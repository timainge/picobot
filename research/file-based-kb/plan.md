# Plan: Simplify KB to Filesystem + Search

**Date**: 2026-03-06
**Status**: Draft
**Research**: [report.md](report.md)

## Summary

Replace the dedicated `kb` tool (store/read/search/topics) with filesystem conventions + a workspace-level search tool. The agent uses normal file tools for CRUD; search infrastructure (FTS5, embeddings, RRF fusion) is preserved but broadened to index the whole workspace.

## What Changes

### 1. New `search` tool (replaces `kb search`)

Reuse the existing hybrid search infrastructure from `knowledge.py`:
- FTS5 BM25 over all markdown files in workspace (or configurable paths)
- Embedding cosine similarity via `EmbeddingIndex`
- Frontmatter tag/title matching
- RRF fusion with type boosts and recency decay

Tool signature: `search(query="...", scope="knowledge|workspace|path/to/dir")`

Default scope: `knowledge/` (backwards compatible). Optional: index broader workspace paths.

### 2. Remove `kb` tool actions: store, read, topics

- **store** → agent uses `write_file` with prompt guidance on directory structure and YAML frontmatter format
- **read** → agent uses `read_file` (already can read any workspace file)
- **topics** → agent uses `list_dir` on `knowledge/`
- **delete** → agent uses `exec rm` or a future `delete_file` tool (the gap that prompted this)

### 3. Prompt guidance in AGENTS.md

Add a `## Knowledge` section:

```markdown
## Knowledge

Persistent knowledge lives in `knowledge/` organized by topic:
- `knowledge/self/` — stable self-knowledge, capabilities, learned behaviors
- `knowledge/user/` — user preferences, context, working style
- `knowledge/projects/` — project architectures, decisions, conventions
- `knowledge/domains/` — technical references, patterns, best practices
- `knowledge/journal/` — raw observations, unprocessed notes (capture first, promote later)

When storing knowledge:
1. Search first: `search(query="...")` to avoid duplicates
2. Use YAML frontmatter: title, topic, tags, created, updated
3. Filename: lowercase-hyphenated title + .md
4. Write via `write_file` to the appropriate topic directory

Per-topic README.md files contain write templates — read them if unsure about format.
```

### 4. Background indexing

- Re-index on session start (already happens via `_ensure_indexes`)
- Invalidate indexes when file tools write to indexed paths (hook in loop.py post-tool)
- Or: lazy rebuild on next search (current behavior, simplest)

### 5. Preserve what works

- `knowledge/README.md` injected into system prompt (via `get_context_summary`) — keep this
- Per-topic README.md with write templates — keep as prompt-level guidance
- `sharing.yaml` + git sync — keep, move to workspace-level git (already exists via WorkspaceGit)
- Duplicate detection — move to search: "search before write" in prompt guidance, optionally warn in search results if high similarity to existing entries
- Embedding index + HyPE — keep, just broaden scope

## What Stays the Same

- `knowledge/` directory structure and conventions
- YAML frontmatter format on entries
- `get_context_summary()` loading root README into system prompt
- `EmbeddingIndex` and FTS5 infrastructure
- `WorkspaceGit` for sync

## Full Dependency Audit

Every file that imports, references, or mentions `kb`/`KnowledgeBase` and what needs to change:

### Core agent (must change)

| File | Dependency | What changes |
|------|-----------|--------------|
| `agent/tools/knowledge.py` | `KBTool` class — the tool itself | Phase 2: deprecate. Phase 3: delete entirely |
| `agent/knowledge.py` | `KnowledgeBase` class — store/read/search/topics/sync | Rename to `WorkspaceIndex`. Keep search/indexing. Remove store/read (file tools handle). Keep sync, get_context_summary |
| `agent/loop.py:151` | `self._kb = KnowledgeBase(workspace=workspace)` | Rename to `WorkspaceIndex`. Still needed for search + context summary + tool_group_registry |
| `agent/loop.py:29` | `from picobot.agent.tools.knowledge import KBTool` | Phase 2: register search tool instead. Phase 3: remove import |
| `agent/loop.py:510` | `sync_mcp_descriptors(connected, self._kb.base)` | Keep — MCP bridge writes tool descriptors to `knowledge/tools/`. The path `self._index.base` still works |
| `agent/context.py:50` | `self.knowledge.get_context_summary()` | Keep — still loads `knowledge/README.md` into system prompt. Rename ref to `self.index` |
| `agent/tool_groups.py:14-15` | `ToolGroupRegistry(kb)` uses `kb.base / "tools"` | Keep — just receives a path. Change param name from `kb` to `index` |
| `agent/mcp_bridge.py:91` | `kb_base: Path` param in sync functions | Rename param to `tools_dir` or just pass `Path` directly. No logic change |
| `agent/subagent.py:200,233-237` | `_OPTIONAL_TOOLS` includes `"kb"`, constructs `KnowledgeBase` + `ToolGroupRegistry` | Replace `"kb"` with `"search"` in optional tools. Construct `WorkspaceIndex` instead |

