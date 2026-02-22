# Features & Design Rationale

Why picobot has what it has, and why it doesn't have what it doesn't.

## Core Design Principles

**Stay small.** Picobot's 100x code reduction over OpenClaw is a feature, not a limitation. A 6k-line codebase is auditable, understandable, and modifiable by one person. Every addition must justify the complexity it brings.

**Local-first.** Config is a JSON file. Knowledge is markdown. Sessions are JSONL. Everything is human-readable, git-trackable, and works without a network connection.

**OS handles lifecycle.** Daemon mode delegates to launchd/systemd instead of implementing daemonization in Python. The browser uses Playwright instead of reimplementing CDP. LLM access uses LiteLLM instead of provider-specific SDKs.

**Browser is the keystone.** Once the agent controls a browser, accessibility testing, test automation, and RPA all become skills layered on top of the same tool.

## Knowledge Base (Phase 2)

Replaced nanobot's flat `MEMORY.md` + daily notes with a structured topic tree. The key insight: an agent needs both fast recall (tags/title search) and deep search (full-text), so KB uses two-phase search. Duplicate detection prevents the agent from storing the same insight repeatedly, which was a major problem with the flat memory approach.

Format is markdown + YAML frontmatter in topic directories — this makes it Obsidian-compatible for free. Users can point Obsidian at `~/.picobot/workspace/knowledge/` for a visual knowledge browser.

Git sync (`picobot kb sync`) uses `sharing.yaml` for topic-level privacy. Private topics (self/, user/, journal/) are gitignored. Shared topics (projects/, domains/) sync via standard git push/pull. Conflict resolution uses last-write-wins on the YAML `updated` timestamp — simple, predictable, avoids CRDTs.

## Loop Reliability (Phase 4)

Three problems with naive agent loops: they run out of context, they get stuck, and they fail silently.

**Token budget:** `TokenBudget` estimates tokens (chars/4) and compresses history when approaching 80% of budget. Compression keeps system message + first 2 exchanges (for coherence) + recent tail (for relevance). Tool results are truncated to 8k chars.

**Error recovery:** Transient LLM errors (rate limits, timeouts, connection errors) retry with 2s backoff. The loop tracks consecutive errors and stops after 3 failures. Stuck detection hashes tool call arguments and injects a nudge message when the agent calls the same tool with identical args twice.

**Episodic sessions:** Each invocation can get a unique session ID. `--session latest` resumes the most recent session. History trimming keeps sessions bounded.

## Sub-agent System

Sub-agents solve the "one context window isn't enough" problem. The parent spawns background agents for independent tasks, each with isolated context and tools.

**Depth tracking** prevents infinite recursion — at max depth (default 2), the spawn tool is not registered. **Context anchoring** creates TODO.md entries when sub-agents spawn, so the parent remembers what it delegated even after context compression. Results are delivered via passive injection — prepended to the next user message so the LLM sees them naturally.

## Browser Tool (Phase 6)

Playwright wrapper with 9 actions: navigate, click, type, screenshot, get_text, evaluate, select, wait_for, get_elements. `BrowserManager` handles lazy launch and cleanup. Screenshots save to `~/.picobot/data/screenshots/` with base64 preview returned to the agent.

The browser tool is intentionally browser-only, not desktop computer use. Browser-based automation is significantly more reliable than full desktop automation (current best systems hit ~50-60% on real desktop tasks vs much higher on browser-only tasks).

## Accessibility Testing Skill (Phase 7)

Genuine market gap: axe-core catches only ~57% of WCAG issues automatically, and only ~13% of WCAG 2.2 AA criteria can be reliably automated. Manual audits cost $5k-$25k+. No existing tool combines an AI agent loop with axe-core in an open-source package.

The a11y skill injects axe-core via the browser tool's `evaluate` action, then uses the agent loop for behavioral testing: keyboard navigation (Tab order, focus visibility), ARIA role validation, interactive pattern testing (dropdowns, modals). Results go into a WCAG compliance report with severity ratings and remediation suggestions.

## Test Automation Skill (Phase 7)

Natural language test specs + Playwright execution. The key advantage over traditional test frameworks: self-healing selectors. The agent finds elements by purpose ("the submit button") rather than CSS class, so tests don't break when markup changes.

## Daemon Mode (Phase 6)

Keeps cron jobs and heartbeat running without an open terminal. The approach: `picobot daemon run` is a foreground process (for service managers to supervise), `picobot daemon install` generates the OS-specific service file.

macOS gets a launchd plist with `RunAtLoad` + `KeepAlive`. Linux gets a systemd unit with `Restart=on-failure`. PID file with `fcntl.flock` ensures single instance. This is simpler and more reliable than implementing daemonization in Python (no `python-daemon`, no double-fork, no PM2).

## Dashboards (Phase 6-7)

Built incrementally: TUI first (Textual, zero new concepts), web second (FastAPI + HTMX, accessible from any device).

Both dashboards are read-only consumers of the same data files the agent writes. This means they add zero coupling to the agent loop — they're pure observers. Six panels: status, sub-agents, cron jobs, activity log, KB tree, TODO.

HTMX was chosen over React/Vue because it eliminates the JS build toolchain. The entire web dashboard is Python backend + HTML templates + 268 lines of CSS.

## JSON Channel (Phase 5)

NDJSON protocol on stdin/stdout for programmatic integration. Designed to be wrappable in HTTP/WebSocket later for richer integrations (Phase 9 channel adapters). Supports multimodal inputs via attachments, structured outputs, and progress streaming.

## Structured Tracing

`Tracer` class records per-turn metrics (timing, token counts, cost) as JSONL. Event subscriber pattern means it doesn't modify the agent loop — it observes events. Currently stores to `~/.picobot/data/traces/traces.jsonl`. Foundation for future OpenTelemetry integration (Phase 9).

## What We Chose Not to Build

**Desktop computer use.** 75% of agentic AI tasks fail in complex scenarios. Wait for the ecosystem to mature.

**CRDTs for KB sync.** Append-mostly file-per-entry pattern avoids most merge conflicts without the complexity. LWW on timestamps handles the rare same-file conflict.

**Database for KB.** Human-readable markdown is a strength. Git-trackable, Obsidian-compatible, inspectable with any text editor.

**Server process for KB.** No Redis, no vector DB server. Conflicts with "init and go" philosophy.

**Channel integrations (yet).** CLI-first is fine for research. Telegram/Slack adapters are Phase 9, built on the JSON channel protocol.

**Plugin system.** OpenClaw's hooks-based extension API adds significant complexity. Picobot's approach: edit the code directly. At 6k lines, the codebase *is* the API.

## Lineage

```
OpenClaw (430k lines TypeScript, 214k+ GitHub stars)
  --> Nanobot (HKUDS, ~4k lines Python, 22k+ stars)
    --> Picobot (research fork, ~6k lines)
```

Picobot's niche: research-grade agent kernel. Small enough to understand, modify, and experiment with. Not trying to be OpenClaw (production multi-channel) or PicoClaw (edge hardware).
