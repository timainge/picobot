"""FastAPI APIRouter with all REST endpoints versioned under /api/v1/.

Services are accessed via request.app.state (wired by Task F):
  - app.state.agent_loop     — AgentLoop
  - app.state.session_manager — SessionManager
  - app.state.cron_service   — CronService (may be None)
  - app.state.kb             — WorkspaceIndex
  - app.state.config         — Config
"""

from __future__ import annotations

import re
import subprocess
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from fastapi import APIRouter, HTTPException, Request

from picobot.api.models import (
    AgentStatus,
    CronCreateRequest,
    CronJobInfo,
    CronScheduleSpec,
    CronSummary,
    DaemonStatus,
    KBEntryFull,
    KBEntryInfo,
    KBSearchRequest,
    KBSearchResponse,
    KBSearchResult,
    KBStoreRequest,
    KBSummary,
    KBTopicInfo,
    SessionDetailResponse,
    SessionInfo,
    SessionListResponse,
    SessionMessage,
    SessionsSummary,
    StatusResponse,
    SubagentInfo,
    SubagentSpawnRequest,
    SubagentsSummary,
    ToolDefinition,
    ToolListResponse,
    WorkspaceStatus,
)
from picobot.config.loader import load_config
from picobot.dashboard.data import (
    read_cron_jobs,
    read_daemon_status,
    read_kb_tree,
    read_recent_logs,
    read_subagent_registry,
    read_todo,
)

router = APIRouter()


# ------------------------------------------------------------------
# Internal helpers
# ------------------------------------------------------------------


def _redact_config(data: Any) -> Any:
    """Recursively mask values for keys containing 'api_key' or ending with 'key'."""
    if isinstance(data, dict):
        result = {}
        for k, v in data.items():
            k_lower = k.lower()
            if "api_key" in k_lower or k_lower.endswith("key"):
                if isinstance(v, str) and v:
                    result[k] = f"sk-...{v[-4:]}" if len(v) > 4 else "***"
                else:
                    result[k] = v
            else:
                result[k] = _redact_config(v)
        return result
    if isinstance(data, list):
        return [_redact_config(item) for item in data]
    return data


def _ms_to_iso(ms: int | None) -> str | None:
    """Convert a milliseconds-since-epoch timestamp to ISO 8601 string."""
    if ms is None:
        return None
    return datetime.fromtimestamp(ms / 1000, UTC).isoformat().replace("+00:00", "Z")


def _deep_merge(base: dict, override: dict) -> dict:
    """Recursively merge *override* into *base* (non-destructive on base)."""
    result = dict(base)
    for k, v in override.items():
        if k in result and isinstance(result[k], dict) and isinstance(v, dict):
            result[k] = _deep_merge(result[k], v)
        else:
            result[k] = v
    return result


def _cron_job_to_info(job: Any) -> CronJobInfo:
    """Convert a CronJob dataclass to a CronJobInfo response model."""
    return CronJobInfo(
        id=job.id,
        name=job.name,
        enabled=job.enabled,
        schedule=CronScheduleSpec(
            kind=job.schedule.kind,
            at_ms=job.schedule.at_ms,
            every_ms=job.schedule.every_ms,
            expr=job.schedule.expr,
            tz=job.schedule.tz,
        ),
        message=job.payload.message,
        next_run_at=_ms_to_iso(job.state.next_run_at_ms),
        last_run_at=_ms_to_iso(job.state.last_run_at_ms),
        last_status=job.state.last_status,
    )


def _cron_dict_to_info(d: dict) -> CronJobInfo:
    """Convert a raw cron dict (from disk) to a CronJobInfo response model."""
    schedule = d.get("schedule", {})
    state = d.get("state", {})
    payload = d.get("payload", {})
    return CronJobInfo(
        id=d.get("id", ""),
        name=d.get("name", ""),
        enabled=d.get("enabled", True),
        schedule=CronScheduleSpec(
            kind=schedule.get("kind", "every"),
            at_ms=schedule.get("atMs"),
            every_ms=schedule.get("everyMs"),
            expr=schedule.get("expr"),
            tz=schedule.get("tz"),
        ),
        message=payload.get("message", ""),
        next_run_at=_ms_to_iso(state.get("nextRunAtMs")),
        last_run_at=_ms_to_iso(state.get("lastRunAtMs")),
        last_status=state.get("lastStatus"),
    )


