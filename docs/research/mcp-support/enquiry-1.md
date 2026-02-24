# Enquiry 1: MCP Current State — Spec Version, Adoption, Major Implementations, Transports

## Findings (JSON)

```json
{
  "sub_question": "What is MCP's current state — spec version, adoption, major implementations, transport protocols (stdio, SSE, HTTP streaming)?",
  "confidence": 0.92,
  "satisfactorily_explored": true,
  "findings": [
    {
      "claim": "The current stable MCP specification is version 2025-11-25, released on the protocol's first anniversary.",
      "source_url": "https://modelcontextprotocol.io/specification/2025-11-25",
      "source_tier": "primary",
      "quote": "2025-11-25 (Latest Stable)"
    },
    {
      "claim": "MCP uses JSON-RPC 2.0 as its message format, reusing message-flow patterns from the Language Server Protocol (LSP).",
      "source_url": "https://en.wikipedia.org/wiki/Model_Context_Protocol",
      "source_tier": "secondary",
      "quote": "re-uses the message-flow ideas of the Language Server Protocol"
    },
    {
      "claim": "MCP supports three transport mechanisms: stdio (local processes), Streamable HTTP (the modern remote transport introduced 2025-03-26), and SSE (deprecated as of 2025-06-18).",
      "source_url": "https://modelcontextprotocol.info/docs/concepts/transports/",
      "source_tier": "primary",
      "quote": "SSE is deprecated in the 2025-06-18 specification"
    },
    {
      "claim": "Streamable HTTP uses a single endpoint supporting POST and GET methods, with optional SSE for streaming. It supports session management via Mcp-Session-Id headers and connection resumability via Last-Event-ID.",
      "source_url": "https://modelcontextprotocol.io/specification/2025-03-26/basic/transports",
      "source_tier": "primary",
      "quote": "server MUST provide a single HTTP endpoint path"
    },
    {
      "claim": "The 2025-11-25 spec introduced experimental Tasks primitive (call-now, fetch-later pattern), server discovery via .well-known URLs, enhanced authorization with OpenID Connect Discovery 1.0, icon metadata for tools/resources/prompts, and a formalized extensions framework.",
      "source_url": "https://modelcontextprotocol.io/specification/2025-11-25/changelog",
      "source_tier": "primary",
      "quote": ""
    },
    {
      "claim": "The 2025-06-18 spec introduced OAuth 2.1 for authentication/authorization, replacing ad-hoc auth approaches.",
      "source_url": "https://stackoverflow.blog/2026/01/21/is-that-allowed-authentication-and-authorization-in-model-context-protocol",
      "source_tier": "secondary",
      "quote": ""
    },
    {
      "claim": "OpenAI officially adopted MCP in March 2025, integrating it across products including the ChatGPT desktop app. Google DeepMind confirmed MCP support for Gemini models.",
      "source_url": "https://www.pento.ai/blog/a-year-of-mcp-2025-review",
      "source_tier": "secondary",
      "quote": "OpenAI officially adopted the MCP"
    },
    {
      "claim": "Over 1,000 community-built MCP servers now exist. The official MCP servers GitHub repository has over 66,000 stars. Major adopters include Salesforce, ServiceNow, Workday, Cursor, Replit, Sourcegraph, and Zapier.",
      "source_url": "https://www.cdata.com/blog/2026-year-enterprise-ready-mcp-adoption",
      "source_tier": "secondary",
      "quote": ""
    },
    {
      "claim": "The official Python SDK (pip install mcp) is at v1.x stable with v2 in pre-alpha. FastMCP 1.0 was incorporated into the SDK in 2024. The TypeScript SDK (@modelcontextprotocol/sdk on npm) has nearly 27,000 dependents.",
      "source_url": "https://github.com/modelcontextprotocol/python-sdk",
      "source_tier": "primary",
      "quote": ""
    },
    {
      "claim": "The official MCP Registry launched in preview on September 8, 2025 at registry.modelcontextprotocol.io. Third-party directories include PulseMCP (8,610+ servers), mcp.so (17,786 servers), and the Docker MCP Catalog.",
      "source_url": "http://blog.modelcontextprotocol.io/posts/2025-09-08-mcp-registry-preview/",
      "source_tier": "primary",
      "quote": ""
    },
    {
      "claim": "JSON Schema 2020-12 is now the default dialect for MCP schema definitions as of 2025-11-25.",
      "source_url": "https://modelcontextprotocol.io/specification/2025-11-25/changelog",
      "source_tier": "primary",
      "quote": ""
    }
  ],
  "gaps": [
    "Exact adoption numbers (how many production deployments vs. experimental) are not well-documented.",
    "The v2 Python SDK pre-alpha details are sparse — unclear what breaking changes it introduces.",
    "Governance structure details are newly formalized but not yet fully documented in public materials."
  ]
}
```

## Prose Findings

### Specification Evolution

MCP has evolved rapidly since its initial release by Anthropic in late 2024. The current stable specification is **2025-11-25**, which represents the third major revision following 2025-03-26 and 2025-06-18. The protocol is built on JSON-RPC 2.0 and draws architectural inspiration from the Language Server Protocol (LSP), establishing a client-server model where MCP hosts (typically AI applications) connect to MCP servers that expose tools, resources, and prompts.

The 2025-11-25 revision introduced several significant features. The experimental **Tasks primitive** enables a "call-now, fetch-later" pattern where any request can return a task handle for asynchronous status checking and result retrieval -- particularly useful for long-running operations in agent workflows. **Server discovery** via `.well-known` URLs allows servers to advertise themselves without requiring clients to connect first, enabling registry systems to catalog capabilities automatically. The spec also formalized an **extensions framework** for naming, discovering, and configuring optional protocol extensions, and established **JSON Schema 2020-12** as the default dialect for all MCP schema definitions.

