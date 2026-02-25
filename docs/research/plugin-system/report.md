# Research Report: Lightweight Plugin System for AI Agent Framework

**Date**: 2026-02-22
**Lines of enquiry**: 8
**Sources**: See [sources.md](sources.md)

---

## Executive Summary

Picobot's core tools directory is accumulating use-case-specific tools (axe accessibility, browser automation for a11y) that bloat both the codebase and the agent's context window. This report examines how to externalize optional tools into a lightweight plugin system.

The industry has converged on two complementary patterns: (1) MCP as the universal protocol for external tool integration, and (2) native plugin systems for framework-specific extensions that go beyond tools (skills, hooks, context injection, agents). The recommendation for picobot is a layered approach: MCP client support as the primary extensibility mechanism for external tools, with a thin native plugin layer for picobot-specific extensions (skills, context, tool bundles).

---

## 1. Claude Code Plugin System

Claude Code's plugin system is the most comprehensive reference implementation in the AI coding agent space.

### Architecture

A plugin is a directory containing a `.claude-plugin/plugin.json` manifest and optional component directories:

```
my-plugin/
  .claude-plugin/plugin.json    # manifest (only name required)
  commands/                     # slash commands (.md files)
  agents/                       # sub-agent definitions (.md files)
  skills/                       # skill directories (name/SKILL.md)
  hooks/hooks.json              # event handlers
  .mcp.json                     # MCP server definitions
  .lsp.json                     # language server configs
  scripts/                      # hook/utility scripts
  settings.json                 # default settings
```

### Key Design Decisions

**Convention over configuration.** The manifest is optional. If omitted, Claude Code auto-discovers components in default directories and derives the plugin name from the directory name. This is a critical simplicity win.

**Component types span the full agent lifecycle.** Plugins can provide: slash commands (user-invocable shortcuts), sub-agents (specialized AI agents for delegation), skills (SKILL.md knowledge files that teach the agent capabilities), hooks (event handlers for 14+ lifecycle events like PreToolUse, PostToolUse, SessionStart), MCP servers (external tool connections), and LSP servers (code intelligence).

**Three installation scopes.** User scope (`~/.claude/settings.json`), project scope (`.claude/settings.json`, committed to git), and local scope (`.claude/settings.local.json`, gitignored). This enables team-shared plugins via version control.

**Plugin caching.** Marketplace plugins are copied to `~/.claude/plugins/cache/` for security and verification. Plugins cannot reference files outside their directory (path traversal prevention).

**Environment variable templating.** `${CLAUDE_PLUGIN_ROOT}` resolves to the plugin's absolute path, ensuring portability regardless of installation location.

### Context Management

Claude Code implemented "Tool Search" (January 2026) to address MCP tool context bloat. When tool descriptions exceed 10K tokens, tools are marked with `defer_loading: true`. The agent receives a Tool Search tool instead of all definitions. When it needs a tool, it searches by keyword (regex or BM25 mode), and 3-5 relevant tools (~3K tokens) get loaded per query. This reduced token overhead from ~77K to ~8.7K for 50+ tool setups (85% reduction) and improved accuracy from 49% to 74% on Opus 4.

### What Makes It Effective

1. Zero boilerplate: a single SKILL.md file is a valid plugin
2. No build step, no compilation, no registry approval
3. MCP integration is native, not bolted on
4. Hooks provide lifecycle extensibility beyond just tools
5. The manifest schema is additive (convention-first, configure when needed)
6. Tool Search solves the context bloat problem that would otherwise make plugins counterproductive

---

## 2. OpenAI Codex CLI

Codex CLI takes a deliberately simpler approach: it does not have a plugin system. Instead, it uses MCP as its sole extensibility mechanism.

### Architecture

Configuration lives in `config.toml` at `~/.codex/config.toml` (user-level) or `.codex/config.toml` (project-level). MCP servers are the only way to add tools:

```toml
[mcp_servers.my_tool]
command = "npx"
args = ["-y", "@company/mcp-server"]

[mcp_servers.my_tool.env]
API_KEY = "..."
```

Codex supports two server types: STDIO (local process) and streamable HTTP (remote). It provides granular tool control with `enabled_tools` (allowlist), `disabled_tools` (blocklist), and `tool_timeout_sec`.

### Key Insight

