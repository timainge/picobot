# Picobot

Research fork of HKUDS/nanobot focused on agent loop reliability and knowledge architecture.

## Commands

```
uv pip install -e ".[dev]"   # install (use uv, not pip)
pytest tests/ -v              # run tests (655 tests)
ruff check picobot/ tests/    # lint
ruff check --fix picobot/     # auto-fix lint issues
picobot init                  # init config + workspace + KB
picobot wipe                  # delete workspace + re-init fresh
picobot clean                 # remove runtime artifacts (logs, sessions, history)
picobot agent -m "hello"      # single message
picobot agent --stream --show-tools  # stream + tool visibility
picobot agent                  # interactive REPL
picobot dashboard              # TUI dashboard
picobot daemon run             # run daemon (foreground)
picobot kb sync                # sync KB with git remote
```

## Architecture

See [docs/architecture.md](docs/architecture.md) for full module map.

Key entry points:
- `picobot/agent/loop.py` — ReAct loop, `process_direct()` is the primary interface
- `picobot/agent/context.py` — system prompt assembly
- `picobot/agent/knowledge.py` — progressive KB with git sync
- `picobot/agent/subagent.py` — sub-agent execution with depth tracking
- `picobot/agent/budget.py` — token budget management
- `picobot/agent/plugins.py` — entry-point plugin discovery (`picobot.tools` entry points)
- `picobot/agent/tools/mcp_client.py` — MCP client manager + MCPToolProxy
- `picobot/agent/tool_groups.py` — tool group registry (resolves schemas from MCP/entry-point/builtin)
- `picobot/agent/mcp_bridge.py` — syncs MCP tool definitions to KB descriptors
- `picobot/agent/tools/tool_search.py` — dynamic tool discovery and loading
- `picobot/agent/tools/` — tool implementations (filesystem, shell, web, browser, cron, spawn, kb)
- `picobot/cli/commands.py` — CLI entry point (typer app)
- `picobot/config/schema.py` — Pydantic config models

Config: `~/.picobot/config.json`, workspace: `~/.picobot/workspace/`, knowledge: `~/.picobot/workspace/knowledge/`, sessions: `~/.picobot/sessions/`

Data: `~/.picobot/data/logs/*.jsonl` (tool call logs), `~/.picobot/data/subagents/registry.json` (sub-agent registry), `~/.picobot/data/cron/jobs.json` (cron jobs), `~/.picobot/data/traces/traces.jsonl` (execution traces)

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
- Browser tool requires `playwright` optional dependency — guarded by `PLAYWRIGHT_AVAILABLE` sentinel
- MCP client requires `fastmcp` optional dependency — guarded by `MCP_AVAILABLE` sentinel. Install with `pip install picobot[mcp]`

## Plugin System & MCP

Entry-point plugins and MCP servers are wired into the agent loop:

- `discover_tool_plugins()` is called in `_register_default_tools()` — pip-installed plugins auto-register at init
- MCP servers connect at start of `process_direct()`, proxy tools registered, descriptors synced to KB
- `tool_search` resolves real tool schemas and registers actual tool instances (MCPToolProxy or plugin Tool)
- Sub-agents share the parent's MCPClientManager (shared connections) but load tools into their own local ToolRegistry
- Config: `tools.mcp_servers` (Claude Desktop-compatible format), `tools.mcp_security` (allowlists, hashing, output limits), `plugins.disabled`
- MCP disconnect happens in the `process_direct()` finally block alongside browser cleanup

## Knowledge Base

The `kb` tool is the agent's persistent memory. No legacy `memory.py` — KB is the sole memory system.

- Topics: `self/` (stable/processed), `user/`, `projects/`, `domains/`, `journal/` (raw captures), `tools/` (tool group descriptors)
- Entries use YAML frontmatter (title, topic, tags, created, updated)
- Two-phase search: frontmatter tags/title first, full-text fallback
- Duplicate detection on store (title >60% overlap or content >70% overlap)
- Root `README.md` is injected into every system prompt as context summary
- Per-topic `README.md` files contain Handlebars write templates
- Git sync via `picobot kb sync` with `sharing.yaml` for topic-level privacy

## Sub-agents

- `spawn` tool creates background sub-agents with isolated context (identity + bootstrap + KB + skills, no cron/spawn at max depth)
- Depth tracking prevents infinite recursion (configurable max, default 2)
- Results tracked in `~/.picobot/data/subagents/registry.json` — complete/fail status, delivered flag
- Pending results injected as prefix to user message on next `process_direct()` call
- TODO.md anchoring: entries created on spawn, updated on completion/failure
- Console notification on completion in interactive mode

## Messaging (SCRATCH.md)

`SCRATCH.md` in the project root is a two-way async channel between the human and Claude Code.

- **`## To Claude`** — human leaves messages for Claude Code. Read at session start, act on them, then clear consumed items.
- **`## To Human`** — Claude Code leaves status updates, questions, or findings for the human. Human reads and clears when seen.
- **`## Notes`** — shared scratchpad for project ideas and research items (not cleared).

## Autonomy

When a task is well-defined (TASK files, ROADMAP items, SCRATCH.md TODOs), proceed autonomously:
- After parallel agents complete: merge worktrees, resolve conflicts, run tests, clean up branches — don't wait for approval
- After implementing features: update docs, run lint+tests, fix issues — don't ask "should I continue?"
- Multi-step workflows: if the user gave a clear end goal, keep going through intermediate steps
- Only pause to ask when there's genuine ambiguity about intent or a destructive/irreversible action

## Docs

- `docs/roadmap.md` — completed phases and upcoming plans
- `docs/architecture.md` — full module map and system design
- `docs/features.md` — feature rationale and design decisions

Phases 1-7 done. Phase 8 (plugin/MCP wiring) done. Phase 9 TODO.
