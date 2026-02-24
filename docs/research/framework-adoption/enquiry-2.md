# Enquiry 2: PydanticAI Built-in MCP and OpenTelemetry Capabilities

**Question:** What are PydanticAI's built-in MCP and OpenTelemetry capabilities -- MCPServer, FastMCPToolset integration, Logfire/OTel instrumentation -- and how do they compare to what a custom implementation would require (~400-600 LOC for MCP client, ~200-300 LOC for OTel)?

**Date:** 2026-02-22

```json
{
  "question_id": "enquiry-2",
  "parent_query": "Should picobot adopt PydanticAI or a similar agent framework instead of maintaining its own agent loop?",
  "verdict": "PydanticAI's MCP and OTel capabilities are production-grade and would eliminate 500-800 LOC of custom implementation while adding filtering, multi-transport, and semantic-convention-compliant instrumentation that would be difficult to replicate correctly from scratch.",
  "confidence": 0.90,
  "savings_estimate": {
    "mcp_client_custom_loc": "400-600",
    "mcp_client_pydantic_ai_loc": "5-30 (configuration only)",
    "otel_custom_loc": "200-300",
    "otel_pydantic_ai_loc": "3-10 (configuration only)",
    "total_savings": "~600-900 LOC eliminated",
    "additional_capability_gap": "Tool filtering, tool transformation, multi-transport, sampling, elicitation, 4 OTel schema versions, aggregated usage metrics -- none of which a 400-600 LOC custom MCP client would include"
  },
  "key_findings": [
    "PydanticAI provides three MCP transport classes (stdio, SSE, Streamable HTTP) plus FastMCPToolset as a fourth option",
    "MCP tool filtering is handled by composable FilteredToolset -- a lambda over (ctx, tool_def) returning bool",
    "OTel instrumentation is fully decoupled from Logfire; custom TracerProvider/MeterProvider/LoggerProvider accepted",
    "Follows OpenTelemetry Semantic Conventions for Generative AI v1.37.0 with 4 schema versions",
    "Agent.instrument_all() is a single call to enable tracing across all agents",
    "JSON config file loading (load_mcp_servers) supports env var expansion, matching Claude Desktop format",
    "Picobot would need zero MCP protocol code and zero OTel span-building code"
  ]
}
```

---

## 1. MCP Client Integration

### 1.1 Transport Classes

PydanticAI provides four ways to connect to MCP servers:

| Class | Transport | Status | Key Parameters |
|-------|-----------|--------|----------------|
| `MCPServerStdio` | stdin/stdout subprocess | Stable | `command`, `args`, `env`, `cwd`, `timeout` |
| `MCPServerStreamableHTTP` | HTTP Streamable | Recommended | `url`, `http_client`, `tool_prefix` |
| `MCPServerSSE` | HTTP Server-Sent Events | Deprecated | `url`, `http_client`, `tool_prefix` |
| `FastMCPToolset` | Any (stdio, HTTP, SSE, in-process) | Stable | FastMCP server/client/transport/URL/config |

All four are registered identically via the `toolsets` parameter:

```python
from pydantic_ai import Agent
from pydantic_ai.mcp import MCPServerStdio

server = MCPServerStdio('python', args=['mcp_server.py'], timeout=10)
agent = Agent('openai:gpt-5.2', toolsets=[server])

async with agent:
    result = await agent.run('Do the thing')
```

### 1.2 Configuration File Loading

`load_mcp_servers()` reads a JSON config file compatible with the Claude Desktop format:

```json
{
  "mcpServers": {
    "filesystem": {
      "command": "npx",
      "args": ["-y", "@anthropic/mcp-filesystem"]
    },
    "api": {
      "url": "https://${SERVER_HOST:-localhost}:${SERVER_PORT:-8080}/mcp"
    }
  }
}
```

```python
from pydantic_ai.mcp import load_mcp_servers

servers = load_mcp_servers('mcp_config.json')
agent = Agent('openai:gpt-5.2', toolsets=servers)
```

Environment variable expansion (`${VAR}` and `${VAR:-default}`) is built in. This means picobot would not need to write any config parsing for MCP servers.

### 1.3 Tool Filtering and Allowlisting

PydanticAI solves MCP tool filtering through composable toolset wrappers, not MCP-specific APIs:

```python
# Allowlist specific tools
allowed = ("list_issues", "search_code", "search_pull_requests")
filtered = server.filtered(lambda ctx, tool: tool.name in allowed)
agent = Agent(model, toolsets=[filtered])

# Block tools by pattern
safe = server.filtered(lambda ctx, tool: 'delete' not in tool.name)

# Filter based on tool metadata/annotations
restricted = server.filtered(lambda ctx, tool: tool.metadata.get('safe', False))
```

