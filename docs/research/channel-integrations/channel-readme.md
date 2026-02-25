# Channel Integrations: Universal API

## What Was Built

Instead of platform-specific adapters (Telegram, Slack, etc.), we built a **universal API server** that exposes picobot's full capabilities over two transports:

- **REST** (`/api/v1/...`) -- state and control (CRUD for sessions, KB, cron, sub-agents, tools, config, workspace)
- **WebSocket** (`/ws`) -- real-time conversation streaming and event observation

External clients (Telegram bots, Slack bots, macOS apps, web UIs) consume this API. Picobot maintains zero platform-specific code.

### Files Created

```
picobot/api/
  __init__.py
  models.py       -- Pydantic response models (data contracts)
  routes.py       -- 30 REST endpoints under /api/v1/
  auth.py         -- Bearer token auth, rate limiting, WS token validation
  events.py       -- Async pub/sub event bus for real-time observation
  websocket.py    -- WebSocket handler (conversation + observation)
  app.py          -- FastAPI app factory (wires all services together)

tests/
  test_api_models.py      -- model instantiation/serialization (22 tests)
  test_api_auth.py        -- token mgmt, auth dependency, rate limiting (18 tests)
  test_api_events.py      -- event bus pub/sub (20 tests)
  test_api_routes.py      -- REST endpoint tests with mocked services (14 tests)
  test_api_websocket.py   -- WebSocket auth/connect/ping tests (5 tests)
```

### Files Modified

```
picobot/cli/commands.py  -- added `picobot serve` command, `picobot daemon run --serve` flag
```

### Research Documents (this directory)

- `report.md` -- original adapter-based approach (rejected)
- `universal-option.md` -- universal API design rationale
- `implementation-plan.md` -- task breakdown with dependency graph
- `plan.md` -- initial planning notes
- `sources.md` -- research sources

## Starting the Server

### Standalone

```bash
picobot serve                         # default: 127.0.0.1:7700
picobot serve --port 8080             # custom port
picobot serve --host 0.0.0.0         # expose on network
picobot serve --no-auth              # disable auth (dev only)
```

On startup, the server prints the API token (auto-generated, stored at `~/.picobot/api_token`).

### With the Daemon

```bash
picobot daemon run --serve            # cron + API server together
picobot daemon run --serve --port 8080
```

### OpenAPI Docs

Once running, interactive API docs are at `http://localhost:7700/docs`.

## Authentication

All endpoints require a Bearer token in the `Authorization` header:

```bash
# Get your token (auto-created on first `picobot serve`)
cat ~/.picobot/api_token

# Use it
curl -H "Authorization: Bearer pico_..." http://localhost:7700/api/v1/status
```

WebSocket uses a query parameter instead:

```
ws://localhost:7700/ws?token=pico_...
```

Rate limiting: 60 requests/minute per IP (configurable via `PICOBOT_API_RATE_LIMIT` env var).

Token rotation:

```bash
curl -X POST -H "Authorization: Bearer pico_..." http://localhost:7700/api/v1/auth/rotate
```

## REST Endpoints

### System

| Method | Path | Description |
|--------|------|-------------|
| GET | `/api/v1/status` | Full system status (daemon, agent, sessions, cron, KB, workspace) |
| GET | `/api/v1/logs?n=50` | Recent tool call logs |

### Sessions

| Method | Path | Description |
|--------|------|-------------|
| GET | `/api/v1/sessions` | List all sessions |
| GET | `/api/v1/sessions/{key}` | Session detail with messages |
| GET | `/api/v1/sessions/{key}/messages?offset=0&limit=50` | Paginated messages |
| DELETE | `/api/v1/sessions/{key}` | Delete a session |

### Knowledge Base

| Method | Path | Description |
|--------|------|-------------|
| GET | `/api/v1/kb/topics` | List topics with entry counts |
| GET | `/api/v1/kb/topics/{topic}` | List entries in a topic |
| GET | `/api/v1/kb/entries/{path}` | Read a full entry (frontmatter + content) |
| POST | `/api/v1/kb/entries` | Store a new entry |
| POST | `/api/v1/kb/search` | Search the knowledge base |
| POST | `/api/v1/kb/sync` | Sync KB with git remote |

### Sub-agents

| Method | Path | Description |
|--------|------|-------------|
| GET | `/api/v1/subagents` | List all sub-agents |
| GET | `/api/v1/subagents/{id}` | Get sub-agent detail |
| POST | `/api/v1/subagents` | Spawn a new sub-agent |

### Cron

| Method | Path | Description |
|--------|------|-------------|
| GET | `/api/v1/cron` | List cron jobs |
| GET | `/api/v1/cron/{id}` | Get cron job detail |
| POST | `/api/v1/cron` | Create a cron job |
| PUT | `/api/v1/cron/{id}` | Update a cron job |
| DELETE | `/api/v1/cron/{id}` | Delete a cron job |
| POST | `/api/v1/cron/{id}/trigger` | Trigger a job immediately |

### Tools

| Method | Path | Description |
|--------|------|-------------|
| GET | `/api/v1/tools` | List available tools |
| GET | `/api/v1/tools/{name}` | Get tool definition (name, description, parameters) |

### Config

| Method | Path | Description |
|--------|------|-------------|
| GET | `/api/v1/config` | Get config (API keys redacted) |
| GET | `/api/v1/config/schema` | Get config JSON Schema |
| PATCH | `/api/v1/config` | Update config fields |

### Workspace

