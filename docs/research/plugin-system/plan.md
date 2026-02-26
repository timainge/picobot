# Plugin & MCP System — Consolidated Plan

**Date**: 2026-02-26
**Supersedes**: All prior docs in this directory (report.md, mcp-report.md, slim-core.md, implementation-plan.md, testing.md, mcp-plan.md, anthropic-plugins.md, sources.md, mcp-sources.md)

---

## Current State

Most building blocks are **already implemented and tested** but **not wired into the agent loop**:

| Component | File | Tests | Wired? |
|---|---|---|---|
| Entry-point plugin discovery | `plugins.py` | 8 | No |
| MCP client + MCPToolProxy | `tools/mcp_client.py` | 15 | No |
| Tool group descriptors | `tool_descriptors.py` | Yes | Partially (context only) |
| Tool group registry | `tool_groups.py` | Yes | Partially (stubs) |
| MCP bridge (descriptor gen) | `mcp_bridge.py` | Yes | No |
| Config schema (MCP, plugins) | `config/schema.py` | Yes | No |
| FTS5 search | `knowledge.py` | Yes | Yes |
| Embedding index | `knowledge_embeddings.py` | Yes | Yes |
| HyPE questions | `knowledge_embeddings.py` | Yes | Yes |
| RRF fusion | `knowledge.py` | Yes | Yes |
| ToolSearchTool | `tools/tool_search.py` | Yes | Yes (registered) |
| Context builder (tool groups) | `context.py` | Yes | Yes |

The KB retrieval pipeline (FTS5 + embeddings + HyPE + RRF) is done. Tool search is registered. What's missing is connecting the plugin/MCP infrastructure to the loop so tools actually load.

---

## Architecture

```
                Agent Loop
                    |
           _register_default_tools()
                    |
     +--------------+--------------+
     |              |              |
  Core Tools   Entry-Point    MCP Client
  (always)     Plugins        (protocol)
  fs,shell,    (pip pkgs)     (FastMCP)
  web,kb,          |              |
  spawn,cron   picobot.tools  MCP servers
  tool_search  entry points   (GitHub, etc)
                    |              |
              +-----+--------------+
              |
        Tool Group Descriptors
        (knowledge/tools/*.md)
              |
        Unified KB Search
        (FTS5 + embeddings + RRF)
              |
        Dynamic tool loading
        via tool_search
```

**Core tools** (12): read_file, write_file, edit_file, list_dir, exec, web_search, web_fetch, spawn, check_subagents, kb, cron, tool_search. Always registered at init.

**Everything else** is discovered on demand through tool_search, which queries the KB `tools/` topic and dynamically loads matching tool definitions into the active ToolRegistry.

---

## What Remains — Two Phases

### Phase A: Wire What Exists (~50-100 LOC)

The individual pieces work. Connect them.

**A1. Wire entry-point plugins into AgentLoop**

In `_register_default_tools()`, after core tools:
```python
from picobot.agent.plugins import discover_tool_plugins
for tool_cls in discover_tool_plugins(disabled=self.config.plugins.disabled):
    self.tools.register(tool_cls())
```

Alternatively, for lazy loading: only generate descriptors at init, let tool_search load the actual tools on demand.

**A2. Wire MCP client into AgentLoop**

Read `config.tools.mcp_servers`, instantiate `MCPClientManager`, call `connect_all()` (lazy on first use), register proxy tools. Disconnect in `process_direct()` finally block.

```python
if self.config.tools.mcp_servers and MCP_AVAILABLE:
    self.mcp_manager = MCPClientManager(
        server_configs=self.config.tools.mcp_servers,
        security_config=self.config.tools.mcp_security,
    )
```

**A3. Complete ToolGroupRegistry.get_tool_schemas()**

Currently returns stubs. Needs to resolve real schemas by source:
- `source=mcp` → query MCPClientManager for live tool definitions
- `source=entry-point` → load from pip package entry point
- `source=builtin` → look up in existing ToolRegistry

**A4. Wire MCP bridge**