Additional composition options:
- **PrefixedToolset**: `server.prefixed('github')` adds `github_` prefix to avoid name collisions
- **RenamedToolset**: explicit name mapping
- **PreparedToolset**: modify tool definitions dynamically per-run
- **ApprovalRequiredToolset**: require human approval for specific tools
- **WrapperToolset**: subclass to override `call_tool()` for logging, metrics, etc.

### 1.4 Advanced MCP Features

| Feature | MCPServer | FastMCPToolset |
|---------|-----------|----------------|
| Sampling (server-initiated LLM calls) | Yes | No |
| Elicitation (server requests structured input) | Yes | No |
| Resource access (list/read) | Yes | Yes |
| Tool transformation | No | Yes |
| OAuth configuration | No | Yes (simpler) |
| Tool caching | Yes (`cache_tools=True`) | Yes |
| Custom TLS/SSL | Yes (`http_client` param) | Yes |
| Server instructions injection | Yes (`server.instructions`) | Yes |

### 1.5 Lifecycle Management

```python
# Recommended: context manager handles subprocess/connection lifecycle
async with agent:
    result = await agent.run('prompt')

# Or per-server
async with server:
    result = await agent.run('prompt')

# Or automatic: connections open on first use, close when agent is garbage collected
result = await agent.run('prompt')
```

### 1.6 Comparison to Custom MCP Client (~400-600 LOC)

A custom MCP client for picobot would need to implement:

| Component | Custom LOC | PydanticAI |
|-----------|-----------|------------|
| MCP protocol handshake (initialize, capabilities) | ~60-80 | Built in |
| stdio transport (subprocess mgmt, stdin/stdout framing) | ~80-120 | `MCPServerStdio` |
| HTTP/SSE transport | ~60-100 | `MCPServerStreamableHTTP` / `MCPServerSSE` |
| Tool schema conversion (MCP tool -> picobot tool format) | ~50-80 | Automatic (toolset interface) |
| Tool call dispatch and result handling | ~40-60 | Built in |
| Connection lifecycle (open, close, reconnect) | ~40-60 | Context manager |
| Config file parsing with env var expansion | ~30-50 | `load_mcp_servers()` |
| Tool filtering/allowlisting | ~30-50 | `FilteredToolset` |
| Error handling, timeouts, retries | ~40-60 | Built in (`timeout`, `max_retries`) |
| **Total** | **~430-660** | **~5-30 lines of config** |

PydanticAI also includes features that a minimal custom client would not: sampling, elicitation, resource access, tool transformation, approval workflows, custom TLS, and tool caching with server notifications.

---

## 2. OpenTelemetry / Logfire Instrumentation

### 2.1 Architecture: OTel-Native, Not Proprietary

Logfire is an opinionated wrapper around OpenTelemetry. PydanticAI's instrumentation is OTel-native: it emits standard OTel spans, metrics, and logs using the OpenTelemetry SDK. Logfire is one possible backend, not a requirement.

Key evidence:
- `InstrumentationSettings` accepts `tracer_provider`, `meter_provider`, `logger_provider` -- all standard OTel types
- Internally creates tracer via `tracer_provider.get_tracer('pydantic-ai', __version__)`
- Follows OpenTelemetry Semantic Conventions for Generative AI systems v1.37.0

### 2.2 Instrumentation Methods (4 options)

```python
# Method 1: Global (simplest)
from pydantic_ai import Agent
Agent.instrument_all()

# Method 2: Per-agent
agent = Agent('model', instrument=InstrumentationSettings())

# Method 3: Via logfire (if using Logfire)
import logfire
logfire.configure()
logfire.instrument_pydantic_ai()

# Method 4: Wrapped model
from pydantic_ai.models.instrumented import InstrumentedModel
model = InstrumentedModel('openai:gpt-5.2', InstrumentationSettings())
agent = Agent(model)
```

### 2.3 Using Standard OTel Exporters (No Logfire)

```python
from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor
from opentelemetry.trace import set_tracer_provider
from pydantic_ai import Agent

# Standard OTel setup -- works with Jaeger, SigNoz, Grafana Tempo, etc.
tracer_provider = TracerProvider()
tracer_provider.add_span_processor(BatchSpanProcessor(OTLPSpanExporter()))
set_tracer_provider(tracer_provider)

Agent.instrument_all()  # That's it. All agents now emit OTel spans.
```

For a SQLite exporter, you would plug in a custom `SpanExporter` implementation:

```python
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor
from pydantic_ai import Agent, InstrumentationSettings

# Custom SQLite exporter (your ~50 LOC implementation)
sqlite_exporter = SQLiteSpanExporter('traces.db')
tracer_provider = TracerProvider()
tracer_provider.add_span_processor(BatchSpanProcessor(sqlite_exporter))

Agent.instrument_all(InstrumentationSettings(tracer_provider=tracer_provider))
```