Codex's approach validates the "MCP-only" path: if your extensibility needs are primarily about adding tools that call external services, MCP alone may suffice. Codex does not need hooks, skills, agents, or other plugin components because its agent loop is simpler.

The limitation: Codex cannot extend agent behavior beyond tool definitions. There is no way to inject context, modify the system prompt, add event handlers, or provide knowledge files through MCP alone.

---

## 3. Other AI Agent Frameworks

### LangChain / LangGraph

LangChain provides two tool registration mechanisms:

- **@tool decorator**: Converts a Python function into a tool. Name comes from function name, description from docstring, schema from type hints. Minimal boilerplate.
- **BaseTool class**: For stateful tools needing initialization, dependency injection, or complex validation. Subclass with `_run()` and `_arun()` methods.

LangChain's ecosystem is the broadest, with hundreds of community-contributed tool integrations. However, tools are tightly coupled to the LangChain framework and its LCEL abstraction.

### Semantic Kernel (Microsoft)

SK's plugin system is the most enterprise-oriented:

- **@kernel_function decorator**: Marks class methods as AI-callable functions. Descriptions from docstrings, parameter info from type hints and `Annotated` types.
- **Plugin = group of functions**: Functions are grouped into named plugins, registered with the Kernel. This provides namespacing (`Lights.get_state`).
- **Three import methods**: Native code (Python classes), OpenAPI specifications, and MCP servers.
- **Plugin discovery**: The Kernel uses reflection to build semantic descriptions, which the AI uses for function selection.

SK explicitly recommends no more than 20 tools per API call, ideally under 10, citing degraded selection accuracy beyond that threshold.

### AutoGPT Forge

AutoGPT replaced its legacy plugin system with a component-based architecture:

- **Components inherit from AgentComponent** and implement protocols (interfaces).
- **Protocols define capabilities**: commands, messages, context provision.
- **Ordering**: Each protocol is handled in a specific order defined by the agent.
- **Dependency injection**: Components receive other components through constructors.

The shift from plugins to components reflects a common pattern: monolithic plugin APIs get replaced by composable, protocol-based systems.

### PydanticAI

PydanticAI introduces the most sophisticated tool composition system through Toolsets:

- **FunctionToolset**: Bundle tools defined via `@toolset.tool` decorator or `add_function()`.
- **Wrapper toolsets**: `PrefixedToolset` (namespace), `FilteredToolset` (dynamic exclusion), `PreparedToolset` (modify definitions per step), `ApprovalRequiredToolset` (human-in-the-loop).
- **Dynamic toolsets**: Functions returning toolsets based on runtime context (deps, state).
- **MCP integration**: `MCPServer` and `FastMCPToolset` expose MCP server tools as native agent tools.
- **Composition**: Toolsets chain: `toolset.prefixed('weather').filtered(...).prepared(...)`

This is the closest existing design to what picobot could adopt for its tool registry.

### smolagents (HuggingFace)

Minimal and Pythonic:

- **@tool decorator**: Function name, docstring, type hints define the tool schema.
- **Tool class**: Subclass with `name`, `description`, `inputs` attributes.
- **Hub sharing**: Tools can be published to and installed from HuggingFace Hub.
- **Cross-framework**: Can import LangChain tools directly.

smolagents demonstrates that the simplest possible tool interface (decorated function with docstring) is sufficient for capable agents.

### Common Patterns Across Frameworks

| Pattern | Used By |
|---------|---------|
| Function decorator for tool registration | LangChain, SK, PydanticAI, smolagents, OpenAI SDK |
| Class-based tools for stateful operations | LangChain, SK, AutoGPT, picobot (current) |
| JSON Schema for parameters | All frameworks |
| Docstring as tool description | All frameworks |
| Namespaced plugin groups | SK, PydanticAI, Claude Code |
| MCP as tool source | SK, PydanticAI, Codex, Claude Code |
| Dynamic tool filtering | PydanticAI, Manus, Claude Code |

---

## 4. Minimal Viable Plugin System for Picobot

### Current Architecture

Picobot tools are Python classes inheriting from `Tool(ABC)` with:
- `name` property (string)
- `description` property (string)
- `parameters` property (JSON Schema dict)
- `execute(**kwargs)` async method
- `validate_params()` for schema validation
- `to_schema()` for OpenAI function format