After MCP connect, call `sync_mcp_descriptors()` to write tool group descriptors to KB, making MCP tools discoverable via tool_search.

**A5. Read config at startup**

The config models (`MCPServerConfig`, `MCPSecurityConfig`, `PluginsConfig`) exist in schema.py but are never read by the CLI's AgentLoop instantiation. Pass them through.

### Phase B: Extract & Polish (when Phase A is proven)

**B1. Extract firecrawl to `picobot-firecrawl` plugin**

Ideal first extraction — zero coupling to picobot internals, already conditional on API key.

Changes to picobot:
- Delete `picobot/agent/tools/firecrawl.py`
- Remove 4-line conditional block from `loop.py`
- Remove `firecrawl-py` from dependencies
- Remove `FirecrawlConfig` from schema.py

New package: `picobot-firecrawl` with `picobot.tools` entry points + skill + descriptor.

**B2. Browser decision**

Choose one:
- Extract as `picobot-browser` entry-point plugin
- Drop built-in, recommend Playwright MCP server instead
- Keep as core optional dep (status quo)

Decision informed by how firecrawl extraction goes.

**B3. Toolset composition patterns (if needed)**

Port from PydanticAI concepts to ToolRegistry:
- `filtered(predicate)` — context-aware tool filtering
- `prefixed(prefix)` — namespace MCP tools
- `with_approval(check)` — gate destructive tools

~150 LOC. Only needed when tool count pushes past ~20. Skip if MCP allowlists + tool_search handle the load.

---

## Key Design Decisions (Resolved)

| Decision | Resolution | Source |
|---|---|---|
| Plugin dependency target | Plugins depend on `picobot` directly (not a separate picobot-core) | Defer picobot-core extraction until real need |
| MCP client library | FastMCP (part of official MCP SDK, no PydanticAI dep) | mcp-report |
| Config format | Claude Desktop-compatible JSON (`tools.mcpServers`) | mcp-report, report |
| Sub-agent MCP access | Shared MCPClientManager, filtered via ToolRegistry | mcp-report |
| Tool discovery mechanism | KB-unified search (tool groups as KB entries) | implementation-plan |
| Core tool list | 12 tools (fs, shell, web, kb, spawn, cron, tool_search) | report, slim-core |
| Marketplace | Defer until 2+ plugins exist. PyPI is the registry for now. | report |
| Hook/middleware system | Not building one. No demonstrated need. | report |
| MCP server mode | Defer. Nice-to-have, not blocking. | mcp-report |
| Embeddings dep | nomic[local] already integrated | implementation-plan |

## Security (MCP)

All from mcp-report, already implemented in MCPClientManager:

| Measure | Priority | Status |
|---|---|---|
| Tool description hashing (anti-rug-pull) | P0 | Implemented |
| Output size limits (25K tokens) | P0 | Implemented |
| Per-server tool allowlisting | P0 | Implemented |
| Output sandboxing (never in system prompt) | P1 | Implemented |
| MCP_AVAILABLE guard | P0 | Implemented |

## Config Format

```json
{
  "tools": {
    "mcp_servers": {
      "github": {
        "command": "npx",
        "args": ["-y", "@modelcontextprotocol/server-github"],
        "env": {"GITHUB_TOKEN": "..."}
      },
      "remote": {
        "url": "https://example.com/mcp",
        "headers": {"Authorization": "Bearer ..."}
      }
    },
    "mcp_security": {
      "allowed_tools": {"github": ["search_repositories", "get_file_contents"]},
      "output_max_tokens": 25000,
      "hash_tool_descriptions": true
    }
  },
  "plugins": {
    "disabled": ["some-plugin-name"]
  }
}
```

## Plugin Package Template

```
picobot-example/
  pyproject.toml          # entry points: picobot.tools, picobot.skills
  src/picobot_example/
    __init__.py
    tools.py              # Tool subclasses
    descriptor.md         # Tool group descriptor (copied to KB on install)
  skills/
    example/SKILL.md      # Teaches agent when/how to use these tools
  tests/
```

