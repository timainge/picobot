# Enquiry 4: Nanobot's MCP Implementation — Can/Should Picobot Port or Diverge?

## Findings (JSON)

```json
{
  "sub_question": "What is nanobot's MCP implementation (added 2026-02-14) and can/should picobot port or diverge from it?",
  "confidence": 0.78,
  "satisfactorily_explored": false,
  "findings": [
    {
      "claim": "Nanobot (HKUDS) released MCP support in v0.1.4 on February 17, 2026. The implementation supports MCP custom auth headers, and MCP tools are automatically discovered and registered on startup alongside built-in tools.",
      "source_url": "https://github.com/HKUDS/nanobot/releases",
      "source_tier": "primary",
      "quote": "MCP tools are automatically discovered and registered on startup"
    },
    {
      "claim": "Nanobot's MCP implementation lives in agent/tools/mcp.py with an MCPToolManager class. The ToolRegistry (agent/tools/registry.py) handles unified registration, and AgentLoop (agent/loop.py lines 124-132) initializes MCP connections.",
      "source_url": "https://deepwiki.com/HKUDS/nanobot/1.2-key-features",
      "source_tier": "secondary",
      "quote": ""
    },
    {
      "claim": "Nanobot supports two MCP transports: stdio (for local processes via npx/uvx commands) and HTTP (for remote endpoints via SSE). The HTTP transport includes header-based authentication support.",
      "source_url": "https://deepwiki.com/HKUDS/nanobot/1.2-key-features",
      "source_tier": "secondary",
      "quote": ""
    },
    {
      "claim": "Nanobot's MCP configuration format is compatible with Claude Desktop / Cursor. Config is stored under tools.mcpServers in config.json, supporting both command-based (local) and url-based (remote) server definitions.",
      "source_url": "https://github.com/HKUDS/nanobot/blob/main/README.md",
      "source_tier": "primary",
      "quote": "config format is compatible with Claude Desktop / Cursor"
    },
    {
      "claim": "The MCP tool discovery workflow in nanobot is: AgentLoop reads config, MCPToolManager establishes transport, queries server for tools via MCP protocol, converts tools to OpenAI function schema format, and presents all tools to LLM in a single function calling interface.",
      "source_url": "https://deepwiki.com/HKUDS/nanobot/1.2-key-features",
      "source_tier": "secondary",
      "quote": ""
    },
    {
      "claim": "MCP tools in nanobot respect the same security constraints as built-in tools: workspace sandboxing, iteration limits (max 20), and channel access controls.",
      "source_url": "https://deepwiki.com/HKUDS/nanobot",
      "source_tier": "secondary",
      "quote": ""
    },
    {
      "claim": "Nanobot declares 'mcp>=1.0.0' as a dependency in pyproject.toml, using the official MCP Python SDK.",
      "source_url": "https://github.com/HKUDS/nanobot/blob/main/pyproject.toml",
      "source_tier": "primary",
      "quote": ""
    },
    {
      "claim": "Nanobot is approximately 4,000 lines of Python total (actual count: 3,656 lines). The MCP integration is a relatively small addition to this codebase, suggesting a lightweight implementation.",
      "source_url": "https://github.com/HKUDS/nanobot",
      "source_tier": "primary",
      "quote": ""
    },
    {
      "claim": "Nanobot only implements MCP client mode (consuming external MCP servers). There is no evidence of MCP server mode (exposing nanobot tools to external MCP clients).",
      "source_url": "https://deepwiki.com/HKUDS/nanobot",
      "source_tier": "secondary",
      "quote": ""
    }
  ],
  "gaps": [
    "Cannot inspect the actual source code of agent/tools/mcp.py — DeepWiki provides architecture summaries but not line-by-line code.",
    "Error handling and reconnection logic in nanobot's MCP implementation is unknown.",
    "Whether nanobot supports Streamable HTTP (vs. just SSE for HTTP transport) is unclear.",
    "No information on how nanobot handles MCP tool timeouts or server crashes.",
    "The exact schema conversion process (MCP schema to OpenAI function schema) details are not documented."
  ]
}
```

## Prose Findings

### Nanobot's MCP Architecture

Nanobot (HKUDS/nanobot) added MCP support in version 0.1.4, released on February 17, 2026. The implementation is client-only — nanobot can consume external MCP servers but does not expose its own tools as an MCP server. The architecture follows the same patterns seen across other agent frameworks: automatic tool discovery at startup, unified tool presentation to the LLM, and Claude Desktop-compatible configuration.

