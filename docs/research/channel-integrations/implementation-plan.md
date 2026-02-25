# Implementation Plan: Universal API

**Date**: 2026-02-25
**Based on**: [universal-option.md](universal-option.md)

---

## Overview

Build a universal API server (`picobot serve`) that exposes picobot's full capabilities over two transports: **REST** (state & control) and **WebSocket** (conversation + observation). This replaces the need for platform-specific channel adapters. External clients (Telegram bots, Slack bots, macOS apps, web UIs) consume this API.

### Dependency Graph

```
                    ┌──────────┐
                    │  Task A  │  Pydantic response models
                    │  Models  │  (no dependencies)
                    └────┬─────┘
                         │
              ┌──────────┼──────────┐
              │          │          │
         ┌────▼───┐ ┌───▼────┐ ┌──▼───────┐
         │ Task B │ │ Task C │ │ Task D   │
         │  REST  │ │  Auth  │ │ Event Bus│
         └────┬───┘ └───┬────┘ └──┬───────┘
              │         │         │
              └─────────┼─────────┘
                        │
                   ┌────▼────┐
                   │ Task E  │
                   │WebSocket│
                   └────┬────┘
                        │
                   ┌────▼────┐
                   │ Task F  │
                   │  CLI +  │
                   │  Daemon │
                   └────┬────┘
                        │
                   ┌────▼────┐
                   │ Task G  │
                   │  Tests  │
                   └─────────┘
```

**Parallel opportunities**: Tasks B, C, and D can all run in parallel after A completes. Everything else is sequential.

---

## Task A: Pydantic Response Models

**Depends on**: Nothing
**Blocks**: B, C, D, E
**Estimated size**: ~150 lines across 1 file

### What

Create the Pydantic models that define the API's data contracts. These are used by FastAPI for automatic OpenAPI schema generation, response serialization, and request validation. Every subsequent task imports from this module.

### Where

Create `picobot/api/models.py` (new file).

### Models to Define

```python
# System status
class DaemonStatus(BaseModel): running: bool; pid: int | None
class AgentStatus(BaseModel): model: str; token_budget: int; max_iterations: int; tools_available: list[str]
class SessionsSummary(BaseModel): active: int; total: int
class SubagentsSummary(BaseModel): running: int; completed: int; failed: int
class CronSummary(BaseModel): enabled: int; disabled: int; next_run_at: str | None
class KBSummary(BaseModel): topics: int; total_entries: int
class WorkspaceStatus(BaseModel): path: str; git_clean: bool; last_commit: str | None
class StatusResponse(BaseModel): daemon: DaemonStatus; agent: AgentStatus; sessions: SessionsSummary; subagents: SubagentsSummary; cron: CronSummary; kb: KBSummary; workspace: WorkspaceStatus

# Sessions
class SessionInfo(BaseModel): key: str; created_at: datetime; updated_at: datetime; message_count: int
class SessionListResponse(BaseModel): sessions: list[SessionInfo]; total: int; offset: int; limit: int
class SessionMessage(BaseModel): role: str; content: str; timestamp: str | None = None
class SessionDetailResponse(BaseModel): key: str; created_at: datetime; updated_at: datetime; message_count: int; messages: list[SessionMessage]

# Knowledge Base
class KBTopicInfo(BaseModel): name: str; entry_count: int
class KBEntryInfo(BaseModel): path: str; title: str; topic: str; tags: list[str]; created: str; updated: str
class KBEntryFull(KBEntryInfo): content: str
class KBSearchRequest(BaseModel): query: str; topic: str | None = None
class KBSearchResult(BaseModel): path: str; title: str; score: float; snippet: str
class KBSearchResponse(BaseModel): results: list[KBSearchResult]; phase: str
class KBStoreRequest(BaseModel): topic: str; title: str; content: str; tags: list[str] = []

# Sub-agents
class SubagentInfo(BaseModel): id: str; label: str; task: str; status: str; result: str | None; spawned_at: str; completed_at: str | None; delivered: bool
class SubagentSpawnRequest(BaseModel): task: str; label: str | None = None

# Cron
class CronScheduleSpec(BaseModel): kind: str; at_ms: int | None = None; every_ms: int | None = None; expr: str | None = None; tz: str | None = None
class CronJobInfo(BaseModel): id: str; name: str; enabled: bool; schedule: CronScheduleSpec; message: str; next_run_at: str | None; last_run_at: str | None; last_status: str | None
class CronCreateRequest(BaseModel): name: str; schedule: CronScheduleSpec; message: str; delete_after_run: bool = False

# Tools
class ToolDefinition(BaseModel): name: str; description: str; parameters: dict
class ToolListResponse(BaseModel): tools: list[ToolDefinition]

# Config
class ConfigResponse(BaseModel): model_config = ConfigDict(extra="allow")  # dynamic shape, secrets redacted

# Errors
class ErrorResponse(BaseModel): error: str; code: str

# WebSocket events (for documentation/typing, not serialization)
class ConversationEvent(BaseModel): type: str  # text_delta, reasoning_delta, tool_start, tool_done, response, error
class ObserveEvent(BaseModel): type: Literal["observe"]; topic: str; data: dict
```

