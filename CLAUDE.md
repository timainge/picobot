# Picobot

Research fork of HKUDS/nanobot focused on agent loop reliability and knowledge architecture.

## Commands

```
uv pip install -e ".[dev]"   # install (use uv, not pip)
pytest tests/ -v              # run tests (98 tests)
ruff check picobot/ tests/    # lint
ruff check --fix picobot/     # auto-fix lint issues
picobot init                  # init config + workspace + KB
picobot wipe                  # delete workspace + re-init fresh
picobot clean                 # remove runtime artifacts (logs, sessions, history)
picobot agent -m "hello"      # single message
picobot agent --stream --show-tools  # stream + tool visibility
picobot agent                  # interactive REPL
```

## Architecture

- `picobot/agent/loop.py` — ReAct loop, `process_direct()` is the primary interface
- `picobot/agent/context.py` — system prompt assembly (identity + knowledge + skills + TODOs)
- `picobot/agent/knowledge.py` — progressive knowledge base (structured topics, YAML frontmatter, two-phase search)
- `picobot/agent/subagent.py` — background sub-agent execution with registry-based result tracking
- `picobot/agent/registry.py` — persistent sub-agent registry (spawn/complete/fail/deliver)
- `picobot/agent/tools/` — tool implementations (filesystem, shell, web, cron, spawn, kb)
- `picobot/workspace/tracker.py` — tool call JSONL logger + workspace git wrapper
- `picobot/cron/service.py` — scheduling engine, persists to ~/.picobot/data/cron/jobs.json
- `picobot/cli/commands.py` — CLI entry point (typer app: init, wipe, clean, agent, status, cron)
- `picobot/config/schema.py` — Pydantic config models
- `picobot/providers/litellm_provider.py` — LLM abstraction via LiteLLM

Config: `~/.picobot/config.json`, workspace: `~/.picobot/workspace/`, knowledge: `~/.picobot/workspace/knowledge/`, sessions: `~/.picobot/sessions/`

Data: `~/.picobot/data/logs/*.jsonl` (tool call logs), `~/.picobot/data/subagents/registry.json` (sub-agent registry), `~/.picobot/data/cron/jobs.json` (cron jobs)

## Code Style

- ruff with `select = ["E", "F", "I", "N", "W"]`
- N803 ignored globally: tool `execute()` methods use camelCase args to match JSON schema names
- E501 ignored: no line length enforcement
- Use `from __future__ import annotations` in files with `int | None` dataclass fields (cron/types.py)

## Gotchas

- `ExecToolConfig` type hint uses `Any` in loop.py and subagent.py to avoid forward ref issues with lazy import
- `SessionManager` hardcodes sessions dir to `~/.picobot/sessions/` regardless of workspace param — override `mgr.sessions_dir` in tests
- Tool parameter names must match JSON schema property names (camelCase) — this is why N803 is ignored
- Use `uv` for all Python tooling, not pip. Venv at `.venv/`
- Skills frontmatter uses simple line-by-line YAML parser (no nested structures). `always` flag goes in `metadata: '{"picobot": {"always": true}}'` JSON string, not as a top-level key
- Workspace is git-tracked — `WorkspaceGit` auto-commits at session boundaries. `picobot wipe` destroys `.git` and re-inits

## Knowledge Base

The `kb` tool is the agent's persistent memory. No legacy `memory.py` — KB is the sole memory system.

- Topics: `self/` (stable/processed), `user/`, `projects/`, `domains/`, `journal/` (raw captures)
- Entries use YAML frontmatter (title, topic, tags, created, updated)
- Two-phase search: frontmatter tags/title first, full-text fallback
- Duplicate detection on store (title >60% overlap or content >70% overlap)
- Root `README.md` is injected into every system prompt as context summary
- Per-topic `README.md` files contain Handlebars write templates

## Sub-agents

- `spawn` tool creates background sub-agents with isolated context (identity + bootstrap + KB + skills, no cron/spawn/TODO)
- Results tracked in `~/.picobot/data/subagents/registry.json` — complete/fail status, delivered flag
- Pending results injected as prefix to user message on next `process_direct()` call
- Console notification on completion in interactive mode
- Message mode (`-m`) waits up to 5min for running sub-agents before exiting

## Workspace Templates

`picobot init`/`wipe` creates these in `~/.picobot/workspace/`:
- `IDENTITY.md` — agent identity with `{{timestamp}}`, `{{runtime}}`, `{{workspace_path}}` placeholders
- `AGENTS.md` — behavioral instructions (review before creating, plan multi-step work, TODO usage, sub-agent delegation)
- `SOUL.md`, `USER.md` — personality and user info
- `TODO.md` — task tracking (injected into system prompt every turn)
- `HEARTBEAT.md` — periodic task file checked by heartbeat cron job

## Messaging (SCRATCH.md)

`SCRATCH.md` in the project root is a two-way async channel between the human and Claude Code.

- **`## To Claude`** — human leaves messages for Claude Code. Read at session start, act on them, then clear consumed items.
- **`## To Human`** — Claude Code leaves status updates, questions, or findings for the human. Human reads and clears when seen.
- **`## Notes`** — shared scratchpad for project ideas and research items (not cleared).

## Autonomy

When a task is well-defined (TASK files, ROADMAP items, SCRATCH.md TODOs), proceed autonomously:
- After parallel agents complete: merge worktrees, resolve conflicts, run tests, clean up branches — don't wait for approval
- After implementing features: update ROADMAP.md status, run lint+tests, fix issues — don't ask "should I continue?"
- Multi-step workflows: if the user gave a clear end goal, keep going through intermediate steps
- Only pause to ask when there's genuine ambiguity about intent or a destructive/irreversible action

## Phase Status

See ROADMAP.md for details. Phases 1-7 done. Phases 8-9 TODO.