def _subagent_dict_to_info(d: dict) -> SubagentInfo:
    """Convert a raw subagent registry dict to a SubagentInfo response model."""
    return SubagentInfo(
        id=d.get("id", ""),
        label=d.get("label", ""),
        task=d.get("task", ""),
        status=d.get("status", "unknown"),
        result=d.get("result"),
        spawned_at=d.get("spawned_at", ""),
        completed_at=d.get("completed_at"),
        delivered=d.get("delivered", False),
    )


def _parse_kb_frontmatter(content: str) -> dict:
    """Parse YAML frontmatter from a KB markdown file."""
    import yaml

    match = re.match(r"^---\n(.*?)\n---\n?", content, re.DOTALL)
    if not match:
        return {}
    try:
        return yaml.safe_load(match.group(1)) or {}
    except Exception:
        return {}


def _kb_path_to_entry_info(file_path: Path, base: Path) -> KBEntryInfo | None:
    """Parse a KB entry file into a KBEntryInfo model."""
    try:
        content = file_path.read_text(encoding="utf-8")
    except OSError:
        return None
    fm = _parse_kb_frontmatter(content)
    rel = str(file_path.relative_to(base))
    return KBEntryInfo(
        path=rel,
        title=fm.get("title", file_path.stem),
        topic=fm.get("topic", file_path.parent.name),
        tags=fm.get("tags") or [],
        created=fm.get("created", ""),
        updated=fm.get("updated", ""),
    )


def _workspace_git_status(workspace: Path) -> tuple[bool, str | None]:
    """Return (git_clean, last_commit_summary) for the workspace directory."""
    try:
        result = subprocess.run(
            ["git", "-C", str(workspace), "status", "--porcelain"],
            capture_output=True, text=True, timeout=5,
        )
        git_clean = result.returncode == 0 and not result.stdout.strip()
    except Exception:
        git_clean = True

    try:
        result = subprocess.run(
            ["git", "-C", str(workspace), "log", "-1", "--format=%H %s"],
            capture_output=True, text=True, timeout=5,
        )
        last_commit = result.stdout.strip() or None
    except Exception:
        last_commit = None

    return git_clean, last_commit


def _get_kb_base(request: Request) -> Path:
    """Resolve the knowledge base root path from app state or config."""
    kb = getattr(request.app.state, "kb", None)
    if kb:
        return kb.base
    config = getattr(request.app.state, "config", None) or load_config()
    return config.workspace_path / "knowledge"


def _get_config(request: Request) -> Any:
    """Resolve the Config from app state or load from disk."""
    return getattr(request.app.state, "config", None) or load_config()


# ------------------------------------------------------------------
# Status
# ------------------------------------------------------------------


