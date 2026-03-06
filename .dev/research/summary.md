# Research Summary: picobot

- **Date**: 2026-03-06
- **Tech Stack**: Python 3.11+, LiteLLM, Pydantic, Typer, Rich/Textual, FastAPI, FastMCP, Playwright (optional), Firecrawl, nomic embeddings
- **Origin**: Fork of [HKUDS/nanobot](https://github.com/HKUDS/nanobot) (started 2026-02-12, stripped and rebuilt)
- **State**: Working — active development, 8 phases complete
- **Completion**: ~75-80% toward stated vision (Phase 9 capabilities not yet built)
- **Branch**: main @ 864ab12

## What It Is

Picobot is a lightweight AI agent research platform (~6k LOC, 81 source files) focused on agent loop reliability, progressive knowledge management, and self-improvement. It provides a full ReAct loop with sub-agent orchestration, a git-backed knowledge base, MCP client integration, an entry-point plugin system, and an eval framework. It targets developers who want to study and modify the agent loop directly rather than adopting a heavy framework.

## Current State

**Working well:**
- Full ReAct agent loop with streaming, token budget management, and error recovery
- Progressive KB with YAML frontmatter, two-phase search, git sync, and duplicate detection
- Sub-agent system: spawn/cancel, depth limiting, message queues, overdue nudges, token tracking
- MCP client (FastMCP, stdio + HTTP, Claude Desktop-compatible config)
- Entry-point plugin discovery
- Eval framework (26 tasks, 6 difficulty levels, 7 grader types, claimed 100% pass rate)
- CLI (REPL, streaming, dashboard TUI), daemon, cron scheduler, Firecrawl web tools
- FastAPI web server with SSE, 44 test files (~10k lines, 655 tests claimed)

**Not yet built (Phase 9+):**
- Channel integrations (Telegram, Slack)
- MCP server mode (expose picobot tools to Claude Desktop)
- Semantic/hybrid KB search (numpy + FTS5 + nomic embeddings — dep listed, not wired)
- Personal RPA skill (explore-replay-heal pattern)
- SwiftUI menubar app (Phase 10, macOS)
- Federated KB (Phase 10)
- OTel instrumentation (deferred from Phase 8)

## Potential

This is a well-structured research platform with genuine architectural intentionality — the decisions document (roadmap.md) shows real evaluation of alternatives (PydanticAI, LangGraph, etc.) and reasoned rejections. The sub-agent supervision model and progressive KB are non-trivial contributions. At ~6k LOC it stays comprehensible, which is its stated differentiator from heavier frameworks.

The eval framework (26 tasks, structured graders) is a meaningful quality gate. The channel integrations, MCP server mode, and semantic search in Phase 9 are well-scoped with research reports already done — they could be implemented incrementally without architectural changes. The project appears actively maintained with commits as recent as today.

## Recommendation

**Action**: Finish & launch

Phase 9 features are well-researched and independently shippable. MCP server mode (~300-500 LOC) is the highest-leverage next step — it would let Claude Desktop/VS Code users access picobot's KB and sub-agent tools immediately, filling a real gap. Channel integrations (Telegram/Slack) would make picobot usable outside the terminal. Semantic search would meaningfully improve KB recall at scale. The project is solid enough that a proper launch (PyPI publish, polished README with demo, Hacker News post) would attract early users and feedback.

Concrete next steps: (1) implement MCP server mode via `picobot serve-mcp`, (2) wire nomic embeddings into KB search, (3) add Telegram channel adapter, (4) publish to PyPI, (5) write a "building a reliable agent loop" blog post using the research artifacts already in `docs/`.