### Project Context

- Picobot uses Pydantic v2 (`pydantic>=2.0.0` is in pyproject.toml)
- Existing config models are in `picobot/config/schema.py` — use `from pydantic import BaseModel, Field, ConfigDict`
- Follow existing code style: `from __future__ import annotations` if using `int | None` in dataclass-style fields
- ruff linting: `select = ["E", "F", "I", "N", "W"]`, ignore E501 (no line length limit)

### Acceptance Criteria

- All models importable from `picobot.api.models`
- `ruff check picobot/api/models.py` passes
- Models can be instantiated with example data (basic unit test)

---

## Task B: REST State & Control Endpoints

**Depends on**: A (models)
**Blocks**: E, F
**Estimated size**: ~250 lines across 1-2 files

### What

Extend the existing read-only JSON API endpoints into a full REST API with CRUD operations, versioned under `/api/v1/`. The existing `web/app.py` has 6 read-only endpoints that return raw dicts. This task versions them, adds response models, and adds write endpoints for KB, cron, sub-agents, sessions, config, and workspace.

### Where

Create `picobot/api/routes.py` (new file) with an `APIRouter`. The existing `picobot/web/app.py` stays as-is for now (the HTMX dashboard). The new `picobot serve` command (Task F) will mount the API router onto a new FastAPI app alongside the existing dashboard.

### Endpoints to Implement

**Read endpoints** (port from existing `web/app.py`, add response models):
```
GET /api/v1/status           → StatusResponse
GET /api/v1/subagents        → list[SubagentInfo]
GET /api/v1/cron             → list[CronJobInfo]
GET /api/v1/logs?n=50        → list[dict]       (keep raw format)
GET /api/v1/kb/topics        → list[KBTopicInfo]
GET /api/v1/workspace/todo   → {"content": str}
GET /api/v1/workspace/status → WorkspaceStatus
```

**New read endpoints:**
```
GET    /api/v1/sessions                    → SessionListResponse
GET    /api/v1/sessions/{key}              → SessionDetailResponse
GET    /api/v1/sessions/{key}/messages     → list[SessionMessage]   (paginated: ?offset=0&limit=50)
GET    /api/v1/kb/topics/{topic}           → list[KBEntryInfo]
GET    /api/v1/kb/entries/{path:path}      → KBEntryFull
GET    /api/v1/subagents/{id}              → SubagentInfo
GET    /api/v1/cron/{id}                   → CronJobInfo
GET    /api/v1/tools                       → ToolListResponse
GET    /api/v1/tools/{name}                → ToolDefinition
GET    /api/v1/config                      → ConfigResponse         (secrets redacted)
GET    /api/v1/config/schema               → dict                   (JSON Schema)
GET    /api/v1/workspace/files?path=.      → list[str]              (file listing)
GET    /api/v1/workspace/files/{path:path} → {"content": str}       (file read, workspace only)
```

