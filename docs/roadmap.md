# Picobot Roadmap

## Completed

| Phase | Description | Date |
|-------|-------------|------|
| 0 | Repo setup from nanobot at `b429bf9` | 2026-02-12 |
| 1 | Strip and simplify (8,500 → ~2,800 lines) | 2026-02-12 |
| 1.5 | Re-add cron service with heartbeat | 2026-02-12 |
| 2 | Progressive knowledge base | 2026-02-13 |
| 3 | Self-improvement skills (reflect, evaluate, improve) | 2026-02-13 |
| Post-3 | Streaming, observability, CLI, Firecrawl, TODO tracking | 2026-02-13 |
| 4 | Loop reliability (budget, error recovery, tracing, sessions) | 2026-02-21 |
| 5 | JSON channel (NDJSON stdin/stdout protocol) | 2026-02-21 |
| 6 | Foundation (daemon, browser, TUI dashboard, observability, depth tracking) | 2026-02-21 |
| 7 | Application skills (a11y, test automation, KB sync, web dashboard) | 2026-02-21 |

## Upcoming

### Phase 8: Core Extensibility

MCP, plugins, OTel, and eval — the foundational infrastructure that unblocks everything else. Research reports in `docs/research/` informed all decisions below.

- **MCP client** (~300-500 LOC) — Use [FastMCP](https://github.com/jlowin/fastmcp) directly (independent package, no framework dependency). Stdio + Streamable HTTP transports. Claude Desktop-compatible JSON config with env var expansion. Tool allowlisting per server. Security: tool description hashing, output size limits, per-server isolation. Guard behind `MCP_AVAILABLE` sentinel like browser tool. See [research/mcp-support](research/mcp-support/report.md).

- **Plugin system** (~50-100 LOC for MVP) — Python entry points (`importlib.metadata.entry_points(group="picobot.tools")`) for tool discovery. Extract firecrawl and a11y tools to separate pip packages (`picobot-firecrawl`, `picobot-a11y`). Add `plugins.disabled` list to config schema. No marketplace, no custom manifest — PyPI is the registry, `uv pip install` is the installer. See [research/plugin-system](research/plugin-system/report.md).

- **ToolRegistry composition** (~150-200 LOC) — Port PydanticAI's toolset design patterns (not the framework itself): `ToolRegistry.filtered(predicate)` for context-aware tool selection, `.prefixed(prefix)` for MCP namespace collision avoidance, `.with_approval(check)` for destructive tool gates. See [research/framework-adoption](research/framework-adoption/report.md).

- **OpenTelemetry instrumentation** (~250-350 LOC) — Native implementation following GenAI Semantic Conventions v1.37.0 (same attributes PydanticAI uses). Custom `SQLiteSpanExporter` (~50 LOC) writing to `~/.picobot/data/traces/traces.db`. Span tree: session > iteration > llm_call / tool_call. Sub-agent correlation via span links (same trace ID, not parent-child). Optional dependency (`picobot[tracing]`). Guard behind `OTEL_AVAILABLE` sentinel. See [research/opentelemetry](research/opentelemetry/report.md).

- **Eval framework** — 30-task suite across 6 difficulty levels (L1: single-step 90%+ → L6: sub-agent coordination 5-15%). 8 task patterns: factual lookup, multi-source aggregation, file transformation, shell pipeline, research report, KB CRUD, error recovery, sub-agent delegation. 7 grader types including LLM-as-judge with rubric. Metrics: success rate, tokens, tool calls, elapsed time, cost. CI integration: L1-3 on every PR (~$2-5), full suite on merge to main. See [research/eval-framework](research/eval-framework/report.md).

### Phase 9: Capabilities

Features that build on Phase 8 infrastructure. Each is independent and can be done in any order.

- **Personal RPA skill** — Thin orchestration layer on existing Playwright + cron + agent loop. "Explore-replay-heal" pattern: AI discovers workflow once, compiles to deterministic Playwright steps, re-invokes AI only when selectors break. Hybrid YAML workflow format with both selectors and natural language descriptions. Credentials via Python `keyring` (OS-native). Position as "last resort when no API exists" — not a general automation platform. ~500-800 LOC. See [research/personal-rpa](research/personal-rpa/report.md).

- **Channel integrations** — `BaseChannel` ABC with Telegram and Slack implementations. In-process via `process_direct()` (not NDJSON subprocess). Telegram: `python-telegram-bot` with long polling, streaming via `sendMessageDraft` (API 9.3). Slack: `slack-bolt` Socket Mode, streaming via `chat.startStream/appendStream/stopStream`. Session keys: `channel:chat_id`. ~1,100-1,500 LOC total (350-450 per adapter + gateway + markdown conversion). See [research/channel-integrations](research/channel-integrations/report.md).

- **MCP server mode** (~300-500 LOC) — Expose picobot's unique tools (KB, sub-agents, cron) as MCP server via FastMCP. Stdio transport for Claude Desktop/VS Code integration, Streamable HTTP for remote access. `picobot serve-mcp` CLI command. Fills a gap in the MCP ecosystem — no existing server offers progressive KB or sub-agent orchestration. See [research/mcp-support](research/mcp-support/report.md).

### Phase 10: Scale

Features with higher complexity or dependency cost. Build only when there's demonstrated need.

- **Semantic search** — Three-retriever hybrid search: frontmatter tags (existing) + SQLite FTS5 BM25 in-memory + numpy vector search, fused via Reciprocal Rank Fusion. Nomic embeddings (`nomic-embed-text-v1.5`, 768d, local+remote unified). HyPE (Hypothetical Question Embedding) at index time for intent-based agent queries (+42pp context precision). Embeddings cached in gitignored `.npz` sidecar. `nomic[local]` is a required dependency. Graduate to faiss-cpu at 5K docs, ChromaDB at 10K+. See [research/kb-retrieval](research/kb-retrieval/report.md).

- **Federated KB** — Separate repos with virtual overlay (not git submodules). Priority resolution at application layer: local > project > org > community. Each remote is independent git repo cloned to cache dir with per-remote sync policy. Encryption: `age` with topic-level recipient lists, agebox-style explicit encrypt/decrypt on sync. Unified search spanning all remotes. See [research/federated-kb](research/federated-kb/report.md).

- **SwiftUI menubar app** (optional, macOS) — `MenuBarExtra` (.window style) with status popover. Thin client (~500-1000 lines Swift) consuming existing FastAPI server via SSE (real-time events) + REST (queries/commands). Native notifications via `UNUserNotificationCenter` with actionable buttons for sub-agent completion. Distribution: DMG + Sparkle auto-update + Homebrew cask. Skip App Sandbox (not needed outside App Store). See [research/swiftui-menubar](research/swiftui-menubar/report.md).

## Decisions

Research conducted 2026-02-22. Full reports in `docs/research/`.

### Framework adoption: Don't adopt, cherry-pick

Evaluated PydanticAI (v1.62.0), LangGraph, smolagents, OpenAI Agents SDK, CrewAI, Agno, Google ADK. **No framework offers both PydanticAI-quality features AND the loop-level control picobot needs.** PydanticAI's toolset composition (FilteredToolset, PreparedToolset, ApprovalRequired) is tightly coupled to RunContext — can't use without adopting the full agent loop. Picobot exists to study agent loop reliability; adopting a framework defeats the purpose.

**Approach**: Use FastMCP directly (independent package). Implement OTel natively (same GenAI Semantic Conventions). Port toolset design patterns onto ToolRegistry. Optionally evaluate PydanticAI Agent for sub-agents only later. Total custom code: ~750-1,150 LOC vs ~600-900 LOC savings from framework adoption — not worth the coupling. See [research/framework-adoption](research/framework-adoption/report.md).

### Plugin system: Entry points + MCP, not a framework

MCP for external/third-party tools. Python entry points for picobot-native tool packages. No custom manifest (pyproject.toml is the manifest), no marketplace (PyPI is the registry), no plugin CLI (`uv pip install` suffices), no hook system (until demonstrated need). Phase B: local directory plugins + Tool Search for context management when > 20 tools. Phase C: hooks + settings overlay if community materializes. See [research/plugin-system](research/plugin-system/report.md).

### Semantic search: numpy brute-force, not ChromaDB

numpy brute-force + SQLite FTS5 in-memory is simpler and adequate at picobot's 100-1000 doc scale: <0.1ms vector query, ~26 MB memory, ~15 LOC for RRF fusion. Nomic at 768d (MTEB 62.28) as required dependency — the only viable model with unified local+remote API. ChromaDB is lighter than initially researched (~150 MB with ONNX, not 2.2 GB with PyTorch) but still unnecessary at this scale. Always-on embeddings — no optional/fallback pattern. Graduate to faiss-cpu at 5K docs, ChromaDB at 10K+. See [research/kb-retrieval](research/kb-retrieval/report.md).

### RPA: Build on existing stack, not external libraries

Skyvern (AGPL-3.0), Browser-Use, and similar tools add licensing constraints and dependency churn. Picobot already has Playwright + cron + agent loop — the RPA skill formalizes their combination. "Explore-replay-heal" pattern amortizes AI cost. Position as last-resort for sites without APIs (traditional RPA has 30-50% failure rate). See [research/personal-rpa](research/personal-rpa/report.md).