### Transport Protocols

MCP defines three transport mechanisms at different maturity levels. **Stdio transport** remains the simplest option for local integrations, where the MCP client spawns a server process and communicates via standard input/output streams. This is the most common transport for development tools and CLI integrations.

**Streamable HTTP** is the modern remote transport, introduced in the 2025-03-26 spec to replace SSE. It uses a single HTTP endpoint supporting both POST and GET methods, with optional Server-Sent Events for streaming multiple server messages. It supports session management through `Mcp-Session-Id` headers and connection resumability via `Last-Event-ID`. Session termination uses HTTP DELETE. This transport enables both basic request-response MCP servers and feature-rich servers supporting bidirectional streaming and server-initiated notifications.

**SSE (Server-Sent Events)** was deprecated in the 2025-06-18 specification and should not be used for new implementations, though it remains supported for backwards compatibility.

### Adoption and Industry Support

MCP has achieved remarkable industry adoption. OpenAI officially adopted MCP in March 2025, integrating it across products including the ChatGPT desktop app. Google DeepMind confirmed support for Gemini models. The major AI providers -- Anthropic, OpenAI, Hugging Face, and LangChain -- have standardized around MCP as a core integration interface.

On the enterprise side, over 50 partners including Salesforce, ServiceNow, and Workday are leading MCP implementations. IDEs and coding platforms like Cursor, Replit, VS Code, and Sourcegraph have adopted MCP to give AI coding assistants real-time project context. The ecosystem has grown to over 1,000 community-built MCP servers, with the official GitHub repository accumulating over 66,000 stars.

### SDK Ecosystem

The official **Python SDK** (`pip install mcp`) is at v1.x stable, with FastMCP (a high-level API originally created by the community) incorporated directly into the SDK. It provides both server classes (`from mcp.server.fastmcp import FastMCP`) and client classes for connecting to servers via stdio, SSE, and Streamable HTTP. A v2 pre-alpha is in development.

The official **TypeScript SDK** (`@modelcontextprotocol/sdk` on npm) has nearly 27,000 dependents and publishes middleware packages for Node.js, Express, and Hono. It uses Zod for schema validation, requiring Zod v3.25 or later.

### Registry and Discovery

The official MCP Registry launched in preview on September 8, 2025, providing an open catalog and API for publicly available MCP servers. The registry is open-source, allowing organizations to build compatible sub-registries. Third-party directories have also flourished: PulseMCP tracks over 8,610 servers, mcp.so catalogs over 17,786 servers, and Docker offers an MCP Catalog integrated with Docker Hub for containerized MCP servers.

## Sources

### Accessed Sources

| Source | URL | Type |
|--------|-----|------|
| MCP Specification 2025-11-25 | https://modelcontextprotocol.io/specification/2025-11-25 | Primary |
| MCP Specification Changelog | https://modelcontextprotocol.io/specification/2025-11-25/changelog | Primary |
| MCP Wikipedia | https://en.wikipedia.org/wiki/Model_Context_Protocol | Secondary |
| MCP Transports | https://modelcontextprotocol.info/docs/concepts/transports/ | Primary |
| Pento: A Year of MCP | https://www.pento.ai/blog/a-year-of-mcp-2025-review | Secondary |
| CData: 2026 Enterprise MCP Adoption | https://www.cdata.com/blog/2026-year-enterprise-ready-mcp-adoption | Secondary |
| MCP Python SDK (GitHub) | https://github.com/modelcontextprotocol/python-sdk | Primary |
| MCP TypeScript SDK (npm) | https://www.npmjs.com/package/@modelcontextprotocol/sdk | Primary |
| MCP Registry Blog | http://blog.modelcontextprotocol.io/posts/2025-09-08-mcp-registry-preview/ | Primary |
| WorkOS: MCP 2025-11-25 Spec Update | https://workos.com/blog/mcp-2025-11-25-spec-update | Secondary |
| Streamable HTTP Transport Spec | https://modelcontextprotocol.io/specification/2025-03-26/basic/transports | Primary |
| Stack Overflow: MCP Auth | https://stackoverflow.blog/2026/01/21/is-that-allowed-authentication-and-authorization-in-model-context-protocol | Secondary |

### Cited Sources

| Source | URL |
|--------|-----|
| MCP Specification 2025-11-25 | https://modelcontextprotocol.io/specification/2025-11-25 |
| MCP Specification Changelog | https://modelcontextprotocol.io/specification/2025-11-25/changelog |
| MCP Transports | https://modelcontextprotocol.info/docs/concepts/transports/ |
| MCP Python SDK | https://github.com/modelcontextprotocol/python-sdk |
| Pento: A Year of MCP | https://www.pento.ai/blog/a-year-of-mcp-2025-review |
| CData: Enterprise MCP | https://www.cdata.com/blog/2026-year-enterprise-ready-mcp-adoption |
| MCP Registry Blog | http://blog.modelcontextprotocol.io/posts/2025-09-08-mcp-registry-preview/ |

## Evaluation

**Confidence: 0.92** — High confidence. The MCP specification is well-documented and publicly available. Adoption claims are corroborated by multiple independent sources including Wikipedia, industry blogs, and the official specification repository.

**Coverage: Strong.** The specification details, transport protocols, SDK ecosystem, and adoption landscape are well-covered. The main gaps are around exact production deployment numbers (vs. experimental adoption) and the v2 Python SDK roadmap.
