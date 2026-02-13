# Picobot

Research fork of HKUDS/nanobot focused on agent loop reliability and knowledge architecture.

## Commands

```
uv pip install -e ".[dev]"   # install (use uv, not pip)
pytest tests/ -v              # run tests (86 tests)
ruff check picobot/ tests/    # lint
ruff check --fix picobot/     # auto-fix lint issues
picobot init                  # init config + workspace + KB
picobot wipe                  # delete workspace + re-init fresh
picobot agent -m "hello"      # single message
picobot agent --stream --show-tools  # stream + tool visibility
picobot agent                  # interactive REPL
```

## Architecture

- `picobot/agent/loop.py` — ReAct loop, `process_direct()` is the primary interface
- `picobot/agent/context.py` — system prompt assembly (identity + knowledge + skills)
- `picobot/agent/knowledge.py` — progressive knowledge base (structured topics, YAML frontmatter, two-phase search)
- `picobot/agent/tools/` — tool implementations (filesystem, shell, web, cron, spawn, kb)
- `picobot/cron/service.py` — scheduling engine, persists to ~/.picobot/data/cron/jobs.json
- `picobot/cli/commands.py` — CLI entry point (typer app)
- `picobot/config/schema.py` — Pydantic config models
- `picobot/providers/litellm_provider.py` — LLM abstraction via LiteLLM

Config: `~/.picobot/config.json`, workspace: `~/.picobot/workspace/`, knowledge: `~/.picobot/workspace/knowledge/`, sessions: `~/.picobot/sessions/`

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

## Knowledge Base

The `kb` tool is the agent's persistent memory. No legacy `memory.py` — KB is the sole memory system.

- Topics: `self/` (stable/processed), `user/`, `projects/`, `domains/`, `journal/` (raw captures)
- Entries use YAML frontmatter (title, topic, tags, created, updated)
- Two-phase search: frontmatter tags/title first, full-text fallback
- Duplicate detection on store (title >60% overlap or content >70% overlap)
- Root `README.md` is injected into every system prompt as context summary
- Per-topic `README.md` files contain Handlebars write templates

## Phase Status

See ROADMAP.md for details. Phases 1, 1.5, 2, 3 done. Phases 4-5 TODO.