Tools are registered in `ToolRegistry` (dict of name -> Tool). Registration happens in `AgentLoop._register_default_tools()`, which is a hardcoded list of imports and instantiations. Skills are separate (SKILL.md files in workspace, loaded by SkillsLoader).

### Proposed Design: Three-Layer Plugin System

**Layer 1: Tool Plugins (Python packages)**

The simplest extension point. A tool plugin is a Python package that exposes `Tool` subclasses via entry points:

```toml
# In plugin's pyproject.toml
[project.entry-points."picobot.tools"]
axe = "picobot_axe:AxeAccessibilityTool"
lighthouse = "picobot_axe:LighthouseTool"
```

Discovery at runtime:
```python
from importlib.metadata import entry_points

def discover_tool_plugins():
    eps = entry_points(group="picobot.tools")
    tools = []
    for ep in eps:
        tool_class = ep.load()
        tools.append(tool_class)
    return tools
```

Registration in the loop:
```python
def _register_default_tools(self):
    # ... existing core tools ...

    # Discover and register plugin tools
    for tool_class in discover_tool_plugins():
        try:
            tool = tool_class()  # or tool_class(config=self.config)
            self.tools.register(tool)
        except Exception as e:
            logger.warning(f"Failed to load plugin tool {tool_class}: {e}")
```

**Layer 2: MCP Client (external tools)**

MCP servers configured in `config.json` expose tools through the standard protocol. The MCP client translates MCP tool definitions into picobot's `Tool` interface:

```python
class MCPToolProxy(Tool):
    """Wraps an MCP server tool as a picobot Tool."""
    def __init__(self, server_name, tool_def):
        self._name = f"mcp_{server_name}_{tool_def.name}"
        self._description = tool_def.description
        self._parameters = tool_def.inputSchema
        self._client = ...  # MCP client connection

    async def execute(self, **kwargs):
        return await self._client.call_tool(self._name, kwargs)
```

**Layer 3: Skill Plugins (knowledge + context)**

Skills are already external (SKILL.md files in workspace). A plugin package can include skills alongside tools:

```
picobot-a11y/
  pyproject.toml
  picobot_a11y/
    __init__.py
    axe_tool.py          # Tool subclass
    lighthouse_tool.py   # Tool subclass
  skills/
    accessibility/
      SKILL.md           # Teaching the agent how to use a11y tools
```

The plugin's `pyproject.toml` declares both tool entry points and a skill directory:
```toml
[project.entry-points."picobot.tools"]
axe = "picobot_a11y:AxeAccessibilityTool"

[project.entry-points."picobot.skills"]
accessibility = "picobot_a11y:skills/accessibility"
```

### What Gets Extracted from Core

Candidates for extraction to plugins:
- **axe/accessibility tools** -> `picobot-a11y` plugin
- **browser tool** -> optional dependency (keep as core-optional, not a separate plugin, since sub-agents use it)
- **firecrawl tools** -> `picobot-firecrawl` plugin (already conditionally loaded)

Core tools that should stay:
- filesystem (read, write, edit, list_dir)
- shell (exec)
- web (search, fetch)
- knowledge (kb)
- spawn + check_subagents
- cron

### Configuration

```json
{
  "plugins": {
    "enabled": ["picobot-a11y", "picobot-firecrawl"],
    "disabled": [],
    "mcp_servers": {
      "github": {
        "command": "npx",
        "args": ["-y", "@modelcontextprotocol/server-github"]
      }
    }
  }
}
```

---

## 5. Context Impact of Plugins

### The Problem

Each tool adds ~100-300 tokens to the system prompt (name, description, parameter schema). With 10 core tools, that is ~2K tokens. Adding 20 plugin tools pushes to ~6K tokens. With MCP servers exposing 50+ tools, context can exceed 70K tokens before any conversation begins.

Semantic Kernel's guidance states: use no more than 20 tools per API call, ideally under 10, as accuracy degrades beyond that.

Manus's engineering team found that dynamically adding or removing tools mid-iteration invalidates KV-cache, causing a 10x cost increase (cached tokens at $0.30/MTok vs uncached at $3.00/MTok). Their recommendation: mask tool availability at the logit level rather than modifying tool definitions.

### Strategies for Picobot

**Strategy 1: Lazy tool registration (recommended for MVP)**

Only register tools that are relevant to the current context. During `_register_default_tools()`, check plugin metadata for activation conditions:

