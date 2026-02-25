# Unified Tool Discovery & KB Retrieval — Implementation Plan

**Date**: 2026-02-25
**Supersedes**: Separate plugin-system and kb-retrieval plans
**Depends on**: Research from `plugin-system/report.md`, `mcp-report.md`, `kb-retrieval/implementation-plan.md`

---

## Design Summary

One search stack for both knowledge and tools. Instead of building a separate "tool search" mechanism alongside KB retrieval, we unify them: tool group descriptors are indexed as KB entries, searched via the same hybrid pipeline (FTS5 + embeddings + HyPE), and ranked together with knowledge entries via RRF fusion. Results above threshold dynamically load tool definitions into the LLM context.

Core tools (fs, shell, web, kb, spawn, cron) remain always-present. Everything else — MCP servers, entry-point plugins, optional built-in tools — is discovered through search.

### Architecture

```
                    Agent Query
                        |
                   Unified Search
              (FTS5 + embeddings + HyPE)
                   RRF fusion
                        |
              +---------+---------+
              |                   |
         KB Entries          Tool Groups
       (knowledge)        (descriptor + schemas
              |            + optional skill)
        injected as              |
        context           tools loaded into
                          active tool set
```

### Key Decisions

1. **One search mechanism, not two.** The KB retrieval pipeline handles both knowledge and tool discovery.
2. **Tool groups are indexed documents.** A tool group descriptor is a markdown file with frontmatter (tags, description) and body (tool schemas, usage guidance). HyPE generates intent questions for it just like any KB entry.
3. **Companion skills are optional.** Simple, self-documenting tools don't need a skill. Complex tool groups benefit from one. The descriptor's `skill` frontmatter field links to a SKILL.md if present.
4. **Core tools are always baked in.** Only non-core tools go through search.
5. **MCP tools are wrapped as tool groups.** When an MCP server connects, its tools are registered as a tool group descriptor and indexed.

---

## Task Breakdown

### Dependency Graph

```
T1 (FTS5 search)  ─────────────────┐
                                    ├──→ T4 (RRF fusion) ──→ T7 (unified search in agent loop)
T2 (embedding index) ──────────────┘         |                        |
                                             |                  T8 (context builder integration)
T3 (HyPE question generation) ──────────────┘                        |
                                                              T9 (sub-agent tool filtering)
T5 (tool group descriptors) ──→ T6 (tool group indexing) ──→ T7

T10 (MCP client) ──→ T11 (MCP-to-tool-group bridge) ──→ T7

T12 (entry point plugin discovery) ──→ T7

T13 (config schema updates)  ←── needed by T10, T12
```

### Parallelism

**Wave 1** (no dependencies, all parallel):
- T1: FTS5 search
- T2: Embedding index
- T5: Tool group descriptor format
- T10: MCP client
- T12: Entry point plugin discovery
- T13: Config schema updates

**Wave 2** (depends on Wave 1):
- T3: HyPE (needs T2 for embedding infrastructure)
- T4: RRF fusion (needs T1 + T2)
- T6: Tool group indexing (needs T5 + at least T1)
- T11: MCP-to-tool-group bridge (needs T10 + T5)

**Wave 3** (integration, depends on Wave 2):
- T7: Unified search wired into agent loop
- T8: Context builder integration
- T9: Sub-agent tool filtering

---

## T1: FTS5 Full-Text Search

**~80 LOC | No new deps | Parallel: yes**

Replace `KnowledgeBase._search_fulltext()` (naive substring scan over every file) with an in-memory SQLite FTS5 index. BM25 ranking and Porter stemming.

### Project Context

- **File to modify**: `picobot/agent/knowledge.py`
- **Class**: `KnowledgeBase`
- **Current search flow**: `search()` calls `_search_frontmatter()` first, falls back to `_search_fulltext()` if <3 results. The fulltext search reads every file and does substring matching with `str.find()`.
- **Entry iteration**: `_iter_entries(topic)` returns `list[Path]` of all .md files excluding README.md, optionally scoped to a topic.
- **Frontmatter parsing**: `_parse_frontmatter(content)` returns `(dict, body_str)` using regex + `yaml.safe_load`.
- **Tests**: `tests/` — existing KB search tests should pass with improved ranking. Add FTS-specific tests.

