# Research: Dedicated KB Tool vs Filesystem + Conventions

**Date**: 2026-03-06
**Context**: picobot item 5 — should we add KB delete, or simplify by making KB a directory convention with file tools?

## How Other Agents Handle Persistent Memory

| Agent | Approach | Dedicated Tool? |
|---|---|---|
| Claude Code | CLAUDE.md + auto-memory files in `~/.claude/projects/` | No — uses file tools |
| Cline | `memory-bank/` directory with 6 conventional markdown files | No — filesystem + prompt |
| Roo Code | `memory-bank/` + `.roo/rules-{slug}/` directories | No — filesystem + prompt |
| Continue.dev | MCP-based `memory-mcp` server (knowledge graph) | Yes — only agent with tool-based API |
| OpenHands | Skills system (markdown files) | No — filesystem |
| Windsurf | Auto-generated memories (workspace + global) + graph-based reasoning | Hybrid — auto-capture + files |
| Cursor | AST chunking + cloud embeddings + Turbopuffer vector DB | Indexing only — no memory tool |
| Aider | No persistent memory | N/A |

**Finding**: The overwhelming trend is filesystem-based. Claude Code scales to millions of users with markdown files + prompt guidance, no dedicated memory tool.

## Tradeoffs: KB Tool vs Filesystem + Conventions

| Aspect | Dedicated KB Tool (picobot today) | Filesystem + Conventions |
|---|---|---|
| Structure enforcement | API enforces topics, frontmatter, dedup | Relies on prompt guidance |
| Discoverability | `kb search` with hybrid retrieval (RRF, embeddings, FTS) | Needs separate search tool |
| Complexity | High — `knowledge.py` 367+ lines + embeddings + FTS + sync | Low — file tools already exist |
| Delete/update/rename | Must add to API (current gap) | Already have write, edit, rm |
| Agent cognitive load | Must learn kb API (action, topic, title, tags, content) | Uses familiar file tools |
| Duplicate detection | Built-in (60% title / 70% content overlap) | Needs background process or prompt |
| Git sync | Built into KB API | Workspace-level git (already exists) |

## Recommended Hybrid Approach

1. **Demote `kb` to a `search` tool** — keep hybrid RRF/FTS/embedding retrieval, but search the whole workspace (not just `knowledge/`)
2. **Use file tools for CRUD** — delete, rename, move come free. Prompt guidance: "store knowledge in `knowledge/{topic}/` with YAML frontmatter"
3. **Background indexing** on file write or session boundaries keeps search indexes current
4. **Keep directory conventions** (`knowledge/self/`, `projects/`, etc.) and per-topic README templates — enforce via prompt, not API
5. **Git sync** stays workspace-level via `WorkspaceGit` with `sharing.yaml` for privacy

## Key Data Points

- Letta benchmarks: plain filesystem scored 74% on LoCoMo long-conversation memory benchmark, beating several embedding/retrieval pipelines
- "Files Are All You Need" paper (arXiv 2601.11672): collapsing diverse interfaces into filesystem abstraction gives agents composability and auditability
- Oracle/Alake analysis: semantic retrieval beats keyword search at scale, and concurrent writes can corrupt — so a search layer adds value even if CRUD moves to files
- The valuable parts of picobot's KB are the **search infrastructure** and **directory conventions**, not the store/read API wrapper

## Sources

| # | URL | Title | Contribution |
|---|-----|-------|-------------|
| 1 | https://code.claude.com/docs/en/memory | Claude Code Memory System | Filesystem-only approach at scale |
| 2 | https://docs.cline.bot/features/memory-bank | Cline Memory Bank | Directory convention + prompt enforcement |
| 3 | https://docs.roocode.com/features/custom-modes | Roo Code Custom Modes | Mode-specific rule directories |
| 4 | https://docs.continue.dev/customize/deep-dives/mcp | Continue.dev MCP | Only tool-based memory API example |
| 5 | https://read.engineerscodex.com/p/how-cursor-indexes-codebases-fast | How Cursor Indexes Codebases | AST chunking + Merkle tree sync + embeddings |
| 6 | https://arxiv.org/html/2601.11672 | Files Are All You Need | Filesystem as universal agent interface |
| 7 | https://www.arsturn.com/blog/understanding-windsurf-memories-system-persistent-context | Windsurf Memories | Hybrid auto-capture + file persistence |
| 8 | https://institute.sfeir.com/en/claude-code/claude-code-memory-system-claude-md/deep-dive/ | CLAUDE.md Deep Dive | 6-layer memory hierarchy via files |