@router.get("/api/v1/status", response_model=StatusResponse)
async def get_status(request: Request) -> StatusResponse:
    daemon_data = read_daemon_status()
    daemon = DaemonStatus(running=daemon_data["running"], pid=daemon_data.get("pid"))

    config = _get_config(request)
    agent_loop = getattr(request.app.state, "agent_loop", None)
    tools_available: list[str] = agent_loop.tools.tool_names if agent_loop else []
    agent = AgentStatus(
        model=config.agents.defaults.model,
        token_budget=config.agents.defaults.token_budget,
        max_iterations=config.agents.defaults.max_tool_iterations,
        tools_available=tools_available,
    )

    session_manager = getattr(request.app.state, "session_manager", None)
    total_sessions = len(session_manager.list_sessions()) if session_manager else 0
    sessions = SessionsSummary(active=0, total=total_sessions)

    subagent_list = read_subagent_registry()
    running_count = sum(1 for s in subagent_list if s.get("status") == "running")
    completed_count = sum(1 for s in subagent_list if s.get("status") == "completed")
    failed_count = sum(1 for s in subagent_list if s.get("status") == "failed")
    subagents = SubagentsSummary(running=running_count, completed=completed_count, failed=failed_count)

    cron_list = read_cron_jobs()
    enabled_count = sum(1 for c in cron_list if c.get("enabled", True))
    disabled_count = len(cron_list) - enabled_count
    next_run_ms: int | None = None
    for c in cron_list:
        nrms = c.get("state", {}).get("nextRunAtMs")
        if nrms and (next_run_ms is None or nrms < next_run_ms):
            next_run_ms = nrms
    cron = CronSummary(
        enabled=enabled_count,
        disabled=disabled_count,
        next_run_at=_ms_to_iso(next_run_ms),
    )

    kb_tree = read_kb_tree()
    kb = KBSummary(topics=len(kb_tree), total_entries=sum(kb_tree.values()))

    workspace = config.workspace_path
    git_clean, last_commit = _workspace_git_status(workspace)
    ws = WorkspaceStatus(path=str(workspace), git_clean=git_clean, last_commit=last_commit)

    return StatusResponse(
        daemon=daemon,
        agent=agent,
        sessions=sessions,
        subagents=subagents,
        cron=cron,
        kb=kb,
        workspace=ws,
    )


# ------------------------------------------------------------------
# Sub-agents
# ------------------------------------------------------------------


@router.get("/api/v1/subagents", response_model=list[SubagentInfo])
async def list_subagents() -> list[SubagentInfo]:
    return [_subagent_dict_to_info(d) for d in read_subagent_registry()]


@router.get("/api/v1/subagents/{subagent_id}", response_model=SubagentInfo)
async def get_subagent(subagent_id: str) -> SubagentInfo:
    for d in read_subagent_registry():
        if d.get("id") == subagent_id:
            return _subagent_dict_to_info(d)
    raise HTTPException(status_code=404, detail="Subagent not found")


@router.post("/api/v1/subagents", response_model=SubagentInfo)
async def spawn_subagent(request: Request, body: SubagentSpawnRequest) -> SubagentInfo:
    agent_loop = getattr(request.app.state, "agent_loop", None)
    if not agent_loop:
        raise HTTPException(status_code=503, detail="Agent loop not available")

    result_msg = await agent_loop.subagents.spawn(task=body.task, label=body.label)

    # Extract the task_id from the return string: "Subagent [...] started (id: <id>, depth: ...)"
    id_match = re.search(r"\(id:\s*([a-f0-9]+)", result_msg)
    if id_match:
        task_id = id_match.group(1)
        for d in read_subagent_registry():
            if d.get("id") == task_id:
                return _subagent_dict_to_info(d)

    raise HTTPException(status_code=500, detail="Failed to retrieve spawned subagent info")


# ------------------------------------------------------------------
# Cron
# ------------------------------------------------------------------


@router.get("/api/v1/cron", response_model=list[CronJobInfo])
async def list_cron() -> list[CronJobInfo]:
    return [_cron_dict_to_info(d) for d in read_cron_jobs()]


@router.get("/api/v1/cron/{job_id}", response_model=CronJobInfo)
async def get_cron_job(job_id: str, request: Request) -> CronJobInfo:
    cron_service = getattr(request.app.state, "cron_service", None)
    if cron_service:
        for job in cron_service.list_jobs(include_disabled=True):
            if job.id == job_id:
                return _cron_job_to_info(job)
    else:
        for d in read_cron_jobs():
            if d.get("id") == job_id:
                return _cron_dict_to_info(d)
    raise HTTPException(status_code=404, detail="Cron job not found")


