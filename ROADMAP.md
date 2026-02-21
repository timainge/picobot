# Picobot Roadmap

Forked from [HKUDS/nanobot](https://github.com/HKUDS/nanobot) for research on agent loop reliability, progressive knowledge management, and self-improvement capabilities.

---

## Completed Phases

| Phase | Description | Date |
|-------|-------------|------|
| Phase 0 | Repo setup from nanobot at `b429bf9` | 2026-02-12 |
| Phase 1 | Strip and simplify (8,500 → ~2,800 lines) | 2026-02-12 |
| Phase 1.5 | Re-add cron service with heartbeat | 2026-02-12 |
| Phase 2 | Progressive knowledge base | 2026-02-13 |
| Phase 3 | Self-improvement skills (reflect, evaluate, improve) | 2026-02-13 |
| Post-3 | Streaming, observability, CLI improvements, Firecrawl, TODO tracking | 2026-02-13 |
| Phase 6a | Daemon mode (launchd/systemd service management) | 2026-02-21 |
| Phase 6b | Browser tool (Playwright, 9 actions, BrowserManager) | 2026-02-21 |
| Phase 6c | TUI dashboard (Textual, 6 panels, live-updating) | 2026-02-21 |
| Phase 7a | Accessibility testing skill (axe-core + behavioral) | 2026-02-21 |
| Phase 7b | KB git sync (sharing.yaml, LWW conflict resolution) | 2026-02-21 |
| Phase 4 | Loop reliability (budget, error recovery, tracing, sessions) | 2026-02-21 |
| Phase 5 | JSON channel (NDJSON stdin/stdout protocol) | 2026-02-21 |
| Phase 6d | Token/cost tracking + sub-agent depth tracking | 2026-02-21 |
| Phase 7c | Test automation skill (natural language test specs) | 2026-02-21 |
| Phase 7d | Web dashboard (FastAPI + HTMX, SSE, 6 panels) | 2026-02-21 |

See [README.md](README.md) for detailed changelog of completed work.

---

## Upcoming Phases

### Phase 8: Extensions

- **Personal RPA skill** — cron-scheduled browser workflows
  - Recurring web form filling, data extraction, report generation
  - Error recovery with screenshot capture

- **MCP support** — Model Context Protocol for tool integration
  - MCP client (consume external MCP servers) + MCP server mode (expose picobot tools)
  - Nanobot added MCP support on 2026-02-14

- **SwiftUI menubar app** (optional, macOS) — `MenuBarExtra` with status popover
  - Native notifications for sub-agent completion and errors
  - Communicates with FastAPI server over HTTP

- **ChromaDB semantic search** (optional) — third search phase for KB
  - Embed on store, re-embed on pull; markdown remains source of truth

### Phase 9: Scale

- **Federated KB** — multiple remotes (personal, team, community)
  - BMAD-style priority: local > project > organization > community
  - Encrypted topics using `age`

- **Channel integrations** — Telegram, Slack (lightweight adapters, not nanobot's full infrastructure)
  - Built on Phase 5 JSON channel protocol

- **OpenTelemetry instrumentation** — deep observability
  - Span trees for agent loop iterations
  - Local SQLite exporter (no external service required)

---

## Phase Sequencing

```
Phase 1 (strip & simplify)  ✅
  ├── Phase 1.5 (cron service)  ✅
  ├── Phase 2 (knowledge base)  ✅
  │   └── Phase 3 (self-improvement)  ✅
  │       └── Post-3 (tooling & infra)  ✅
  ├── Phase 6a (daemon)  ✅
  ├── Phase 6b (browser tool)  ✅
  ├── Phase 6c (TUI dashboard)  ✅
  ├── Phase 7a (a11y skill)  ✅
  ├── Phase 7b (KB git sync)  ✅
  ├── Phase 4 (loop reliability)  ✅
  ├── Phase 5 (JSON channel)  ✅
  ├── Phase 6d (observability)  ✅
  ├── Phase 7c (test automation skill)  ✅
  ├── Phase 7d (web dashboard)  ✅
  ├── Phase 8 (extensions)
  └── Phase 9 (scale)
```