### Changes

1. Add `_fts_db` attribute (initially `None`) to `KnowledgeBase.__init__`.

2. Add `_build_fts_index()`:
   - Creates `:memory:` SQLite database.
   - `CREATE VIRTUAL TABLE kb_fts USING fts5(doc_id, title, tags, body, tokenize='porter')`.
   - Iterates `_iter_entries()`, parses frontmatter, inserts rows. `doc_id` is the relative path from `self.base`.
   - Set `self._fts_db` to the connection.

3. Replace `_search_fulltext()` with `_search_fts(query, topic)`:
   ```sql
   SELECT doc_id, rank FROM kb_fts WHERE kb_fts MATCH ? ORDER BY rank LIMIT 20
   ```
   If `topic` is set, filter with `doc_id LIKE 'topic/%'`.

4. Add `_invalidate_fts()` — sets `self._fts_db = None`. Call from `store()` and `sync()`.

5. Lazy build: `_search_fts()` calls `_build_fts_index()` if `self._fts_db is None`.

### Tests

- BM25 ordering: store 3 entries about "python", "python testing", "javascript". Search "python testing" → "python testing" ranks first.
- Stemming: search "running" matches entry containing "run".
- Topic scoping: search with topic filter only returns entries from that topic.
- Index invalidation: store new entry, search finds it without manual rebuild.

---

## T2: Embedding Index

**~120 LOC | New dep: `nomic[local]` | Parallel: yes**

New module for embedding KB documents, caching vectors, and cosine similarity search.

### Project Context

- **New file**: `picobot/agent/knowledge_embeddings.py`
- **Consumed by**: `KnowledgeBase` (T4 wires it in) and tool group indexing (T6)
- **Cache location**: `~/.picobot/data/embeddings.npz`
- **Config**: `knowledge.embeddings.inference_mode` in `config.json` (T13 adds this)
- **Existing deps**: numpy is already installed. `nomic[local]` is new (~55 MB SDK + GPT4All, ~140 MB GGUF model on first use).
- **pyproject.toml**: Add `nomic[local]` as required dependency.

### Interface

```python
class EmbeddingIndex:
    def __init__(self, cache_path: Path, inference_mode: str = "local"):
        ...

    def build(self, entries: list[dict]) -> None:
        """Embed all entries, save to .npz. entries = [{doc_id, title, tags, body}]"""

    def load(self) -> bool:
        """Load cached .npz. Returns True if loaded successfully."""

    def update(self, changed_entries: list[dict]) -> None:
        """Re-embed only entries with changed content hash."""

    def search(self, query: str, top_k: int = 20) -> list[tuple[str, float]]:
        """Cosine similarity search. Returns [(doc_id, score)]."""

    def add_hype_vectors(self, doc_id: str, questions: list[str]) -> None:
        """Add HyPE question vectors for a document. (Used by T3)"""
```

### Implementation Details

- Model: `nomic-embed-text-v1.5` at 768 dimensions.
- Input format: `f"{title}. Tags: {tags_csv}. {body}"` — KB entries are coherent semantic units, no chunking needed.
- Vector search: `scores = self.vectors @ query_vec` (pre-normalized at index time). `np.argsort(scores)[-top_k:][::-1]`.
- Cache: numpy `.npz` with `vectors` (N, 768), `doc_ids`, `content_hashes`. Content-hash invalidation: `hashlib.md5(body.encode()).hexdigest()`.
- Lazy loading: build index on first search if not cached.

### Tests

- Unit tests with mocked `nomic.embed.text()` — don't require Nomic model in CI.
- Test `build()` → `search()` round-trip with mock embeddings.
- Test `update()` only re-embeds changed entries (check content hash comparison).
- Integration tests under `pytest -m embeddings` marker (requires Nomic model).

---

## T3: HyPE Question Generation

**~80 LOC | No new deps | Depends on: T2**

At `kb store` time, use the LLM to generate 5-10 hypothetical questions each document could answer, then embed those alongside the document vector.

### Project Context