**Write endpoints:**
```
POST   /api/v1/kb/entries                  → KBEntryInfo            (body: KBStoreRequest)
POST   /api/v1/kb/search                  → KBSearchResponse       (body: KBSearchRequest)
POST   /api/v1/kb/sync                    → {"result": str}
DELETE /api/v1/sessions/{key}             → {"deleted": true}
POST   /api/v1/subagents                  → SubagentInfo            (body: SubagentSpawnRequest)
POST   /api/v1/cron                       → CronJobInfo             (body: CronCreateRequest)
PUT    /api/v1/cron/{id}                  → CronJobInfo
DELETE /api/v1/cron/{id}                  → {"deleted": true}
POST   /api/v1/cron/{id}/trigger          → {"triggered": true}
PATCH  /api/v1/config                     → ConfigResponse          (body: partial config dict)
```

### How to Access Backend Services

The REST router needs access to live service instances (`AgentLoop`, `SessionManager`, `CronService`, `KnowledgeBase`, etc.). Use FastAPI's dependency injection via `app.state`:

```python
# In the serve command (Task F), services are attached to app.state:
app.state.agent_loop = agent_loop
app.state.session_manager = session_manager
app.state.cron_service = cron_service
app.state.kb = kb

# In route handlers, access via request:
@router.get("/api/v1/sessions")
async def list_sessions(request: Request):
    mgr = request.app.state.session_manager
    return mgr.list_sessions()
```

For read-only endpoints that don't need live services (status, logs, subagents, cron listing), the existing `picobot.dashboard.data` reader functions work fine — they read directly from disk.

For write endpoints (spawn subagent, create cron job, store KB entry), use the live service instances from `app.state`.

### Project Context

- Existing data readers: `from picobot.dashboard.data import read_subagent_registry, read_cron_jobs, read_recent_logs, read_kb_tree, read_daemon_status, read_todo`
- SessionManager: `from picobot.session.manager import SessionManager` — `list_sessions(channel=None)`, `get_or_create(key)`, `delete(key)`, `save(session)`
- KnowledgeBase: `from picobot.agent.knowledge import KnowledgeBase` — `topics()`, `read(path)`, `store(topic, title, content, tags)`, `search(query, topic)`, `sync(remote)`
- CronService: `from picobot.cron.service import CronService` — `list_jobs()`, `add_job(name, schedule, message)`, `remove_job(id)`, `enable_job(id, enabled)`, `run_job(id)`
- ToolRegistry: `agent_loop.tools` — `tool_names`, `get(name)`, `get_definitions()`
- Config: `from picobot.config.loader import load_config` — returns `Config` (Pydantic model). Config file at `~/.picobot/config.json`
- Config redaction: mask API keys to show only last 4 chars (e.g., `sk-...abcd`)
- Workspace path: `config.workspace_path` (expands `~`)

### Acceptance Criteria

- All read endpoints return correctly shaped responses with response models
- Write endpoints correctly call backend services
- `ruff check picobot/api/routes.py` passes
- Config endpoint redacts `api_key` fields
- FastAPI auto-generates valid OpenAPI schema at `/openapi.json`

---

## Task C: Authentication Middleware

**Depends on**: A (models — for ErrorResponse)
**Blocks**: E, F
**Estimated size**: ~80 lines across 1 file

### What

Implement bearer token authentication for the API. Token is auto-generated on first `picobot serve` run and stored at `~/.picobot/api_token`. All REST and WebSocket endpoints require the token. Rate limiting protects against accidental loops.

### Where

Create `picobot/api/auth.py` (new file).

### Components