@router.post("/api/v1/cron", response_model=CronJobInfo)
async def create_cron_job(request: Request, body: CronCreateRequest) -> CronJobInfo:
    cron_service = getattr(request.app.state, "cron_service", None)
    if not cron_service:
        raise HTTPException(status_code=503, detail="Cron service not available")

    from picobot.cron.types import CronSchedule

    schedule = CronSchedule(
        kind=body.schedule.kind,
        at_ms=body.schedule.at_ms,
        every_ms=body.schedule.every_ms,
        expr=body.schedule.expr,
        tz=body.schedule.tz,
    )
    job = cron_service.add_job(
        name=body.name,
        schedule=schedule,
        message=body.message,
        delete_after_run=body.delete_after_run,
    )
    return _cron_job_to_info(job)


@router.put("/api/v1/cron/{job_id}", response_model=CronJobInfo)
async def update_cron_job(job_id: str, request: Request) -> CronJobInfo:
    cron_service = getattr(request.app.state, "cron_service", None)
    if not cron_service:
        raise HTTPException(status_code=503, detail="Cron service not available")

    body = await request.json()
    enabled = body.get("enabled")
    if enabled is not None:
        job = cron_service.enable_job(job_id, enabled=bool(enabled))
        if job:
            return _cron_job_to_info(job)

    raise HTTPException(status_code=404, detail="Cron job not found")


@router.delete("/api/v1/cron/{job_id}")
async def delete_cron_job(job_id: str, request: Request) -> dict:
    cron_service = getattr(request.app.state, "cron_service", None)
    if not cron_service:
        raise HTTPException(status_code=503, detail="Cron service not available")

    removed = cron_service.remove_job(job_id)
    if not removed:
        raise HTTPException(status_code=404, detail="Cron job not found")
    return {"deleted": True}


@router.post("/api/v1/cron/{job_id}/trigger")
async def trigger_cron_job(job_id: str, request: Request) -> dict:
    cron_service = getattr(request.app.state, "cron_service", None)
    if not cron_service:
        raise HTTPException(status_code=503, detail="Cron service not available")

    triggered = await cron_service.run_job(job_id, force=True)
    if not triggered:
        raise HTTPException(status_code=404, detail="Cron job not found")
    return {"triggered": True}


# ------------------------------------------------------------------
# Logs
# ------------------------------------------------------------------


@router.get("/api/v1/logs")
async def get_logs(n: int = 50) -> list[dict]:
    return read_recent_logs(n)


# ------------------------------------------------------------------
# Sessions
# ------------------------------------------------------------------


@router.get("/api/v1/sessions", response_model=SessionListResponse)
async def list_sessions(request: Request, offset: int = 0, limit: int = 50) -> SessionListResponse:
    session_manager = getattr(request.app.state, "session_manager", None)
    if not session_manager:
        raise HTTPException(status_code=503, detail="Session manager not available")

    all_sessions = session_manager.list_sessions()
    total = len(all_sessions)
    page = all_sessions[offset : offset + limit]

    infos = []
    for s in page:
        created_at = s.get("created_at")
        updated_at = s.get("updated_at")
        if isinstance(created_at, str):
            created_at = datetime.fromisoformat(created_at)
        if isinstance(updated_at, str):
            updated_at = datetime.fromisoformat(updated_at)
        infos.append(SessionInfo(
            key=s["key"],
            created_at=created_at or datetime.now(),
            updated_at=updated_at or datetime.now(),
            message_count=s.get("metadata", {}).get("message_count", 0),
        ))

    return SessionListResponse(sessions=infos, total=total, offset=offset, limit=limit)


@router.get("/api/v1/sessions/{key}/messages", response_model=list[SessionMessage])
async def get_session_messages(key: str, request: Request, offset: int = 0, limit: int = 50) -> list[SessionMessage]:
    session_manager = getattr(request.app.state, "session_manager", None)
    if not session_manager:
        raise HTTPException(status_code=503, detail="Session manager not available")

    session = session_manager._load(key)
    if session is None:
        raise HTTPException(status_code=404, detail="Session not found")

    page = session.messages[offset : offset + limit]
    return [
        SessionMessage(role=m["role"], content=m["content"], timestamp=m.get("timestamp"))
        for m in page
    ]