```python
class ToolPlugin:
    name: str
    tools: list[type[Tool]]
    activate_when: str  # "always", "browser_available", "config_enabled"
    context_keywords: list[str]  # for keyword-based activation
```

**Strategy 2: Tool search (recommended for scale)**

Implement Claude Code's approach: when total tool description tokens exceed a threshold (e.g., 10K), replace plugin tool definitions with a single `tool_search` meta-tool. The agent searches for tools by keyword, and matching tools are loaded into context on demand.

**Strategy 3: Per-sub-agent tool filtering (already partially implemented)**

Sub-agents at depth > 0 already get filtered tool sets (no spawn/cron). Extend this to filter out plugin tools irrelevant to the sub-agent's task:

```python
def get_tools_for_depth(self, depth: int, task_keywords: list[str]):
    tools = self._core_tools.copy()
    if depth < self.max_depth:
        tools.update(self._filtered_plugin_tools(task_keywords))
    return tools
```

**Strategy 4: Skill-based progressive disclosure (already implemented)**

Skills already use progressive loading: only always-loaded skills get full content in the system prompt. Other skills show a summary; the agent reads the full SKILL.md via `read_file` when needed. Plugin skills should follow the same pattern.

### Recommendation

Start with Strategy 1 (lazy registration based on config). Plan for Strategy 2 (tool search) as the number of available plugins grows beyond ~20 tools. Strategies 3 and 4 are already partially in place.

---

## 6. MCP as Plugin Protocol

### Arguments For MCP-as-Plugin-System

**Ecosystem.** MCP has 97M+ monthly SDK downloads, 10K+ active servers, and first-class support in Claude, ChatGPT, Cursor, Gemini, VS Code, and more. By December 2025, it was donated to the Linux Foundation's Agentic AI Foundation with co-founders Anthropic, Block, and OpenAI. The ecosystem is enormous and growing.

**Standardization.** One protocol, any tool. An MCP server written for Claude Code works with Codex, Cursor, and (with picobot MCP client support) picobot. No lock-in.

**Dynamic discovery.** Agents can inspect available tools at runtime without hardcoding.

**Security model.** OAuth 2.1, scoped permissions, server-side execution protecting credentials.

**Community tools.** GitHub MCP server, Slack, Notion, databases, file systems -- hundreds of pre-built servers ready to use.

### Arguments Against MCP-as-Only-Plugin-System

**MCP only provides tools (and resources/prompts).** It cannot inject context into the system prompt, register event hooks, provide skill files, or modify agent behavior. For picobot, plugins that teach the agent new capabilities (skills) or respond to lifecycle events (hooks) require something beyond MCP.

**Operational overhead.** Each MCP server is a separate process. Managing 10+ servers means managing 10+ processes, their logs, their crashes, their restarts. For a lightweight agent, this is heavy.

**Latency.** Every MCP tool call involves JSON-RPC serialization, IPC (stdio or HTTP), and deserialization. For high-frequency tools (filesystem, shell), native Python calls are faster.

**Security immaturity.** Community-contributed servers may lack authentication. Tool poisoning (malicious descriptions) and cross-server shadowing are documented attack vectors.

**Context cost.** MCP servers expose all their tools by default. Without Tool Search-style lazy loading, a single GitHub MCP server consumes ~25% of the context window.

### Recommendation

Use MCP as the primary mechanism for external/third-party tool integration. Do not use MCP as the only plugin mechanism. Keep a thin native plugin layer for:
- Bundling tools with their skills (teaching the agent how to use them)
- Lifecycle hooks
- Context injection
- Tools that need deep integration with picobot internals (filesystem with PathGuard, spawn with depth tracking)

---

## 7. Discovery and Distribution

### Python Entry Points (Recommended)

The standard Python approach and the recommended pattern for picobot:

```toml
# Plugin pyproject.toml
[project.entry-points."picobot.tools"]
my_tool = "my_plugin:MyTool"
```

**Pros:** Standard Python packaging, works with pip/uv, discoverable at runtime via `importlib.metadata.entry_points()`, no custom registry needed.

**Cons:** Requires the plugin to be an installable Python package.

### Local Directory Plugins

For development and project-specific plugins:

```json
{
  "plugins": {
    "local_dirs": ["./plugins/my-custom-tool"]
  }
}
```