- **File to modify**: `picobot/agent/knowledge_embeddings.py` (extend `EmbeddingIndex`)
- **LLM access**: Picobot uses `LLMProvider` from `picobot/providers/base.py`. For HyPE generation, we need a lightweight provider call. The agent loop's provider is available at construction time.
- **Model choice**: Use whatever model is configured in `config.json`. This is a structured extraction task — any model works.
- **When it runs**: On `kb store()` and on `EmbeddingIndex.build()` for entries without cached questions.

### Changes

1. Add `generate_hype_questions(title: str, body: str, provider: LLMProvider, model: str) -> list[str]`:
   - Single LLM call with prompt asking for 5-10 intent questions.
   - Parse response into list of strings.
   - Returns empty list on failure (graceful degradation).

2. Extend `.npz` cache to include `hype_questions` (list of question strings per doc_id) and `hype_vectors` (M, 768) with `hype_doc_ids` mapping each vector back to its source doc.

3. Extend `search()` to search both document vectors and HyPE vectors. A document's final score = max(doc_vec_score, max(hype_vec_scores)).

4. `update()` regenerates HyPE questions when content hash changes.

### Configuration

- `knowledge.embeddings.hype: true` (default). Disable for CI/testing.

### Tests

- Mock LLM provider returns known questions. Verify questions are embedded and searchable.
- Test that HyPE questions improve retrieval: document about "error handling" is found when searching "how do I handle errors" (question-to-question match).
- Test graceful degradation when LLM call fails (falls back to doc-only vectors).

---

## T4: Three-Retriever RRF Fusion

**~60 LOC | No new deps | Depends on: T1, T2**

Wire all three retrievers into `KnowledgeBase.search()` and fuse results with Reciprocal Rank Fusion.

### Project Context

- **File to modify**: `picobot/agent/knowledge.py`
- **Current search flow**: `search()` returns early when frontmatter yields 3+ results. Hybrid search must always run all retrievers — every signal improves ranking.
- **EmbeddingIndex**: Available as `self._embedding_index` (initialized lazily).
- **Output**: Same `search()` return format (formatted string with results).

### Changes

1. Add `_embedding_index: EmbeddingIndex | None` to `__init__`. Lazy initialization.

2. Rewrite `search()`:
   ```python
   def search(self, query, topic=None):
       fm_results = self._search_frontmatter(query, topic)
       fts_results = self._search_fts(query, topic)
       vec_results = self._get_embedding_index().search(query, top_k=20)

       fused = self._rrf_fuse([
           [r['path'] for r in fm_results],
           [r['path'] for r in fts_results],
           [doc_id for doc_id, _ in vec_results],
       ])
       return self._format_results(fused[:10])
   ```

3. Add `_rrf_fuse(ranked_lists, k=60)`:
   ```python
   def _rrf_fuse(self, ranked_lists, k=60):
       scores = {}
       for ranked in ranked_lists:
           for rank, doc_id in enumerate(ranked):
               scores[doc_id] = scores.get(doc_id, 0) + 1.0 / (k + rank + 1)
       return sorted(scores, key=scores.get, reverse=True)
   ```

4. Add document-type weighting after RRF:
   - KB entries (`self/`, `user/`, `projects/`, `domains/`): 1.0x
   - Skills / tool groups: 1.2x
   - Journal: 0.8x + recency decay (30-day half-life)

5. Extract `_format_results()` from current `search()` body.

### Tests

- Existing KB search tests should pass with improved ranking.
- RRF-specific: document appearing in 2/3 retrievers ranks above document in 1/3.
- Type boost: skill entry outranks same-relevance journal entry.
- Recency decay: recent journal entry outranks old journal entry of same relevance.

---

## T5: Tool Group Descriptor Format

**~40 LOC (format definition + validation) | No new deps | Parallel: yes**

Define the markdown format for tool group descriptors — the indexable documents that represent a set of related tools.

### Project Context

- **New directory**: `~/.picobot/workspace/knowledge/tools/` — a new KB topic for tool group descriptors.
- **Consumed by**: T6 (indexing), T7 (loading), T11 (MCP bridge writes these).
- **Relationship to skills**: A tool group descriptor is NOT a skill. It's an index entry. The optional `skill` frontmatter field points to a companion SKILL.md.
- **Existing KB topics**: `self/`, `user/`, `projects/`, `domains/`, `journal/`. This adds `tools/`.