### 2.4 Span Structure

PydanticAI generates a hierarchical span tree for each agent run:

```
agent run (top-level span)
  |-- gen_ai.system_instructions
  |-- gen_ai.input.messages
  |-- model request span
  |     |-- gen_ai.request.model
  |     |-- gen_ai.response.model
  |     |-- gen_ai.response.finish_reasons
  |     |-- gen_ai.usage.input_tokens
  |     |-- gen_ai.usage.output_tokens
  |     |-- operation.cost (USD)
  |-- tool execution span
  |     |-- gen_ai.tool.call.arguments (v3+)
  |     |-- gen_ai.tool.call.result (v3+)
  |-- model request span (retry/continuation)
  |-- gen_ai.output.messages
  |-- pydantic_ai.all_messages (full conversation on agent span)
```

### 2.5 Schema Versions

| Version | Description | Key Additions |
|---------|-------------|---------------|
| v1 | Legacy GenAI spec (v1.36.0), event-based | `event_mode` param; deprecated |
| v2 (default) | Newer GenAI spec, attribute-based | `gen_ai.input/output.messages`, `pydantic_ai.all_messages` |
| v3 | Spec-compliant naming | Span names: `invoke_agent {name}`, `execute_tool {name}`; thinking tokens |
| v4 | Multimodal content | URL-based media (`type=uri`), inline binary (`type=blob`) |

### 2.6 InstrumentationSettings Parameters

| Parameter | Type | Default | Purpose |
|-----------|------|---------|---------|
| `tracer_provider` | `TracerProvider` | Global | Custom OTel tracer |
| `meter_provider` | `MeterProvider` | Global | Custom OTel meter |
| `logger_provider` | `LoggerProvider` | Global | Custom OTel logger |
| `include_content` | `bool` | `True` | Include prompts/completions in spans |
| `include_binary_content` | `bool` | `True` | Include images/binary data |
| `version` | `1\|2\|3\|4` | `2` | Schema version |
| `event_mode` | `str` | `'attributes'` | v1 only: `'attributes'` or `'logs'` |
| `use_aggregated_usage_attribute_names` | `bool` | `False` | Prevent double-counting in backends |

### 2.7 Comparison to Custom OTel (~200-300 LOC)

A custom OTel implementation for picobot would need:

| Component | Custom LOC | PydanticAI |
|-----------|-----------|------------|
| TracerProvider setup + exporter wiring | ~20-30 | Built in (accepts custom provider) |
| Agent run span creation + context propagation | ~30-50 | Automatic |
| Model call span with token usage attributes | ~40-60 | Automatic, GenAI semantic conventions |
| Tool call span with args/result capture | ~30-40 | Automatic |
| Cost tracking (operation.cost) | ~20-30 | Automatic |
| Content filtering (redaction for sensitive data) | ~20-30 | `include_content=False` |
| Semantic convention compliance (attribute naming) | ~30-50 | Built in, v1.37.0 compliant |
| Schema versioning / format evolution | ~0 (skip) | 4 versions available |
| **Total** | **~190-290** | **~3-10 lines of config** |

Additionally, PydanticAI provides out-of-the-box integration with 12+ observability backends (Langfuse, W&B Weave, Arize, SigNoz, etc.) through standard OTel export.

---

## 3. Combined Savings Analysis

### 3.1 LOC Comparison

| Capability | Custom Build | PydanticAI Config | Savings |
|------------|-------------|-------------------|---------|
| MCP client (2 transports) | 400-600 LOC | 5-30 LOC | ~95-99% |
| OTel instrumentation | 200-300 LOC | 3-10 LOC | ~97-99% |
| **Total** | **600-900 LOC** | **8-40 LOC** | **~95-99%** |

### 3.2 Capability Gap

Features PydanticAI provides that a minimal custom implementation would not include:

| Feature | Custom Effort to Add | PydanticAI |
|---------|---------------------|------------|
| MCP tool filtering (FilteredToolset) | ~30-50 LOC | Built in |
| MCP tool prefixing (namespace collision avoidance) | ~20-30 LOC | Built in |
| MCP sampling (server-initiated LLM calls) | ~60-100 LOC | Built in |
| MCP elicitation (structured input requests) | ~40-60 LOC | Built in |
| MCP resource access (list/read) | ~30-50 LOC | Built in |
| MCP config file with env var expansion | ~30-50 LOC | Built in |
| OTel content redaction | ~20-30 LOC | One boolean flag |
| OTel aggregated usage (double-count prevention) | ~30-40 LOC | One boolean flag |
| OTel multimodal content conventions | ~40-60 LOC | Schema v4 |
| 12+ observability backend compatibility | N/A (manual per-backend) | Standard OTel export |