@router.get("/api/v1/sessions/{key}", response_model=SessionDetailResponse)
async def get_session(key: str, request: Request) -> SessionDetailResponse:
    session_manager = getattr(request.app.state, "session_manager", None)
    if not session_manager:
        raise HTTPException(status_code=503, detail="Session manager not available")

    session = session_manager._load(key)
    if session is None:
        raise HTTPException(status_code=404, detail="Session not found")

    messages = [
        SessionMessage(role=m["role"], content=m["content"], timestamp=m.get("timestamp"))
        for m in session.messages
    ]
    return SessionDetailResponse(
        key=session.key,
        created_at=session.created_at,
        updated_at=session.updated_at,
        message_count=len(session.messages),
        messages=messages,
    )


@router.delete("/api/v1/sessions/{key}")
async def delete_session(key: str, request: Request) -> dict:
    session_manager = getattr(request.app.state, "session_manager", None)
    if not session_manager:
        raise HTTPException(status_code=503, detail="Session manager not available")

    deleted = session_manager.delete(key)
    if not deleted:
        raise HTTPException(status_code=404, detail="Session not found")
    return {"deleted": True}


# ------------------------------------------------------------------
# Knowledge Base
# ------------------------------------------------------------------


@router.get("/api/v1/kb/topics", response_model=list[KBTopicInfo])
async def list_kb_topics(request: Request) -> list[KBTopicInfo]:
    base = _get_kb_base(request)
    if not base.exists():
        return []

    topics = []
    try:
        for item in sorted(base.iterdir()):
            if item.is_dir() and not item.name.startswith("."):
                entries = [f for f in item.glob("*.md") if f.name != "README.md"]
                topics.append(KBTopicInfo(name=item.name, entry_count=len(entries)))
    except OSError:
        pass
    return topics


@router.get("/api/v1/kb/topics/{topic}", response_model=list[KBEntryInfo])
async def list_kb_topic_entries(topic: str, request: Request) -> list[KBEntryInfo]:
    base = _get_kb_base(request)
    topic_dir = base / topic
    if not topic_dir.is_dir():
        raise HTTPException(status_code=404, detail="Topic not found")

    entries = []
    for f in sorted(topic_dir.glob("*.md")):
        if f.name == "README.md":
            continue
        info = _kb_path_to_entry_info(f, base)
        if info:
            entries.append(info)
    return entries


@router.get("/api/v1/kb/entries/{path:path}", response_model=KBEntryFull)
async def get_kb_entry(path: str, request: Request) -> KBEntryFull:
    base = _get_kb_base(request)
    target = (base / path).resolve()
    if not str(target).startswith(str(base.resolve())):
        raise HTTPException(status_code=400, detail="Path escapes knowledge base")
    if not target.exists():
        raise HTTPException(status_code=404, detail="Entry not found")

    try:
        content = target.read_text(encoding="utf-8")
    except OSError as e:
        raise HTTPException(status_code=500, detail=str(e))

    fm = _parse_kb_frontmatter(content)
    rel = str(target.relative_to(base))
    return KBEntryFull(
        path=rel,
        title=fm.get("title", target.stem),
        topic=fm.get("topic", target.parent.name),
        tags=fm.get("tags") or [],
        created=fm.get("created", ""),
        updated=fm.get("updated", ""),
        content=content,
    )