1. **Token management:**
   - `generate_token() -> str` — generates `pico_` + 32 hex chars, writes to `~/.picobot/api_token`
   - `load_or_create_token() -> str` — reads token file, creates if missing
   - `rotate_token() -> str` — generates new token, overwrites file, returns new token
   - Token file: `~/.picobot/api_token` with mode 0o600

2. **FastAPI dependency for REST:**
   ```python
   async def require_auth(request: Request, authorization: str = Header(None)) -> None:
       # Validates "Bearer {token}" header
       # Raises HTTPException(401) with ErrorResponse body on failure
   ```

3. **WebSocket token validation function:**
   ```python
   def validate_ws_token(token: str | None) -> bool:
       # Called by WebSocket handler (Task E) to check query param token
       # Returns True/False (WebSocket can't use HTTP middleware)
   ```

4. **Rate limiting:**
   - Simple in-memory counter per client IP
   - Max 60 REST requests/minute (configurable via env var `PICOBOT_API_RATE_LIMIT`)
   - Returns 429 with `Retry-After` header when exceeded
   - Implementation: dict of `{ip: (count, window_start)}`, cleaned on access

5. **Token rotation endpoint** (can live here or in routes):
   ```
   POST /api/v1/auth/rotate → {"token": "pico_new..."}
   ```

### Project Context

- `~/.picobot/` directory structure already exists (config, sessions, data dirs are created by `picobot init`)
- Use `pathlib.Path` for file operations (consistent with codebase)
- Use `secrets.token_hex(32)` for token generation
- The token is shared across all clients — picobot is single-user

### Acceptance Criteria

- Token file created with 0o600 permissions on first call
- REST endpoints return 401 without valid Bearer token
- WebSocket validation function returns bool
- Rate limiter returns 429 after exceeding limit
- `ruff check picobot/api/auth.py` passes

---

## Task D: Internal Event Bus

**Depends on**: A (models — for ObserveEvent typing)
**Blocks**: E
**Estimated size**: ~100 lines across 1 file

### What

Create an async event bus that internal components publish to and WebSocket observation subscribers consume from. This is the backbone for real-time state observation — when a sub-agent completes, a cron job fires, or KB changes, the event bus broadcasts to all connected WebSocket clients.

### Where

Create `picobot/api/events.py` (new file).

### Design

```python
class EventBus:
    """Async pub/sub for picobot state change events."""

    def __init__(self):
        self._subscribers: dict[str, set[asyncio.Queue]] = {}  # topic -> queues

    def subscribe(self, topics: list[str]) -> asyncio.Queue:
        """Create a queue that receives events for the given topics."""

    def unsubscribe(self, queue: asyncio.Queue, topics: list[str] | None = None):
        """Remove a queue from given topics (or all if topics is None)."""

    async def publish(self, topic: str, data: dict):
        """Broadcast an event to all subscribers of this topic.
        Non-blocking — drops events for slow consumers (bounded queue)."""

    @property
    def subscriber_count(self) -> int:
        """Total number of active subscriber queues across all topics."""
```

### Topics

- `status` — daemon start/stop, config changes
- `subagents` — spawn, complete, fail
- `cron` — job triggered, completed, failed
- `sessions` — new session, message activity
- `kb` — entry stored, updated, deleted, sync
- `agent_activity` — thinking, tool_call, idle (per session)

### Integration Points (for wiring in Task F)

The event bus needs to be wired into existing services so they publish events. This wiring happens in the `picobot serve` startup (Task F). The event bus itself doesn't import any picobot services — it's a generic pub/sub.

Publishing will happen in Task F by wrapping/hooking service calls:
- After `SubagentManager.spawn()` completes → publish to `subagents`
- After `CronService.run_job()` → publish to `cron`
- After `SessionManager.save()` → publish to `sessions`
- During `process_direct()` on_event callback → publish to `agent_activity`

### Project Context