Total additional capability: ~300-470 LOC that picobot would either skip or implement ad-hoc.

### 3.3 Maintenance Burden

| Concern | Custom | PydanticAI |
|---------|--------|------------|
| MCP spec updates (new transports, features) | Manual tracking + impl | Upstream updates |
| OTel semantic convention evolution | Manual tracking + impl | Schema versions |
| Python MCP SDK breaking changes | Direct exposure | Abstracted away |
| Security patches in transport layer | Direct responsibility | Upstream |

---

## 4. Caveats and Risks

1. **Logfire commercial pressure**: While OTel export is fully decoupled today, Pydantic could theoretically gate advanced features behind Logfire in the future. Mitigation: the OTel layer uses standard interfaces (`TracerProvider`, `SpanExporter`), so switching away is straightforward.

2. **SQLite exporter not included**: PydanticAI does not ship a SQLite span exporter. Picobot would still need ~50 LOC for a custom `SpanExporter` subclass writing to SQLite, but this plugs into the standard OTel SDK, not PydanticAI-specific code.

3. **FastMCPToolset vs MCPServer**: Two overlapping approaches with different feature sets (FastMCPToolset lacks sampling/elicitation; MCPServer lacks tool transformation). Picobot would need to choose one or understand both.

4. **Framework coupling**: Using PydanticAI's MCP and OTel means adopting PydanticAI's agent model. These features are not available as standalone libraries -- they are part of the agent framework. This is the core adoption trade-off explored in the parent research query.

---

## Sources

### Tier 1: Official Documentation (ai.pydantic.dev)

| Page | URL | Key Content |
|------|-----|-------------|
| MCP Client | https://ai.pydantic.dev/mcp/client/ | MCPServerStdio/SSE/StreamableHTTP, config loading, lifecycle |
| MCP Overview | https://ai.pydantic.dev/mcp/overview/ | Architecture, MCPServer vs FastMCPToolset |
| FastMCP Client | https://ai.pydantic.dev/mcp/fastmcp-client/ | FastMCPToolset, tool transformation, OAuth |
| MCP API Reference | https://ai.pydantic.dev/api/mcp/ | Class signatures, all parameters |
| Logfire Integration | https://ai.pydantic.dev/logfire/ | Instrumentation methods, span structure, OTel without Logfire |
| InstrumentedModel API | https://ai.pydantic.dev/api/models/instrumented/ | InstrumentationSettings params, schema versions |
| Toolsets | https://ai.pydantic.dev/toolsets/ | FilteredToolset, PrefixedToolset, composition |

### Tier 1: GitHub

| Page | URL | Key Content |
|------|-----|-------------|
| MCP Tool Filtering Issue | https://github.com/pydantic/pydantic-ai/issues/1432 | FilteredToolset resolution |
| MCP Allowlist Issue | https://github.com/pydantic/pydantic-ai/issues/1219 | Tool allowlisting feature request |

### Tier 2: Third-Party Technical

| Page | URL | Key Content |
|------|-----|-------------|
| SigNoz PydanticAI Observability | https://signoz.io/docs/pydantic-ai-observability/ | OTel without Logfire, span hierarchy |
| Langfuse Integration | https://langfuse.com/integrations/frameworks/pydantic-ai/ | Alternative OTel backend |
| Blog: Filter MCP Tools | http://blog.pamelafox.org/2025/09/filter-tools-from-mcp-servers.html | FilteredToolset practical usage |

---

## Evaluation

**Verdict**: PydanticAI's MCP and OTel capabilities are mature, production-grade, and would eliminate 600-900 LOC of custom implementation while providing significantly richer functionality. The MCP integration handles all three transports, config file loading, tool filtering, and advanced features (sampling, elicitation, resources). The OTel integration is genuinely OTel-native (not Logfire-locked), follows GenAI semantic conventions, and works with any OTel-compatible backend via standard `TracerProvider` injection.

**For picobot specifically**: The Phase 8 MCP client work (~400-600 LOC) would be reduced to ~10-20 lines of configuration. The OTel work (~200-300 LOC) would be reduced to ~5-10 lines plus ~50 LOC for a custom SQLite exporter. The total savings of ~600-900 LOC comes with the trade-off of adopting PydanticAI as the agent framework, which is the subject of the parent research query.

**Strength of evidence**: High. All findings come from official PydanticAI documentation (ai.pydantic.dev) and verified against the GitHub source repository. The OTel-without-Logfire path is explicitly documented with code examples. The MCP integration is well-documented across multiple transport types.
