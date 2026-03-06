---
goal: Replace the dedicated `kb` tool with filesystem conventions + a workspace-level
  `search` tool. The agent uses normal file tools for CRUD; search infrastructure
  (FTS5, embeddings, RRF fusion) is preserved but broadened.
context: research/file-based-kb/plan.md
approved: true
status: active
---

# Simplify KB to Filesystem + Search

## Tasks

### Phase 1: Add search tool alongside kb (no breaking changes)

- [x] Create SearchTool in `picobot/agent/tools/search.py` that wraps `KnowledgeBase.search()`. Follow the pattern in `picobot/agent/tools/knowledge.py` (extends `Tool` base class). Tool name: `"search"`. Description: `"Search the knowledge base and workspace files. Use this to find existing knowledge before creating new entries, and to discover relevant context."` Parameters: `query` (string, required — "Plain text search query"), `scope` (string, optional — "Search scope: 'knowledge' (default) or a relative directory path"). The `execute()` method calls `self._kb.search(query, topic=None)` (scope filtering comes in phase 4). Register it in `picobot/agent/loop.py:_register_default_tools()` alongside the existing `kb` tool. Add `"search"` to `_OPTIONAL_TOOLS` in `picobot/agent/subagent.py:200`. Done: `search(query="test")` returns hybrid search results from `knowledge/`. [id: create-search-tool]

- [x] Add tests for SearchTool in `tests/test_search_tool.py`. Cover: basic query returns results, scope parameter filters correctly, empty query returns helpful message, tool schema matches expected signature. [depends: create-search-tool] [id: test-search-tool]

### Phase 2: Update prompts and skills (soft migration)

- [x] Update CLI default prompts in `picobot/cli/commands.py` — replace all `kb` tool references with `search` + file tool conventions. Specifically update: AGENTS.md default text (~line 452, 480), IDENTITY.md template (~line 525, 531), onboard prompt (~line 556). Add a `## Knowledge` section to the AGENTS.md template explaining file-based conventions (see `research/file-based-kb/plan.md` "Prompt guidance in AGENTS.md" for exact wording). Also update the **live deployed** `~/.picobot/workspace/AGENTS.md` and `~/.picobot/workspace/IDENTITY.md` — `picobot init` only writes defaults if files don't exist, so the live files must be patched separately. Also check `picobot/cli/repl_commands.py` and `picobot/cli/references.py` for any `kb` references and update if found. [depends: create-search-tool] [id: update-cli-prompts]

- [x] Add deprecation warning to `KBTool.execute()` in `picobot/agent/tools/knowledge.py`. When any action is called, prepend "Note: the `kb` tool is deprecated. Use `search` for queries and file tools (write_file, read_file, edit_file) for read/write." to the response. [depends: create-search-tool] [id: deprecate-kb-tool]

- [x] Update workspace skills to replace `kb()` calls with `search()` + `write_file()`. Files to update (all in `~/.picobot/workspace/skills/`): `self-reflect/SKILL.md`, `self-evaluate/SKILL.md`, `self-improve/SKILL.md`, `self-improvement-cron/SKILL.md`, `test-automation/SKILL.md` **and** `test-automation/references/report-template.md` (has 3 `kb()` calls at lines 90, 100, 131), `a11y/SKILL.md`. Delete `skills/kb/SKILL.md` entirely. Pattern: `kb(action="search", query="...")` → `search(query="...")`; `kb(action="store", topic="X", title="Y", content="Z", tags=[...])` → `write_file(path="knowledge/X/y-slug.md", content="---\ntitle: Y\ntopic: X\ntags: [...]\ncreated: <now>\nupdated: <now>\n---\n\n# Y\n\nZ\n")`; `kb(action="read", path="...")` → `read_file(path="knowledge/...")`. [depends: update-cli-prompts] [id: update-skills]

- [x] Update `knowledge/README.md` quick reference table in `~/.picobot/workspace/knowledge/README.md` — replace `kb(action=...)` examples with `search(query=...)` + file tool examples. [depends: update-cli-prompts] [id: update-kb-readme]