@router.post("/api/v1/kb/entries", response_model=KBEntryInfo)
async def store_kb_entry(request: Request, body: KBStoreRequest) -> KBEntryInfo:
    import re as _re
    from datetime import datetime as _dt

    import yaml as _yaml

    base = _get_kb_base(request)
    topic_dir = base / body.topic
    topic_dir.mkdir(parents=True, exist_ok=True)

    # Slugify the title to build the filename
    slug = body.title.lower()
    slug = _re.sub(r"[^\w\s-]", "", slug)
    slug = _re.sub(r"[\s_]+", "-", slug).strip("-")
    slug = slug[:60] or "entry"
    file_path = topic_dir / f"{slug}.md"

    # Avoid overwriting: append -1, -2, ... if needed
    if file_path.exists():
        counter = 1
        while file_path.exists():
            file_path = topic_dir / f"{slug}-{counter}.md"
            counter += 1

    now = _dt.now().strftime("%Y-%m-%d")
    tags = body.tags or []
    frontmatter = _yaml.dump(
        {"title": body.title, "topic": body.topic, "tags": tags, "created": now, "updated": now},
        default_flow_style=False,
        allow_unicode=True,
    ).strip()
    file_content = f"---\n{frontmatter}\n---\n\n# {body.title}\n\n{body.content}"

    try:
        file_path.write_text(file_content, encoding="utf-8")
    except OSError as e:
        raise HTTPException(status_code=500, detail=f"Failed to write entry: {e}")

    info = _kb_path_to_entry_info(file_path, base)
    if not info:
        raise HTTPException(status_code=500, detail="Failed to read stored entry")
    return info


@router.post("/api/v1/kb/search", response_model=KBSearchResponse)
async def search_kb(request: Request, body: KBSearchRequest) -> KBSearchResponse:
    kb = getattr(request.app.state, "kb", None)
    base = _get_kb_base(request)

    if kb:
        results = _kb_structured_search(kb, body.query, body.topic)
    else:
        results = _kb_direct_search(base, body.query, body.topic)

    return KBSearchResponse(results=results, phase="frontmatter+fulltext")


def _kb_structured_search(kb: Any, query: str, topic: str | None) -> list[KBSearchResult]:
    """Perform structured search using WorkspaceIndex internals."""
    raw = kb._search_frontmatter(query, topic)
    if len(raw) < 3:
        fulltext = kb._search_fulltext(query, topic)
        seen = {r["path"] for r in raw}
        for r in fulltext:
            if r["path"] not in seen:
                raw.append(r)
                seen.add(r["path"])
    return [
        KBSearchResult(
            path=r["path"],
            title=r["title"],
            score=r["score"],
            snippet=r.get("snippet", ""),
        )
        for r in raw[:10]
    ]


def _kb_direct_search(base: Path, query: str, topic: str | None) -> list[KBSearchResult]:
    """Fallback KB search without a live WorkspaceIndex instance."""
    terms = [t for t in query.lower().split() if len(t) >= 2]
    if not terms:
        return []

    search_root = base / topic if topic else base
    if not search_root.exists():
        return []

    pattern = "*.md" if topic else "**/*.md"
    results: list[KBSearchResult] = []
    for f in search_root.glob(pattern):
        if f.name == "README.md" or not f.is_file():
            continue
        try:
            content = f.read_text(encoding="utf-8")
        except OSError:
            continue

        fm = _parse_kb_frontmatter(content)
        title = fm.get("title", f.stem)
        tags = [t.lower() for t in (fm.get("tags") or [])]
        searchable = title.lower().split() + tags
        overlap = sum(1 for t in terms if any(t in w for w in searchable))
        if overlap > 0:
            results.append(KBSearchResult(
                path=str(f.relative_to(base)),
                title=title,
                score=overlap / len(terms),
                snippet="",
            ))

    results.sort(key=lambda r: r.score, reverse=True)
    return results[:10]


@router.post("/api/v1/kb/sync")
async def sync_kb(request: Request) -> dict:
    kb = getattr(request.app.state, "kb", None)
    if not kb:
        raise HTTPException(status_code=503, detail="Knowledge base not available")
    result = kb.sync()
    return {"result": result}


# ------------------------------------------------------------------
# Tools
# ------------------------------------------------------------------


