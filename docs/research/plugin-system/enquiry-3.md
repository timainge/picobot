# Enquiry 3: MCP Server Mode — Exposing Agent Tools via MCP

## Findings (JSON)

```json
{
  "sub_question": "How does MCP server mode work — what does it take to expose an agent's tools as an MCP server? What are the design patterns?",
  "confidence": 0.88,
  "satisfactorily_explored": true,
  "findings": [
    {
      "claim": "MCP servers expose three core primitives: Tools (executable functions the AI can invoke), Resources (URI-addressable read-only data sources), and Prompts (reusable interaction templates with variables).",
      "source_url": "https://workos.com/blog/mcp-features-guide",
      "source_tier": "secondary",
      "quote": ""
    },
    {
      "claim": "FastMCP (now part of the official Python SDK) uses Python type hints and docstrings to automatically generate tool definitions, schemas, and validation. A minimal server is: create FastMCP instance, decorate async functions with @mcp.tool(), call mcp.run(transport='stdio').",
      "source_url": "https://github.com/jlowin/fastmcp",
      "source_tier": "primary",
      "quote": ""
    },
    {
      "claim": "Best practice is to model an MCP server around a single microservice domain, keeping tools cohesive and uniquely named with clear JSON-schema'd inputs and outputs so the client/LLM can disambiguate actions.",
      "source_url": "https://thenewstack.io/15-best-practices-for-building-mcp-servers-in-production/",
      "source_tier": "secondary",
      "quote": "Model your MCP server around a single microservice domain"
    },
    {
      "claim": "Tools represent 'doing' (actions) while Resources represent 'reading' (data). This separation is core to MCP architecture. Prompts should be stored server-side and exposed via the MCP prompts interface rather than hardcoded in tools.",
      "source_url": "https://www.getknit.dev/blog/mcp-architecture-deep-dive-tools-resources-and-prompts-explained",
      "source_tier": "secondary",
      "quote": ""
    },
    {
      "claim": "LangGraph Platform automatically exposes deployed agents as MCP servers via a /mcp endpoint. The agent's name, description, and input schema are registered as MCP-compatible tools without manual schema definition.",
      "source_url": "https://docs.langchain.com/langsmith/server-mcp",
      "source_tier": "primary",
      "quote": ""
    },
    {
      "claim": "Microsoft's agent framework provides an as_mcp_server() method that wraps an agent as an MCP server, allowing it to be invoked as a tool by any MCP-compatible client.",
      "source_url": "https://learn.microsoft.com/en-us/agent-framework/tutorials/agents/agent-as-mcp-tool",
      "source_tier": "primary",
      "quote": ""
    },
    {
      "claim": "The mcp-agent framework supports create_mcp_server_for_app() to expose agent tools as an MCP server, effectively creating a 'server-of-servers' where MCP clients interface with sophisticated AI workflows.",
      "source_url": "https://github.com/lastmile-ai/mcp-agent",
      "source_tier": "primary",
      "quote": ""
    },
    {
      "claim": "Input validation errors in MCP servers should be returned as Tool Execution Errors (not Protocol Errors) to enable model self-correction. Clear, actionable error messages help the LLM recover from failures.",
      "source_url": "https://modelcontextprotocol.io/specification/2025-11-25/changelog",
      "source_tier": "primary",
      "quote": ""
    },
    {
      "claim": "MCP servers should validate resource URIs before access to prevent injection or tampering, block directory traversal, enforce access controls and encryption for sensitive data.",
      "source_url": "https://modelcontextprotocol.info/docs/best-practices/",
      "source_tier": "primary",
      "quote": ""
    },
    {
      "claim": "For server mode, use stdio for local single-user agents and Streamable HTTP for remote multi-user deployments. Async functions are recommended for I/O-bound operations like database queries or API calls.",
      "source_url": "https://github.com/jlowin/fastmcp",
      "source_tier": "primary",
      "quote": ""
    }
  ],
  "gaps": [
    "How to handle stateful agent tools that require conversation context when exposed via MCP is under-documented.",
    "Performance characteristics of exposing complex agent loops as MCP tools are not benchmarked.",
    "The interaction between MCP server-side prompts and agent system prompts needs more design guidance."
  ]
}
```

## Prose Findings

### Core MCP Server Primitives

An MCP server exposes three types of capabilities to clients. **Tools** are executable functions that AI applications can invoke to perform actions — they are the most commonly used primitive and map directly to function-calling schemas. **Resources** are URI-addressable data sources that provide read-only contextual information — they represent passive data that can be retrieved on demand. **Prompts** are reusable interaction templates with variables that clients fill in dynamically, guiding the model during inference. This separation of "doing" (tools), "reading" (resources), and "structuring" (prompts) is fundamental to MCP's architecture.

### Building an MCP Server with FastMCP

The FastMCP framework (now incorporated into the official MCP Python SDK) provides the most ergonomic path to building an MCP server in Python. The framework uses Python type hints and docstrings to automatically generate tool definitions, JSON schemas, and validation. A minimal server requires three steps: create a `FastMCP` instance, decorate async (or sync) functions with `@mcp.tool()`, and call `mcp.run(transport="stdio")` to serve them.

