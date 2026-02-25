# Control Centre: Extracting the Web Dashboard into a Standalone Module

**Date**: 2026-02-25

---

## Task

Review the current web/API/HTMX implementation and recommend how to make it a separate module (or repo) that consumes the channel integration proposed in the channel-integrations research.

---

## Current Implementation: What Exists

### 1. Web Dashboard (`picobot/web/`)

A FastAPI + HTMX app with three endpoint layers, all **read-only**:

| Layer | Routes | Purpose |
|-------|--------|---------|
| HTML pages | `GET /` | Full dashboard via Jinja2 |
| HTMX partials | `GET /partials/{panel}` (x6) | HTML fragments for live-polling panels |
| JSON API | `GET /api/{resource}` (x6) | Raw data (subagents, cron, logs, kb, status, todo) |
| SSE | `GET /events` | Real-time push every 2s |

Files: `app.py` (162 lines), `templates/` (base + index + 6 partials), `static/style.css` (269 lines).

Key fact: **no `picobot serve` CLI command exists** — the web app can only be launched manually via `uvicorn picobot.web.app:app`. This is referenced in docs but never wired.

### 2. TUI Dashboard (`picobot/dashboard/`)

Textual-based terminal UI with 6 panels. Files: `app.py` (66 lines), `data.py` (155 lines), `widgets.py` (305 lines). CLI: `picobot dashboard`.

### 3. Shared Data Layer (`picobot/dashboard/data.py`)

Six read-only functions that read JSON/JSONL files from `~/.picobot/data/` and `~/.picobot/workspace/`. Both dashboards import from here. This is the real interface — it reads flat files, no network calls, no agent coupling.

### 4. JSON Channel (`picobot/channels/json_channel.py`)

NDJSON stdin/stdout protocol (184 lines). The only existing channel. No `BaseChannel` ABC yet. CLI flag `--json` is referenced in docs but not wired.

### 5. Agent Interface

`AgentLoop.process_direct(content, session_key, on_event)` is the single entry point. Transport-agnostic. The `LoopEvent` union type (`TextDelta`, `ReasoningDelta`, `ToolCallStart`, `ToolCallDone`) is the streaming contract. All consumers — CLI, JSON channel, any future channel — call this same method.

---

## How It Fits With Channel Integrations Research

The channel-integrations research produced two competing proposals:

**Option A (report.md)**: Build `BaseChannel` ABC + in-process Telegram/Slack adapters calling `process_direct()` directly. ~1,120-1,540 lines inside picobot.

**Option B (universal-option.md)**: Build a universal API server (`picobot serve`) with WebSocket + REST. External bots become thin scripts (~150 lines each) that connect to the API. ~520-770 lines inside picobot.

The control centre question intersects directly with Option B — the web dashboard *is* the read-only half of what the universal API would become. The question is whether to extract it or evolve it in-place.

---

## Recommendations

### Keep the web dashboard inside picobot (don't extract to separate repo)

Extracting to a separate repo would create more problems than it solves right now:

1. **The data layer is tightly coupled to picobot's file layout.** `dashboard/data.py` reads `~/.picobot/data/subagents/registry.json`, `~/.picobot/data/cron/jobs.json`, `~/.picobot/workspace/TODO.md`, etc. These paths are hardcoded and mirror picobot's internal structure. A separate repo would need to either duplicate this knowledge or depend on picobot as a library — neither is clean.

2. **There's no stable API contract yet.** The current JSON endpoints are un-versioned (`/api/subagents`, not `/api/v1/subagents`), read-only (GET only), and incomplete (no conversation, no writes, no auth). Extracting before the API is stable means you'd be publishing an unstable interface.

3. **The web module is small.** It's 162 lines of Python + templates + CSS. The overhead of a separate repo (CI, releases, version coordination, import management) far exceeds the complexity of the code.

4. **Both dashboards share `data.py`.** Extracting the web module means either extracting `data.py` too (breaking the TUI dashboard) or duplicating it.

### Do restructure it as a distinct module boundary

Instead of extraction, make the separation **architecturally clean** within the monorepo so extraction becomes trivial later if needed:

#### Step 1: Separate data layer from dashboard module

```
picobot/
  data/                          # NEW: shared data access layer
    readers.py                   # moved from dashboard/data.py
    __init__.py
  dashboard/
    app.py                       # TUI (imports from picobot.data)
    widgets.py
  web/
    app.py                       # FastAPI (imports from picobot.data)
    templates/
    static/
```

This makes `picobot.data` the explicit contract. Both dashboards import from it. If you later extract the web module, it depends on `picobot.data` as a library or the data layer gets replaced by API calls.

#### Step 2: Wire the missing CLI commands

- Add `picobot serve` — launches `uvicorn picobot.web.app:app` with configurable host/port
- Add `--json` flag to `picobot agent` — launches `JsonChannel`

These are already designed and documented, just not wired. Doing this makes the web dashboard usable without manual uvicorn invocations.

#### Step 3: Version the API and add write endpoints

- Move JSON endpoints from `/api/subagents` to `/api/v1/subagents`
- Add write endpoints: `POST /api/v1/messages` (send message to agent), `DELETE /api/v1/cron/{id}`, etc.
- Add WebSocket at `/ws` for bidirectional conversation (per the universal-option.md design)
- Add bearer token auth from `~/.picobot/api_token`

This is the bulk of the universal API work. Once complete, the web module becomes the "control centre" that both displays state and drives the agent.

#### Step 4: When (if ever) to extract

Extract the web module into a separate repo only when:
- The API is stable (versioned, documented, tested)
- There's a second consumer that needs to install it independently (e.g., a separate desktop app, a hosted version)
- The web module grows beyond ~1,000 lines of Python and warrants its own release cycle

Until then, the monorepo is simpler, faster to iterate, and avoids premature abstraction.

---

## Summary

| Decision | Recommendation |
|----------|---------------|
| Separate repo now? | **No** — too early, no stable API, too little code |
| Separate module boundary? | **Yes** — extract `data.py` into `picobot/data/`, keep web/ self-contained |
| Wire CLI commands? | **Yes** — `picobot serve` and `--json` flag are overdue |
| Which channel option? | **Option B (universal API)** — the web dashboard naturally evolves into it |
| When to extract? | When API is stable + a second consumer needs independent installation |

The web dashboard isn't something to extract *from* picobot — it's the seed of picobot's primary interface. The right move is to grow it into the universal API server in-place, with clean module boundaries that make future extraction trivial but don't force it prematurely.
