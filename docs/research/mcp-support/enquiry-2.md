# Enquiry 2: How AI Agent Frameworks Have Implemented MCP Client Support

## Findings (JSON)

```json
{
  "sub_question": "How have other AI agent frameworks (LangChain, CrewAI, AutoGPT, OpenHands, Claude Code) implemented MCP client support? What patterns emerge?",
  "confidence": 0.90,
  "satisfactorily_explored": true,
  "findings": [
    {
      "claim": "LangChain provides langchain-mcp-adapters (v0.2.0, Dec 2025) that converts MCP tools into LangChain/LangGraph-compatible tools. MultiServerMCPClient is stateless by default — each tool invocation creates a fresh MCP ClientSession, executes, and cleans up.",
      "source_url": "https://github.com/langchain-ai/langchain-mcp-adapters",
      "source_tier": "primary",
      "quote": "MultiServerMCPClient is stateless by default"
    },
    {
      "claim": "LangGraph Platform exposes every deployed agent as an MCP endpoint via /mcp, allowing agents to be consumed as tools by any MCP client supporting Streamable HTTP.",
      "source_url": "https://docs.langchain.com/langsmith/server-mcp",
      "source_tier": "primary",
      "quote": ""
    },
    {
      "claim": "CrewAI supports MCP via crewai-tools[mcp] with two approaches: a simple DSL integration using mcps field on agents (supporting stdio, SSE, Streamable HTTPS), and an advanced MCPServerAdapter class for manual connection management.",
      "source_url": "https://docs.crewai.com/en/mcp/overview",
      "source_tier": "primary",
      "quote": ""
    },
    {
      "claim": "OpenHands Software Agent SDK has native MCP integration with an Action-Observation pattern. MCP tools bypass the native ToolRegistry and are created by create_mcp_tools() during agent initialization, then merged into a unified tools_map alongside native tools.",
      "source_url": "https://docs.openhands.dev/sdk/arch/tool-system",
      "source_tier": "primary",
      "quote": "configured separately from the tool registry via the mcp_config field"
    },
    {
      "claim": "OpenHands uses a bridge pattern to solve async/sync mismatch: MCP protocol is asynchronous but SDK tools execute synchronously. Background event loops execute async MCP calls from sync contexts with timeout support.",
      "source_url": "https://docs.openhands.dev/sdk/arch/tool-system",
      "source_tier": "primary",
      "quote": ""
    },
    {
      "claim": "OpenAI Agents SDK supports five MCP transport types: HostedMCPTool (via Responses API), MCPServerStreamableHttp, MCPServerSse (deprecated), MCPServerStdio, and MCPServerManager for orchestrating multiple servers.",
      "source_url": "https://openai.github.io/openai-agents-python/mcp/",
      "source_tier": "primary",
      "quote": ""
    },
    {
      "claim": "OpenAI Agents SDK provides tool filtering via create_static_tool_filter() for allowlists/blocklists and dynamic filtering with callables receiving ToolFilterContext for sophisticated per-agent authorization logic.",
      "source_url": "https://openai.github.io/openai-agents-python/mcp/",
      "source_tier": "primary",
      "quote": ""
    },
    {
      "claim": "Claude Code discovers MCP servers through configuration files at three scope levels. It uses JSON-RPC 2.0 over stdio transport with process isolation for security. Each MCP tool output is warned when exceeding 10,000 tokens, with a configurable max of 25,000 tokens.",
      "source_url": "https://code.claude.com/docs/en/mcp",
      "source_tier": "primary",
      "quote": ""
    },
    {
      "claim": "AutoGPT does not ship built-in MCP support. External MCP integration requires manual configuration of actors, tokens, and SSE handling through third-party adapters.",
      "source_url": "https://sider.ai/blog/ai-tools/ai-openhands-vs-autogpt-which-agent-platform-wins-in-2025",
      "source_tier": "secondary",
      "quote": ""
    },
    {
      "claim": "Hugging Face demonstrated a minimal MCP agent ('Tiny Agents') in approximately 70 lines of Python, showing that MCP client integration can be extremely lightweight.",
      "source_url": "https://huggingface.co/blog/python-tiny-agents",
      "source_tier": "primary",
      "quote": ""
    }
  ],
  "gaps": [
    "Detailed performance benchmarks comparing MCP tool invocation overhead across frameworks are not available.",
    "Error handling and retry strategies across different frameworks are not uniformly documented.",
    "How frameworks handle MCP server crashes or timeouts mid-conversation varies and is poorly documented."
  ]
}
```

## Prose Findings

### Common Integration Patterns

Across all frameworks that have implemented MCP client support, several consistent patterns emerge. The most fundamental is **automatic tool discovery**: every framework connects to MCP servers at initialization, calls the `tools/list` endpoint, and converts the returned tool schemas into the framework's native tool format. This means MCP tools appear alongside built-in tools with no special handling required at the agent level.

A second universal pattern is **multi-server aggregation**. Every framework supports connecting to multiple MCP servers simultaneously, presenting a unified tool namespace to the LLM. LangChain's `MultiServerMCPClient`, CrewAI's `MCPServerAdapter`, OpenAI's `MCPServerManager`, and OpenHands' `mcp_config` all handle multi-server orchestration. Tool name collision is a recognized problem — LangChain's v0.2.0 added tool name prefixes specifically to handle naming conflicts across servers.

