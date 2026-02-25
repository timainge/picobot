# MCP Support for Picobot: Research Report

**Date**: 2026-02-22
**Enquiries Completed**: 7/7
**Overall Confidence**: 0.88

---

## Executive Summary

MCP (Model Context Protocol) has become the de facto standard for connecting AI agents to external tools and data sources. With adoption from OpenAI, Google, Anthropic, Microsoft, and an ecosystem of 17,000+ servers, the question is no longer whether to adopt MCP but how to implement it well. Nanobot (picobot's upstream fork) added client-only MCP support on 2026-02-14 using a lightweight pattern (~few hundred lines) that is structurally compatible with picobot's architecture.

Picobot should implement MCP in two phases: **Phase 1 (client mode)** to consume external MCP servers, and **Phase 2 (server mode)** to expose picobot's unique capabilities (knowledge base, sub-agents, cron) as MCP tools. The implementation should be an optional dependency layer on top of the existing tool system, not a replacement for it.

The primary risks are security-related: tool poisoning, rug pull attacks, and cross-server exploitation are well-documented MCP vulnerabilities. Picobot's implementation must include tool description hashing, output sandboxing, and per-server isolation from day one.

---

## Key Findings

### 1. MCP Has Won the Protocol War

MCP is the only AI agent tool protocol with critical mass. The spec is at version 2025-11-25 with three core transports (stdio, Streamable HTTP, deprecated SSE) and three primitives (Tools, Resources, Prompts). OpenAI, Google, Anthropic, and Microsoft have all adopted it. Google's competing A2A protocol has effectively faded. The network effects are self-reinforcing: tools are built as MCP servers because that is where the clients are.

**Implication for picobot**: Not implementing MCP would cut picobot off from the largest AI tool ecosystem. The cost of adoption is low relative to the opportunity cost of abstaining.

### 2. Every Major Agent Framework Has Implemented MCP Client Support

LangChain (`langchain-mcp-adapters`), CrewAI (`crewai-tools[mcp]`), OpenHands, OpenAI Agents SDK, and Claude Code all implement MCP client mode. The universal pattern is:

1. Read MCP server configurations at startup
2. Connect to servers and discover tools via `tools/list`
3. Convert MCP tool schemas to the framework's native format
4. Merge MCP tools into a unified tool registry alongside built-in tools
5. Route tool calls to the appropriate MCP server during execution

The implementation effort is modest. Hugging Face demonstrated a complete MCP agent in 70 lines of Python. Nanobot (3,656 LOC total) added MCP support in a single release.

**Implication for picobot**: The pattern is proven and well-understood. Picobot's architecture (tool system with JSON schema parameters, Pydantic config) maps directly to this pattern.

### 3. Agent-as-MCP-Server Is an Emerging Pattern

LangGraph Platform, Microsoft's agent framework, and `mcp-agent` all support exposing agents as MCP servers. This allows agents to be consumed as tools by other MCP clients (VS Code, Claude Desktop, other agents). The pattern is: wrap the agent's primary entry point as an MCP tool, define a clear input schema, and serve it over stdio or Streamable HTTP.

**Implication for picobot**: Picobot's unique capabilities (progressive knowledge base, sub-agent orchestration, cron scheduling) do not exist as MCP servers in the ecosystem. Exposing them via MCP makes picobot composable with the entire MCP ecosystem.

### 4. Security Is MCP's Achilles Heel

Tool poisoning (malicious instructions in tool metadata), rug pull attacks (silent tool modification after approval), cross-server exploitation (malicious server stealing data from trusted servers), and prompt injection via MCP sampling are all well-documented attack vectors. 43% of tested MCP implementations have command injection vulnerabilities. Even Anthropic's own Git MCP server had RCE vulnerabilities.

The MCP spec provides OAuth 2.1 for HTTP transports but does not enforce security. Sandboxing, tool validation, and output sanitization are entirely the client's responsibility.

**Implication for picobot**: Security must be a first-class design consideration, not an afterthought. Picobot should implement: tool description hashing (anti-rug-pull), output sandboxing (treat all MCP output as untrusted), per-server isolation, tool allowlisting, human-in-the-loop for destructive operations, and output size limits.

### 5. Nanobot's Implementation Is a Starting Point, Not a Template

Nanobot's MCP implementation (`agent/tools/mcp.py`, `MCPToolManager`) is client-only, supporting stdio and HTTP/SSE transports with Claude Desktop-compatible configuration. The architecture -- config in `tools.mcpServers`, discovery at startup, merge into `ToolRegistry` -- maps cleanly to picobot. However, nanobot does not implement:

- MCP server mode (exposing tools)
- Streamable HTTP (may use deprecated SSE only)
- Security measures beyond workspace sandboxing
- Sub-agent MCP isolation
- Knowledge base as MCP resources

**Implication for picobot**: Port nanobot's general pattern but diverge significantly on server mode, transport, security, and integration with picobot-specific features.

### 6. Context Bloat Is a Real Scalability Problem

Connecting many MCP servers creates tool definition bloat in the LLM context window. 10 servers with 5 tools each means 50 tool definitions consuming tokens in every request. No framework has solved this elegantly yet, though some use tool filtering (OpenAI Agents SDK) or stateless connections (LangChain).

**Implication for picobot**: Implement tool filtering (allowlists per server) and consider lazy tool loading where tools are injected based on conversation relevance rather than all-at-once.

### 7. The MCP Ecosystem Provides Immediate Value

The filesystem, GitHub, database, search, and browser MCP servers are mature and well-maintained. Rather than reimplementing these capabilities natively, picobot can consume them via MCP. Conversely, picobot's unique capabilities (KB, sub-agents, cron) should be exposed as MCP tools since they fill gaps in the ecosystem.

---

## Recommendation for Picobot

### Architecture: Layered, Optional, Bidirectional

```
+-------------------------------------------+
|           picobot agent loop              |
|  (process_direct / ReAct)                 |
+-------------------------------------------+
|     unified tool interface                |
|  (existing JSON schema tools)             |
+---+-------------------+------------------+
    |                   |                  |
    v                   v                  v
 built-in         MCP client          MCP server
  tools           (consume)           (expose)
 (fs,shell,      +----------+        +-----------+
  web,kb,        | MCPClient|        | MCPServer  |
  cron,spawn)    | Manager  |        | (FastMCP)  |
                 +----------+        +-----------+
                      |                    |
              external MCP          external MCP
              servers              clients (Claude
              (GitHub,DB,          Desktop, VS Code,
               search...)          other agents)
```

### Phase 1: MCP Client Mode

**Priority**: High (Phase 8 of picobot roadmap)
**Effort estimate**: 300-500 LOC (reduced from 400-600 by using FastMCP)
**Dependency**: `fastmcp` (optional, independent package — no PydanticAI dependency)

Implementation:
1. Add `MCPClientManager` in `picobot/agent/tools/mcp_client.py` using FastMCP's `Client` class
2. Configuration in `config.json` under `tools.mcpServers` (Claude Desktop-compatible JSON format, same as PydanticAI's `load_mcp_servers()`)
3. Startup discovery: connect to configured servers via FastMCP, call `tools/list`, convert to picobot tool format
4. Registration: merge discovered tools into the existing tool system with `mcp:` prefix using `ToolRegistry.prefixed()` (see [framework-adoption report](../framework-adoption/report.md) Strategy E Phase 3)
5. Execution: route `mcp:*` tool calls to the appropriate MCP server via FastMCP client
6. Transports: stdio (launch local processes) and Streamable HTTP (remote servers with OAuth 2.1) — both supported by FastMCP
7. Security: tool description hashing, output size limits, per-server tool allowlisting
8. Tool filtering: `ToolRegistry.filtered()` for conversation-aware MCP tool injection (addresses context bloat)

Guard the entire MCP client module behind `MCP_AVAILABLE` sentinel (similar to `PLAYWRIGHT_AVAILABLE` for the browser tool).

### Phase 2: MCP Server Mode

**Priority**: Medium (Phase 9 of picobot roadmap)
**Effort estimate**: 300-500 LOC
**Dependency**: `mcp>=1.0.0` (same optional dependency)

Implementation:
1. Add `picobot/mcp_server.py` using FastMCP from the official SDK
2. Expose picobot tools as MCP tools (all built-in tools become MCP-callable)
3. Expose knowledge base topics as MCP resources (URI-addressable)
4. Expose common prompts as MCP prompts (system prompt templates)
5. Support stdio transport (for Claude Desktop / VS Code integration) and Streamable HTTP (for remote access)
6. Add `picobot serve-mcp` CLI command

### Configuration Format

```json
{
  "tools": {
    "mcpServers": {
      "github": {
        "command": "npx",
        "args": ["-y", "@modelcontextprotocol/server-github"],
        "env": {"GITHUB_TOKEN": "..."}
      },
      "postgres": {
        "url": "https://db-mcp.example.com/mcp",
        "headers": {"Authorization": "Bearer ..."}
      }
    },
    "mcpSecurity": {
      "allowedTools": {
        "github": ["search_repositories", "get_file_contents", "create_issue"],
        "postgres": ["query", "list_tables"]
      },
      "outputMaxTokens": 25000,
      "hashToolDescriptions": true
    }
  }
}
```

### Security Implementation

| Measure | Priority | Description |
|---------|----------|-------------|
| Tool description hashing | P0 | Hash descriptions at discovery, alert on change |
| Output size limits | P0 | Warn at 10K tokens, hard cap at 25K |
| Tool allowlisting | P0 | Per-server allowlists in config |
| Output sandboxing | P1 | Never pass raw MCP output into system prompts |
| Per-server isolation | P1 | Separate security contexts per server |
| Human-in-the-loop | P1 | Require confirmation for destructive MCP tools |
| OAuth 2.1 | P2 | For Streamable HTTP transport |
| Process sandboxing | P2 | Minimal privilege for stdio server processes |

---

## Framework-Adoption Recommendations (from cross-cutting research)

The [framework-adoption report](../framework-adoption/report.md) evaluated PydanticAI and alternatives. Several recommendations directly inform MCP implementation:

### FastMCP as Client Library (Strategy E, Phase 1)

The framework-adoption research confirms **FastMCP** (`pip install fastmcp`) as the recommended MCP client library. Key findings:

- **Fully independent package** — no PydanticAI dependency required
- **Now part of the official MCP SDK** — reducing concerns about third-party maintenance
- **Claude Desktop-compatible config format** — `load_mcp_servers()` supports the same JSON format as Claude Desktop, Codex CLI, and PydanticAI, maximizing config portability
- **Reduces implementation effort** — from 400-600 LOC (raw MCP protocol) to ~300-500 LOC (FastMCP handles protocol details, transport negotiation, and connection lifecycle)
- **Four transport options** — `MCPServerStdio`, `MCPServerStreamableHTTP`, `MCPServerSSE`, `FastMCPToolset`

This replaces the open question about "FastMCP vs raw MCP SDK" — FastMCP is the clear choice given it is now part of the official SDK.

### Toolset Composition for MCP Tool Management

PydanticAI's toolset composition patterns — while tightly coupled to its framework — provide the design vocabulary for managing MCP tools at scale. The framework-adoption report recommends **porting these patterns natively** to picobot's `ToolRegistry` (~150-200 LOC):

- **`ToolRegistry.prefixed(prefix)`** — namespace MCP tools as `mcp:github:search_repositories` to prevent collisions with native tools. This is essential for the `mcp:` prefix scheme proposed in Phase 1 above.
- **`ToolRegistry.filtered(predicate)`** — filter MCP tools per-iteration based on conversation context. Addresses the context bloat problem described in Key Finding 6.
- **`ToolRegistry.with_approval(check)`** — gate destructive MCP tools behind user confirmation. Complements the security measures in the Security Implementation table above.

These patterns replace the need for PydanticAI's `FilteredToolset` and `PrefixedToolset` while working natively with picobot's tool system.

### Sub-Agent MCP Access: Consistent Architecture

The framework-adoption report's suggestion to use PydanticAI Agent for sub-agents (Strategy E, Phase 4) is **not being adopted**. Picobot requires consistent mechanisms across top-level and sub-agents for knowledge, tools, and state management.

For MCP specifically, this means:
- Sub-agents **inherit the parent's MCP connections** (shared `MCPClientManager`) rather than establishing independent connections
- Sub-agent MCP tool access is controlled through the same `ToolRegistry.filtered()` mechanism used for native tool depth-filtering
- MCP tool OTel spans in sub-agents use the same native instrumentation as the parent (see [OTel report](../opentelemetry/report.md) Section 8)
- The `mcp:` prefix namespace works identically at all agent depths

This resolves Open Question 1 below: shared connections with filtered access, not independent connections per sub-agent.

### Implementation Options

| Option | Description | Dependency | Effort |
|--------|-------------|------------|--------|
| **A: FastMCP client (recommended)** | Use FastMCP package directly for MCP client support | `fastmcp` (independent) | ~300-500 LOC |
| **B: Raw `mcp` SDK** | Use the lower-level `mcp` package directly | `mcp>=1.0.0` | ~400-600 LOC |
| **C: PydanticAI FastMCPToolset** | Use PydanticAI's MCP integration | `pydantic-ai` (framework coupling) | ~30 LOC but couples to PydanticAI |

**Option A is recommended.** Option B is viable but more effort for the same result. Option C provides the least code but couples picobot to PydanticAI's execution model, which contradicts the consistent-architecture requirement.

---

## Open Questions

1. **Sub-agent MCP access**: ~~Should sub-agents inherit the parent agent's MCP connections, or should each sub-agent establish its own?~~ **Resolved**: Sub-agents inherit shared connections with filtered access via `ToolRegistry.filtered()`. Consistency across agent levels takes priority. See Framework-Adoption Recommendations section above.

2. **KB as MCP resources vs. tools**: Should knowledge base access be exposed as MCP resources (read-only, URI-addressable) or as tools (read/write)? Resources are more semantically correct for reads, but tools are needed for writes (kb store/update). (Unresolved.)

3. **Tool filtering strategy**: Should picobot implement conversation-aware lazy tool loading (only inject relevant MCP tool definitions) or rely on simple per-server allowlists? The former reduces context bloat but adds complexity.

4. **Spec version pinning**: Should picobot target 2025-11-25 exclusively, or also support 2025-06-18 for backwards compatibility? The experimental Tasks primitive in 2025-11-25 is potentially valuable for long-running agent operations.

5. **NDJSON vs. MCP**: Picobot uses NDJSON for its own protocol. Should MCP's Streamable HTTP become picobot's primary external interface, or should NDJSON and MCP coexist as separate transport options?

6. **MCP dependency weight**: The `mcp>=1.0.0` package pulls in its own dependency tree. What is the impact on picobot's install size and startup time? Should it remain a strict optional dependency?

---

## Appendix: Spec Version Timeline

| Date | Spec Version | Key Changes |
|------|-------------|-------------|
| 2024-11 | Initial | Protocol launch by Anthropic |
| 2025-03-26 | 2025-03-26 | Streamable HTTP transport, replaces SSE |
| 2025-06-18 | 2025-06-18 | OAuth 2.1, SSE deprecated, elicitation |
| 2025-11-25 | 2025-11-25 | Tasks (async), server discovery, icons, extensions, JSON Schema 2020-12 |