```toml
[project]
name = "picobot-example"
dependencies = ["picobot"]

[project.entry-points."picobot.tools"]
example_tool = "picobot_example.tools:ExampleTool"

[project.entry-points."picobot.skills"]
example = "picobot_example:skills/example"
```

## Testing

All test files already exist. Current suite: 340+ tests.

Key test files for plugin system:
- `tests/test_plugins.py` — entry-point discovery (8 tests)
- `tests/test_mcp_client.py` — MCP client + proxy (15 tests)
- `tests/test_tool_descriptors.py` — descriptor parsing
- `tests/test_tool_groups.py` — registry scan/resolve
- `tests/test_mcp_bridge.py` — MCP-to-descriptor generation
- `tests/test_tool_search.py` — tool search integration
- `tests/test_context_tool_groups.py` — context builder
- `tests/test_subagent_tool_search.py` — sub-agent isolation

## What Not to Build

- **picobot-core package** — premature extraction. Plugins depend on picobot directly.
- **Plugin marketplace / registry** — PyPI + `uv pip install` is sufficient. Revisit at 5+ plugins.
- **Plugin CLI** (`picobot plugin install/search/list`) — `uv pip install` works.
- **Plugin manifest format** — `pyproject.toml` entry points are the manifest.
- **Plugin sandboxing** — Python packages run with full permissions.
- **Hook/middleware system** — no demonstrated need.
- **MCP server mode** (`picobot serve-mcp`) — defer to Phase 9+.
- **Local directory plugins** — editable pip install (`uv pip install -e .`) covers the dev workflow.
- **Logit-level tool masking** — requires custom inference infrastructure we don't have.

## Open Questions

1. **Eager vs lazy plugin loading** — Register plugin tools at init (simple, always available) or only via tool_search (lower context cost)? Recommendation: eager by default, with `plugins.lazy` config list for opt-in lazy loading.

2. **KB-as-MCP-resources** — Should KB topics be exposed as MCP resources (read-only, URI-addressable) or tools (read/write)? Unresolved, deferred to server mode.

3. **NDJSON vs MCP** — Should MCP's Streamable HTTP replace picobot's NDJSON protocol, or coexist? Deferred.

4. **SkillsLoader extension** — Need to extend SkillsLoader to scan `picobot.skills` entry points for plugin-bundled skills (~30 LOC). Not yet built.

---

## Research Provenance

This plan consolidates findings from 10 research documents produced 2026-02-22 to 2026-02-25:

- **report.md** — Primary plugin architecture research (8 lines of enquiry). Proposed 3-layer system (entry points + MCP + skills). Benchmarked Claude Code, Codex CLI, PydanticAI, LangChain, Semantic Kernel, AutoGPT, smolagents.
- **mcp-report.md** — MCP-specific research (7 enquiries, confidence 0.88). Concluded MCP has won the protocol war (17K+ servers). Recommended FastMCP client, two-phase implementation (client then server). Detailed security analysis (tool poisoning, rug-pull, cross-server exploitation).
- **slim-core.md** — Tool extraction plan. Defined core vs extractable tools. Proposed picobot-core package (deferred) and GitHub marketplace (deferred). Detailed firecrawl extraction as proving ground.
- **implementation-plan.md** — Master 13-task plan unifying tool discovery with KB retrieval. FTS5 + embeddings + HyPE + RRF fusion. Most of this is now implemented.
- **testing.md** — Test guide for all 12 plugin system components. Test patterns for mocked entry points, mocked MCP servers, mocked embeddings.
- **plan.md** (old) — Original research brief defining 8 lines of enquiry.
- **mcp-plan.md** — MCP research brief defining 7 lines of enquiry.
- **anthropic-plugins.md** — Reference copy of Anthropic's Claude Code plugin SDK docs.
- **sources.md** — Bibliography for plugin research (50+ sources across 8 enquiry lines).
- **mcp-sources.md** — Bibliography for MCP research (62 sources across 7 enquiry lines).
