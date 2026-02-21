# picobot

A lightweight AI agent research platform, forked from [HKUDS/nanobot](https://github.com/HKUDS/nanobot).

Focused on agent loop reliability, progressive knowledge management, and self-improvement capabilities.

## Install

```bash
git clone https://github.com/timainge/picobot.git
cd picobot
uv venv && uv pip install -e ".[dev]"
```

## Quick Start

**1. Initialize**

```bash
picobot onboard
```

**2. Configure** (`~/.picobot/config.json`)

```json
{
  "providers": {
    "openai": {
      "apiKey": "sk-..."
    }
  },
  "agents": {
    "defaults": {
      "model": "gpt-4o"
    }
  }
}
```

Any OpenAI-compatible API works — set `apiBase` under `providers.local` for vLLM, ollama, lmstudio, etc.

**3. Chat**

```bash
picobot agent -m "What tools do you have?"
picobot agent   # interactive REPL
```

## CLI Reference

| Command | Description |
|---------|-------------|
| `picobot init` | Initialize config, workspace, and knowledge base |
| `picobot wipe` | Delete workspace and re-initialize fresh (preserves config) |
| `picobot clean` | Remove runtime artifacts (logs, sessions, history, non-heartbeat cron) |
| `picobot clean --keep-sessions` | Clean but preserve session history |
| `picobot clean --all-cron` | Clean and remove ALL cron jobs (including heartbeat) |
| `picobot clean --full` | Nuclear option: remove entire `~/.picobot/` directory |
| `picobot agent` | Interactive chat mode |
| `picobot agent -m "..."` | Single message mode |
| `picobot agent --logs` | Show runtime logs |
| `picobot agent --no-markdown` | Plain-text output |
| `picobot agent --stream` | Stream LLM output tokens |
| `picobot agent --show-tools` | Show tool calls inline |
| `picobot status` | Show config and workspace status |
| `picobot cron list` | List scheduled jobs |
| `picobot cron add "message" --every 3600` | Add a recurring job (seconds) |
| `picobot cron add "message" --cron "0 9 * * *"` | Add a cron-scheduled job |
| `picobot cron remove <id>` | Remove a job |
| `picobot cron enable <id> [--disable]` | Enable/disable a job |
| `picobot cron run <id>` | Manually trigger a job |

Interactive mode exits: `exit`, `quit`, `/exit`, `/quit`, `:q`, or `Ctrl+C`.

## Architecture

```
picobot/
  cli/commands.py                 — init, wipe, clean, agent REPL, status, cron, daemon, kb subcommands
  agent/
    loop.py                       — ReAct loop with budget management, error recovery, retry
    context.py                    — system prompt assembly (identity + knowledge + skills + TODOs)
    events.py                     — streaming event types (TextDelta, ReasoningDelta, ToolCall*)
    knowledge.py                  — progressive KB (topics, YAML frontmatter, search, git sync)
    skills.py                     — skill loading from workspace (seeded from builtins on init)
    subagent.py                   — background sub-agent execution with depth tracking
    registry.py                   — persistent sub-agent registry (spawn/complete/fail/deliver)
    budget.py                     — token budget estimation, history compression, result truncation
    trace.py                      — structured tracing (per-turn timing, tokens, cost)
    tools/
      pathguard.py                — centralized path access control (allow/block lists)
      filesystem.py               — read/write/edit/listdir
      knowledge.py                — kb tool (search, read, store, topics, sync)
      shell.py                    — exec with safety guards
      web.py                      — web search (Brave) + fetch
      firecrawl.py                — Firecrawl scrape + search (optional)
      browser.py                  — Playwright browser automation (9 actions)
      cron.py                     — schedule/list/remove cron jobs
      spawn.py                    — spawn subagent tool (depth-aware)
      subagent_status.py          — check/list sub-agent status
  workspace/
    tracker.py                    — tool call JSONL logger + token usage tracking
  channels/
    json_channel.py               — NDJSON stdin/stdout protocol for programmatic access
  daemon/
    service.py                    — OS service file generation (launchd/systemd)
    logging.py                    — rotating file handler for daemon logs
  dashboard/
    app.py                        — Textual TUI dashboard (6 live-updating panels)
    data.py                       — read-only data readers for dashboard
    widgets.py                    — Textual widget components
  web/
    app.py                        — FastAPI + HTMX web dashboard with SSE
    templates/                    — Jinja2 templates (index + partials)
    static/                       — CSS styles
  cron/
    types.py                      — CronSchedule, CronJob, CronStore dataclasses
    service.py                    — scheduling engine (at/every/cron, persistence, async timer)
  providers/
    base.py                       — LLMProvider ABC with token/cost tracking
    litellm_provider.py           — LiteLLM wrapper (OpenAI-compatible + Anthropic)
  session/manager.py              — JSONL session persistence with history trimming
  config/                         — Pydantic config, JSON loader
  skills/                         — builtin skill templates (a11y, test-automation, self-*)
```

## What Changed from Nanobot

### Cut from nanobot

| Component | Details |
|-----------|---------|
| 9 chat channels | telegram, discord, whatsapp, feishu, mochat, dingtalk, email, slack, qq |
| Channel infrastructure | base class, manager, message bus routing |
| Provider registry | 12-provider declarative system, transcription provider |
| WhatsApp bridge | Node.js bridge (`bridge/`) |
| Flat memory system | `memory.py` with `MEMORY.md` + daily notes — replaced by knowledge base |
| Demo assets | GIFs (`case/`), upstream docs (`SECURITY.md`, `COMMUNICATION.md`) |
| ~12 dependencies | All channel-specific packages, websockets, etc. |

### Added to picobot

| Component | Details |
|-----------|---------|
| Knowledge base | Structured topic tree (`self/`, `user/`, `projects/`, `domains/`, `journal/`) with YAML frontmatter, two-phase search, duplicate detection, Handlebars templates |
| `kb` tool | Agent-facing tool for search, read, store, topics |
| PathGuard | Centralized allow/block path lists for filesystem + shell tools |
| Self-improvement skills | `self-reflect` (extract patterns from sessions), `self-evaluate` (score on 5 dimensions), `self-improve` (turn findings into KB updates or proposals) |
| `kb` skill | On-demand protocol teaching search-before-store, topic selection, curation |
| Cron + heartbeat | Re-ported and simplified — heartbeat is a default cron job, not a separate service |
| Streaming + observability | `--stream` (token-by-token output), `--show-tools` (inline tool call display), event callback architecture |
| Firecrawl tools | `firecrawl_scrape` + `firecrawl_search` via firecrawl-py SDK (optional, alongside Brave) |
| TODO tracking | `TODO.md` workspace file with context injection, `todo` skill |
| Workspace skills | Skills seeded from builtins on init, editable by the agent for self-improvement |
| `init` / `wipe` | `picobot init` (replaces `onboard`), `picobot wipe` (reset workspace, optionally config) |

### Simplified from nanobot

| Area | Before | After |
|------|--------|-------|
| Config | 287 lines, 9 channel configs, 12 provider configs | ~100 lines, 2 providers (openai, local) |
| Agent loop | MessageBus consumer + process_direct | `process_direct()` only |
| Providers | Registry with 12 declarative providers | LiteLLM as sole abstraction |
| CLI | 842 lines with gateway/channels/cron | ~650 lines, init/wipe/agent/status/cron |
| Dependencies | ~20 packages | 12 packages |
| Dead code removed | MessageBus (`bus/`), message tool stub | No longer in codebase |

## Cron and Heartbeat

The cron service runs scheduled jobs through the agent loop. Jobs are persisted to `~/.picobot/data/cron/jobs.json`.

A default **heartbeat** job is created during `picobot onboard` — it runs every 30 minutes and checks `HEARTBEAT.md` in the workspace for tasks. Edit that file to give the agent periodic work.

The cron service starts automatically in interactive mode (`picobot agent`). The agent can also self-schedule jobs using the built-in `cron` tool.

## Sub-agents

The agent can spawn sub-agents for background tasks via the `spawn` tool. Sub-agents receive a cut-down version of the parent's system prompt, including identity, bootstrap files (AGENTS.md, SOUL.md, etc.), knowledge base context, and skills summary. TODO tracking is excluded since that is the parent's concern.

Sub-agents have the core tools (filesystem read/write/edit, shell, web search/fetch, KB) but no cron or spawn tools, preventing recursive spawning and schedule modifications. A sub-agent preamble constrains them to their assigned task.

Results are tracked in a persistent registry (`~/.picobot/data/subagents/registry.json`) and delivered to the parent on the next `process_direct()` call via passive injection — completed results are prepended to the user message so the LLM sees them. A console notification (`Sub-agent [label] completed`) prints immediately when a sub-agent finishes in interactive mode.

In single-message mode (`picobot agent -m "..."`), the CLI waits up to 5 minutes for running sub-agents to finish before exiting, preventing asyncio teardown from killing them.

## Configuration

Config file: `~/.picobot/config.json`

| Section | Key fields |
|---------|------------|
| `providers.openai` | `apiKey`, `apiBase` (optional) |
| `providers.local` | `apiKey`, `apiBase` — for local/self-hosted models |
| `agents.defaults` | `model`, `maxToolIterations` |
| `tools.exec` | `timeout` |
| `tools.web.search` | `apiKey` (Brave Search, optional) |
| `tools.web.firecrawl` | `apiKey` (Firecrawl scrape/search, optional) |
| `tools.restrictToWorkspace` | Sandbox agent to workspace directory |
| `tools.allowPaths` | Paths allowed outside workspace (when restricted) |
| `tools.blockPaths` | Paths always denied (block overrides allow) |

## Roadmap

See [ROADMAP.md](ROADMAP.md) for detailed plans and [RESEARCH.md](RESEARCH.md) for research findings.

### Completed

- **Phase 1**: Strip and simplify (8,500 → ~2,800 lines)
- **Phase 1.5**: Re-add cron service with heartbeat
- **Phase 2**: Progressive knowledge base (structured topics, YAML frontmatter, two-phase search)
- **Phase 3**: Self-improvement skills (reflect → evaluate → improve pipeline)
- **Post-3**: Streaming, observability, Firecrawl, TODO tracking, workspace skills, init/wipe/clean
- **Phase 4**: Agent loop reliability (token budget, error recovery, tracing, episodic sessions)
- **Phase 5**: JSON-over-stdio channel
- **Phase 6**: Foundation (daemon, browser tool, TUI dashboard, token/cost tracking, sub-agent depth)
- **Phase 7**: Application skills (a11y testing, test automation, KB git sync, web dashboard)

### Upcoming

- **Phase 8**: Extensions (personal RPA, MCP support, menubar app)
- **Phase 9**: Scale (federated KB, channel integrations, OpenTelemetry)

## License

MIT. Originally forked from [HKUDS/nanobot](https://github.com/HKUDS/nanobot) (v0.1.3.post6).