@router.get("/api/v1/tools", response_model=ToolListResponse)
async def list_tools(request: Request) -> ToolListResponse:
    agent_loop = getattr(request.app.state, "agent_loop", None)
    if not agent_loop:
        raise HTTPException(status_code=503, detail="Agent loop not available")

    defs = []
    for schema in agent_loop.tools.get_definitions():
        fn = schema.get("function", {})
        defs.append(ToolDefinition(
            name=fn.get("name", ""),
            description=fn.get("description", ""),
            parameters=fn.get("parameters", {}),
        ))
    return ToolListResponse(tools=defs)


@router.get("/api/v1/tools/{name}", response_model=ToolDefinition)
async def get_tool(name: str, request: Request) -> ToolDefinition:
    agent_loop = getattr(request.app.state, "agent_loop", None)
    if not agent_loop:
        raise HTTPException(status_code=503, detail="Agent loop not available")

    tool = agent_loop.tools.get(name)
    if not tool:
        raise HTTPException(status_code=404, detail="Tool not found")

    schema = tool.to_schema()
    fn = schema.get("function", {})
    return ToolDefinition(
        name=fn.get("name", ""),
        description=fn.get("description", ""),
        parameters=fn.get("parameters", {}),
    )


# ------------------------------------------------------------------
# Config
# ------------------------------------------------------------------


@router.get("/api/v1/config")
async def get_config(request: Request) -> dict:
    config = _get_config(request)
    return _redact_config(config.model_dump())


@router.get("/api/v1/config/schema")
async def get_config_schema() -> dict:
    from picobot.config.schema import Config

    return Config.model_json_schema()


@router.patch("/api/v1/config")
async def patch_config(request: Request) -> dict:
    from picobot.config.loader import save_config
    from picobot.config.schema import Config

    config = _get_config(request)
    body = await request.json()
    merged = _deep_merge(config.model_dump(), body)
    updated = Config.model_validate(merged)
    save_config(updated)
    if hasattr(request.app.state, "config"):
        request.app.state.config = updated
    return _redact_config(updated.model_dump())


# ------------------------------------------------------------------
# Workspace
# ------------------------------------------------------------------


@router.get("/api/v1/workspace/todo")
async def get_workspace_todo() -> dict:
    return {"content": read_todo()}


@router.get("/api/v1/workspace/status", response_model=WorkspaceStatus)
async def get_workspace_status(request: Request) -> WorkspaceStatus:
    config = _get_config(request)
    workspace = config.workspace_path
    git_clean, last_commit = _workspace_git_status(workspace)
    return WorkspaceStatus(path=str(workspace), git_clean=git_clean, last_commit=last_commit)


@router.get("/api/v1/workspace/files")
async def list_workspace_files(request: Request, path: str = ".") -> list[str]:
    config = _get_config(request)
    workspace = config.workspace_path
    target = (workspace / path).resolve()
    if not str(target).startswith(str(workspace.resolve())):
        raise HTTPException(status_code=400, detail="Path escapes workspace")
    if not target.exists():
        raise HTTPException(status_code=404, detail="Path not found")

    if target.is_file():
        return [str(target.relative_to(workspace))]

    files: list[str] = []
    try:
        for f in sorted(target.rglob("*")):
            if f.is_file():
                files.append(str(f.relative_to(workspace)))
    except OSError as e:
        raise HTTPException(status_code=500, detail=str(e))
    return files


@router.get("/api/v1/workspace/files/{path:path}")
async def read_workspace_file(path: str, request: Request) -> dict:
    config = _get_config(request)
    workspace = config.workspace_path
    target = (workspace / path).resolve()
    if not str(target).startswith(str(workspace.resolve())):
        raise HTTPException(status_code=400, detail="Path escapes workspace")
    if not target.exists():
        raise HTTPException(status_code=404, detail="File not found")
    if not target.is_file():
        raise HTTPException(status_code=400, detail="Path is not a file")

    try:
        content = target.read_text(encoding="utf-8")
    except OSError as e:
        raise HTTPException(status_code=500, detail=str(e))
    return {"content": content}