### Format

```markdown
---
title: "GitHub Integration"
topic: tools
tags: [github, git, issues, pull-requests, code-review]
source: mcp              # "mcp", "entry-point", "builtin"
server: github            # MCP server name (if source=mcp)
package: picobot-github   # pip package (if source=entry-point)
skill: github-workflows   # optional companion skill name
created: 2026-02-25T10:00:00
updated: 2026-02-25T10:00:00
---

# GitHub Integration

Tools for interacting with GitHub repositories, issues, and pull requests.

## When to Use

- Creating, reading, or updating GitHub issues
- Reviewing pull requests and code changes
- Searching repositories and code
- Managing branches and releases

## Tools

### search_repositories
Search for GitHub repositories by keyword.
- `query` (string, required): Search query
- `sort` (string): Sort by stars, forks, updated

### create_issue
Create a new issue in a repository.
- `repo` (string, required): owner/repo format
- `title` (string, required): Issue title
- `body` (string): Issue body in markdown

### get_file_contents
Read file contents from a repository.
- `repo` (string, required): owner/repo
- `path` (string, required): File path
- `ref` (string): Branch or commit SHA
```

### Changes

1. Add `"tools"` to `KnowledgeBase.DEFAULT_TOPICS`.

2. Add `_topic_readme_content()` entry for `"tools"` topic with appropriate write template.

3. Add `ToolGroupDescriptor` dataclass for parsed descriptors:
   ```python
   @dataclass
   class ToolGroupDescriptor:
       title: str
       tags: list[str]
       source: str          # "mcp", "entry-point", "builtin"
       server: str | None   # MCP server name
       package: str | None  # pip package name
       skill: str | None    # companion skill name
       tool_names: list[str] # extracted from ## Tools sections
       path: str            # relative KB path
   ```

4. Add parser: `parse_tool_group(content: str) -> ToolGroupDescriptor`.

### Tests

- Parse a sample descriptor, verify all fields extracted.
- Verify `tool_names` parsed from `### ` headings under `## Tools`.
- Missing optional fields default to None.

---

## T6: Tool Group Indexing

**~60 LOC | No new deps | Depends on: T5, T1 (at minimum)**

Index tool group descriptors alongside KB entries so they appear in unified search results.

### Project Context

- **File to modify**: `picobot/agent/knowledge.py` (or new `picobot/agent/tool_groups.py`)
- **Tool group descriptors live at**: `~/.picobot/workspace/knowledge/tools/*.md`
- **Already indexed by**: FTS5 and embedding index (they iterate `_iter_entries()` which will include the `tools/` topic). This task ensures they're correctly typed and that search results distinguish them.
- **Type boost**: Tool group entries get 1.2x in RRF fusion (same as skills, defined in T4).

### Changes

1. Add `doc_type` field to search results: `"kb"` or `"tool_group"`. Determine by checking if `path.startswith("tools/")`.

2. Add `ToolGroupRegistry` class:
   ```python
   class ToolGroupRegistry:
       def __init__(self, kb: KnowledgeBase):
           self._kb = kb
           self._loaded_groups: dict[str, ToolGroupDescriptor] = {}

       def scan(self) -> list[ToolGroupDescriptor]:
           """Scan tools/ topic and parse all descriptors."""

       def get(self, name: str) -> ToolGroupDescriptor | None:
           """Get a parsed descriptor by title or path."""

       def get_tool_schemas(self, descriptor: ToolGroupDescriptor) -> list[dict]:
           """Get OpenAI-format tool schemas for a tool group."""
   ```

3. The `get_tool_schemas()` method delegates to the appropriate source:
   - `source=mcp` → ask MCP client for tool definitions (T10/T11)
   - `source=entry-point` → load from pip package entry point (T12)
   - `source=builtin` → look up in existing `ToolRegistry`

### Tests

- Scan `tools/` directory with 2 descriptors, verify both parsed.
- Search for "github" finds the GitHub tool group descriptor.
- `doc_type` correctly set to `"tool_group"` for tools/ entries.