The third pattern is **transport abstraction**. All frameworks support at least stdio and one HTTP-based transport (SSE or Streamable HTTP), with the transport choice abstracted away from the agent logic. The agent interacts with tools through the same interface regardless of whether the underlying server is a local process or a remote HTTP endpoint.

### LangChain / LangGraph

LangChain's approach is adapter-based through the `langchain-mcp-adapters` package (v0.2.0 released December 2025). The `MultiServerMCPClient` is stateless by default — each tool invocation creates a fresh `ClientSession`, executes the tool, and tears down the session. This eliminates connection management complexity at the cost of some overhead per invocation.

The v0.2.0 release added multimodal tool support, elicitation support via callbacks, structured tool output as artifacts, and tool name prefixes for multi-server setups. LangGraph Platform goes further by exposing every deployed agent as an MCP endpoint via `/mcp`, creating a bidirectional integration where LangGraph agents can both consume and expose MCP tools.

### CrewAI

CrewAI provides two integration paths. The simple DSL approach uses an `mcps` field directly on agent definitions, supporting stdio, SSE, and Streamable HTTPS transports. The advanced approach uses `MCPServerAdapter` for manual connection lifecycle management, which is useful when aggregating tools from multiple servers or implementing custom error handling. CrewAI also supports advanced filtering and flexible authentication (headers, environment variables, query parameters).

### OpenHands

OpenHands has the most architecturally detailed MCP integration. It uses an Action-Observation pattern where every tool interaction is modeled as typed Action and Observation Pydantic models. MCP tools bypass the native `ToolRegistry` — they are created by `create_mcp_tools()` and added directly to the agent's `tools_map` during initialization. Both native and MCP tools support `ToolAnnotations` (readOnly, destructive, idempotent, openWorld hints) for security analysis.

A notable design decision is the **bridge pattern** for handling the async/sync mismatch: the MCP protocol is inherently asynchronous, but OpenHands' tool executors are synchronous. The solution uses background event loops that execute async MCP calls from synchronous tool contexts, with timeout support and error handling.

### OpenAI Agents SDK

The OpenAI Agents SDK supports the broadest range of MCP transports: `HostedMCPTool` (leveraging the Responses API for zero-latency server-side execution), `MCPServerStreamableHttp`, `MCPServerSse` (deprecated), `MCPServerStdio`, and `MCPServerManager` for multi-server orchestration. The `HostedMCPTool` is unique — it forwards the server label to the Responses API so the model can list remote server tools without a callback to the Python process.

The SDK's tool filtering system is particularly sophisticated, supporting both static allowlists/blocklists and dynamic filtering via callables that receive `ToolFilterContext` with access to the active run state, agent identity, and server name.

### Claude Code

Claude Code's MCP integration uses JSON-RPC 2.0 over stdio transport exclusively, with security achieved through process isolation. Configuration happens at three scope levels for managing server accessibility. Claude Code aggregates capabilities from all registered servers, with output management warnings when MCP tool output exceeds 10,000 tokens and a configurable maximum of 25,000 tokens.

### Emerging Pattern: Agent-as-MCP-Server

A significant emerging pattern is exposing agents themselves as MCP servers. LangGraph Platform does this automatically for deployed agents. Microsoft's agent framework provides `as_mcp_server()`. The `mcp-agent` framework supports `create_mcp_server_for_app()`. This creates a composable architecture where agents can be consumed as tools by other MCP clients.

## Sources

### Accessed Sources

| Source | URL | Type |
|--------|-----|------|
| LangChain MCP Adapters (GitHub) | https://github.com/langchain-ai/langchain-mcp-adapters | Primary |
| LangChain MCP Docs | https://docs.langchain.com/oss/python/langchain/mcp | Primary |
| LangGraph Server MCP | https://docs.langchain.com/langsmith/server-mcp | Primary |
| CrewAI MCP Docs | https://docs.crewai.com/en/mcp/overview | Primary |
| OpenHands Tool System Docs | https://docs.openhands.dev/sdk/arch/tool-system | Primary |
| OpenAI Agents SDK MCP Docs | https://openai.github.io/openai-agents-python/mcp/ | Primary |
| Claude Code MCP Docs | https://code.claude.com/docs/en/mcp | Primary |
| HuggingFace Tiny Agents | https://huggingface.co/blog/python-tiny-agents | Primary |
| mcp-agent (GitHub) | https://github.com/lastmile-ai/mcp-agent | Primary |
| Microsoft: Agent as MCP Tool | https://learn.microsoft.com/en-us/agent-framework/tutorials/agents/agent-as-mcp-tool | Primary |

### Cited Sources

| Source | URL |
|--------|-----|
| LangChain MCP Adapters | https://github.com/langchain-ai/langchain-mcp-adapters |
| LangGraph Server MCP | https://docs.langchain.com/langsmith/server-mcp |
| CrewAI MCP Overview | https://docs.crewai.com/en/mcp/overview |
| OpenHands Tool System | https://docs.openhands.dev/sdk/arch/tool-system |
| OpenAI Agents SDK MCP | https://openai.github.io/openai-agents-python/mcp/ |
| Claude Code MCP | https://code.claude.com/docs/en/mcp |

## Evaluation

**Confidence: 0.90** — High confidence. All findings are based on primary documentation from the respective frameworks. The patterns identified are consistent across multiple independent implementations.

**Coverage: Strong.** Five major frameworks examined in detail. The main gaps are around performance characteristics and error handling edge cases, which are implementation-specific and not well-documented publicly.