The key implementation component is `MCPToolManager` in `agent/tools/mcp.py`, which manages MCP server connections and tool discovery. During `AgentLoop` initialization (lines 124-132 of `agent/loop.py`), the loop reads MCP server configurations and establishes connections. Discovered tools are merged into the `ToolRegistry` (`agent/tools/registry.py`), and tool calls are routed to the appropriate MCP server during execution (lines 232-239 of `agent/loop.py`).

### Configuration and Compatibility

Nanobot's MCP configuration is stored in `config.json` under `tools.mcpServers`, using a format compatible with Claude Desktop and Cursor. This means users can copy MCP server configurations directly from any MCP server's README. The configuration supports two transport types:

- **Stdio**: For local MCP servers, specifying a `command` and `args` (e.g., `npx -y @modelcontextprotocol/server-filesystem /path`)
- **HTTP**: For remote servers, specifying a `url` and optional `headers` for authentication

### Dependency and SDK Usage

Nanobot depends on `mcp>=1.0.0` in its `pyproject.toml`, using the official MCP Python SDK. Given nanobot's total size of approximately 3,656 lines, the MCP integration is necessarily lightweight — likely a few hundred lines at most.

### Relevance to Picobot

Picobot's architecture has significant structural parallels with nanobot, making a port feasible:

| Aspect | Nanobot | Picobot |
|--------|---------|---------|
| Agent loop | `agent/loop.py` (AgentLoop) | `agent/loop.py` (process_direct) |
| Tool system | `agent/tools/registry.py` (ToolRegistry) | `agent/tools/` (tool implementations) |
| Config | `config/schema.py` (Pydantic) | `config/schema.py` (Pydantic) |
| MCP code | `agent/tools/mcp.py` | Does not exist yet |
| Total size | ~3,656 LOC | Larger (has KB, sub-agents, cron, etc.) |

The key architectural difference is that picobot has a more complex tool system with sub-agents, knowledge base, cron, and browser tools. Nanobot's MCP implementation likely does not handle these complexities.

### Port vs. Diverge Analysis

**Arguments for porting nanobot's approach:**
- Structural similarity means the integration pattern will map cleanly
- Claude Desktop-compatible config format is valuable for ecosystem compatibility
- The client-only approach is the natural first step
- Using the same `mcp>=1.0.0` dependency simplifies things

**Arguments for diverging:**
- Picobot should also implement server mode (exposing picobot tools via MCP), which nanobot does not do
- Picobot's sub-agent system creates unique requirements: should sub-agents have independent MCP server connections?
- Picobot's knowledge base could be exposed as MCP resources, not just tools
- Picobot's NDJSON protocol could benefit from MCP's Streamable HTTP transport
- Nanobot may only support SSE (deprecated), while picobot should target Streamable HTTP
- Picobot's security model (workspace sandboxing, tool annotations) may need deeper MCP integration than nanobot provides

**Recommendation:** Port the general pattern (MCPToolManager, config format, startup discovery) but diverge on: server mode implementation, Streamable HTTP support, sub-agent MCP isolation, KB-as-resources, and deeper security integration.

## Sources

### Accessed Sources

| Source | URL | Type |
|--------|-----|------|
| HKUDS/nanobot (GitHub) | https://github.com/HKUDS/nanobot | Primary |
| Nanobot README | https://github.com/HKUDS/nanobot/blob/main/README.md | Primary |
| Nanobot Releases | https://github.com/HKUDS/nanobot/releases | Primary |
| DeepWiki: Nanobot | https://deepwiki.com/HKUDS/nanobot | Secondary |
| DeepWiki: Nanobot Key Features | https://deepwiki.com/HKUDS/nanobot/1.2-key-features | Secondary |
| Nanobot pyproject.toml | https://github.com/HKUDS/nanobot/blob/main/pyproject.toml | Primary |
| Nanobot Roadmap Discussion | https://github.com/HKUDS/nanobot/discussions/431 | Primary |

### Cited Sources

| Source | URL |
|--------|-----|
| HKUDS/nanobot | https://github.com/HKUDS/nanobot |
| Nanobot Releases | https://github.com/HKUDS/nanobot/releases |
| DeepWiki: Nanobot Features | https://deepwiki.com/HKUDS/nanobot/1.2-key-features |

## Evaluation

**Confidence: 0.78** — Moderate confidence. The architectural overview is well-supported by DeepWiki documentation and the GitHub repository, but the actual source code of `mcp.py` was not inspectable. Key implementation details (error handling, exact transport support, schema conversion) remain undocumented.

**Coverage: Moderate.** Good overview of the architecture and configuration approach. Significant gaps around implementation details, error handling, and edge cases. The port-vs-diverge analysis is based on architectural reasoning rather than code-level analysis.
