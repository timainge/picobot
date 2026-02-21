"""Data reader functions for the picobot dashboard.

These functions read directly from picobot's on-disk data stores
(registry JSON, cron jobs JSON, JSONL logs, workspace files) and
return plain dicts/lists suitable for JSON serialisation or template
rendering.
"""

import json
from pathlib import Path

PICOBOT_HOME = Path.home() / ".picobot"
DATA_DIR = PICOBOT_HOME / "data"
WORKSPACE_DIR = PICOBOT_HOME / "workspace"


# ------------------------------------------------------------------
# Sub-agent registry
# ------------------------------------------------------------------

def read_subagent_registry() -> list[dict]:
    """Return all sub-agent entries from the registry."""
    path = DATA_DIR / "subagents" / "registry.json"
    if not path.exists():
        return []
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return []


# ------------------------------------------------------------------
# Cron jobs
# ------------------------------------------------------------------

def read_cron_jobs() -> list[dict]:
    """Return all cron jobs from the store."""
    path = DATA_DIR / "cron" / "jobs.json"
    if not path.exists():
        return []
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return data.get("jobs", [])
    except (json.JSONDecodeError, OSError):
        return []


# ------------------------------------------------------------------
# Activity logs
# ------------------------------------------------------------------

def read_recent_logs(n: int = 50) -> list[dict]:
    """Return the most recent *n* tool-call log entries across all sessions.

    Reads every ``*.jsonl`` file under ``~/.picobot/data/logs/``, collects
    entries of type ``tool_call``, and returns the newest *n* sorted by
    timestamp descending.
    """
    logs_dir = DATA_DIR / "logs"
    if not logs_dir.exists():
        return []

    entries: list[dict] = []
    for log_file in logs_dir.glob("*.jsonl"):
        try:
            for line in log_file.read_text(encoding="utf-8").splitlines():
                line = line.strip()
                if not line:
                    continue
                try:
                    entry = json.loads(line)
                    if entry.get("type") == "tool_call":
                        entries.append(entry)
                except json.JSONDecodeError:
                    continue
        except OSError:
            continue

    entries.sort(key=lambda e: e.get("timestamp", ""), reverse=True)
    return entries[:n]


# ------------------------------------------------------------------
# Knowledge base tree
# ------------------------------------------------------------------

def read_kb_tree() -> list[dict]:
    """Return the KB topic tree as a list of topic dicts.

    Each dict has ``name`` (topic directory name) and ``entries`` (list of
    relative file paths within the topic, excluding README.md).
    """
    kb_dir = WORKSPACE_DIR / "knowledge"
    if not kb_dir.exists():
        return []

    topics = []
    for item in sorted(kb_dir.iterdir()):
        if item.is_dir() and not item.name.startswith("."):
            files = sorted(
                str(f.relative_to(kb_dir))
                for f in item.glob("*.md")
                if f.name != "README.md"
            )
            topics.append({"name": item.name, "entries": files})
    return topics


# ------------------------------------------------------------------
# Daemon / service status
# ------------------------------------------------------------------

def read_daemon_status() -> dict:
    """Return a simple status dict for the picobot installation.

    This is a read-only check of on-disk artefacts; it does not
    inspect running processes.
    """
    config_exists = (PICOBOT_HOME / "config.json").exists()
    workspace_exists = WORKSPACE_DIR.exists()
    registry_path = DATA_DIR / "subagents" / "registry.json"
    cron_path = DATA_DIR / "cron" / "jobs.json"

    subagent_count = 0
    if registry_path.exists():
        try:
            entries = json.loads(registry_path.read_text(encoding="utf-8"))
            subagent_count = len(entries)
        except (json.JSONDecodeError, OSError):
            pass

    cron_count = 0
    if cron_path.exists():
        try:
            data = json.loads(cron_path.read_text(encoding="utf-8"))
            cron_count = len(data.get("jobs", []))
        except (json.JSONDecodeError, OSError):
            pass

    return {
        "config_exists": config_exists,
        "workspace_exists": workspace_exists,
        "subagent_count": subagent_count,
        "cron_job_count": cron_count,
    }


# ------------------------------------------------------------------
# TODO.md
# ------------------------------------------------------------------

def read_todo() -> str:
    """Return the raw contents of TODO.md, or an empty string."""
    path = WORKSPACE_DIR / "TODO.md"
    if not path.exists():
        return ""
    try:
        return path.read_text(encoding="utf-8")
    except OSError:
        return ""