The plugin directory contains a `plugin.json` (or `pyproject.toml`) and Python modules. Picobot adds the directory to `sys.path` and imports tool classes.

**Pros:** No packaging step, fast iteration, project-specific.

**Cons:** Not shareable, not versioned (unless in the project's git repo).

### Git Repository Plugins

For sharing without a registry:

```json
{
  "plugins": {
    "git": ["https://github.com/user/picobot-my-tool.git"]
  }
}
```

`picobot plugin install` clones the repo and installs it.

**Pros:** No registry needed, version pinning via tags/commits.

**Cons:** Requires git, slower than pip install.

### MCP Server Registry

For MCP-based tools, the GitHub MCP Registry (launched 2025) provides discovery with one-click installation. Picobot could reference MCP servers by registry name:

```json
{
  "mcp_servers": {
    "github": "@modelcontextprotocol/server-github"
  }
}
```

### Recommended Distribution Strategy

1. **Primary**: pip/uv installable packages with entry points (`uv pip install picobot-a11y`)
2. **Development**: Local directory plugins for project-specific tools
3. **MCP tools**: Configuration-based (config.json mcp_servers section)
4. **Future**: Git-based installation for community plugins without PyPI publishing

---

## 8. Counter-Perspective: Is a Plugin System Premature?

### The Case for "Just Use MCP"

Picobot has 13 tool files in `picobot/agent/tools/`. Of these, the candidates for extraction are arguably just 2-3 (axe, firecrawl, potentially browser). The core tools (filesystem, shell, web, kb, spawn, cron) are universal and should stay.

MCP client support (Phase 8 on the roadmap) would solve the immediate problem: users who need GitHub integration, database access, or specialized APIs configure an MCP server. No custom plugin system needed.

The "just use MCP" approach:
1. Add MCP client to picobot (planned for Phase 8)
2. Move firecrawl to an MCP server (it already has one: `@anthropic/mcp-server-firecrawl`)
3. Move axe/a11y tools to an MCP server or just remove them from core
4. Users configure MCP servers in `config.json` for any additional tools they need

This avoids building: plugin discovery, plugin installation CLI, plugin manifest parsing, plugin dependency resolution, plugin versioning, plugin marketplace.

### The Case Against "Just MCP"

1. **Skills cannot be delivered via MCP.** Teaching the agent how to use tools (SKILL.md) requires filesystem access to the workspace. MCP's "prompts" feature is not equivalent -- it provides prompt templates, not progressive knowledge injection.

2. **Hooks cannot be delivered via MCP.** Event handlers (PostToolUse, SessionStart) that modify agent behavior require framework integration.

3. **Context injection cannot be delivered via MCP.** Plugins that add context to the system prompt (like a project-specific IDENTITY.md overlay) require framework hooks.

4. **Tool bundling matters.** An a11y plugin is not just 2 tools -- it is 2 tools + a skill that teaches the agent WCAG patterns + a hook that checks accessibility after file writes. MCP can only deliver the tools.

5. **Python-native tools are faster.** PathGuard integration, workspace awareness, and picobot internals access require native Python, not IPC over JSON-RPC.

### The Pragmatic Middle Ground

The minimal viable approach that avoids over-engineering:

**Phase A (now, with MCP client work in Phase 8):**
- Add MCP client support to picobot
- Move firecrawl to MCP server configuration
- Move axe/a11y tools to a separate pip package (`picobot-a11y`) with entry point registration
- Add entry point discovery to `_register_default_tools()`
- Total new code: ~50-100 lines in loop.py + registry.py

**Phase B (when there are 5+ community plugins):**
- Add `picobot plugin install` CLI command
- Add local directory plugin support
- Add plugin configuration section to config.json
- Add Tool Search for context management

**Phase C (when there is a community):**
- Plugin marketplace (git-based, no central registry)
- Plugin hooks (lifecycle events)
- Plugin settings overlay

This phased approach means picobot gets plugin-like extensibility immediately (Phase A is ~1 day of work) without building infrastructure nobody needs yet.

---

## 9. Framework-Adoption Recommendations (from cross-cutting research)

The [framework-adoption report](../framework-adoption/report.md) evaluated PydanticAI and alternatives, concluding with **Strategy E: Layered Adoption**. Several recommendations directly inform the plugin system design:

### FastMCP as MCP Client Library (Strategy E, Phase 1)

The framework-adoption research confirms **FastMCP** (`pip install fastmcp`) as the recommended MCP client library. It is a fully independent package with no PydanticAI dependency, now part of the official MCP SDK. This aligns with this report's MCP client recommendation in Section 6 and reduces the MCP client implementation from 400-600 LOC (raw protocol) to ~300-500 LOC.

FastMCP supports the **Claude Desktop-compatible JSON config format** (`load_mcp_servers()`), which means picobot's `config.json` MCP server definitions can use the same format as Claude Desktop, Codex CLI, and PydanticAI — maximizing config portability across tools.

### Port Toolset Composition Patterns (Strategy E, Phase 3)

PydanticAI's toolset system is its most distinctive feature and directly addresses the context bloat problem identified in Section 5 of this report. However, these toolsets are tightly coupled to PydanticAI's `RunContext` and cannot be used independently. The framework-adoption report recommends **porting the design patterns** to picobot's `ToolRegistry` natively (~150-200 LOC):

| PydanticAI Pattern | Picobot Implementation | Plugin System Relevance |
|-------------------|----------------------|------------------------|
| `FilteredToolset` | `ToolRegistry.filtered(predicate)` | Essential for plugin tool context management — filter out irrelevant plugin tools per-iteration |
| `PrefixedToolset` | `ToolRegistry.prefixed(prefix)` | Critical for MCP tools — namespace `mcp:github:*` to prevent collisions with native tools |
| `ApprovalRequiredToolset` | `ToolRegistry.with_approval(check)` | Gate destructive MCP and plugin tools behind user confirmation |
| `PreparedToolset` | Per-iteration tool definition modification | Dynamic tool descriptions based on conversation context |
| `WrapperToolset` | Execution wrapping (logging, metrics) | OTel instrumentation of plugin/MCP tool calls |

These patterns are a prerequisite for scaling the plugin system beyond ~10-15 tools. Without filtered/prefixed toolsets, MCP servers with many tools (e.g. GitHub MCP exposes 20+ tools) will bloat the context window as described in Section 5.

This approach delivers PydanticAI-quality tool composition at ~150-200 LOC without the framework dependency, and integrates naturally with the entry point plugin system and MCP client proposed in this report.

### Sub-Agent Tool Consistency (PydanticAI Sub-Agent Path Rejected)

The framework-adoption report's Phase 4 suggested evaluating PydanticAI Agent for sub-agents only, arguing that sub-agents have simpler loop requirements. **This option is not being pursued.** Picobot requires consistent mechanisms across top-level and sub-agents for:

- **Knowledge**: Both levels use the same KB tool with the same progressive retrieval
- **Tools**: Both levels use the same ToolRegistry with depth-based filtering (existing `get_tools_for_depth`)
- **State management**: Both levels use the same session management and budget tracking
- **Tracing**: Both levels produce the same OTel span structure (see [OTel report](../opentelemetry/report.md) Section 6)

Using PydanticAI for sub-agents would create a split-brain architecture where sub-agents have different tool registration, different execution semantics, different error handling, and no access to picobot's budget compression or stuck detection. The per-sub-agent tool filtering described in Section 5 (Strategy 3) works precisely because sub-agents and top-level agents share the same `ToolRegistry` interface.

The native toolset composition patterns (Filtered, Prefixed, Approval) replace the value PydanticAI sub-agents would have provided, while maintaining the consistency that picobot's architecture requires.

### Implementation Options for Plugin Tool Management

The framework-adoption research surfaces three viable approaches to managing plugin tools at scale:

| Option | Description | When to Use |
|--------|-------------|-------------|
| **A: Lazy registration + filtering (recommended MVP)** | Entry point discovery + `ToolRegistry.filtered()` to include only relevant plugin tools per context | Phase 8 (now), <20 total tools |
| **B: Tool Search meta-tool** | Claude Code-style deferred loading — replace 50+ tool defs with a single search tool | Phase B, when MCP servers push past 20+ tools |
| **C: Logit-level masking** | Manus-style approach — keep all tools in context but mask unavailable ones at generation time | Not recommended for picobot (requires custom inference infrastructure) |

Option A is the immediate path. Option B is the scaling path. Option C is noted for completeness but requires inference-level control picobot doesn't have.

---

## Design Recommendation

### The Picobot Plugin Architecture

```
                    +------------------+
                    |   Agent Loop     |
                    |                  |
                    | _register_tools()|
                    +--------+---------+
                             |
              +--------------+--------------+
              |              |              |
     +--------v---+  +------v------+  +----v--------+
     | Core Tools |  | Entry Point |  | MCP Client  |
     | (builtin)  |  | Plugins     |  | (protocol)  |
     +------------+  +------+------+  +------+------+
                            |                |
                    +-------v-------+  +-----v--------+
                    | picobot-a11y  |  | GitHub MCP   |
                    | picobot-crawl |  | Slack MCP    |
                    | picobot-rpa   |  | DB MCP       |
                    +---------------+  +--------------+
```

### Immediate Actions (Phase 8)

1. **Add `importlib.metadata.entry_points()` discovery** to `_register_default_tools()` in `loop.py`. ~20 lines of code.

2. **Add MCP client support via FastMCP** (independent package, `pip install fastmcp`). Use Claude Desktop-compatible JSON config format for MCP server definitions. Translate MCP tool definitions into picobot `Tool` instances with `mcp:` prefix. See [framework-adoption report](../framework-adoption/report.md) Strategy E Phase 1.

3. **Port toolset composition patterns** to `ToolRegistry`: `filtered(predicate)`, `prefixed(prefix)`, `with_approval(check)`. ~150-200 LOC. These are essential for MCP tool namespace management and plugin tool context filtering. See [framework-adoption report](../framework-adoption/report.md) Strategy E Phase 3.

4. **Extract firecrawl** to `picobot-firecrawl` pip package with entry point. Remove conditional import from `loop.py`.

5. **Extract axe/a11y tools** (if they exist in skills/) to `picobot-a11y` pip package.

6. **Add `plugins` section to config schema**:
   ```python
   class PluginsConfig(BaseModel):
       disabled: list[str] = Field(default_factory=list)  # entry point names to skip
       mcp_servers: dict[str, MCPServerConfig] = Field(default_factory=dict)
   ```

### Plugin Package Template

```
picobot-example/
  pyproject.toml
  picobot_example/
    __init__.py
    tools.py          # Tool subclasses
  skills/
    example/
      SKILL.md        # Agent knowledge
  README.md
```

```toml
# pyproject.toml
[project]
name = "picobot-example"
version = "0.1.0"
dependencies = ["picobot"]

[project.entry-points."picobot.tools"]
example_tool = "picobot_example.tools:ExampleTool"

[project.entry-points."picobot.skills"]
example = "picobot_example:skills/example"
```

### What Not to Build

- **Plugin marketplace / registry.** PyPI is the registry. `uv pip install` is the installer.
- **Plugin manifest format.** `pyproject.toml` entry points are the manifest.
- **Plugin sandboxing.** Python packages run with full permissions. Accept this.
- **Plugin versioning / dependency resolution.** pip/uv handle this.
- **Custom plugin CLI.** `uv pip install picobot-a11y` is sufficient for Phase A.
- **Hook system for plugins.** Not until there is demonstrated need (Phase C).

### Compatibility

This design is compatible with but not a replica of Claude Code's plugin system. Claude Code plugins are directory-based with JSON manifests; picobot plugins are pip packages with entry points. The overlap is in MCP server configuration, which uses the same format.

Full Claude Code plugin compatibility is not a goal: picobot is a Python framework, not a TypeScript TUI. The audiences and constraints differ.

---

## Summary Table

| Approach | Complexity | Ecosystem | Context Impact | When to Use |
|----------|-----------|-----------|----------------|-------------|
| Core tools only | None | None | Fixed ~2K tokens | Current state |
| Entry point plugins | Low (~50 LOC) | PyPI | +100-300 tokens/tool | Phase 8 (now) |
| MCP client | Medium (~500 LOC) | Huge (10K+ servers) | Needs Tool Search | Phase 8 (now) |
| Local dir plugins | Low (~100 LOC) | Project-local | Same as entry points | Phase B |
| Full plugin system (hooks, marketplace) | High (~2K LOC) | Custom | Managed | Phase C (if ever) |
| Claude Code replication | Very High | Claude Code | Full | Not recommended |
| Toolset composition (ported from PydanticAI patterns) | Low (~150 LOC) | PydanticAI-inspired | Filtered/Prefixed reduces bloat | Phase 8 (with plugin system) |