### CLI (must change)

| File | Dependency | What changes |
|------|-----------|--------------|
| `cli/commands.py:54-55` | `kb_app` typer sub-command (`picobot kb sync`, `picobot kb reindex`) | Keep `picobot kb sync` and `picobot kb reindex` as CLI commands — they're infra ops, not agent tools |
| `cli/commands.py:452` | AGENTS.md default text mentions `kb search` | Update to mention `search` tool and file-based conventions |
| `cli/commands.py:480` | General guidelines: "Use the `kb` tool to persist important findings" | Update to "Store important findings in `knowledge/` using write_file" |
| `cli/commands.py:525` | IDENTITY.md template: "use the `kb` tool to search, read, store" | Update to "use `search` to find knowledge, file tools to read/write" |
| `cli/commands.py:531` | "When remembering something, use the `kb` tool to store it" | Update to file-based guidance |
| `cli/commands.py:556` | Onboard prompt: "Use the `kb` tool to store a short journal entry" | Update to write_file guidance |
| `cli/commands.py:572-576` | `picobot init`: creates KB structure via `kb.ensure_structure()` | Keep — still need to create `knowledge/` dirs and READMEs. Call on `WorkspaceIndex` |
| `cli/commands.py:812` | Passes `kb=agent_loop._kb` to dashboard | Rename to `index=` |
| `cli/commands.py:891,928,1095,1129` | Various commands construct `KnowledgeBase` | Rename to `WorkspaceIndex` |

### Prompts and templates (must change)

| File | What changes |
|------|--------------|
| `~/.picobot/workspace/AGENTS.md` | Remove "Use the `kb` tool" references. Add `## Knowledge` section with file-based conventions |
| `~/.picobot/workspace/IDENTITY.md` | Update knowledge base reference |
| `~/.picobot/workspace/knowledge/README.md` | Update Quick Reference table: replace `kb(action=...)` examples with `search(query=...)` + file tool examples |

### Skills (must change — 8 skills reference `kb()`)

| Skill | References | What changes |
|-------|-----------|--------------|
| `skills/kb/SKILL.md` | Entire skill is about `kb` tool usage | **Delete** — replaced by prompt conventions in AGENTS.md |
| `skills/self-reflect/SKILL.md:47,70` | `kb(action="store", ...)` and `kb(action="search", ...)` | Replace with `search(query=...)` + `write_file(path="knowledge/journal/...")` |
| `skills/self-evaluate/SKILL.md:40,62,94` | `kb(action="search/store", ...)` | Replace with search + write_file |
| `skills/self-improve/SKILL.md:22-23,55,89` | `kb(action="search/store", ...)` | Replace with search + write_file |
| `skills/self-improvement-cron/SKILL.md:90-92` | `kb(action="search", ...)` | Replace with `search(query=...)` |
| `skills/test-automation/SKILL.md` + `references/report-template.md` | Multiple `kb(action="store/search", ...)` | Replace with search + write_file |
| `skills/a11y/SKILL.md:226,232,247` | `kb(action="search/read/store", ...)` | Replace with search + read_file + write_file |

### Eval tasks (must change)

| File | What changes |
|------|--------------|
| `eval/tasks/level1.yaml:33-41` | `L1-kb-search` task uses KB | Update instruction to use `search` tool |
| `eval/tasks/level2.yaml:41-51` | `L2-kb-crud` task stores + searches | Update to write_file + search |
| `eval/tasks/level3.yaml:19-26` | `L3-fetch-to-kb` stores to KB | Update to write_file |
| `eval/tasks/level3.yaml:75-89` | `L3-kb-augment` searches + updates KB | Update to search + edit_file |
| `eval/tasks/level5.yaml:19` | Uses `kb_entry_exists` grader | Keep grader (checks file exists in knowledge/) — it just reads the filesystem |
| `eval/graders/deterministic.py:101-122` | `KBEntryExistsGrader` | Keep — it searches `knowledge/` directory for files matching a title. Doesn't use the `kb` tool API |
| `eval/schema.py:26` | `kb_entry_exists` grader type | Keep — name is fine, it's a grader type not a tool reference |

### API / Web / Dashboard (must change)

