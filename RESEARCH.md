# Picobot Research Report

> Compiled 2026-02-21 from parallel research across 6 topic areas.
> Addresses all TODO items from SCRATCH.md.

---

## Table of Contents

1. [OpenClaw vs Picobot: Architecture Comparison](#1-openclaw-vs-picobot-architecture-comparison)
2. [Daemon: Autostart & Crash Recovery](#2-daemon-autostart--crash-recovery)
3. [Control Panel Options](#3-control-panel-options)
4. [Ecosystem & Use Cases](#4-ecosystem--use-cases)
5. [Skills, Sub-agent Specs & Agent Souls Library](#5-skills-sub-agent-specs--agent-souls-library)
6. [Shared Knowledge Base](#6-shared-knowledge-base)
7. [Computer Use, RPA, Testing & Accessibility](#7-computer-use-rpa-testing--accessibility)
8. [Summary of Recommendations](#8-summary-of-recommendations)

---

## 1. OpenClaw vs Picobot: Architecture Comparison

### Lineage

```
OpenClaw (Peter Steinberger, 430k lines TypeScript, 214k+ GitHub stars)
  --> Nanobot (HKUDS, ~4k lines Python, 22k+ stars)
    --> Picobot (this repo, research fork for agent loop reliability & KB architecture)

PicoClaw (Sipeed, Go, <10MB RAM) -- parallel branch from nanobot for edge deployment
```

### Side-by-Side Comparison

| Dimension | OpenClaw | Picobot (via Nanobot) |
|-----------|----------|----------------------|
| **Language** | TypeScript (Node.js 22+) | Python |
| **Codebase** | 430k+ lines, >1GB RAM | ~4k lines (nanobot), ~100MB RAM |
| **Interface** | Messaging-first (12+ channels: WhatsApp, Telegram, Slack, Discord, Signal, iMessage, Teams, etc.) | CLI-first (interactive REPL, single-message mode) |
| **Agent Loop** | Gateway WebSocket control plane + embedded runner | ReAct loop via `process_direct()` |
| **LLM Providers** | Anthropic, OpenAI, Bedrock, Together, Venice, Gemini + auth profile rotation with failover | LiteLLM abstraction (any provider) |
| **Tool System** | bash, file read/write/edit, browser (CDP), canvas (A2UI), camera/screen/location nodes, cron, sessions, memory, Discord/Slack actions | filesystem, shell, web fetch, cron, spawn, kb |
| **Memory/KB** | Hybrid embeddings (OpenAI/Voyage/Gemini) + keyword search, batch processing, query cache | Markdown files with YAML frontmatter, two-phase search (tags/title then full-text), duplicate detection |
| **Sub-agents** | Registry-based with depth tracking, policy isolation, model selection per subagent | Registry-based (`registry.json`), isolated context, console notification on completion |
| **Scheduling** | Cron + webhooks + Gmail Pub/Sub triggers | Cron service with `at`/`every`/`cron` schedules |
| **Security** | Tool policies (owner/groups/sandbox), Docker isolation for non-main sessions, approval workflows | Direct host access, no sandbox |
| **Daemon** | launchd (macOS), systemd (Linux), schtasks (Windows) with gateway lock, service audit, restart sentinel | None (CLI process only) |
| **Workspace** | IDENTITY.md, AGENTS.md, SOUL.md, USER.md, TODO.md, HEARTBEAT.md, TOOLS.md | Same template set (forked from nanobot) |
| **Skills** | 54 bundled skills, YAML frontmatter, install gating, ClawHub remote registry | Skills with frontmatter, `always` flag, no remote registry |
| **Config** | TypeBox JSON schema with UI hints, plugin/channel extension | Pydantic models (`config/schema.py`) |
| **Plugins** | Hooks-based extension API (channels, memory, tools) | None |

### Key Gaps Picobot Should Address

1. **No daemon mode** -- OpenClaw's daemon with crash recovery is essential for an always-on agent
2. **No embeddings search** -- OpenClaw's hybrid embeddings give far better recall than keyword-only
3. **No browser tool** -- OpenClaw has CDP browser control; picobot has only web fetch
4. **No channel integrations** -- picobot is CLI-only, no Telegram/WhatsApp/Slack
5. **No sandbox** -- picobot runs with full host access, no isolation for risky operations

### What Picobot Does Better

1. **Simplicity** -- 100x less code means auditable, understandable, modifiable
2. **Python ecosystem** -- richer ML/data science library access
3. **Research-oriented** -- designed for experimentation, not production multi-tenant
4. **Local-first KB** -- human-readable markdown, git-trackable, Obsidian-compatible

---

## 2. Daemon: Autostart & Crash Recovery

### Do We Need It?

**Yes, but keep it simple.** A daemon enables:
- Cron jobs running without an open terminal
- Sub-agent execution in background
- Heartbeat monitoring
- Always-on availability for scheduled tasks

OpenClaw's daemon is sophisticated (gateway lock, service audit, restart sentinel, cross-platform). Picobot should take a minimalist approach.

### Recommended Architecture

**Do NOT implement daemonization in Python.** Let the OS handle it.

```
picobot daemon          # runs cron + heartbeat + sub-agents in foreground
picobot daemon install  # generates launchd plist (macOS) or systemd unit (Linux)
picobot daemon uninstall
picobot daemon status   # checks PID file + process liveness
picobot daemon logs     # tails daemon log
```

### Platform-Specific Details

**macOS (launchd):**
- Plist at `~/Library/LaunchAgents/com.picobot.agent.plist`
- `RunAtLoad` + `KeepAlive` for autostart and crash recovery
- `ThrottleInterval: 5` to cap restart delay
- `ProcessType: Background` for resource-friendly scheduling
- `StandardOutPath`/`StandardErrorPath` -> `~/.picobot/data/logs/`
- Appears in System Settings > Login Items automatically

**Linux (systemd):**
- Unit at `~/.config/systemd/user/picobot.service`
- `Type=simple`, `Restart=on-failure`, `RestartSec=5`
- `WatchdogSec=30` with `sdnotify` for hang detection
- `MemoryMax=512M` for resource limits
- `loginctl enable-linger` for persistence without login

### Process Management

- PID file: `~/.picobot/data/daemon.pid` with `fcntl.flock` for single-instance
- Signal handling: SIGTERM/SIGINT -> graceful shutdown, SIGHUP -> config reload
- Logging: Loguru with `rotation="10 MB"`, `retention="30 days"`
- Graceful shutdown: save cron state, flush JSONL logs, mark sub-agents interrupted, commit workspace git

### Phasing

| Phase | Work | Effort |
|-------|------|--------|
| 1 | `picobot daemon` foreground command with signal handling + PID file | Small |
| 2 | `picobot daemon install/uninstall` with launchd plist generation | Small |
| 3 | systemd unit generation for Linux | Small |
| 4 | Health monitoring (systemd WatchdogSec, custom heartbeat for launchd) | Medium |

### What NOT to Do

- Don't use `python-daemon` or double-fork
- Don't require PM2, supervisord, or Docker
- Don't build a web server for daemon management
- Don't try cross-platform daemonization in Python code

---

## 3. Control Panel Options

### Options Evaluated

| Approach | Effort | Best For | Verdict |
|----------|--------|----------|---------|
| **Textual TUI** | Low | Quick terminal dashboard | **Start here** |
| **FastAPI + HTMX** | Medium | Rich web dashboard | **Phase 2** |
| **SwiftUI menubar** | Medium | Ambient macOS awareness | **Phase 3 (optional)** |
| **Tauri** | High | Distributable desktop app | Skip |
| **Streamlit** | Low | Data dashboards | Poor fit (no push updates) |
| **Gradio** | Low | ML demos | Wrong paradigm |

### Recommended: Build Incrementally

**Phase 1 -- Textual TUI (`picobot dashboard`)**
- Live-updating terminal UI reading existing data files
- Agent status header, message log, sub-agent table, cron jobs table, KB tree
- Zero new dependencies beyond Textual (pure Python)
- SSH-friendly, can serve in browser via `textual-web`
- Covers all Tier 1 observability needs

**Phase 2 -- FastAPI + HTMX web dashboard (`picobot serve`)**
- Same FastAPI server can power both the web UI and the daemon's health endpoint
- HTMX (10KB) eliminates JS build toolchain -- pure Python backend
- SSE for real-time agent status streaming
- Richer visualizations (timelines, charts, cost tracking)
- Accessible from any device on local network

**Phase 3 -- SwiftUI menubar app (optional)**
- `MenuBarExtra` with compact status popover
- Native macOS notifications for sub-agent completion, errors
- "Open Dashboard" -> opens browser to localhost
- Communicates with FastAPI server over HTTP

### Observability Tiers

| Tier | Signals | Status |
|------|---------|--------|
| 1 (Essential) | Agent state, messages, sub-agents, cron jobs, errors | Mostly available from existing data files |
| 2 (Debugging) | Per-turn tool calls with duration, token usage, cost, LLM latency | Needs token/cost tracking in LiteLLM provider |
| 3 (Deep) | Full prompt/completion text, span trees, Gantt timelines | OpenTelemetry with local SQLite exporter (future) |

### Not Recommended

- **Tauri**: Rust toolchain + PyInstaller + process management = too much complexity for personal use
- **Electron**: Heavy, no advantage over localhost web
- **Streamlit**: Can't push updates to client (rerun-on-interaction model)

---

## 4. Ecosystem & Use Cases

### The Landscape (Feb 2026)

OpenClaw is the phenomenon (214k GitHub stars, now transitioning to OpenAI-sponsored foundation). The community has spawned: Nanobot, PicoClaw, IronClaw, ZeroClaw (Rust), GeneClaw, MoChat, SecureClaw, and more.

**Market context:**
- Gartner: 40% of enterprise apps will feature AI agents by 2026 (up from <5% in 2025)
- Agent market: $12-15B (2025) projected to $80-100B by 2030
- MCP becoming the standard for agent-to-tool connections ("USB-C for AI")
- Agent Skills (markdown-based) adopted by Claude Code, GitHub Copilot, Cursor, OpenCode, Codex, Kiro

### Top Use Cases for Personal AI Agents

| Use Case | Adoption | Picobot Fit |
|----------|----------|-------------|
| Research & summarization | 58% of users | Good (needs browser tool) |
| Personal workflow automation | 53.5% | Good (cron + shell + future browser) |
| Email/calendar management | High | Needs channel integration |
| Agentic coding | Growing fast | Already strong (file + shell tools) |
| Web scraping & data extraction | High | Needs browser tool |
| Recurring task automation | High | Strong (cron already built) |
| Multi-agent orchestration | Emerging | Foundation exists (sub-agents) |
| Edge/IoT deployment | Niche | Not a fit (Python, not Go) |

### Security Warning

OpenClaw has significant security issues: 30,000+ internet-exposed instances without auth, CVE-2026-25253 (RCE, CVSS 8.8), 800+ malicious skills (~20% of community registry). Picobot should learn from this:
- Never expose the agent to the network without auth
- Validate skills before loading
- Consider sandbox isolation for shell commands

### Competitive Positioning

Picobot's niche: **research-grade agent kernel** -- small enough to understand, modify, and experiment with. Not trying to be OpenClaw (production multi-channel) or PicoClaw (edge hardware). The value is in the agent loop + KB architecture as a platform for experimentation.

---

## 5. Skills, Sub-agent Specs & Agent Souls Library

### Skills Architecture Comparison

| Feature | OpenClaw | Picobot |
|---------|----------|---------|
| Count | 54 bundled | ~5 |
| Format | YAML frontmatter + SKILL.md | YAML frontmatter + markdown |
| Install gating | OS detection, binary requirements, install methods (uv/brew/go/npm) | None |
| Remote registry | ClawHub (clawhub.ai) | None |
| Progressive loading | References/ subdirs | `always` flag in metadata JSON |

### Skills Picobot Should Build (Priority Order)

1. **Browser automation** (Playwright wrapper) -- foundation for testing, RPA, a11y
2. **Accessibility auditing** (axe-core + behavioral testing) -- genuine market gap
3. **Test automation** (natural language specs + visual regression) -- strong second
4. **Personal RPA** (recurring browser workflows via cron) -- good fit
5. **Research/summarization** (web scraping + KB storage) -- common use case

### Sub-agent Patterns

OpenClaw's sub-agent system is similar to picobot's but adds:
- **Depth tracking** to prevent infinite recursion (picobot should add)
- **Model selection per subagent** (picobot uses parent's model)
- **Sandbox context** with explicit policy (picobot isolates tools but no policy framework)
- **Run timeout** per subagent (picobot has 5min wait in message mode)

### Agent Soul Templates

The "soul" concept (SOUL.md) defines personality and behavioral patterns. A library of souls would enable different agent personas:

| Soul | Purpose | Key Traits |
|------|---------|------------|
| **Researcher** | Deep web research, paper analysis | Thorough, source-citing, skeptical |
| **Developer** | Code generation, debugging, refactoring | Precise, test-oriented, minimal |
| **Operator** | System monitoring, automation, ops | Alert-driven, cautious, procedural |
| **Analyst** | Data analysis, report generation | Quantitative, visual, structured |
| **Assistant** | General productivity, email, calendar | Conversational, proactive, organized |

These would be stored as templates in `~/.picobot/workspace/` or as selectable profiles in config.

### MCP vs Skills

The industry is converging on a clear split:
- **MCP**: Extends functionality via APIs/databases/tools (loaded up front, requires server)
- **Skills**: Share knowledge via markdown (loaded progressively, no server)

Picobot should support both. MCP for tool integration (nanobot added MCP on Feb 14, 2026). Skills for domain knowledge and behavioral instructions.

---

## 6. Shared Knowledge Base

### Should KB Be Built-in or Shared?

**Both.** Keep the built-in KB as the default, add optional sharing via git sync.

### Sharing Patterns

| Pattern | Description | Picobot Fit |
|---------|-------------|-------------|
| **Single-instance** (current) | Each agent owns its KB | Default, simple |
| **Shared** (blackboard) | All agents read/write same KB | Good for multi-agent on same project |
| **Federated** | Agents selectively share topics | Best for personal + work separation |
| **Hybrid** | Private core + shared domains | Recommended target |

Research shows blackboard architectures outperform master-slave patterns by 13-57% for multi-agent collaboration.

### Recommended Architecture: Git is the Protocol

Picobot already git-tracks its workspace. The natural path:

**Phase 1 -- Git sync (low effort, high value):**
1. Add `remote` field to config for KB git remote
2. Add `picobot kb sync` command (pull, auto-merge, push)
3. Add `sharing.yaml` at KB root marking topics as `private`/`shared`
4. Private topics get `.gitignore`d from the shared remote
5. File-per-entry pattern avoids most merge conflicts
6. LWW on `updated` timestamp for rare same-file conflicts

**Phase 2 -- Topic-level access control:**
- Per-topic config in `sharing.yaml`: `{topic: "projects", access: "shared", encrypt: false}`
- Encrypted topics using `age` (modern GPG alternative)
- Agent instance ID in git commit messages for audit trail

**Phase 3 -- Enhanced search (optional):**
- ChromaDB as optional third search phase (semantic similarity)
- Embed on store, re-embed on pull for synced entries
- Keep markdown as source of truth; ChromaDB as index only

**Phase 4 -- Federated KB (if multi-team needed):**
- Multiple remotes (personal, team, community)
- BMAD-style priority: local > project > organization > community
- Read-only subscriptions to external KBs

### What NOT to Do

- Don't replace markdown with a database -- human-readable, git-trackable, Obsidian-compatible format is a strength
- Don't add a server process (Redis, vector DB server) -- conflicts with "init and go" philosophy
- Don't use CRDTs yet -- append-mostly file-per-entry avoids conflicts without the complexity
- Don't build Mem0 integration yet -- adds dependency and API calls unnecessarily

### Obsidian Compatibility

Picobot's KB format (markdown + YAML frontmatter + topic directories) is already Obsidian-compatible. Users can point Obsidian at `~/.picobot/workspace/knowledge/` for a visual knowledge browser. This is a free feature worth documenting.

---

## 7. Computer Use, RPA, Testing & Accessibility

### Computer Use: Current State

| Agent | OSWorld Score | WebArena Score | Notes |
|-------|-------------|---------------|-------|
| The AGI Company | 76.3% | -- | Exceeds 72% human baseline (aggressive scaling) |
| OpenAI Operator/CUA | 38.1% | 58.1% | Now integrated into ChatGPT |
| Best open-source | 24.6% | -- | Significant gap to commercial |
| Human baseline | 72.4% | -- | Reference point |

**Reality check:** 75% of agentic AI tasks fail in complex scenarios. Best systems hit 50-60% on real desktop tasks. Browser-only tasks are more reliable than full desktop. Desktop computer use is not ready for reliable personal automation.

**Recommendation:** Focus on browser-based automation (Playwright) where reliability is higher. Wait for desktop computer use ecosystem to mature.

### RPA: AI Disrupting Traditional Approaches

Traditional RPA (UiPath, Automation Anywhere) is pivoting to "agentic automation." AI-native approaches use vision + LLMs instead of brittle selectors.

**Personal RPA opportunity is underserved** -- most vendors target enterprise. A personal AI agent for:
- Recurring web form filling (expense reports, job applications)
- Data extraction from websites
- Report generation from multiple sources
- Cross-platform scheduling

### Test Automation: The Third Wave

AI reduces test authoring time by up to 70% (McKinsey 2025). Key developments:
- **Cypress cy.prompt()**: Tests written as natural language statements
- **Self-healing tests**: Agent recognizes "Submit" button regardless of CSS class changes
- **Playwright MCP**: AI agents generate, run, and maintain Playwright tests
- **Agent loop maps to testing**: observe (screenshot) -> think (compare to expected) -> act (interact) -> verify (assert)

### Accessibility Testing: Biggest Market Gap

**The gap is enormous:**
- axe-core catches only 57% of WCAG issues automatically
- Only 13% of WCAG 2.2 AA criteria can be reliably automated
- Manual audits cost $5,000-$25,000+ and take weeks
- Mobile apps: <30% automated coverage
- No existing tool combines AI agent loop + axe-core in an open-source package

**What a picobot a11y skill looks like:**
```
picobot agent loop
    |
    +-- browser tool (Playwright)
    |       |
    |       +-- axe-core scan (static rule violations)
    |       +-- keyboard navigation test (Tab through all elements)
    |       +-- focus visibility check
    |       +-- ARIA role validation
    |       +-- interactive pattern testing (dropdowns, modals)
    |       +-- LLM vision for contrast/layout checks
    |
    +-- WCAG compliance report with severity + remediation
    +-- knowledge base for tracking over time
    +-- baseline comparison for regression detection
```

### Priority Ranking for Picobot

| Area | Potential | Feasibility | Market Gap | Priority |
|------|-----------|-------------|------------|----------|
| **Accessibility testing** | Very High | High | Large | **1st** |
| **Test automation** | High | High | Medium | **2nd** |
| **Personal RPA** | High | Medium | Medium | **3rd** |
| **Desktop computer use** | Medium | Low | Small | **Wait** |

### Unique Value Proposition

**An open-source personal AI agent combining a11y auditing, test automation, and browser RPA with persistent memory and scheduling.** Nothing like this exists today. The browser tool is the keystone -- once picobot controls a browser, all three application areas become skills layered on top.

---

## 8. Summary of Recommendations

### Priority Matrix

| Item | Effort | Impact | Recommendation |
|------|--------|--------|----------------|
| `picobot daemon` (foreground + install) | Small | High | **Build now** (Phase 1-2) |
| Browser tool (Playwright wrapper) | Medium | Very High | **Build now** -- keystone for testing/RPA/a11y |
| Textual TUI dashboard | Small | Medium | **Build now** |
| KB git sync | Small | High | **Build soon** |
| a11y skill (axe-core + behavioral) | Medium | Very High | **Build after browser tool** |
| Test automation skill | Medium | High | **Build after browser tool** |
| FastAPI + HTMX web dashboard | Medium | Medium | **Phase 2** |
| Sub-agent depth tracking | Small | Medium | **Quick win** |
| Token/cost tracking in LiteLLM | Small | Medium | **Quick win** |
| Personal RPA skill | Medium | Medium | **Phase 3** |
| SwiftUI menubar app | Medium | Low | **Optional/Phase 3** |
| MCP support | Medium | High | **Important** (nanobot already added it) |
| Federated KB | Medium | Low | **Later** |
| Tauri desktop app | High | Low | **Skip** |
| Desktop computer use | High | Low | **Wait for ecosystem** |

### Build Order

```
Phase 1: Foundation
  - picobot daemon (foreground + launchd install)
  - Browser tool (Playwright wrapper)
  - Textual TUI dashboard
  - Token/cost tracking
  - Sub-agent depth tracking

Phase 2: Application Skills
  - a11y skill (axe-core + agent behavioral testing)
  - Test automation skill (NL specs + visual regression)
  - KB git sync with sharing.yaml
  - FastAPI + HTMX web dashboard

Phase 3: Extensions
  - Personal RPA skill (cron-scheduled browser workflows)
  - MCP support
  - SwiftUI menubar app (optional)
  - ChromaDB semantic search (optional)

Phase 4: Scale (if needed)
  - Federated KB with multiple remotes
  - Channel integrations (Telegram/Slack)
  - OpenTelemetry instrumentation
```

### Key Architectural Decisions

1. **Browser tool is the keystone** -- invest here first, everything else builds on it
2. **Git is the shared KB protocol** -- no database, no server, just markdown + git
3. **OS handles daemon lifecycle** -- don't implement daemonization in Python
4. **Build incrementally** -- TUI -> web -> native, each layer additive
5. **Stay small** -- picobot's 100x code reduction over OpenClaw is a feature, not a limitation
6. **a11y testing is the killer app** -- genuine market gap, technically feasible now

---

## Sources

### OpenClaw & Ecosystem
- [OpenClaw GitHub](https://github.com/openclaw/openclaw) | [OpenClaw.ai](https://openclaw.ai/)
- [CNBC: From Clawdbot to OpenClaw](https://www.cnbc.com/2026/02/02/openclaw-open-source-ai-agent-rise-controversy-clawdbot-moltbot-moltbook.html)
- [Fortune: Who is Peter Steinberger?](https://fortune.com/2026/02/19/openclaw-who-is-peter-steinberger-openai-sam-altman-anthropic-moltbook/)
- [TechCrunch: Steinberger Joins OpenAI](https://techcrunch.com/2026/02/15/openclaw-creator-peter-steinberger-joins-openai/)
- [CrowdStrike: OpenClaw Security Advisory](https://www.crowdstrike.com/en-us/blog/what-security-teams-need-to-know-about-openclaw-ai-super-agent/)
- [HKUDS Nanobot GitHub](https://github.com/HKUDS/nanobot) | [Nanobot.club](https://nanobot.club/)
- [PicoClaw GitHub](https://github.com/sipeed/picoclaw)
- [Growth Foundry: OpenClaw Viral Case Study](https://growth.maestro.onl/en/articles/openclaw-viral-growth-case-study)

### Daemon & Process Management
- [launchd Tutorial](https://www.launchd.info/) | [launchd.plist man page](https://keith.github.io/xcode-man-pages/launchd.plist.5.html)
- [python-systemd-tutorial](https://github.com/torfsen/python-systemd-tutorial)
- [sdnotify Python library](https://github.com/bb4242/sdnotify)
- [Asyncio Graceful Shutdowns](https://roguelynn.com/words/asyncio-graceful-shutdowns/)

### Control Panel
- [FastAPI + HTMX Dashboard Example](https://github.com/volfpeter/fastapi-htmx-tailwind-example)
- [Textual Framework](https://textual.textualize.io/) | [Textual-web](https://github.com/Textualize/textual-web)
- [Tauri 2.0](https://v2.tauri.app/) | [PyTauri](https://github.com/pytauri/pytauri)
- [AgentPulse](https://github.com/nandusmasta/agentpulse) | [OpenTelemetry AI Observability](https://opentelemetry.io/blog/2025/ai-agent-observability/)

### Computer Use & Testing
- [Anthropic Computer Use](https://www.anthropic.com/news/3-5-models-and-computer-use)
- [OpenAI Operator/CUA](https://openai.com/index/computer-using-agent/)
- [Browser Use](https://github.com/browser-use/browser-use) | [Stagehand](https://github.com/browserbase/stagehand) | [Skyvern](https://github.com/Skyvern-AI/skyvern)
- [AI Agent Reality Gap](https://superface.ai/blog/agent-reality-gap)
- [Cypress cy.prompt()](https://www.cypress.io/blog/cy-prompt-experimental-launch)
- [Playwright MCP](https://www.testleaf.com/blog/playwright-mcp-ai-test-automation-2026/)
- [axe-core](https://github.com/dequelabs/axe-core) | [Test-Lab.ai](https://www.test-lab.ai/blog/accessibility-testing-agent)
- [AI Hybrid WCAG Audits](https://accessible.org/ai-hybrid-wcag-audits/)

### Knowledge Base Architecture
- [Blackboard Architecture for LLM Multi-Agent Systems](https://arxiv.org/html/2507.01701v1)
- [BMAD Federated Knowledge](https://github.com/vishalmysore/bmad-federated-knowledge)
- [CrewAI Memory](https://docs.crewai.com/en/concepts/memory) | [Letta v1](https://www.letta.com/blog/letta-v1-agent) | [Mem0](https://github.com/mem0ai/mem0)
- [Automerge](https://automerge.org/) | [Yjs](https://docs.yjs.dev) | [CRDTs.tech](https://crdt.tech/)
- [Obsidian MCP Server](https://github.com/cyanheads/obsidian-mcp-server)

### Market & Trends
- [Gartner: 40% Enterprise Apps by 2026](https://www.gartner.com/en/newsroom/press-releases/2025-08-26-gartner-predicts-40-percent-of-enterprise-apps-will-feature-task-specific-ai-agents-by-2026-up-from-less-than-5-percent-in-2025)
- [MCP, Skills, and Agents](https://cra.mr/mcp-skills-and-agents/)
- [Agent Skills from Claude to Open Standard](https://laurentkempe.com/2026/01/27/Agent-Skills-From-Claude-to-Open-Standard/)
- [OSWorld Benchmarks](https://o-mega.ai/articles/the-2025-2026-guide-to-ai-computer-use-benchmarks-and-top-ai-agents)
