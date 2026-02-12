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

---

## Current Architecture

```
picobot/                          ~3,350 lines total
  cli/commands.py                   524  — onboard, agent (REPL + single-message), status, cron subcommands
  agent/
    loop.py                         166  — ReAct loop, process_direct() interface
    context.py                      224  — system prompt assembly (bootstrap + memory + skills)
    skills.py                       228  — progressive skill loading (always-loaded vs on-demand)
    subagent.py                     153  — background task execution
    memory.py                       109  — MEMORY.md + daily notes (replaced in Phase 2)
    tools/
      base.py                       102  — Tool ABC with JSON Schema validation
      registry.py                    73  — dynamic tool registration
      filesystem.py                 211  — read/write/edit/listdir
      web.py                        163  — web search (Brave) + fetch
      shell.py                      144  — exec with safety guards
      spawn.py                       48  — spawn subagent tool
      message.py                     40  — no-op stub for CLI
      cron.py                        106  — schedule/list/remove cron jobs
  cron/
    types.py                          71  — CronSchedule, CronJob, CronStore dataclasses
    service.py                       379  — scheduling engine (at/every/cron, persistence, async timer)
  config/
    schema.py                        90  — Pydantic config (agents, providers, tools)
    loader.py                        80  — JSON load/save with camelCase conversion
  providers/
    base.py                          70  — LLMProvider ABC, LLMResponse, ToolCallRequest
    litellm_provider.py             117  — LiteLLM wrapper (OpenAI-compatible + Anthropic)
  session/manager.py                202  — JSONL session persistence
  bus/
    events.py                        37  — InboundMessage/OutboundMessage dataclasses
    queue.py                         25  — minimal async queue
  utils/helpers.py                   91  — path helpers, truncation, formatting
  skills/                                — built-in skills (github, weather, summarize, tmux, skill-creator)
tests/
  test_basics.py                    340  — 24 smoke tests (imports, config, tools, memory, sessions, skills, context, cron)
```

---

## Next Steps

### Phase 2: Progressive Knowledge Base

**Problem:** Current memory is a single `MEMORY.md` dumped into every context window. Doesn't scale — context fills with irrelevant information as knowledge grows.

**Design:** File-based knowledge tree with progressive disclosure.

```
workspace/knowledge/
  INDEX.md              ← always loaded (~200-500 tokens), agent knows what it knows
  self/                 ← identity, capabilities, learned preferences
  user/                 ← profile, preferences, projects
  projects/             ← per-project context
  domains/              ← topic-specific knowledge
  journal/              ← daily notes (replaces memory/YYYY-MM-DD.md)
  meta/                 ← reflections, evaluations, improvements (Phase 3)
```

**Three disclosure levels:**
1. **Always loaded** — root INDEX.md only
2. **Relevance-loaded** — keyword matching against indexes, loaded up to a token budget
3. **On-demand** — agent uses `read_file` to load specific knowledge files

**New code:**
- `picobot/agent/knowledge.py` (~250 lines) — KnowledgeBase class with store/recall/search/journal/reindex
- `picobot/agent/tools/knowledge.py` (~120 lines) — dedicated tool enforcing directory structure, auto-updating indexes
- Modify `context.py` to inject knowledge summary instead of raw MEMORY.md

**Verification:** Store a preference, then recall it in a new message without being told the file path.

### Phase 3: Self-Improvement Skills

Three SKILL.md files forming a pipeline: **reflect → evaluate → improve**

These are markdown instruction protocols, not Python code. They teach the agent to use its existing tools for self-improvement.

- **self-reflect** — read session history, extract patterns (corrections, failures, successes), write to `knowledge/meta/reflections.md`
- **self-evaluate** — score recent interactions on 5 dimensions (accuracy, efficiency, helpfulness, knowledge use, communication), write to `knowledge/meta/evaluations.md`
- **self-improve** — read evaluations, identify lowest-scoring areas, take concrete action (update knowledge, create skills, log proposals for human review)

**Safety:** Agent can modify workspace files but not picobot source code (enforced by `restrict_to_workspace`).

### Phase 4: Agent Loop Reliability

Can proceed in parallel with Phases 2-3.

- **Token budget management** (`budget.py`) — estimate tokens, compress history when approaching limits, truncate oversized tool results
- **Error recovery** in `loop.py` — tool retry for transient errors, LLM error recovery with backoff, stuck detection (same tool+args called twice)
- **Observability** (`trace.py`) — structured trace per loop execution (timing, token counts, outcome), stored as JSONL, viewable with `--verbose`
- **Context window management** in `session/manager.py` — sliding window (keep first + last N exchanges), configurable `max_history_messages`

### Phase 5: JSON Channel

Can proceed any time after Phase 1.

- **JSON-over-stdio protocol** (`channels/json_channel.py`) — newline-delimited JSON on stdin/stdout, activated with `picobot agent --json`
- Supports: multimodal inputs (attachments), structured outputs, progress streaming, error reporting
- Wrappable in HTTP/WebSocket later for richer integrations

### Phase Sequencing

```
Phase 1 (strip & simplify)  ✅ DONE
  ├── Phase 2 (knowledge base)         → Phase 3 (self-improvement skills)
  ├── Phase 4 (loop reliability)       [parallel with 2/3]
  └── Phase 5 (JSON channel)           [parallel with 2/3/4]
```