---

## T7: Unified Search in Agent Loop

**~100 LOC | No new deps | Depends on: T4, T6**

Wire the unified search into the agent loop so that search results dynamically load tool definitions into the active tool set.

### Project Context

- **File to modify**: `picobot/agent/loop.py`
- **Current tool registration**: `_register_default_tools()` (line 150) registers all tools at init time. Tools are static for the session.
- **Tool definitions sent to LLM**: `self.tools.get_definitions()` called in `_call_llm()` (line 211) and `_stream_turn()` (line 245).
- **ToolRegistry**: `picobot/agent/tools/registry.py` — simple dict of `name -> Tool`. Methods: `register()`, `unregister()`, `get_definitions()`, `execute()`.
- **Context tokens**: Each tool is ~100-300 tokens. 10 core tools ≈ 2K tokens.

### Changes

1. Add `ToolSearchTool` in `picobot/agent/tools/tool_search.py`:
   ```python
   class ToolSearchTool(Tool):
       name = "tool_search"
       description = "Search for additional tools and capabilities. Use when you need a tool that isn't in your current set."
       # parameters: query (string), top_k (int, default 3)
   ```
   - Calls `KnowledgeBase.search(query, topic="tools")`.
   - Returns: list of matching tool groups with descriptions and tool names.
   - **Side effect**: When the agent calls `tool_search`, matching tool groups have their actual tool schemas loaded into `ToolRegistry` for subsequent turns.

2. Modify `_register_default_tools()`:
   - Register core tools as before (fs, shell, web, kb, spawn, cron).
   - Register `ToolSearchTool` (always present).
   - Do NOT register optional/plugin/MCP tools upfront.

3. Add `_load_tool_group(descriptor: ToolGroupDescriptor)` to `AgentLoop`:
   - Calls `ToolGroupRegistry.get_tool_schemas(descriptor)`.
   - Registers each tool in `self.tools`.
   - If descriptor has a companion skill, loads the skill content and appends it to messages as a system message.
   - Tracks loaded groups to avoid double-loading.

4. Modify the ReAct loop in `process_direct()`:
   - After executing a `tool_search` call, the newly loaded tools are available for the next LLM turn (tool definitions are re-fetched via `self.tools.get_definitions()` each iteration — this already happens).

### Tests

- Agent with only core tools + `tool_search`. Give it a task requiring GitHub tools. Verify it calls `tool_search`, gets results, and GitHub tools become available.
- Verify core tools are always present (never removed by tool search).
- Verify same tool group isn't loaded twice.
- Verify companion skill content is injected when present.

---

## T8: Context Builder Integration

**~40 LOC | No new deps | Depends on: T7**

Update `ContextBuilder` to include tool search guidance in the system prompt.

### Project Context

- **File to modify**: `picobot/agent/context.py`
- **Class**: `ContextBuilder`
- **System prompt assembly**: `build_system_prompt()` assembles identity + bootstrap files + KB context + TODOs + skills.
- **Skills**: Already has progressive loading — always-loaded skills get full content, others show summary.

### Changes

1. Add a section to the system prompt listing available tool groups (name + one-line description, not full schemas):
   ```
   # Available Tool Groups

   The following tool groups can be loaded on demand using the tool_search tool:
   - GitHub Integration: Issues, PRs, code search (source: mcp)
   - Firecrawl: Web scraping and search (source: entry-point)
   - Accessibility: Axe + Lighthouse audits (source: entry-point)

   Use tool_search("query") to find and load relevant tools.
   ```

2. This summary is built from `ToolGroupRegistry.scan()` — just names and one-line descriptions, not full tool schemas. Minimal token cost (~5-10 tokens per group).

3. When a tool group has `always` in its frontmatter metadata (same pattern as skills), load its tools at init time instead of on-demand.

### Tests

- System prompt includes tool group summary section.
- Tool group marked `always` has its tools registered at init.
- Tool group NOT marked `always` is only in summary, not registered.

---

## T9: Sub-Agent Tool Filtering

**~30 LOC | No new deps | Depends on: T7**