- Use `asyncio.Queue(maxsize=100)` for bounded subscriber queues — drop oldest events for slow consumers
- The `publish()` method should use `queue.put_nowait()` wrapped in try/except `asyncio.QueueFull` (drop, don't block)
- No external dependencies needed

### Acceptance Criteria

- Subscribe/unsubscribe correctly manages queues per topic
- Publishing to a topic delivers to all subscribers of that topic
- Slow consumers don't block publishers (bounded queue with drop)
- Unsubscribing removes queue from all topics and cancels pending gets
- `ruff check picobot/api/events.py` passes
- Unit test: subscribe, publish, receive, unsubscribe

---

## Task E: WebSocket Handler (Conversation + Observation)

**Depends on**: A (models), C (auth), D (event bus)
**Blocks**: F
**Estimated size**: ~200 lines across 1 file

### What

Implement the WebSocket endpoint at `/ws` that handles both conversation (sending messages to the agent, streaming responses) and observation (subscribing to state-change events). This is the core real-time transport.

### Where

Create `picobot/api/websocket.py` (new file).

### Connection Protocol

```
ws://localhost:7700/ws?token={token}&session={session_key}&observe={topics}
```

- `token` (required) — bearer token for auth
- `session` (optional) — session key for conversation. If omitted, conversation is disabled but can be enabled later by sending a message (which auto-creates a session).
- `observe` (optional) — comma-separated topic names for observation subscriptions

### Handler Structure

```python
async def websocket_handler(websocket: WebSocket, token: str = Query(None), session: str = Query(None), observe: str = Query(None)):
    # 1. Validate token via auth.validate_ws_token()
    # 2. Accept WebSocket connection
    # 3. Set up observation subscriptions via EventBus.subscribe()
    # 4. Send session_started event if session provided
    # 5. Run two concurrent tasks:
    #    a. _read_loop: read client messages, dispatch to agent or handle subscribe/unsubscribe
    #    b. _observe_loop: read from event bus queue, forward to client
    # 6. On disconnect: unsubscribe from event bus, clean up
```

### Client → Server Message Handling

| Message type | Action |
|---|---|
| `{"type": "message", "content": "...", "attachments": [...]}` | Call `agent_loop.process_direct(content, session_key, on_event=_stream_callback)`. If no session exists, create one (key = `"ws:{uuid}"`) and send `session_started`. If another message is already processing on this session, send `{"type": "error", "code": "session_busy"}`. |
| `{"type": "cancel"}` | Cancel in-progress agent processing (set cancellation flag). |
| `{"type": "subscribe", "topics": [...]}` | Add observation subscriptions via event bus. |
| `{"type": "unsubscribe", "topics": [...]}` | Remove observation subscriptions. |
| `{"type": "ping"}` | Reply with `{"type": "pong"}`. |

### Server → Client Event Mapping

The `on_event` callback passed to `process_direct()` translates `LoopEvent` types to WebSocket messages:

```python
async def _stream_callback(event: LoopEvent) -> None:
    if isinstance(event, TextDelta):
        await websocket.send_json({"type": "text_delta", "text": event.text})
    elif isinstance(event, ReasoningDelta):
        await websocket.send_json({"type": "reasoning_delta", "text": event.text})
    elif isinstance(event, ToolCallStart):
        await websocket.send_json({"type": "tool_start", "id": event.id, "tool": event.name, "args": event.arguments})
    elif isinstance(event, ToolCallDone):
        await websocket.send_json({"type": "tool_done", "id": event.id, "tool": event.name, "result_preview": event.result[:500]})
```

After `process_direct()` returns:
```python
await websocket.send_json({"type": "response", "content": result, "session": session_key})
```

Observation events from the event bus queue:
```python
await websocket.send_json({"type": "observe", "topic": topic, "data": data})
```

### Concurrency Model

Two async tasks run concurrently per connection:

1. **Read loop** — `async for data in websocket.iter_json()`, dispatch messages
2. **Observe loop** — `while True: event = await queue.get()`, forward to client

Use `asyncio.gather()` with `return_exceptions=True`. If either task fails (disconnect, error), cancel the other.

Track in-progress `process_direct()` calls per session to prevent concurrent agent turns on the same session. Use a dict: `{session_key: asyncio.Task}`.

### Project Context

- FastAPI WebSocket: `from fastapi import WebSocket, Query` — use `websocket.accept()`, `websocket.send_json()`, `websocket.receive_json()`
- AgentLoop event types: `from picobot.agent.loop import TextDelta, ReasoningDelta, ToolCallStart, ToolCallDone`
- AgentLoop: `await agent_loop.process_direct(content, session_key, on_event=callback)` returns final response string
- SessionManager: accessed via `app.state.session_manager` — `get_or_create(key)` creates session if needed
- EventBus: accessed via `app.state.event_bus`
- Existing JsonChannel (`picobot/channels/json_channel.py`) is the closest reference — it does the same event mapping, just over NDJSON/stdin/stdout instead of WebSocket
- Handle `WebSocketDisconnect` exception for clean disconnect
- Generate session keys as `ws:{uuid4().hex[:8]}` when no session parameter provided

### Acceptance Criteria

- WebSocket connects with valid token, rejects without
- Sending a message produces streaming events (text_delta, tool_start, tool_done, response)
- Observation subscriptions deliver events from the event bus
- Concurrent messages on the same session return `session_busy` error
- Clean disconnect unsubscribes from event bus
- `ruff check picobot/api/websocket.py` passes

---

## Task F: CLI Command + Daemon Integration + Service Wiring

**Depends on**: B (REST), C (auth), D (event bus), E (WebSocket)
**Blocks**: G
**Estimated size**: ~180 lines across 2 files

### What

Create the `picobot serve` CLI command that starts the API server with all services wired together. Also integrate into the existing daemon system so `picobot daemon run --serve` includes the API server.

This is the wiring task — it instantiates all the backend services (`AgentLoop`, `SessionManager`, `CronService`, `KnowledgeBase`), attaches them to the FastAPI app, and starts uvicorn.

### Where

1. Create `picobot/api/app.py` (new file) — FastAPI app factory
2. Modify `picobot/cli/commands.py` — add `serve` command, modify `daemon_run`

### FastAPI App Factory (`picobot/api/app.py`)

```python
def create_api_app(
    agent_loop: AgentLoop,
    session_manager: SessionManager,
    cron_service: CronService | None,
    kb: KnowledgeBase,
    event_bus: EventBus,
) -> FastAPI:
    """Create the universal API FastAPI application."""
    app = FastAPI(title="picobot", version="1.0.0")

    # Attach services to app.state
    app.state.agent_loop = agent_loop
    app.state.session_manager = session_manager
    app.state.cron_service = cron_service
    app.state.kb = kb
    app.state.event_bus = event_bus

    # Mount routes
    app.include_router(api_router)  # from picobot.api.routes
    app.add_api_route("/ws", websocket_handler)  # from picobot.api.websocket

    # Auth middleware
    # Add auth dependency to all /api/v1/ routes

    # Mount existing dashboard (optional, at /dashboard/)
    # from picobot.web.app import app as dashboard_app
    # app.mount("/dashboard", dashboard_app)

    return app
```

### CLI `serve` Command

Add to `picobot/cli/commands.py`:

```python
@app.command()
def serve(
    host: str = typer.Option("127.0.0.1", "--host", "-h"),
    port: int = typer.Option(7700, "--port", "-p"),
    no_auth: bool = typer.Option(False, "--no-auth", help="Disable auth (development only)"),
):
    """Start the universal API server."""
```

This command must:
1. Load config via `load_config()`
2. Create LLM provider (same pattern as existing `agent` command)
3. Create `AgentLoop` with all tools registered (same pattern as existing `agent` command — copy the agent loop setup from the `agent` command)
4. Create `SessionManager`
5. Create `CronService` with `on_job` wired to `agent_loop.process_direct()`
6. Create `KnowledgeBase`
7. Create `EventBus`
8. Wire event publishing (see below)
9. Load or create auth token, display it
10. Call `create_api_app(...)` and run with uvicorn

### Event Bus Wiring

Hook into service callbacks to publish events:

```python
# Subagent completion
original_on_complete = agent_loop.subagents.on_complete
async def _on_subagent_complete(label, result):
    if original_on_complete:
        original_on_complete(label, result)
    await event_bus.publish("subagents", {"label": label, "status": "completed"})
agent_loop.subagents.on_complete = _on_subagent_complete

# Cron job execution
original_on_job = cron_service.on_job
async def _on_cron_job(job):
    await event_bus.publish("cron", {"id": job.id, "name": job.name, "status": "triggered"})
    result = await agent_loop.process_direct(job.payload.message, f"cron:{job.id}")
    await event_bus.publish("cron", {"id": job.id, "name": job.name, "status": "completed"})
    return result
cron_service.on_job = _on_cron_job
```

### Daemon Integration

Modify the existing `_daemon_main()` function in `commands.py` to accept a `--serve` flag:

```python
@daemon_app.command("run")
def daemon_run(
    serve: bool = typer.Option(False, "--serve", help="Also start the API server"),
    host: str = typer.Option("127.0.0.1", "--host"),
    port: int = typer.Option(7700, "--port"),
):
```

When `--serve` is passed, the daemon starts the API server (via uvicorn `Config` + `Server`) alongside the cron service in `asyncio.gather()`.

### Project Context

- The existing `agent` command in `commands.py` (around line 620-680) shows how to create an `AgentLoop` with all services. The `serve` command must replicate this setup. Key steps:
  - `config = load_config()`
  - `provider = OpenAIProvider(api_key, api_base, model)` from `picobot.providers.openai`
  - `agent_loop = AgentLoop(provider=provider, workspace=config.workspace_path, ...)` with all config fields
  - `cron_service = CronService()` and wire `on_job`
  - `agent_loop.cron_service = cron_service` (set after init)
- The daemon's `_daemon_main()` currently just runs `CronService` with a no-op handler (line 916-939). The `--serve` flag would replace the no-op with a full agent loop + API server.
- Use `uvicorn.Config` + `uvicorn.Server` for programmatic startup (not `uvicorn.run()`, which blocks and can't compose with `asyncio.gather()`)
- Display the auth token on startup: `console.print(f"API token: {token}")`
- Default bind: `127.0.0.1:7700` (localhost only — use `0.0.0.0` for network access)

### Acceptance Criteria

- `picobot serve` starts uvicorn, displays token, serves API
- `picobot serve --port 8080` uses custom port
- `picobot daemon run --serve` runs cron + API server together
- All REST endpoints accessible with valid token
- WebSocket connects and can send/receive messages
- Observation events flow when state changes
- Clean shutdown on Ctrl+C / SIGTERM
- `ruff check picobot/api/app.py picobot/cli/commands.py` passes

---

## Task G: Tests

**Depends on**: F (everything wired up)
**Blocks**: Nothing
**Estimated size**: ~300 lines across 2-3 files

### What

Write tests for the universal API following picobot's existing test conventions. The test suite has 340 tests — these should fit the same patterns.

### Where

Create:
- `tests/test_api_models.py` — model instantiation and serialization
- `tests/test_api_routes.py` — REST endpoint tests with httpx
- `tests/test_api_websocket.py` — WebSocket conversation and observation tests
- `tests/test_api_auth.py` — token generation, validation, rate limiting
- `tests/test_api_events.py` — event bus pub/sub

### Testing Approach

**REST endpoints**: Use FastAPI's `TestClient` (from `httpx`):
```python
from fastapi.testclient import TestClient
from picobot.api.app import create_api_app

client = TestClient(app)
response = client.get("/api/v1/status", headers={"Authorization": f"Bearer {token}"})
assert response.status_code == 200
```

**WebSocket**: Use FastAPI's `TestClient` WebSocket support:
```python
with client.websocket_connect(f"/ws?token={token}&session=test") as ws:
    ws.send_json({"type": "message", "content": "hello"})
    data = ws.receive_json()
    assert data["type"] in ("text_delta", "response", "session_started")
```

**Mocking backend services**: Create minimal mock/stub implementations of `AgentLoop`, `SessionManager`, etc. that return predictable data. The `AgentLoop` mock should support `process_direct()` returning a fixed string and emitting a `TextDelta` + `ToolCallStart` + `ToolCallDone` event sequence.

**Event bus**: Test independently — no mocking needed, just subscribe, publish, assert received.

### Key Test Cases

1. **Auth**: request without token → 401; request with wrong token → 401; valid token → 200
2. **Status**: GET /api/v1/status returns complete StatusResponse shape
3. **Sessions**: list, get detail, get messages, delete
4. **KB**: list topics, read entry, store entry, search, sync
5. **Cron**: list, create, trigger, delete
6. **Sub-agents**: list, spawn, get detail
7. **Tools**: list, get by name
8. **Config**: get (secrets redacted), patch
9. **WebSocket conversation**: connect, send message, receive streaming events, receive response
10. **WebSocket observation**: connect with `observe=subagents`, publish subagent event on bus, receive on WebSocket
11. **WebSocket session busy**: two concurrent messages on same session → error
12. **WebSocket auth**: connect without token → close
13. **Rate limiting**: exceed limit → 429

### Project Context

- Existing tests use `pytest` + `pytest-asyncio`. Run with `pytest tests/ -v`
- Test fixtures pattern: see existing tests for how SessionManager is set up with temp dirs
- SessionManager gotcha: it hardcodes `sessions_dir` to `~/.picobot/sessions/` — override `mgr.sessions_dir` in tests (documented in CLAUDE.md)
- Use `tmp_path` pytest fixture for all file-based state
- FastAPI TestClient is synchronous (wraps async internally) — no need for `pytest-asyncio` for basic REST tests

### Acceptance Criteria

- All tests pass with `pytest tests/test_api_*.py -v`
- No test touches real `~/.picobot/` state (all use tmp_path)
- Tests cover auth, REST CRUD, WebSocket conversation, WebSocket observation, event bus
- `ruff check tests/test_api_*.py` passes

---

## Task Execution Summary

| Task | Name | Est. Lines | Depends On | Can Parallel With |
|------|------|-----------|------------|-------------------|
| A | Pydantic Response Models | ~150 | — | — |
| B | REST State & Control Endpoints | ~250 | A | C, D |
| C | Authentication Middleware | ~80 | A | B, D |
| D | Internal Event Bus | ~100 | A | B, C |
| E | WebSocket Handler | ~200 | A, C, D | — |
| F | CLI + Daemon + Wiring | ~180 | B, C, D, E | — |
| G | Tests | ~300 | F | — |
| **Total** | | **~1,260** | | |

### Recommended Execution Order

1. **A** alone (models — everything depends on this)
2. **B + C + D** in parallel (REST, auth, events — all independent after A)
3. **E** alone (WebSocket — needs auth + events)
4. **F** alone (wiring — needs everything)
5. **G** alone (tests — needs everything running)

### New Files Created

```
picobot/api/
├── __init__.py
├── models.py      (Task A)
├── routes.py      (Task B)
├── auth.py        (Task C)
├── events.py      (Task D)
├── websocket.py   (Task E)
└── app.py         (Task F)

tests/
├── test_api_models.py     (Task G)
├── test_api_routes.py     (Task G)
├── test_api_websocket.py  (Task G)
├── test_api_auth.py       (Task G)
└── test_api_events.py     (Task G)
```

### Files Modified

```
picobot/cli/commands.py    (Task F — add serve command, modify daemon_run)
pyproject.toml             (Task F — add websockets dependency if not present)
```
