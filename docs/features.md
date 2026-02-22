# Design Rationale

Why picobot has what it has, and why it doesn't have what it doesn't.

## Principles

**Stay small.** Picobot's 100x code reduction over OpenClaw is a feature. A 6k-line codebase is auditable, understandable, and modifiable by one person. Every addition must justify the complexity it brings.

**Local-first.** Config is JSON. Knowledge is markdown. Sessions are JSONL. Everything is human-readable, git-trackable, and works offline.

**OS handles lifecycle.** Daemon delegates to launchd/systemd. Browser uses Playwright. LLM access uses LiteLLM. Don't reimplement what already works.

**Browser is the keystone.** Once the agent controls a browser, accessibility testing, test automation, and RPA all become skills layered on the same tool.

## Key Decisions

**Markdown KB instead of a database.** Human-readable, git-trackable, Obsidian-compatible. Two-phase search (frontmatter then full-text) gives fast recall without embeddings. Duplicate detection (60% title / 70% content overlap) prevents the agent from storing the same insight repeatedly — the main problem with nanobot's flat MEMORY.md.

**Git for KB sync, not CRDTs.** File-per-entry format means conflicts are rare. LWW on timestamps handles the rare same-file conflict simply and predictably. No server process, no vector DB, no Redis.

**Token budget with chars/4, not a tokenizer.** Fast approximation that avoids a tokenizer dependency. Compression at 80% keeps early context (first 2 exchanges) for coherence and recent context for relevance. Tool results capped at 8k chars.

**Foreground daemon, not Python daemonization.** `picobot daemon run` is a plain foreground process. launchd/systemd handle backgrounding, restart, and lifecycle. No `python-daemon`, no double-fork, no PM2.

**HTMX, not React.** The web dashboard is Python + Jinja2 + 268 lines of CSS. No JS build toolchain, no node_modules. HTMX (10KB) handles partial updates via server-rendered HTML.

**Sub-agent depth tracking, not infinite recursion.** Max depth (default 2) prevents runaway spawning. TODO.md anchoring ensures delegated tasks survive context compression. Results delivered via passive injection — prepended to the next user message.

**Browser-only automation, not desktop computer use.** Best desktop automation systems hit ~50-60% success on real tasks. Browser-only is significantly more reliable. The browser tool enables a11y testing, test automation, and RPA without the fragility of full desktop control.

**axe-core for a11y, not manual rules.** axe-core catches ~57% of WCAG issues automatically. The agent loop adds behavioral testing (keyboard nav, focus management, ARIA patterns) to cover what automation misses. No existing open-source tool combines both.

**Self-healing test selectors.** The agent finds elements by purpose (accessible name, role, text content) instead of CSS class. Tests survive markup changes because the fallback chain tries 10 selector strategies before failing.

## What We Chose Not to Build

| Decision | Rationale |
|----------|-----------|
| Plugin system | At 6k lines, the codebase *is* the API. Edit directly. |
| Channel integrations | CLI-first is fine for research. JSON channel enables adapters later. |
| Embeddings/vector search | Two-phase search is sufficient. ChromaDB is a Phase 8 optional. |
| Sandbox isolation | Research tool, not production multi-tenant. PathGuard provides basic access control. |
| Desktop computer use | 75% failure rate in complex scenarios. Wait for ecosystem maturity. |
| CRDTs for sync | Append-mostly file-per-entry avoids conflicts without the complexity. |
| Server for KB | No Redis, no vector DB. Conflicts with "init and go" philosophy. |

## Lineage

```
OpenClaw (430k lines TypeScript, 214k+ GitHub stars)
  --> Nanobot (HKUDS, ~4k lines Python, 22k+ stars)
    --> Picobot (research fork, ~6k lines)
```

Picobot's niche: research-grade agent kernel. Small enough to understand, modify, and experiment with. Not trying to be OpenClaw (production multi-channel) or PicoClaw (edge hardware).
