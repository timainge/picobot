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

### Phase 8: Extensions

- **Personal RPA skill** — cron-scheduled browser workflows for recurring web form filling, data extraction, report generation. Error recovery with screenshot capture.

- **MCP support** — Model Context Protocol client (consume external MCP servers) + server mode (expose picobot tools). Nanobot added MCP support on 2026-02-14.

- **SwiftUI menubar app** (optional, macOS) — `MenuBarExtra` with status popover, native notifications for sub-agent completion. Communicates with FastAPI server.

- **ChromaDB semantic search** (optional) — third search phase for KB. Embed on store, re-embed on pull; markdown remains source of truth.

### Phase 9: Scale

- **Federated KB** — multiple remotes (personal, team, community) with BMAD-style priority: local > project > organization > community. Encrypted topics using `age`.

- **Channel integrations** — Telegram, Slack as lightweight adapters built on JSON channel protocol.

- **OpenTelemetry instrumentation** — span trees for agent loop iterations, local SQLite exporter (no external service required).
