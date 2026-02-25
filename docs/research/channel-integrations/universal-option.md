# Alternative Report: Universal API as the Single Integration Point

**Date**: 2026-02-25
**Context**: Alternative to the platform-specific adapter approach in [report.md](report.md)

---

## Table of Contents

1. [Thesis](#1-thesis)
2. [What's Wrong with the Adapter Approach](#2-whats-wrong-with-the-adapter-approach)
3. [The Universal API: Design Goals](#3-the-universal-api-design-goals)
4. [API Surface Design](#4-api-surface-design)
5. [WebSocket API (Conversation + Observation)](#5-websocket-api-conversation--observation)
6. [State & Control API (REST)](#6-state--control-api-rest)
7. [Authentication & Multi-Client](#7-authentication--multi-client)
8. [Integration Examples](#8-integration-examples)
9. [Comparison with Adapter Approach](#9-comparison-with-adapter-approach)
10. [Implementation Plan](#10-implementation-plan)

---

## 1. Thesis

Instead of building Telegram and Slack adapters inside picobot, build **one well-defined API server** that exposes everything picobot can do. Telegram bots, Slack bots, macOS apps, iOS apps, web UIs, and integrations not yet imagined all become thin clients against this API. Picobot maintains zero platform-specific code.

The key insight: the adapter report's `BaseChannel` ABC is really just a poor man's HTTP API. Every method it defines — `start`, `stop`, `send`, `handle_message` — maps to an HTTP/WebSocket operation. By making the API the integration point, you get the BaseChannel contract *plus* state visibility, configuration management, and testability for free.

The existing `JsonChannel` (NDJSON over stdin/stdout) and `web/app.py` (read-only FastAPI dashboard) already prove two things: (1) picobot's agent loop is protocol-agnostic, and (2) FastAPI is already a dependency. The universal API completes what these started.

---

## 2. What's Wrong with the Adapter Approach

The adapter report recommends building `TelegramChannel` (350-450 lines) and `SlackChannel` (300-400 lines) as in-process adapters that call `AgentLoop.process_direct()` directly. This works, but has structural problems:

**You maintain the platform, forever.** Telegram's streaming API (`sendMessageDraft`) was buggy when the report was written. Slack tightened rate limits in May 2025. Every API change means a picobot release. The adapter report itself documents 6 risk mitigations for platform API instability — that's a smell.

**Each new platform restarts from scratch.** The adapter report estimates 300-500 lines per adapter, but the real cost is learning each platform's auth model, rate limiting, message format, threading model, and streaming semantics. Discord, Matrix, Signal, WhatsApp, iMessage, Teams — each is a multi-day effort that produces code only useful for that one platform.

**State visibility is an afterthought.** The adapter report focuses entirely on message routing. There's no mention of how a Telegram user would check cron job status, browse the KB, view sub-agent progress, or modify configuration. The existing web dashboard (`web/app.py`) already has `/api/status`, `/api/subagents`, `/api/cron`, `/api/kb`, `/api/logs`, `/api/todo` — but these aren't accessible from a Telegram adapter. You'd end up duplicating this state exposure in every channel.

**Testing is platform-coupled.** Testing a Telegram adapter means mocking `python-telegram-bot`. Testing a Slack adapter means mocking `slack-bolt`. Testing a universal API means sending HTTP requests — the most well-understood testing pattern in software.

**It solves the wrong problem.** Picobot's value is the agent loop, KB, sub-agents, cron, and tool system. The integration question isn't "how do I talk to Telegram?" — it's "how do I expose picobot's full capabilities over a standard protocol that anything can consume?"

---

## 3. The Universal API: Design Goals

1. **One server, all clients.** A single `picobot serve` process exposes everything. No platform-specific code inside picobot.

2. **WebSocket is the real-time channel.** A single WebSocket connection handles both conversation (sending messages, receiving streaming responses) and observation (subscribing to state-change events like sub-agent completion or cron triggers). No need for a separate transport for each concern.

3. **State and control are REST.** Reading and modifying picobot state (sessions, KB, cron, config, sub-agents, tools) uses standard REST endpoints. This is the management protocol — it replaces and extends the current web dashboard API.

4. **The API is the spec.** An OpenAPI schema is the single source of truth. Any language with an HTTP client can build an integration. Platform-specific bots (Telegram, Slack, Discord) become external projects that import nothing from picobot.

5. **Auth is simple but real.** Bearer token auth for single-user self-hosted deployments. No OAuth, no RBAC, no multi-tenancy. One bot, one owner.

---

## 4. API Surface Design

The API has two transport layers:

```
┌─────────────────────────────────────────────────────────┐
│                    picobot serve                         │
│                                                         │
│  WebSocket /ws           ← conversation + observation   │
│  REST      /api/v1/*     ← state & control              │
│                                                         │
│  OpenAPI   /openapi.json ← machine-readable spec        │
│  Docs      /docs         ← interactive docs             │
└─────────────────────────────────────────────────────────┘
```

### Why Two Transports

**WebSocket for everything real-time** — both conversation and observation flow through a single WebSocket connection. The client can send messages and receive streaming responses (conversation), subscribe to state-change events like sub-agent completion or cron triggers (observation), or both at once. One connection, one auth handshake, one reconnection path.

**REST for state and control** because state queries and mutations are classic request/response. "List my cron jobs" → GET, "Create a cron job" → POST. REST is the most universally supported, best-tooled, and easiest-to-test pattern for this.

**SSE as a future optimization.** An SSE endpoint (`/api/v1/events`) could be added later for observation-only clients that don't want to manage a WebSocket connection (e.g., `curl`, simple monitoring scripts, or browser `EventSource`). But it's not needed initially — WebSocket covers all real-time use cases, and REST polling covers simple ones.

---

## 5. WebSocket API (Conversation + Observation)

A single WebSocket connection serves two purposes: **conversation** (sending messages to the agent, receiving streaming responses) and **observation** (subscribing to state-change events). Clients opt into each independently via connection parameters.

### Connection

```
ws://localhost:7700/ws?session={session_key}&observe={topics}
```

Both parameters are optional:

- `session=abc123` — join a conversation session (enables sending messages, receiving agent responses)
- `observe=status,subagents,cron` — subscribe to state-change events (comma-separated topic list)
- Both — conversation + observation on the same connection

Examples:

```
ws://localhost:7700/ws?session=telegram:12345                    # conversation only
ws://localhost:7700/ws?observe=status,subagents                  # observation only
ws://localhost:7700/ws?session=abc&observe=subagents,cron        # both
```

If `session` is omitted but a message is sent, the server creates a new session and sends its key in the `session_started` event. If provided, the server resumes that session's history.

### Client → Server Messages

```jsonc
// Send a message to the agent (requires session)
{
  "type": "message",
  "content": "What files are in the workspace?",
  "attachments": [                          // optional
    {"type": "text", "name": "data.csv", "content": "a,b,c\n1,2,3"}
  ]
}

// Cancel an in-progress response
{"type": "cancel"}

// Change observation subscriptions mid-connection
{"type": "subscribe", "topics": ["status", "subagents", "cron"]}
{"type": "unsubscribe", "topics": ["cron"]}

// Heartbeat
{"type": "ping"}
```

The message format is intentionally close to the existing `JsonChannel` input protocol — the transport changes from stdin to WebSocket.

### Server → Client Messages: Conversation Events

These flow when the client has an active session and sends a message:

```jsonc
// Connection established, session active
{"type": "session_started", "session": "ws:abc123"}

// Streaming text from the agent
{"type": "text_delta", "text": "Here are the files"}

// Reasoning/thinking (if model supports it)
{"type": "reasoning_delta", "text": "I should list the workspace..."}

// Tool execution started
{"type": "tool_start", "id": "call_1", "tool": "list_dir", "args": {"path": "."}}

// Tool execution finished
{"type": "tool_done", "id": "call_1", "tool": "list_dir", "result_preview": "README.md\nsrc/\ntests/"}

// Final complete response
{"type": "response", "content": "Here are the files in the workspace:\n- README.md\n- src/\n- tests/", "session": "ws:abc123"}

// Error during processing
{"type": "error", "message": "Provider timeout", "code": "provider_error"}

// Heartbeat response
{"type": "pong"}
```

This mirrors the existing NDJSON output protocol. A client that already speaks `JsonChannel` needs minimal changes to work over WebSocket instead.

### Server → Client Messages: Observation Events

These flow based on the client's `observe` subscriptions, independently of conversation:

```jsonc
// System status changed (daemon start/stop, config reload)
{"type": "observe", "topic": "status", "data": {"daemon": {"running": true, "pid": 12345}}}

// Sub-agent status changed
{"type": "observe", "topic": "subagent", "data": {"id": "abc", "status": "completed", "label": "research task"}}

// Cron job triggered or completed
{"type": "observe", "topic": "cron", "data": {"id": "xyz", "name": "daily-summary", "status": "triggered"}}

// Session activity (new session, message sent/received)
{"type": "observe", "topic": "session", "data": {"key": "ws:abc123", "action": "message_received"}}

// KB entry created or updated
{"type": "observe", "topic": "kb", "data": {"action": "store", "path": "projects/new-entry.md"}}

// Agent activity across any session (for live status indicators)
{"type": "observe", "topic": "agent_activity", "data": {"session": "ws:abc123", "state": "thinking"}}
```

All observation events are wrapped in `{"type": "observe", "topic": "...", "data": {...}}` so clients can trivially distinguish them from conversation events by checking the `type` field.

### Observable Topics

| Topic | Events | Use Case |
|-------|--------|----------|
| `status` | Daemon start/stop, config reload | Menu bar status icon |
| `subagents` | Spawn, complete, fail | Notification on background task completion |
| `cron` | Trigger, complete, fail | Cron job monitoring |
| `sessions` | New session, message activity | Activity indicator |
| `kb` | Store, update, delete, sync | KB change tracking |
| `agent_activity` | Thinking, tool_call, idle (per session) | Live activity spinner |

### Session Lifecycle

Sessions persist across WebSocket disconnects. A client can reconnect to `?session=ws:abc123` and the agent retains full conversation history. The `SessionManager` handles this — no new persistence layer needed.

Multiple WebSocket connections to the same session are allowed (e.g., phone and laptop). All connections receive the same streaming events. Only one message can be processed at a time per session — concurrent sends return an error.

### Extracting the Event Contract

The WebSocket protocol defines two event contracts that are independent of transport:

**Conversation events** (`text_delta`, `reasoning_delta`, `tool_start`, `tool_done`, `response`, `error`) — reused by:
- The WebSocket API (above)
- The existing `JsonChannel` (NDJSON over stdin/stdout)
- A future MCP server mode (Phase 9)
- Any in-process consumer of `process_direct(on_event=...)`

**Observation events** (`observe` wrapper with topic-specific payloads) — reused by:
- The WebSocket API (above)
- A future SSE endpoint (if added as a lightweight alternative)
- Internal event bus consumers (dashboard, notifications)

Making both explicit (as documented schemas) means integrations can be built and tested against the event contracts without running picobot.

---

## 6. State & Control API (REST)

All REST endpoints live under `/api/v1/`. Responses are JSON. Errors use standard HTTP status codes with a consistent body: `{"error": "message", "code": "error_code"}`.

### 6.1 System Status

```
GET /api/v1/status
```

Returns the full system state snapshot:

```jsonc
{
  "daemon": {"running": true, "pid": 12345, "uptime_seconds": 86400},
  "agent": {
    "model": "openai/gpt-5.2-mini",
    "token_budget": 128000,
    "max_iterations": 20,
    "tools_available": ["read_file", "write_file", "exec", "web_search", "kb", "spawn", "cron"]
  },
  "sessions": {"active": 2, "total": 47},
  "subagents": {"running": 1, "completed": 12, "failed": 0},
  "cron": {"enabled": 3, "disabled": 1, "next_run_at": "2026-02-25T15:00:00Z"},
  "kb": {"topics": 5, "total_entries": 23},
  "workspace": {"path": "~/.picobot/workspace", "git_clean": true, "last_commit": "abc1234"}
}
```

This is the endpoint a macOS menu bar app polls for the status indicator. An iOS app uses it for the overview screen. A web dashboard uses it for the header.

### 6.2 Sessions

```
GET    /api/v1/sessions                    # list sessions (with pagination)
GET    /api/v1/sessions/{key}              # get session metadata + recent messages
GET    /api/v1/sessions/{key}/messages     # full message history (paginated)
DELETE /api/v1/sessions/{key}              # delete session
```

Session listing returns metadata (created, updated, message count, channel) without loading full history:

```jsonc
{
  "sessions": [
    {"key": "ws:abc123", "created_at": "...", "updated_at": "...", "message_count": 14},
    {"key": "cli:direct", "created_at": "...", "updated_at": "...", "message_count": 3}
  ],
  "total": 47,
  "offset": 0,
  "limit": 20
}
```

### 6.3 Knowledge Base

```
GET    /api/v1/kb/topics                   # list topics with entry counts
GET    /api/v1/kb/topics/{topic}           # list entries in a topic
GET    /api/v1/kb/entries/{path}           # read a specific entry
POST   /api/v1/kb/entries                  # store a new entry
PUT    /api/v1/kb/entries/{path}           # update an entry
DELETE /api/v1/kb/entries/{path}           # delete an entry
POST   /api/v1/kb/search                  # search across KB
POST   /api/v1/kb/sync                    # trigger git sync
```

Search request:
```jsonc
{"query": "deployment patterns", "topic": "projects"}   // topic optional
```

Search response:
```jsonc
{
  "results": [
    {"path": "projects/deploy-notes.md", "title": "Deployment Notes", "score": 0.85, "snippet": "..."},
  ],
  "phase": "frontmatter"   // or "fulltext" — tells client which search phase matched
}
```

Store request:
```jsonc
{
  "topic": "projects",
  "title": "Channel Integration Research",
  "content": "...",
  "tags": ["research", "integrations"]
}
```

### 6.4 Sub-agents

```
GET    /api/v1/subagents                   # list all sub-agents
GET    /api/v1/subagents/{id}              # get sub-agent detail
POST   /api/v1/subagents                   # spawn a new sub-agent
DELETE /api/v1/subagents/{id}              # cancel a running sub-agent (future)
```

Spawn request:
```jsonc
{"task": "Research sqlite-vec performance characteristics", "label": "sqlite-vec research"}
```

Response includes the registry entry with status tracking.

### 6.5 Cron Jobs

```
GET    /api/v1/cron                        # list all cron jobs
GET    /api/v1/cron/{id}                   # get cron job detail
POST   /api/v1/cron                        # create a cron job
PUT    /api/v1/cron/{id}                   # update a cron job
DELETE /api/v1/cron/{id}                   # delete a cron job
POST   /api/v1/cron/{id}/trigger           # manually trigger a job
```

Create request:
```jsonc
{
  "name": "daily-summary",
  "schedule": {"type": "cron", "expr": "0 9 * * *", "tz": "US/Pacific"},
  "payload": {"kind": "agent_turn", "message": "Summarize yesterday's activity"}
}
```

### 6.6 Tools

```
GET    /api/v1/tools                       # list available tools with schemas
GET    /api/v1/tools/{name}                # get tool detail (schema, description)
GET    /api/v1/tools/{name}/schema         # JSON Schema for tool parameters
```

This is read-only — tools are registered at startup. But it lets clients discover what the agent can do, which is essential for building UIs that show tool calls meaningfully.

Future: when MCP and plugins land (Phase 8), this endpoint expands to include:

```
GET    /api/v1/tools/sources               # tool origin (builtin, mcp, plugin)
POST   /api/v1/mcp/servers                 # add MCP server at runtime
DELETE /api/v1/mcp/servers/{name}          # remove MCP server
GET    /api/v1/plugins                     # list installed plugins
```

### 6.7 Configuration

```
GET    /api/v1/config                      # current config (secrets redacted)
PATCH  /api/v1/config                      # update config fields
GET    /api/v1/config/schema               # JSON Schema for valid config
```

Config response redacts sensitive fields:

```jsonc
{
  "agents": {"defaults": {"model": "openai/gpt-5.2-mini", "max_tokens": 8192, "...": "..."}},
  "providers": {"openai": {"api_key": "sk-...****", "api_base": null}},
  "tools": {"exec": {"timeout": 60}, "restrict_to_workspace": true},
  "knowledge": {"remote": "git@github.com:user/kb.git"}
}
```

PATCH updates specific fields:
```jsonc
{"agents": {"defaults": {"model": "openai/gpt-5.2-mini", "temperature": 0.5}}}
```

### 6.8 Activity Logs

```
GET /api/v1/logs?n=50&session={key}        # recent tool call logs, optionally filtered
GET /api/v1/logs/sessions                  # list log files by session
```

### 6.9 Workspace

```
GET /api/v1/workspace/status               # git status, last commit, dirty files
GET /api/v1/workspace/todo                 # TODO.md content
GET /api/v1/workspace/files?path=.         # list files in workspace directory
GET /api/v1/workspace/files/{path}         # read a workspace file
```

Read-only access to the workspace. The agent modifies the workspace through conversation; external clients observe it.

---

## 7. Authentication & Multi-Client

### Token Auth

Single static bearer token, generated on first `picobot serve` and stored in `~/.picobot/api_token`:

```
Authorization: Bearer pico_a1b2c3d4e5f6...
```

For WebSocket, the token is sent as a query parameter (WebSocket headers are awkward in browser clients):

```
ws://localhost:7700/ws?token=pico_a1b2c3d4e5f6...&session=abc
```

### Why Not More

Picobot is a personal agent. It has one user. The threat model is:
- **Local network**: Token prevents other devices on the same network from accessing the bot
- **Tunneled access** (Tailscale, Cloudflare Tunnel, ngrok): Token is the auth layer
- **Multiple clients**: Token is shared across all clients belonging to the same user

Multi-user, OAuth, RBAC, and API key rotation are out of scope. If someone needs multi-user picobot, they deploy multiple instances.

### Token Rotation

```
POST /api/v1/auth/rotate
Authorization: Bearer {current_token}
```

Returns new token, invalidates old one. All connected WebSocket clients receive a `token_rotated` event and must reconnect with the new token.

### Rate Limiting

Self-hosted means no commercial rate limiting. But the API should protect against accidental loops:
- Max 1 concurrent `process_direct()` call per session (WebSocket enforced)
- Max 10 WebSocket connections total
- Max 60 REST requests/minute per client IP (configurable)

---

## 8. Integration Examples

### 8.1 Telegram Bot (External Python Script)

A Telegram bot becomes a ~150-line Python script that has zero picobot imports:

```python
"""Telegram bot for picobot — external client, no picobot dependency."""

import asyncio
import json
import aiohttp
from telegram import Update
from telegram.ext import Application, MessageHandler, filters

PICOBOT_URL = "ws://localhost:7700/ws"
PICOBOT_TOKEN = "pico_a1b2c3d4..."
TELEGRAM_TOKEN = "123456:ABC..."

async def handle_message(update: Update, context):
    chat_id = update.effective_chat.id
    session = f"telegram:{chat_id}"

    # Connect to picobot WebSocket
    async with aiohttp.ClientSession() as http:
        async with http.ws_connect(
            f"{PICOBOT_URL}?token={PICOBOT_TOKEN}&session={session}"
        ) as ws:
            # Send user message
            await ws.send_json({"type": "message", "content": update.message.text})

            # Stream response, editing message in place
            msg = await update.message.reply_text("Thinking...")
            buffer = ""

            async for raw in ws:
                event = json.loads(raw.data)

                if event["type"] == "text_delta":
                    buffer += event["text"]
                    if len(buffer) % 100 < len(event["text"]):
                        await msg.edit_text(buffer + " ...")

                elif event["type"] == "tool_start":
                    await context.bot.send_chat_action(chat_id, "typing")

                elif event["type"] == "response":
                    await msg.edit_text(event["content"])
                    break

                elif event["type"] == "error":
                    await msg.edit_text(f"Error: {event['message']}")
                    break

app = Application.builder().token(TELEGRAM_TOKEN).build()
app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_message))
app.run_polling()
```

This script can live in its own repo, be installed with `pip install picobot-telegram`, or just be a gist. It depends on `aiohttp` and `python-telegram-bot` — not picobot. It can be tested by mocking a WebSocket server. If Telegram changes their API, picobot doesn't care. If picobot changes its API, the Telegram bot breaks independently of other integrations.

### 8.2 Slack Bot (External)

Same pattern, ~120 lines:

```python
"""Slack bot for picobot — external client."""

import json
import aiohttp
from slack_bolt.async_app import AsyncApp
from slack_bolt.adapter.socket_mode.async_handler import AsyncSocketModeHandler

PICOBOT_URL = "ws://localhost:7700/ws"
PICOBOT_TOKEN = "pico_a1b2c3d4..."

app = AsyncApp(token="xoxb-...", name="picobot")

@app.event("message")
async def handle_message(event, client, say):
    thread_ts = event.get("thread_ts", event["ts"])
    session = f"slack:{event['channel']}:{thread_ts}"

    async with aiohttp.ClientSession() as http:
        async with http.ws_connect(
            f"{PICOBOT_URL}?token={PICOBOT_TOKEN}&session={session}"
        ) as ws:
            await ws.send_json({"type": "message", "content": event["text"]})

            # Use Slack's native streaming
            streamer = await client.chat_startStream(channel=event["channel"], thread_ts=thread_ts)

            async for raw in ws:
                ev = json.loads(raw.data)
                if ev["type"] == "text_delta":
                    await client.chat_appendStream(stream_id=streamer["stream_id"], text=ev["text"])
                elif ev["type"] == "response":
                    await client.chat_stopStream(stream_id=streamer["stream_id"])
                    break

handler = AsyncSocketModeHandler(app, "xapp-...")
handler.start()
```

### 8.3 macOS SwiftUI App

A macOS menu bar app uses REST for initial state and a WebSocket observation subscription for live updates:

```swift
// Initial status via REST
func fetchStatus() async throws -> PicobotStatus {
    let (data, _) = try await URLSession.shared.data(from: statusURL)
    return try JSONDecoder().decode(PicobotStatus.self, from: data)
}

// Live updates via WebSocket observation (no session = observe only)
let ws = URLSessionWebSocketTask(url: URL(string: "ws://localhost:7700/ws?token=\(token)&observe=status,subagents")!)
ws.resume()

func receiveEvents() {
    ws.receive { result in
        if case .success(.string(let text)) = result,
           let event = try? JSONDecoder().decode(ObserveEvent.self, from: text.data(using: .utf8)!) {
            if event.topic == "subagent" {
                showNotification(title: "Picobot", body: "Sub-agent completed: \(event.data.label)")
            }
        }
        receiveEvents()  // continue listening
    }
}
```

A single WebSocket connection handles both observation (status bar, notifications) and conversation (if the app includes a chat interface) — just add `&session=macos:chat` to the URL.

### 8.4 iOS App

Identical pattern to macOS. REST for initial state, WebSocket observation for push-like updates (triggering local notifications), and the same WebSocket connection can carry conversation if the app includes chat.

### 8.5 Web Dashboard (Upgraded)

The existing web dashboard (`web/app.py`) becomes a static SPA that consumes the API. The HTMX partials approach works today but couples the frontend to server-side rendering. With the universal API, the dashboard is just another client — it could be React, Svelte, plain HTML+JS, or even the existing HTMX approach consuming the JSON endpoints.

### 8.6 CLI (picobot agent)

The existing CLI can optionally connect to a running `picobot serve` instead of spawning its own `AgentLoop`:

```
picobot agent --remote localhost:7700 -m "hello"
```

This means you can have the daemon running with full state, and the CLI connects to it as a client rather than creating an isolated agent instance.

### 8.7 n8n / Make / Zapier Integration

Workflow automation tools can call REST endpoints directly:

- **Trigger**: Poll REST endpoints or connect via WebSocket observation for real-time events
- **Action**: POST to `/api/v1/subagents` to spawn a task, or send a message via WebSocket

No custom picobot integration needed — these tools already speak HTTP.

---

## 9. Comparison with Adapter Approach

| Dimension | Platform Adapters (report.md) | Universal API (this report) |
|-----------|-------------------------------|----------------------------|
| **Picobot code** | +1,100-1,500 LOC (adapters + gateway + markdown) | +500-750 LOC (API server, mostly extending existing web/app.py) |
| **Per-platform cost** | 300-500 LOC inside picobot per platform | 100-200 LOC in an external script per platform |
| **Platform API changes** | Picobot release required | External bot script updated independently |
| **State visibility** | Not addressed (message routing only) | Full state API (sessions, KB, cron, config, tools, workspace) |
| **Testability** | Mock platform SDKs | Standard HTTP testing |
| **New platform** | New picobot module, new dependency, new tests | New external script, no picobot changes |
| **macOS/iOS/web app** | Separate effort, no shared protocol | Same API, same auth, same events |
| **Dependency footprint** | +python-telegram-bot, +slack-bolt in picobot | +websockets in picobot (FastAPI already present) |
| **MCP server mode** | Separate implementation (Phase 9) | Natural extension of the same API server |
| **Deployment** | `picobot daemon run --telegram --slack` | `picobot serve` (one command, all clients) |

### Lines of Code Breakdown

**Universal API (inside picobot):**

| Component | Lines | Notes |
|-----------|-------|-------|
| WebSocket handler (conversation + observation) | 200-280 | Session management, event bridging to `process_direct()`, observation subscriptions, internal event bus |
| REST state endpoints | 200-300 | Extend existing `web/app.py` — many endpoints already exist |
| Auth middleware | 40-60 | Token validation, rate limiting |
| OpenAPI schema refinement | 50-80 | Pydantic response models for auto-generated docs |
| CLI `picobot serve` command | 30-50 | Startup, config, token display |
| **Total** | **520-770** | Less than the adapter approach |

**External Telegram bot (not in picobot):**

| Component | Lines | Notes |
|-----------|-------|-------|
| Message handling + streaming | 80-120 | WebSocket client + Telegram SDK |
| Markdown translation | 40-60 | Standard markdown → Telegram HTML |
| Access control + config | 20-30 | Token + allowed users |
| **Total** | **140-210** | Standalone script, no picobot imports |

**External Slack bot (not in picobot):**

| Component | Lines | Notes |
|-----------|-------|-------|
| Message handling + streaming | 60-100 | WebSocket client + Slack Bolt |
| Markdown translation | 30-40 | Standard markdown → mrkdwn |
| Config | 15-25 | Tokens |
| **Total** | **105-165** | Standalone script, no picobot imports |

### What You Get That Adapters Don't Give You

1. **A testable contract.** The OpenAPI spec is the integration test. Run `picobot serve` and hit endpoints with `curl`, `httpx`, Postman, or generated client libraries. No platform SDK mocking.

2. **Client-side freedom.** A Telegram bot author can use `aiogram`, `python-telegram-bot`, or raw HTTP — picobot doesn't care. A Slack bot author can use `slack-bolt` for Python, `slack-bolt` for Node, or call the Slack API directly.

3. **Incremental state exposure.** When MCP support lands (Phase 8), add `/api/v1/mcp/servers`. When plugins land, add `/api/v1/plugins`. When eval runs, add `/api/v1/eval/runs`. The API grows without touching any integration code.

4. **Composability.** A macOS app can show KB topics (REST), display live sub-agent progress (WebSocket observation), and chat with the agent (WebSocket conversation) — all from the same server, potentially the same connection. With adapters, each capability would be a separate integration effort.

---

## 10. Implementation Plan

### Phase 1: Core API Server (2-3 days)

Extend `picobot/web/app.py` into the full API server (or create `picobot/api/` if the separation is cleaner):

1. **WebSocket endpoint** — `/ws` with session and observe parameters, bridging conversation to `AgentLoop.process_direct()` with streaming event forwarding, and observation to an internal event bus
2. **Internal event bus** — `asyncio.Queue`-based, emits events when state changes. Hook into `SessionManager.save()`, `SubagentManager` status changes, `CronService` triggers, config changes. WebSocket observation subscriptions consume from this bus.
3. **REST state endpoints** — Extend existing `/api/*` to `/api/v1/*` with full CRUD for sessions, KB, cron, sub-agents
4. **Auth middleware** — Bearer token generation, validation, rate limiting
5. **OpenAPI schema** — Pydantic response models for all endpoints (FastAPI generates the schema automatically)
6. **CLI command** — `picobot serve` with host, port, token display

The existing `web/app.py` endpoints (`/api/status`, `/api/subagents`, etc.) are already 80% of the REST surface. The main new work is the WebSocket handler and extending the existing endpoints with write operations.

### Phase 2: Reference Integrations (1-2 days, separate repos)

Build the Telegram and Slack bots as example external clients:

1. **picobot-telegram** — Standalone Python script/package, published as a template
2. **picobot-slack** — Same pattern

These serve as both usable integrations and documentation-by-example for the API.

### Phase 3: Client Libraries (optional, future)

If the API gets enough use:

1. **picobot-client** (Python) — Typed async client wrapping the API
2. **PicobotKit** (Swift) — For macOS/iOS apps
3. **picobot-js** (TypeScript) — For web frontends

These are auto-generatable from the OpenAPI spec via tools like `openapi-generator`.

### Phase 4: SSE Endpoint (optional, future)

If observation-only clients that can't use WebSocket become a real need, add an SSE endpoint (`GET /api/v1/events?topics=...`) that taps into the same internal event bus. This is a thin layer over infrastructure that already exists from Phase 1 — the event bus is built, only the SSE transport is new.

### Daemon Integration

`picobot serve` replaces `picobot dashboard` as the primary server command. The daemon integrates it:

```
picobot daemon run              # existing: cron + heartbeat
picobot serve                   # API server (includes dashboard)
picobot daemon run --serve      # daemon + API server
```

The API server runs alongside the daemon's cron service and heartbeat in the same `asyncio.gather()` loop.

### Migration Path from Existing Dashboard

The existing web dashboard continues working as-is. The universal API is a superset — all existing `/api/*` endpoints get versioned to `/api/v1/*` with the same response format. The HTMX frontend can either be kept (consuming `/api/v1/*` endpoints) or gradually replaced with a richer SPA.

---

## Appendix A: OpenAPI Schema Sketch

Key models (Pydantic, auto-generating OpenAPI):

```python
class StatusResponse(BaseModel):
    daemon: DaemonStatus
    agent: AgentStatus
    sessions: SessionsSummary
    subagents: SubagentsSummary
    cron: CronSummary
    kb: KBSummary
    workspace: WorkspaceStatus

class ConversationEvent(BaseModel):
    type: Literal["text_delta", "reasoning_delta", "tool_start", "tool_done", "response", "error"]
    # ... type-specific fields

class SessionInfo(BaseModel):
    key: str
    created_at: datetime
    updated_at: datetime
    message_count: int

class KBEntry(BaseModel):
    path: str
    title: str
    topic: str
    tags: list[str]
    created: datetime
    updated: datetime
    content: str | None = None  # omitted in list responses

class CronJobSpec(BaseModel):
    name: str
    schedule: CronSchedule
    payload: CronPayload
    enabled: bool = True

class ToolDefinition(BaseModel):
    name: str
    description: str
    parameters: dict  # JSON Schema
    source: Literal["builtin", "mcp", "plugin"] = "builtin"
```

## Appendix B: Relationship to MCP Server Mode

The roadmap (Phase 9) includes "MCP server mode — expose picobot's unique tools as MCP server." The universal API and MCP server mode are complementary:

- **Universal API** = full picobot control (conversation, state, config, observation)
- **MCP server** = picobot's tools exposed to other AI agents (Claude Desktop, VS Code Copilot)

The MCP server could be implemented as another transport on the same `picobot serve` process:

```
picobot serve                       # REST API + WebSocket
picobot serve --mcp-stdio           # also expose MCP over stdio
picobot serve --mcp-http            # also expose MCP over Streamable HTTP
```

The tool definitions are already in the API (`GET /api/v1/tools`). MCP server mode wraps the same tool execution in MCP protocol framing. One server, multiple protocols.

## Appendix C: Why Not Just MCP?

MCP is tool-oriented — it exposes functions that another AI can call. It doesn't define:
- A conversation protocol (streaming text deltas, multi-turn sessions)
- State observation (real-time events, dashboard data)
- Configuration management
- Non-AI client access (mobile apps, web dashboards)

MCP is the right protocol for AI-to-AI integration. The universal API is the right protocol for everything else. Picobot should speak both.
