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
  cli/commands.py                        — onboard, agent (REPL + single-message), status, cron subcommands
  agent/
    loop.py                              — ReAct loop, process_direct() interface
    context.py                           — system prompt assembly (identity + knowledge + skills)
    knowledge.py                         — progressive knowledge base (topics, YAML frontmatter, search)
    skills.py                            — progressive skill loading (always-loaded vs on-demand)
    subagent.py                          — background task execution
    tools/
      base.py                            — Tool ABC with JSON Schema validation
      registry.py                        — dynamic tool registration
      filesystem.py                      — read/write/edit/listdir
      web.py                             — web search (Brave) + fetch
      shell.py                           — exec with safety guards
      spawn.py                           — spawn subagent tool
      knowledge.py                       — kb tool (search, read, store, topics)
      message.py                         — no-op stub for CLI
      cron.py                            — schedule/list/remove cron jobs
  cron/
    types.py                             — CronSchedule, CronJob, CronStore dataclasses
    service.py                           — scheduling engine (at/every/cron, persistence, async timer)
  config/
    schema.py                            — Pydantic config (agents, providers, tools)
    loader.py                            — JSON load/save with camelCase conversion
  providers/
    base.py                              — LLMProvider ABC, LLMResponse, ToolCallRequest
    litellm_provider.py                  — LiteLLM wrapper (OpenAI-compatible + Anthropic)
  session/manager.py                     — JSONL session persistence
  bus/
    events.py                            — InboundMessage/OutboundMessage dataclasses
    queue.py                             — minimal async queue
  utils/helpers.py                       — path helpers, truncation, formatting
  skills/                                — built-in skills (github, weather, summarize, tmux, skill-creator, kb)
tests/
  test_basics.py                         — 24 smoke tests (imports, config, tools, KB, sessions, skills, context, cron)
  test_knowledge.py                      — 28 KB tests (structure, CRUD, search, dedup, tool, context)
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

### Phase 4: Agent Loop Reliability

Can proceed in parallel with Phases 2-3.

- **Token budget management** (`budget.py`) — estimate tokens, compress history when approaching limits, truncate oversized tool results
- **Error recovery** in `loop.py` — tool retry for transient errors, LLM error recovery with backoff, stuck detection (same tool+args called twice)
- **Observability** (`trace.py`) — structured trace per loop execution (timing, token counts, outcome), stored as JSONL, viewable with `--verbose`
- **Context window management** in `session/manager.py` — sliding window (keep first + last N exchanges), configurable `max_history_messages`
- **Episodic sessions** — currently sessions are channel-keyed (one infinite JSONL per channel), not episodic. Stale context from old conversations bleeds in. Add new-session-per-invocation or timeout-based session boundaries, with optional explicit `--session` override for continuations

### Phase 5: JSON Channel

Can proceed any time after Phase 1.

- **JSON-over-stdio protocol** (`channels/json_channel.py`) — newline-delimited JSON on stdin/stdout, activated with `picobot agent --json`
- Supports: multimodal inputs (attachments), structured outputs, progress streaming, error reporting
- Wrappable in HTTP/WebSocket later for richer integrations

### Phase Sequencing

```
Phase 1 (strip & simplify)  ✅ DONE
  ├── Phase 2 (knowledge base)  ✅ DONE  → Phase 3 (self-improvement skills)  ✅ DONE
  ├── Phase 4 (loop reliability)
  └── Phase 5 (JSON channel)
```