| Method | Path | Description |
|--------|------|-------------|
| GET | `/api/v1/workspace/todo` | Read TODO.md |
| GET | `/api/v1/workspace/status` | Git status + last commit |
| GET | `/api/v1/workspace/files?path=.` | List files in workspace |
| GET | `/api/v1/workspace/files/{path}` | Read a workspace file |

## WebSocket Protocol

Connect to `ws://localhost:7700/ws` with query parameters:

| Param | Required | Description |
|-------|----------|-------------|
| `token` | Yes | Bearer token |
| `session` | No | Session key (auto-created on first message if omitted) |
| `observe` | No | Comma-separated event topics to subscribe to |

### Client to Server

```jsonc
// Send a message to the agent
{"type": "message", "content": "What's in my KB?"}

// Cancel in-progress processing
{"type": "cancel"}

// Subscribe to event topics
{"type": "subscribe", "topics": ["subagents", "cron"]}

// Unsubscribe
{"type": "unsubscribe", "topics": ["cron"]}

// Ping
{"type": "ping"}
```

### Server to Client

```jsonc
// Session created/resumed
{"type": "session_started", "session": "ws:a1b2c3d4"}

// Streaming text from the agent
{"type": "text_delta", "text": "Here are the "}

// Streaming reasoning/thinking
{"type": "reasoning_delta", "text": "The user wants..."}

// Tool call started
{"type": "tool_start", "id": "call_1", "tool": "kb", "args": {"action": "topics"}}

// Tool call completed
{"type": "tool_done", "id": "call_1", "tool": "kb", "result_preview": "5 topics..."}

// Final response
{"type": "response", "content": "Your KB has 5 topics...", "session": "ws:a1b2c3d4"}

// Observation event (from event bus)
{"type": "observe", "topic": "subagents", "data": {"label": "research", "status": "completed"}}

// Error
{"type": "error", "code": "session_busy"}

// Pong
{"type": "pong"}
```

### Observation Topics

- `status` -- daemon start/stop, config changes
- `subagents` -- spawn, complete, fail
- `cron` -- job triggered, completed, failed
- `sessions` -- new session, message activity
- `kb` -- entry stored, updated, deleted, sync
- `agent_activity` -- thinking, tool_call, idle

## Testing

### Run API tests

```bash
# All 80 API tests
pytest tests/test_api_*.py -v

# Individual modules
pytest tests/test_api_models.py -v      # 22 tests -- model serialization
pytest tests/test_api_auth.py -v        # 18 tests -- auth + rate limiting
pytest tests/test_api_events.py -v      # 20 tests -- event bus pub/sub
pytest tests/test_api_routes.py -v      # 14 tests -- REST endpoints
pytest tests/test_api_websocket.py -v   #  5 tests -- WS auth/connect
```

### Manual testing with curl

```bash
TOKEN=$(cat ~/.picobot/api_token)

# System status
curl -s -H "Authorization: Bearer $TOKEN" http://localhost:7700/api/v1/status | python -m json.tool

# List sessions
curl -s -H "Authorization: Bearer $TOKEN" http://localhost:7700/api/v1/sessions | python -m json.tool

# Search KB
curl -s -X POST -H "Authorization: Bearer $TOKEN" -H "Content-Type: application/json" \
  -d '{"query": "agent loop"}' \
  http://localhost:7700/api/v1/kb/search | python -m json.tool

# List tools
curl -s -H "Authorization: Bearer $TOKEN" http://localhost:7700/api/v1/tools | python -m json.tool
```

### Manual testing with websocat

```bash
TOKEN=$(cat ~/.picobot/api_token)

# Connect and send a message
websocat "ws://localhost:7700/ws?token=$TOKEN"
{"type": "message", "content": "hello"}

# Connect with observation
websocat "ws://localhost:7700/ws?token=$TOKEN&observe=subagents,cron"
```

## Writing a Client Integration

The API is designed so that platform bots are thin external projects. A Telegram bot, for example, would:

1. Connect to `/ws?token=...&session=telegram:{chat_id}&observe=subagents` on startup
2. Forward user messages as `{"type": "message", "content": "..."}`
3. Stream `text_delta` events back to the chat as typing indicators, send `response` as the final message
4. Forward `observe` events as notifications (e.g., "Sub-agent completed: research")
5. Use REST endpoints for management commands (e.g., `/status`, `/kb/search`)

The OpenAPI schema at `/openapi.json` can generate typed clients in any language. No picobot imports needed.

## Architecture

```
                    ┌─────────────┐
                    │ picobot     │
                    │   serve     │
                    └──────┬──────┘
                           │
         ┌─────────────────┼─────────────────┐
         │                 │                 │
    ┌────▼────┐      ┌────▼────┐      ┌────▼────┐
    │  REST   │      │WebSocket│      │  Event  │
    │ Routes  │      │ Handler │      │   Bus   │
    └────┬────┘      └────┬────┘      └────┬────┘
         │                │                 │
         └────────────────┼─────────────────┘
                          │
              ┌───────────┼───────────┐
              │           │           │
         ┌────▼──┐   ┌───▼───┐  ┌───▼────┐
         │Agent  │   │Session│  │  Cron  │
         │ Loop  │   │  Mgr  │  │Service │
         └───────┘   └───────┘  └────────┘
              │
         ┌────▼──┐
         │  KB   │
         └───────┘
```

REST routes read state from disk (dashboard data readers) or call live services via `app.state`. WebSocket streams agent loop events in real time and forwards event bus observations. The event bus is wired into service callbacks at startup so state changes broadcast automatically.
