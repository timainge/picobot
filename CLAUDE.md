# Picobot

Research fork of HKUDS/nanobot focused on agent loop reliability and knowledge architecture.

## Commands

```
uv pip install -e ".[dev]"   # install (use uv, not pip)
pytest tests/ -v              # run tests (719 tests)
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
- `picobot/agent/subagent.py` — sub-agent execution with depth tracking, message queue, live state, timers
- `picobot/agent/budget.py` — token budget management
- `picobot/agent/plugins.py` — entry-point plugin discovery (`picobot.tools` entry points)
- `picobot/agent/tools/mcp_client.py` — MCP client manager + MCPToolProxy
- `picobot/agent/tool_groups.py` — tool group registry (resolves schemas from MCP/entry-point/builtin)
- `picobot/agent/mcp_bridge.py` — syncs MCP tool definitions to KB descriptors
- `picobot/agent/tools/tool_search.py` — dynamic tool discovery and loading
- `picobot/agent/tools/` — tool implementations (filesystem, shell, web, browser, cron, spawn, search)
- `picobot/cli/commands.py` — CLI entry point (typer app)
- `picobot/config/schema.py` — Pydantic config models

Config: `~/.picobot/config.json`, workspace: `~/.picobot/workspace/`, knowledge: `~/.picobot/workspace/knowledge/`, sessions: `~/.picobot/sessions/`

Data: `~/.picobot/data/logs/*.jsonl` (tool call logs), `~/.picobot/data/subagents/registry.json` (sub-agent registry), `~/.picobot/data/cron/jobs.json` (cron jobs), `~/.picobot/data/traces/traces.jsonl` (execution traces)

## Code Style

- ruff with `select = ["E", "F", "I", "N", "W"]`
- N803 ignored globally: tool `execute()` methods use camelCase args to match JSON schema names
- E501 ignored: no line length enforcement
- Use `from __future__ import annotations` in files with `int | None` dataclass fields (cron/types.py)

## Workspace-Relative Paths

Filesystem tools resolve relative paths against the workspace (not `os.getcwd()`). The agent uses `data/config.json` instead of the full absolute path.

- `_resolve_path()` in `filesystem.py` handles resolution: relative → workspace, absolute/tilde → as-is
- Workspace is passed to tool constructors in `loop.py` and `subagent.py`
- System prompt and sub-agent preambles instruct the LLM to use relative paths
- Shell tool's `_guard_command()` also resolves relative path tokens and checks via PathGuard
- Eval tasks use relative paths in instructions (no `~/workspace/` prefix); runner sets `restrict_to_workspace=True`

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

## System Prompt

`ContextBuilder` in `context.py` assembles the system prompt in this order:
1. Identity (inline fallback — no IDENTITY.md file)
2. Workspace tree (depth-2 directory listing, cached per session, invalidated on file create/delete)
3. Execution environment (OS, Python, shell, package manager)
4. `AGENTS.md` — the single bootstrap file (merged: instructions + personality + user profile stub)
5. Built-in tools listing (dynamic, from `_BUILTIN_TOOLS` in context.py — not a file)
6. KB `README.md` summary
7. Available tool groups (MCP/plugin, on-demand via `tool_search`)
8. `TODO.md` (if non-empty)
9. Always-loaded skills + skills summary

**Workspace bootstrap files:** `AGENTS.md` is the only human-owned file (write-protected). `SOUL.md`, `USER.md`, `IDENTITY.md`, `TOOLS.md` no longer exist — content merged into `AGENTS.md` or replaced by dynamic generation.

**Tool output offloading:** `exec` and `web_fetch` outputs > 4k chars are written to `tmp/` and a reference is returned instead of inlining. Prevents context blowout from large shell output or web pages.

## Knowledge Base

The `search` tool is the agent's persistent memory. No legacy `memory.py` or `kb` tool — KB is the sole memory system.

- Topics: `self/` (stable/processed), `user/`, `projects/`, `domains/`, `journal/` (raw captures), `tools/` (tool group descriptors)
- Entries use YAML frontmatter (title, topic, tags, created, updated)
- Two-phase search: frontmatter tags/title first, full-text fallback
- Duplicate detection on store (title >60% overlap or content >70% overlap)
- Root `README.md` is injected into every system prompt as context summary
- Per-topic `README.md` files contain Handlebars write templates
- Git sync via `picobot kb sync` with `sharing.yaml` for topic-level privacy

## Sub-agents

- `spawn` tool creates background sub-agents with isolated context (identity + bootstrap, lean core tool set)
- Sub-agents get core tools only (read/write/edit/list/exec) by default — extras (web_search, web_fetch, kb, tool_search, browser, spawn) opt-in via `tools` param on spawn
- Depth tracking prevents infinite recursion (configurable max, default 2; eval uses max_depth=1)
- Results delivered two ways: in-loop message queue (intra-session) and registry (cross-session)
- In-loop: `SubagentManager._message_queue` drained at top of each ReAct iteration — completions, failures, overdue nudges
- Cross-session: `~/.picobot/data/subagents/registry.json` — pending results injected as prefix on next `process_direct()` call
- Stop hook prevents premature ReAct loop exit when sub-agents are running (fires once, injects nudge)
- `wait_for_subagents` tool blocks via `asyncio.wait` at zero token cost
- `check_subagents` tool shows live state: iteration progress, tool call log, files written, last activity
- `check_subagents(action="cancel", id="...")` cancels stuck sub-agents
- `expected_duration` / `timeout` params on spawn: overdue nudge at expected_duration, hard cancel at timeout
- Token tracking: `SubagentManager._subagent_tokens` accumulated from `provider.chat()` responses, included in `AgentResult.total_tokens`
- TODO.md anchoring: entries created on spawn, updated on completion/failure
- Sub-agent preamble instructs efficiency: single shell commands, minimize LLM round-trips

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

Phases 1-7 done. Phase 8 (plugin/MCP wiring) done. Phase 8.5 (system prompt consolidation) done. Phase 9 TODO.