- [x] Update eval task instructions in `picobot/eval/tasks/level1.yaml` (L1-kb-search), `level2.yaml` (L2-kb-crud), `level3.yaml` (L3-fetch-to-kb, L3-kb-augment) to reference `search` tool and `write_file` instead of `kb`. Keep `kb_entry_exists` grader as-is (it reads filesystem directly). [depends: create-search-tool] [id: update-eval-tasks]

### Phase 3: Remove kb tool and rename class

- [x] Rename `KnowledgeBase` to `WorkspaceIndex` in `picobot/agent/knowledge.py`. Remove the `store()`, `read()`, and `topics()` methods. Keep: `search()`, `sync()`, `reindex()`, `get_context_summary()`, `ensure_structure()`, all indexing infrastructure. Update the class docstring. [depends: deprecate-kb-tool, update-skills, update-eval-tasks] [id: rename-knowledge-class]

- [x] Delete `picobot/agent/tools/knowledge.py` (KBTool). Remove the `kb` import and registration from `picobot/agent/loop.py`. Remove `"kb"` from `_OPTIONAL_TOOLS` in `picobot/agent/subagent.py`. [depends: rename-knowledge-class] [id: delete-kb-tool]

- [x] Update all imports of `KnowledgeBase` to `WorkspaceIndex` across the codebase. Files: `picobot/agent/loop.py` (import + `self._kb` rename to `self._index`), `picobot/agent/context.py` (`.knowledge` → `.index`), `picobot/agent/subagent.py`, `picobot/cli/commands.py` (multiple locations ~lines 572, 812, 891, 928, 1095, 1129), `picobot/api/routes.py` (import + usage). **Important**: `api/routes.py:577-591` (`store_kb_entry` endpoint) calls `kb.store()` which is being deleted — rewrite this endpoint to write files directly using `Path.write_text()` with YAML frontmatter, mirroring what the old `store()` did (see `knowledge.py:59-123` for the format). Also update `picobot/agent/tools/search.py` if it references `KnowledgeBase`. Note: `picobot/agent/knowledge_embeddings.py` does NOT need changes (it's used by WorkspaceIndex internally, no `KnowledgeBase` import). [depends: rename-knowledge-class] [id: update-imports]

- [x] Update `picobot/agent/tool_groups.py` param name from `kb` to `index`. Update `picobot/agent/mcp_bridge.py` param `kb_base` to `tools_dir`. Update `picobot/dashboard/widgets.py` line 213 tool name check from `"kb"` to `"search"`. [depends: rename-knowledge-class] [id: update-peripheral-refs]

- [x] Run full test suite (`pytest tests/ -v`) and fix any failures from the rename/removal. Run linter (`ruff check picobot/ tests/`). Ensure all 655+ tests pass. Expect breakage in: any test files that import `KBTool` or `KnowledgeBase` (find with `grep -r "KBTool\|KnowledgeBase\|from.*knowledge import" tests/`), tests that call `kb.store()` / `kb.read()` / `kb.topics()`, and tests that register `"kb"` as a tool name. Update these to use `WorkspaceIndex` and `SearchTool`. [depends: delete-kb-tool, update-imports, update-peripheral-refs] [id: fix-test-failures] [attempts: 1]

### Phase 4: Broaden search scope (optional enhancement)

- [ ] Add `scope` parameter to `WorkspaceIndex.search()` supporting `"knowledge"` (default), `"workspace"`, or a relative directory path. Update `SearchTool` schema to expose the scope parameter. Extend `_ensure_indexes()` to index beyond `knowledge/` when broader scope requested. [depends: fix-test-failures] [id: broaden-search-scope]

- [ ] Add post-tool-call hook in `picobot/agent/loop.py` to invalidate search indexes when file tools (`write_file`, `edit_file`) modify files in indexed paths. Alternatively, keep lazy rebuild on next search if simpler. [depends: broaden-search-scope] [id: index-invalidation]
