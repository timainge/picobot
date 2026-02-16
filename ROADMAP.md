# Picobot Roadmap

Forked from [HKUDS/nanobot](https://github.com/HKUDS/nanobot) for research on agent loop reliability, progressive knowledge management, and self-improvement capabilities.

---

## Changelog

### Phase 0: Repo Setup (2026-02-12) — DONE

- Created fresh repo at `timainge/picobot` (private) from nanobot at commit `b429bf9`
- Clean break from upstream — no git history carried over

### Phase 1: Strip and Simplify (2026-02-12) — DONE

Reduced codebase from ~8,500 to ~2,800 lines of Python.

**Deleted:**
- All 9 channel implementations (telegram, discord, whatsapp, feishu, mochat, dingtalk, email, slack, qq)
- Channel base class, manager, `__init__`
- Cron service, heartbeat service
- Provider registry (12-provider declarative system), transcription provider
- WhatsApp Node.js bridge (`bridge/`)
- Demo GIFs (`case/`), upstream docs (`SECURITY.md`, `COMMUNICATION.md`)

**Renamed:**
- `nanobot` → `picobot` throughout (package, CLI, config paths, all references)
- `~/.nanobot/` → `~/.picobot/`

**Simplified:**

| Module | Before | After | What changed |
|--------|--------|-------|--------------|
| `config/schema.py` | 287 lines | 90 lines | Dropped 9 channel configs, 12 provider configs → 2 providers (openai, local) |
| `providers/litellm_provider.py` | 203 lines | 117 lines | Removed registry dependency, direct LiteLLM usage |
| `cli/commands.py` | 842 lines | 367 lines | Kept onboard/agent/status, dropped gateway/channels/cron |
| `agent/loop.py` | 378 lines | 160 lines | Removed MessageBus consumer, `process_direct()` is sole interface |
| `agent/subagent.py` | 244 lines | 153 lines | Removed MessageBus dependency, fire-and-forget results |
| `bus/queue.py` | 82 lines | 25 lines | Minimal async queue, no dispatcher/subscriber |
| `agent/tools/message.py` | 87 lines | 40 lines | No-op stub for CLI mode |
| `agent/tools/spawn.py` | 65 lines | 48 lines | Removed channel context |
| `config/loader.py` | ~120 lines | 80 lines | Removed migration logic |

**Dependencies:** Reduced from ~20 to 9 (removed all channel-specific packages, websockets, etc.)

**Tests:** Created 18 smoke tests covering imports, config, tools, memory, sessions, skills, and context building.

**Verified:** `picobot onboard`, `picobot status`, `picobot --version`, `pytest` all passing. Ruff lint clean.

### Phase 1.5: Re-add Cron Service (2026-02-12) — DONE

Re-ported the cron scheduling service from nanobot after realizing it's important for agent autonomy. Simplified by merging the heartbeat service into a default cron job.

**Added:**
- `picobot/cron/types.py` — CronSchedule, CronPayload, CronJob, CronStore dataclasses
- `picobot/cron/service.py` — Full scheduling engine (at/every/cron modes, persistence, async timer)
- `picobot/cron/__init__.py` — Package exports
- `picobot/agent/tools/cron.py` — Agent-facing tool (add, list, remove scheduled jobs)
- HEARTBEAT.md workspace template — Periodic task file checked by heartbeat job
- 6 new tests covering cron service CRUD, persistence, enable/disable, tool, and status

**Simplified from nanobot:**
- Removed channel delivery (`deliver`, `channel`, `to` fields) — jobs call `process_direct()` directly
- Heartbeat is now a default cron job (every 30min) instead of a separate service module
- Cron job seeded automatically during `picobot onboard`

**Wired into:**
- `AgentLoop.__init__()` — optional `cron_service` parameter, registers CronTool when provided
- CLI `agent` command — creates CronService, passes to AgentLoop, starts/stops around REPL
- CLI `cron` subcommand group — `list`, `add`, `remove`, `enable`, `run`
- `onboard` — seeds default heartbeat cron job

**Dependencies:** Added `croniter>=1.0.0`

**Verified:** 24 tests passing. Ruff lint clean.

### Phase 2: Progressive Knowledge Base (2026-02-13) — DONE

Replaced flat `memory.py` / `MEMORY.md` with a structured, searchable knowledge tree.

**Added:**
- `picobot/agent/knowledge.py` — `KnowledgeBase` class: store/read/search/topics, YAML frontmatter, two-phase search (tags+title → full-text), duplicate detection, Handlebars templates
- `picobot/agent/tools/knowledge.py` — `KBTool` wrapping KnowledgeBase for agent tool use (actions: read, store, search, topics)
- `picobot/skills/kb/SKILL.md` — on-demand skill teaching search-before-store protocol, topic selection, entry quality standards, curation tasks
- `tests/test_knowledge.py` — 28 tests covering structure, CRUD, search, dedup, path traversal, tool integration, context builder

**Deleted:**
- `picobot/agent/memory.py` — legacy flat memory system (no backward compat kept)
- `get_memory_path()` from `utils/helpers.py`
- Memory dir creation from `onboard` command

**Modified:**
- `context.py` — KB context injection replaces memory injection; identity section references `kb` tool
- `loop.py` — registers `KBTool` in default tools
- `subagent.py` — registers `KBTool` for sub-agents
- `commands.py` — `onboard` creates `knowledge/` directory with topic structure via `ensure_structure()`
- `agent/__init__.py` — exports `KnowledgeBase` instead of `MemoryStore`
- `pyproject.toml` — added `pyyaml>=6.0`

**Knowledge base structure (created by `picobot onboard`):**
```
workspace/knowledge/
  README.md               ← always loaded into system prompt
  self/README.md           ← topic README with write template
  user/README.md
  projects/README.md
  domains/README.md
  journal/README.md
```

**Dependencies:** Added `pyyaml>=6.0`

**Verified:** 52 tests passing. Ruff lint clean.

---

## Current Architecture

```
picobot/
  cli/commands.py                        — init, wipe, agent (REPL + single-message), status, cron subcommands
  agent/
    loop.py                              — ReAct loop, process_direct() with streaming event callback
    context.py                           — system prompt assembly (identity + knowledge + skills + TODOs)
    events.py                            — streaming event types (TextDelta, ReasoningDelta, ToolCall*)
    knowledge.py                         — progressive knowledge base (topics, YAML frontmatter, search)
    skills.py                            — skill loading from workspace (seeded from builtins on init)
    subagent.py                          — background task execution
    tools/
      base.py                            — Tool ABC with JSON Schema validation
      registry.py                        — dynamic tool registration
      pathguard.py                       — centralized path access control (allow/block lists)
      filesystem.py                      — read/write/edit/listdir
      web.py                             — web search (Brave) + fetch
      firecrawl.py                       — Firecrawl scrape + search (optional, via firecrawl-py)
      shell.py                           — exec with safety guards
      spawn.py                           — spawn subagent tool
      knowledge.py                       — kb tool (search, read, store, topics)
      cron.py                            — schedule/list/remove cron jobs
  cron/
    types.py                             — CronSchedule, CronJob, CronStore dataclasses
    service.py                           — scheduling engine (at/every/cron, persistence, async timer)
  config/
    schema.py                            — Pydantic config (agents, providers, tools)
    loader.py                            — JSON load/save with camelCase conversion
  providers/
    base.py                              — LLMProvider ABC with streaming, LLMResponse, ToolCallRequest
    litellm_provider.py                  — LiteLLM wrapper (OpenAI-compatible + Anthropic)
  session/manager.py                     — JSONL session persistence
  utils/helpers.py                       — path helpers, truncation, formatting
  skills/                                — builtin skill templates (copied to workspace on init)
tests/
  test_basics.py                         — 24 smoke tests (imports, config, tools, KB, sessions, skills, context, cron)
  test_knowledge.py                      — 32 KB + skill tests (structure, CRUD, search, dedup, tool, context, self-improvement)
  test_streaming.py                      — 15 streaming tests (events, _stream_turn, tool events, fallback)
```

---

## Next Steps

### Phase 3: Self-Improvement Skills (2026-02-13) — DONE

Three SKILL.md files forming a pipeline: **reflect → evaluate → improve**. Pure markdown instruction protocols — no new Python code.

**Added:**
- `picobot/skills/self-reflect/SKILL.md` — reads session JSONL, extracts patterns (corrections, failures, successes, preferences, knowledge gaps), stores raw reflections in `knowledge/journal/`
- `picobot/skills/self-evaluate/SKILL.md` — scores interactions on 5 dimensions (accuracy, efficiency, helpfulness, knowledge use, communication), stores evaluations in `knowledge/self/`
- `picobot/skills/self-improve/SKILL.md` — reads journal observations + evaluations, promotes raw captures into stable knowledge across topics, creates proposals for uncertain changes
- `journal/` = capture layer (raw observations), `self/` = distilled layer (stable conclusions)
- 5 new tests covering journal topic CRUD and skill discoverability/content

**Pipeline:** `self-reflect` → `self-evaluate` → `self-improve` (each can be triggered independently or chained via sub-agent)

**Safety:** Agent can modify workspace files but not picobot source code (enforced by `restrict_to_workspace` + PathGuard).

**Verified:** 71 tests passing. Ruff lint clean.

### Post-Phase 3: Tooling and Infrastructure (2026-02-13) — DONE

Incremental improvements across CLI, agent loop, and tools.

**Streaming + Observability:**
- `picobot/agent/events.py` — typed event dataclasses (`TextDelta`, `ReasoningDelta`, `ToolCallStart`, `ToolCallDone`)
- `process_direct()` accepts `on_event` callback — loop emits events, CLI subscribes to render
- `_stream_turn()` — streams one LLM turn via `provider.chat_stream()`, accumulates tool call deltas, falls back to `chat()` if provider doesn't support streaming
- `--stream` flag — token-by-token LLM output (raw text, no markdown rendering)
- `--show-tools` flag — inline tool call display (name, args, result preview)
- Provider streaming: `chat_stream()` async generator on `LLMProvider` ABC, implemented in LiteLLM provider

**CLI Commands:**
- `picobot init` — replaces `onboard`, creates config + workspace + KB + heartbeat
- `picobot wipe` — deletes workspace, prompts to preserve or delete config, re-initializes fresh
- Removed `onboard` command (no backwards compat)

**Skills in Workspace:**
- Skills now live in `~/.picobot/workspace/skills/` (single source)
- Builtin skills (`picobot/skills/`) are factory defaults, copied to workspace on init/wipe
- Agent can edit its own skills via `write_file`/`edit_file` — enables self-improvement of skill protocols
- `SkillsLoader` simplified: removed `builtin_skills_dir` param and two-source priority logic

**Firecrawl Tools:**
- `picobot/agent/tools/firecrawl.py` — `FirecrawlScrapeTool` (URL → clean markdown) + `FirecrawlSearchTool` (web search with optional content scraping)
- Uses `firecrawl-py` SDK (async), registered conditionally when `tools.web.firecrawl.apiKey` is configured
- Brave search remains recommended default for fast lookups

**TODO Tracking:**
- `TODO.md` workspace template — `## Task Title` with `- [ ] item` checkboxes
- `todo` skill — teaches the agent when/how to use the todo list
- Context injection in `context.py` — pending TODOs included in system prompt (skips empty template)

**Bug Fixes:**
- Fixed "no response" bug in `process_direct()` — LLM returning `content=None` after completing tool work now falls back to last intermediate text → max iterations message → "Done."

**Dead Code Removed:**
- `picobot/bus/` — MessageBus, events, queue (nothing referenced these)
- `picobot/agent/tools/message.py` — no-op stub (unused since Phase 1)

**Verified:** 86 tests passing. Ruff lint clean.

### Phase 4: Agent Loop Reliability

- **Token budget management** (`budget.py`) — estimate tokens, compress history when approaching limits, truncate oversized tool results
- **Error recovery** in `loop.py` — tool retry for transient errors, LLM error recovery with backoff, stuck detection (same tool+args called twice)
- **Structured tracing** (`trace.py`) — per-loop-execution trace (timing, token counts, outcome), stored as JSONL, viewable with `--verbose`. Note: basic streaming observability (`--stream`, `--show-tools`) already done in post-Phase 3
- **Context window management** in `session/manager.py` — sliding window (keep first + last N exchanges), configurable `max_history_messages`
- **Episodic sessions** — currently sessions are channel-keyed (one infinite JSONL per channel), not episodic. Stale context from old conversations bleeds in. Add new-session-per-invocation or timeout-based session boundaries, with optional explicit `--session` override for continuations
- **Sub-agent status listing** — CLI command (`picobot subagents` or `picobot agent --status`) for user-facing status view + `check_subagents` agent tool that reads the registry. Even with passive injection, the agent sometimes needs to explicitly check if sub-agents are done before proceeding.
- **Sub-agent context anchoring** — long-running sub-agents may return after parent context is truncated. TODO anchoring approach: every spawn creates a TODO item ("Spawned X to do Y, when done do Z") which survives truncation because TODO.md is re-injected each turn. Sub-agent result gets appended to the TODO item on completion. Alternative: combine with registry for structured status queries.

### Phase 5: JSON Channel

Can proceed any time after Phase 1.

- **JSON-over-stdio protocol** (`channels/json_channel.py`) — newline-delimited JSON on stdin/stdout, activated with `picobot agent --json`
- Supports: multimodal inputs (attachments), structured outputs, progress streaming, error reporting
- Wrappable in HTTP/WebSocket later for richer integrations

### Phase Sequencing

```
Phase 1 (strip & simplify)  ✅ DONE
  ├── Phase 1.5 (cron service)  ✅ DONE
  ├── Phase 2 (knowledge base)  ✅ DONE
  │   └── Phase 3 (self-improvement skills)  ✅ DONE
  │       └── Post-Phase 3 (tooling & infra)  ✅ DONE
  ├── Phase 4 (loop reliability)
  └── Phase 5 (JSON channel)
```