FastMCP handles both sync and async functions automatically, though async is recommended for I/O-bound operations. Tools return clear, actionable error messages that the LLM can interpret and self-correct from. The 2025-11-25 spec clarified that input validation errors should be returned as Tool Execution Errors (not Protocol Errors) to enable this self-correction pattern.

### Design Patterns for MCP Servers

**Single-Domain Microservice Pattern**: Best practice is to model each MCP server around a single coherent domain, exposing only capabilities that belong to that domain. This keeps the tool namespace clean and prevents the context-bloat problem (where 10 servers with 5 tools each creates 50 tool definitions competing for the model's attention).

**Tools vs Resources Separation**: Actions that modify state should be tools; read-only data should be resources. Prompts should be stored server-side and exposed via the MCP prompts interface rather than hardcoded into tool descriptions.

**Naming Conventions**: Tool names should be clear and uniquely identifiable. The 2025-11-25 spec added formal guidance on tool naming. Prompts should use actionable names like `summarize-errors` rather than verbose descriptors.

**URI Security**: Resource URIs must be validated before access to prevent injection or directory traversal attacks. Strict path sanitization and access controls are essential.

### Agent-as-MCP-Server Pattern

A particularly relevant pattern for picobot is exposing an entire agent as an MCP server. Three frameworks demonstrate this:

1. **LangGraph Platform** automatically wraps deployed agents as MCP tools via a `/mcp` endpoint. The agent's name, description, and input schema become the MCP tool definition, with no manual schema work required.

2. **Microsoft's Agent Framework** provides `as_mcp_server()` that wraps any agent as an MCP server, allowing MCP-compatible clients like VS Code or GitHub Copilot to invoke the agent as a tool.

3. **mcp-agent** supports `create_mcp_server_for_app()` to create a "server-of-servers" where complex agent workflows are exposed through MCP's standard tools API.

The common implementation approach is: define the agent's primary entry point as a tool with a clear input schema (typically a message or task description), map it to an MCP tool definition, and serve it over stdio or Streamable HTTP. The agent's internal complexity (ReAct loop, sub-agents, knowledge base) is completely hidden from the MCP client.

### Transport Choices for Server Mode

For local single-user agents (like picobot running as a CLI tool), **stdio** is the natural transport. The server process is spawned by the client, and communication happens over stdin/stdout. This provides process isolation for security.

For remote or multi-user deployments, **Streamable HTTP** is the modern choice. It uses a single endpoint, supports session management, and enables both request-response and streaming patterns. The 2025-06-18 spec added OAuth 2.1 for authentication on HTTP-based transports.

### Practical Considerations

When exposing agent tools via MCP, several implementation details matter. Tools that require conversation state (multi-turn interactions) need special handling since MCP tools are inherently stateless by default — the Tasks primitive (experimental in 2025-11-25) may help here. Tool output size management is important: Claude Code warns at 10,000 tokens and caps at 25,000. Server implementations should return clear, structured error messages that enable model self-correction.

## Sources

### Accessed Sources

| Source | URL | Type |
|--------|-----|------|
| WorkOS: MCP Features Guide | https://workos.com/blog/mcp-features-guide | Secondary |
| FastMCP (GitHub) | https://github.com/jlowin/fastmcp | Primary |
| MCP Architecture Deep Dive | https://www.getknit.dev/blog/mcp-architecture-deep-dive-tools-resources-and-prompts-explained | Secondary |
| MCP Best Practices | https://modelcontextprotocol.info/docs/best-practices/ | Primary |
| New Stack: 15 Best Practices | https://thenewstack.io/15-best-practices-for-building-mcp-servers-in-production/ | Secondary |
| LangGraph Server MCP | https://docs.langchain.com/langsmith/server-mcp | Primary |
| Microsoft: Agent as MCP Tool | https://learn.microsoft.com/en-us/agent-framework/tutorials/agents/agent-as-mcp-tool | Primary |
| mcp-agent (GitHub) | https://github.com/lastmile-ai/mcp-agent | Primary |
| MCP Specification Changelog | https://modelcontextprotocol.io/specification/2025-11-25/changelog | Primary |
| MCP Build Server Guide | https://modelcontextprotocol.io/docs/develop/build-server | Primary |

### Cited Sources

| Source | URL |
|--------|-----|
| FastMCP | https://github.com/jlowin/fastmcp |
| MCP Best Practices | https://modelcontextprotocol.info/docs/best-practices/ |
| LangGraph Server MCP | https://docs.langchain.com/langsmith/server-mcp |
| Microsoft Agent-as-MCP | https://learn.microsoft.com/en-us/agent-framework/tutorials/agents/agent-as-mcp-tool |
| mcp-agent | https://github.com/lastmile-ai/mcp-agent |
| MCP Specification Changelog | https://modelcontextprotocol.io/specification/2025-11-25/changelog |

## Evaluation

**Confidence: 0.88** — High confidence on the technical patterns. The FastMCP approach and agent-as-server patterns are well-documented across multiple sources. Lower confidence on practical performance implications and stateful tool handling, which remain under-explored.

**Coverage: Good.** The core server primitives, building patterns, and agent-as-server approaches are well-covered. The main gap is around handling stateful multi-turn agent interactions through MCP's inherently stateless tool model.