Ensure sub-agents can use tool search and dynamically loaded tools consistently with the parent agent.

### Project Context

- **File to modify**: `picobot/agent/subagent.py`
- **Current filtering**: Sub-agents at depth > 0 get no `spawn` or `cron` tools. Tool set is built in `SubagentManager._build_tools()` (not shown in read, but exists).
- **Architecture decision**: Sub-agents share the parent's `ToolGroupRegistry` and `KnowledgeBase` — they don't establish independent connections. From `mcp-report.md`: "Sub-agents inherit shared connections with filtered access."

### Changes

1. Pass `ToolGroupRegistry` reference to `SubagentManager`.

2. Sub-agents get `ToolSearchTool` (connected to the same KB/registry).

3. When a sub-agent's `tool_search` loads a tool group, the tools are only added to that sub-agent's local `ToolRegistry`, not the parent's.

4. MCP tool groups loaded by sub-agents reuse the parent's MCP client connections (shared `MCPClientManager` from T10).

### Tests

- Sub-agent can call `tool_search` and load tools.
- Tools loaded by sub-agent don't appear in parent's registry.
- Sub-agent at max depth still gets `tool_search` (it's a discovery tool, not an execution tool like spawn).

---

## T10: MCP Client

**~300-500 LOC | New dep: `fastmcp` (optional) | Parallel: yes**

MCP client support for consuming external MCP servers. Tools discovered from MCP servers are wrapped as picobot `Tool` instances.

### Project Context

- **New file**: `picobot/agent/tools/mcp_client.py`
- **Guard**: `MCP_AVAILABLE` sentinel (same pattern as `PLAYWRIGHT_AVAILABLE` in `picobot/agent/tools/browser.py`).
- **Config**: `tools.mcp_servers` in `config.json` (T13 adds this). Claude Desktop-compatible JSON format.
- **FastMCP**: Independent package (`pip install fastmcp`), now part of official MCP SDK. Supports stdio + Streamable HTTP.
- **Tool base class**: `picobot/agent/tools/base.py` — `Tool(ABC)` with `name`, `description`, `parameters`, `execute()`.
- **Security requirements** (from mcp-report.md): Tool description hashing, output size limits (25K tokens), per-server tool allowlisting.

### Interface

```python
class MCPClientManager:
    def __init__(self, server_configs: dict, security_config: dict | None = None):
        """server_configs: Claude Desktop-compatible JSON format."""

    async def connect_all(self) -> None:
        """Connect to all configured servers, discover tools."""

    async def disconnect_all(self) -> None:
        """Graceful shutdown of all server connections."""

    def get_tools(self, server_name: str | None = None) -> list[MCPToolProxy]:
        """Get Tool instances for a server (or all servers)."""

    def get_tool_definitions(self, server_name: str) -> list[dict]:
        """Get raw MCP tool definitions for a server (for descriptor generation)."""

class MCPToolProxy(Tool):
    """Wraps an MCP server tool as a picobot Tool."""
    # name: f"mcp_{server}_{tool_name}"
    # description: from MCP tool definition
    # parameters: from MCP inputSchema
    # execute: routes to MCP client.call_tool()
```

### Security

- Tool description hashing: hash at discovery, warn on change.
- Output size limits: truncate at 25K tokens.
- Per-server allowlisting: `mcp_security.allowed_tools` in config.
- Output sandboxing: MCP output is never injected into system prompts.

### Connection Lifecycle

- Connect on first use (lazy), not at agent init.
- Shared across sub-agents (passed by reference).
- Disconnect in `AgentLoop.process_direct()` finally block (same as browser cleanup).

### Tests

- Mock FastMCP server with 3 tools. Connect, discover, verify Tool instances created.
- Tool execution routes through MCP client.
- Allowlist filtering: only allowed tools are returned.
- Output truncation at 25K tokens.
- Description hash change triggers warning.
- Guard: when `fastmcp` not installed, `MCP_AVAILABLE = False` and MCP tools silently skipped.

---

## T11: MCP-to-Tool-Group Bridge

**~60 LOC | No new deps | Depends on: T10, T5**

When MCP servers connect, automatically generate tool group descriptors and write them to the KB `tools/` topic so they appear in unified search.

### Project Context

- **File to modify**: `picobot/agent/tools/mcp_client.py` (extend) or new `picobot/agent/mcp_bridge.py`
- **Consumed by**: T7 (tool search finds MCP tool groups)
- **Descriptor format**: Defined in T5. `source: mcp`, `server: <name>`.

### Changes

1. After `MCPClientManager.connect_all()`, for each server:
   - Get tool definitions.
   - Generate a tool group descriptor markdown file.
   - Write to `~/.picobot/workspace/knowledge/tools/mcp-{server_name}.md`.
   - Use tool names and descriptions to generate tags and body.

2. Regenerate descriptors on each connect (overwrite existing). Content hash change triggers FTS5/embedding index invalidation.

3. Cleanup: when a server is removed from config, delete its descriptor.

### Tests

- Connect mock MCP server → descriptor file created in tools/ topic.
- Descriptor content includes all tool names and descriptions.
- Descriptor found by KB search for relevant query.
- Server removed → descriptor deleted.

---

## T12: Entry Point Plugin Discovery

**~50 LOC | No new deps | Parallel: yes**

Discover tool plugins installed as pip packages via `importlib.metadata.entry_points()`.

### Project Context

- **File to modify**: `picobot/agent/loop.py` (or new `picobot/agent/plugins.py`)
- **Current tool registration**: `_register_default_tools()` in `AgentLoop` — hardcoded list.
- **Entry point group**: `picobot.tools` — plugins declare tool classes in their `pyproject.toml`.
- **Config**: `plugins.disabled` list in config (T13 adds this).

### Interface

```python
def discover_tool_plugins(disabled: list[str] | None = None) -> list[type[Tool]]:
    """Discover Tool subclasses from installed pip packages."""
    from importlib.metadata import entry_points
    eps = entry_points(group="picobot.tools")
    tools = []
    for ep in eps:
        if disabled and ep.name in disabled:
            continue
        try:
            tool_class = ep.load()
            tools.append(tool_class)
        except Exception as e:
            logger.warning(f"Failed to load plugin tool {ep.name}: {e}")
    return tools
```

### Tool Group Descriptor Generation

Similar to T11, but for entry point plugins:
- After discovery, generate a descriptor for each plugin package.
- Write to `~/.picobot/workspace/knowledge/tools/plugin-{package_name}.md`.
- If the plugin package declares a `picobot.skills` entry point, set the `skill` field.

### Tests

- Mock entry point with a Tool subclass. Verify it's discovered.
- Disabled plugins are skipped.
- Failed imports produce warning, don't crash.
- Descriptor generated for discovered plugin.

---

## T13: Config Schema Updates

**~40 LOC | No new deps | Parallel: yes**

Add configuration sections for MCP servers, plugins, and embedding settings.

### Project Context

- **File to modify**: `picobot/config/schema.py`
- **Root config**: `Config(BaseSettings)` with `agents`, `providers`, `tools`, `knowledge` sections.
- **Current knowledge config**: Just `remote: str | None` for git sync.
- **Pydantic v2**: Uses `BaseModel` and `BaseSettings` with `ConfigDict`.

### Changes

1. Add `EmbeddingsConfig`:
   ```python
   class EmbeddingsConfig(BaseModel):
       inference_mode: str = "local"  # "local" or "remote"
       hype: bool = True              # generate HyPE questions
   ```

2. Extend `KnowledgeConfig`:
   ```python
   class KnowledgeConfig(BaseModel):
       remote: str | None = None
       embeddings: EmbeddingsConfig = Field(default_factory=EmbeddingsConfig)
   ```

3. Add `MCPServerConfig`:
   ```python
   class MCPServerConfig(BaseModel):
       command: str | None = None     # for stdio transport
       args: list[str] = Field(default_factory=list)
       env: dict[str, str] = Field(default_factory=dict)
       url: str | None = None         # for HTTP transport
       headers: dict[str, str] = Field(default_factory=dict)
   ```

4. Add `MCPSecurityConfig`:
   ```python
   class MCPSecurityConfig(BaseModel):
       allowed_tools: dict[str, list[str]] = Field(default_factory=dict)
       output_max_tokens: int = 25000
       hash_tool_descriptions: bool = True
   ```

5. Add `PluginsConfig`:
   ```python
   class PluginsConfig(BaseModel):
       disabled: list[str] = Field(default_factory=list)
   ```

6. Extend `ToolsConfig`:
   ```python
   class ToolsConfig(BaseModel):
       # ... existing fields ...
       mcp_servers: dict[str, MCPServerConfig] = Field(default_factory=dict)
       mcp_security: MCPSecurityConfig = Field(default_factory=MCPSecurityConfig)
   ```

7. Extend `Config`:
   ```python
   class Config(BaseSettings):
       # ... existing fields ...
       plugins: PluginsConfig = Field(default_factory=PluginsConfig)
   ```

### Tests

- Default config loads with empty MCP servers, empty disabled plugins.
- Config with MCP server entries parses correctly.
- Embeddings config defaults to local inference with HyPE enabled.

---

## Implementation Order & Effort Estimates

| Task | LOC | New Deps | Wave | Parallel With | Depends On |
|------|-----|----------|------|---------------|------------|
| T13: Config schema | ~40 | None | 1 | T1,T2,T5,T10,T12 | — |
| T1: FTS5 search | ~80 | None (stdlib) | 1 | T2,T5,T10,T12,T13 | — |
| T2: Embedding index | ~120 | nomic[local] | 1 | T1,T5,T10,T12,T13 | — |
| T5: Tool group format | ~40 | None | 1 | T1,T2,T10,T12,T13 | — |
| T10: MCP client | ~400 | fastmcp | 1 | T1,T2,T5,T12,T13 | — |
| T12: Entry point plugins | ~50 | None | 1 | T1,T2,T5,T10,T13 | — |
| T3: HyPE questions | ~80 | None | 2 | T4,T6,T11 | T2 |
| T4: RRF fusion | ~60 | None | 2 | T3,T6,T11 | T1, T2 |
| T6: Tool group indexing | ~60 | None | 2 | T3,T4,T11 | T5, T1 |
| T11: MCP-to-TG bridge | ~60 | None | 2 | T3,T4,T6 | T10, T5 |
| T7: Unified search in loop | ~100 | None | 3 | — | T4, T6 |
| T8: Context builder | ~40 | None | 3 | T9 | T7 |
| T9: Sub-agent filtering | ~30 | None | 3 | T8 | T7 |
| **Total** | **~1,160** | **nomic[local], fastmcp** | | | |

### Critical Path

T1 + T2 → T4 → T7 → T8/T9

This is the core retrieval pipeline. Everything else (MCP, plugins, HyPE) enhances it but isn't blocking.

### Minimum Viable Slice

If you want to ship incrementally, the smallest useful chunk is:

1. **T1 + T4** (FTS5 + RRF with frontmatter only, no embeddings) — immediately improves KB search quality with BM25 ranking and stemming. ~140 LOC, no new deps.
2. **Then T2** — adds semantic search. ~120 LOC, adds nomic.
3. **Then T5 + T6 + T7** — adds tool discovery. This is the architectural leap.
4. **Then T10 + T11** — adds MCP.
5. **Then T3** — adds HyPE for best retrieval quality.

---

## Migration Notes

### KB Structure Change

Adding `tools/` topic to `DEFAULT_TOPICS` means `picobot init` and `picobot wipe` will create it. Existing installations need:
- Running `picobot init` again (safe — only creates missing directories).
- Or manual `mkdir ~/.picobot/workspace/knowledge/tools/`.

### Search API Compatibility

`KnowledgeBase.search()` return format stays the same (formatted string). Internal result dicts gain a `doc_type` field but that doesn't affect the public API.

### Tool Registration

`_register_default_tools()` still registers core tools the same way. The only change is: optional tools (firecrawl, browser potentially) move from hardcoded registration to tool group descriptors discovered on demand.

### Backward Compatibility

- Agents that don't use `tool_search` work exactly as before (core tools always present).
- KB entries without embeddings still work (FTS5 + frontmatter search is the first two retrievers).
- Config without `mcp_servers` or `plugins` sections works (defaults to empty).