| File | Dependency | What changes |
|------|-----------|--------------|
| `api/routes.py:516-671` | 6 KB endpoints (`/api/v1/kb/*`) | Keep endpoints, update to use `WorkspaceIndex` or read filesystem directly. The API serves the dashboard |
| `api/routes.py:7,53` | Imports `KnowledgeBase` types + `read_kb_tree` | Update imports |
| `api/models.py` | `KBSummary`, `KBEntryInfo`, etc. response models | Keep — they describe the data shape, not the tool |
| `web/app.py:78-82,125-128` | KB partial + API endpoint | Keep — reads filesystem via `read_kb_tree()` |
| `dashboard/data.py:90-98` | `read_kb_tree()` walks `knowledge/` | Keep as-is — reads filesystem directly, no KnowledgeBase dependency |
| `dashboard/widgets.py:213` | `if tool_name == "kb":` in tool call display | Update to `"search"` |
| `dashboard/widgets.py:231-252` | `KBPanel` widget | Keep — reads filesystem via `read_kb_tree()` |

### Config (no change needed)

| File | Note |
|------|------|
| `config/schema.py:69,118` | `KnowledgeConfig` with embeddings settings, `knowledge` field on main config | Keep — still configures embeddings/indexing |

## Migration Path

### Phase 1: Add search tool alongside kb (no breaking changes)
1. Create `agent/tools/search.py` with `SearchTool` wrapping `KnowledgeBase.search()`
2. Register `search` in `loop.py._register_default_tools()` alongside `kb`
3. Add `"search"` to `subagent.py._OPTIONAL_TOOLS`
4. Update AGENTS.md with `## Knowledge` section using file-based conventions
5. **Test**: existing kb tool still works, search tool also works

### Phase 2: Update prompts and skills (soft migration)
1. Update `cli/commands.py` default prompts: AGENTS.md, IDENTITY.md, onboard text — replace `kb` references with search + file tools
2. Update all 8 skills to use `search()` + `write_file()` instead of `kb()`
3. Delete `skills/kb/SKILL.md`
4. Update `knowledge/README.md` quick reference table
5. Add deprecation warning to `KBTool.execute()` output: "Note: the `kb` tool is deprecated. Use `search` for queries and file tools for read/write."
6. Update eval task instructions (level1-3, level5) to use new tool names
7. **Test**: run eval suite, verify tasks pass with new instructions

### Phase 3: Remove kb tool (breaking change)
1. Delete `agent/tools/knowledge.py` (KBTool)
2. Rename `KnowledgeBase` → `WorkspaceIndex` in `agent/knowledge.py`
3. Remove `store()`, `read()`, `topics()` methods — keep `search()`, `sync()`, `reindex()`, `get_context_summary()`, `ensure_structure()`
4. Update all imports: loop.py, subagent.py, context.py, cli/commands.py, api/routes.py
5. Update `tool_groups.py` and `mcp_bridge.py` param names
6. Update `dashboard/widgets.py` tool name check
7. **Test**: full test suite + eval suite

### Phase 4: Broaden search scope (optional enhancement)
1. Allow `WorkspaceIndex` to index beyond `knowledge/` (skills, workspace root)
2. Add `scope` parameter to search tool
3. Background re-indexing on file write (post-tool hook in loop.py)

## Risks

- **Agent may not follow conventions**: Without API enforcement, the agent might store knowledge in wrong format or location. Mitigation: strong prompt guidance + search-before-write instruction. Claude Code proves this works at scale.
- **Duplicate entries**: Without built-in dedup, the agent may create redundant files. Mitigation: search results can show similarity warnings; prompt says "always search first."
- **Index staleness**: File writes outside the search tool won't trigger re-indexing. Mitigation: lazy rebuild on next search (current behavior) or post-tool hook.
- **Skill breakage**: 8 skills reference `kb()` syntax. Must update all in phase 2 or they'll confuse the agent.
- **Eval regression**: 4 eval tasks reference KB operations. Must update instructions or they'll fail.
- **API consumers**: Dashboard and web UI read `knowledge/` directly via `read_kb_tree()` — these are fine. The `/api/v1/kb/entries` POST endpoint calls `kb.store()` — needs updating to use file write directly.

## Estimated Effort

- Phase 1 (search tool + AGENTS.md, no breakage): ~2 hours
- Phase 2 (prompts, 8 skills, eval tasks, deprecation): ~3 hours
- Phase 3 (remove kb tool, rename class, update imports): ~2 hours
- Phase 4 (broaden scope, optional): ~2 hours
- Total: ~7-9 hours across 4 phases, incrementally deliverable with no breakage until phase 3
