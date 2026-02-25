# Research Report: OpenTelemetry Instrumentation for AI Agent Frameworks

**Date**: 2026-02-22
**Status**: Complete
**Lines of Enquiry**: 7

---

## 1. OpenTelemetry Python SDK: Stability, Performance, and API Patterns

### Stability

The OpenTelemetry Python SDK has reached production maturity. The tracing API and SDK (traces signal) are **stable** as of the current specification. The logs signal is nearing stability with some breaking changes expected during the transition. The project follows independent versioning for API, SDK, semantic conventions, and contrib components.

The Python SDK on PyPI reports over 224 million monthly downloads, making Python one of the most instrumented languages in the ecosystem. The core packages are:

- `opentelemetry-api`: 65.8 kB -- abstract interfaces and no-op implementations
- `opentelemetry-sdk`: 171.5 kB -- reference implementation

This separation means libraries can depend on the API alone (zero runtime overhead if no SDK is configured), while applications choose the SDK and exporters.

### Performance Overhead

The SDK runs benchmark tests on every commit to the repository, tracking performance trends of critical operations. While the official benchmarks are rendered as interactive charts (not easily extractable as static numbers), the general guidance is:

- Span creation and attribute setting overhead is in the **low microseconds** range
- The `BatchSpanProcessor` (default) buffers spans and exports asynchronously, minimizing hot-path impact
- `SimpleSpanProcessor` exports synchronously on span end (suitable for development, not production)
- Head-based sampling makes decisions at trace start, avoiding processing of unsampled spans entirely
- Span attribute filtering processors add less than 5% CPU overhead

For picobot's use case (tens of spans per agent turn, not thousands per second), the overhead is negligible -- likely under 1ms total per `process_direct()` call.

### API Patterns for Custom Spans

The core pattern for manual instrumentation:

```python
from opentelemetry import trace
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor

provider = TracerProvider()
provider.add_span_processor(BatchSpanProcessor(exporter))
trace.set_tracer_provider(provider)

tracer = trace.get_tracer("picobot.agent")
```

Span creation uses context managers for automatic lifecycle management:

```python
with tracer.start_as_current_span("agent.process_direct") as span:
    span.set_attribute("session.key", session_key)
    with tracer.start_as_current_span("agent.llm_call") as llm_span:
        llm_span.set_attribute("gen_ai.request.model", model)
```

Child spans are automatically parented to the current span via context propagation. The decorator `@tracer.start_as_current_span("name")` simplifies single-span functions.

Key API methods:

- `span.set_attribute(key, value)` -- add key-value metadata
- `span.add_event(name, attributes)` -- record timestamped events within a span
- `span.set_status(Status(StatusCode.ERROR))` -- mark failures
- `span.record_exception(exc)` -- capture exception details
- `trace.Link(context)` -- create causal links between non-hierarchical spans

### Dependency Footprint

Minimal installation requires only `opentelemetry-api` + `opentelemetry-sdk`. The semantic conventions package (`opentelemetry-semantic-conventions`) is optional. Exporters are separate packages installed as needed. No C extensions or heavy dependencies.

---

## 2. How Other AI/LLM Frameworks Instrument with OpenTelemetry

### OpenLLMetry (Traceloop)

The most widely adopted open-source LLM observability library (6.8k GitHub stars). Built on top of OpenTelemetry with auto-instrumentation for 16+ LLM providers (OpenAI, Anthropic, Google, Cohere, Mistral, Groq, AWS Bedrock/SageMaker) and 7 vector databases (Chroma, Pinecone, Qdrant, Weaviate, Milvus, LanceDB, Marqo).

Initialization is minimal:

```python
from traceloop.sdk import Traceloop
Traceloop.init(disable_batch=True)
```

It monkey-patches provider SDKs to automatically create spans for every LLM call, capturing prompts, completions, token counts, and model metadata. Supports 25+ observability backends.

### OpenInference (Arize Phoenix)

Defines its own semantic conventions complementary to OpenTelemetry with five span kinds:

| Span Kind | Purpose |
|-----------|---------|
| `LLM` | Language model completions and embeddings |
| `CHAIN` | Orchestrated sequences of operations |
| `TOOL` | External function calls and APIs |
| `AGENT` | Agentic decision-making loops |
| `RETRIEVER` | Vector store and knowledge retrieval |

Provides 30+ Python instrumentation packages for specific frameworks. Natively supported by Phoenix but works with any OTel-compatible backend.

### AG2 (AutoGen successor)

The most relevant reference for picobot because it instruments a multi-agent framework. AG2 classifies spans using a custom `ag2.span.type` attribute:

| Span Type | Name Format | Trigger |
|-----------|-------------|---------|
| `conversation` | `conversation {agent}` | `run`, `initiate_chat` |
| `agent` | `invoke_agent {agent}` | `generate_reply` calls |
| `llm` | `chat {model}` | `OpenAIWrapper.create()` |
| `tool` | `execute_tool {func}` | `execute_function` calls |
| `code_execution` | `execute_code {agent}` | Code-execution handlers |
| `human_input` | `await_human_input {agent}` | Human input requests |
| `speaker_selection` | `speaker_selection` | Group chat routing |

AG2 uses `CLIENT` span kind for outbound LLM API calls and `INTERNAL` for agent turns, tool runs, and conversations. Instrumentation is explicit via `instrument_agent()`, `instrument_llm_wrapper()`, and `instrument_pattern()` functions.

### LangSmith/LangChain

LangSmith added OpenTelemetry export support, allowing traces generated by LangChain's built-in tracing to be exported via OTLP. Span structure follows the LangChain Expression Language (LCEL) chain structure.

### Common Patterns Across Frameworks

All frameworks converge on:
- **Token counts** as span attributes (`gen_ai.usage.input_tokens`, `gen_ai.usage.output_tokens`)
- **Model name** as a span attribute
- **Tool name + arguments** on tool execution spans
- **Hierarchical span trees** reflecting the logical execution structure
- **Opt-in content capture** for prompts/responses (privacy-sensitive)

---

## 3. Span Tree Design for a ReAct Agent

### Proposed Span Hierarchy for Picobot

```
session (root)                              # process_direct() call
  |
  +-- iteration.1                           # ReAct loop iteration
  |     |
  |     +-- llm.call                        # provider.chat() / chat_stream()
  |     |     attributes: model, tokens, cost, finish_reason
  |     |
  |     +-- tool.read_file                  # tool execution
  |     |     attributes: tool_name, args_hash, duration_ms, result_length
  |     |
  |     +-- tool.exec                       # another tool in same iteration
  |           attributes: tool_name, args_hash, duration_ms, result_length
  |
  +-- iteration.2
  |     |
  |     +-- llm.call
  |     +-- tool.web_search
  |     +-- tool.write_file
  |
  +-- iteration.3
        |
        +-- llm.call                        # final response (no tool calls)
              attributes: model, tokens, cost, finish_reason=stop
```

### OpenTelemetry Semantic Conventions Alignment

The OTel GenAI semantic conventions (currently in development status) define standard attribute names. Picobot should use these where applicable:

**Session/Agent Span Attributes:**

| Attribute | Type | Description |
|-----------|------|-------------|
| `gen_ai.operation.name` | string | `"invoke_agent"` |
| `gen_ai.agent.name` | string | `"picobot"` |
| `gen_ai.conversation.id` | string | Session key |
| `picobot.iteration.count` | int | Total iterations in this call |
| `picobot.session.key` | string | Session identifier |

**LLM Call Span Attributes:**

| Attribute | Type | Description |
|-----------|------|-------------|
| `gen_ai.operation.name` | string | `"chat"` |
| `gen_ai.request.model` | string | Model name |
| `gen_ai.request.max_tokens` | int | Max tokens setting |
| `gen_ai.usage.input_tokens` | int | Prompt tokens |
| `gen_ai.usage.output_tokens` | int | Completion tokens |
| `gen_ai.response.finish_reason` | string | `"stop"`, `"tool_calls"` |
| `picobot.cost_usd` | float | Estimated cost |
| `picobot.iteration` | int | Current iteration number |

**Tool Execution Span Attributes:**

| Attribute | Type | Description |
|-----------|------|-------------|
| `gen_ai.operation.name` | string | `"execute_tool"` |
| `gen_ai.tool.name` | string | Tool name |
| `gen_ai.tool.call.id` | string | Tool call ID |
| `picobot.tool.duration_ms` | int | Execution time |
| `picobot.tool.result_length` | int | Result string length |
| `picobot.tool.error` | boolean | Whether execution errored |

**Sub-agent Span Attributes:**

| Attribute | Type | Description |
|-----------|------|-------------|
| `gen_ai.operation.name` | string | `"invoke_agent"` |
| `gen_ai.agent.name` | string | Sub-agent label |
| `picobot.subagent.id` | string | Task ID |
| `picobot.subagent.depth` | int | Nesting depth |
| `picobot.subagent.parent_session` | string | Parent session key |

### Span Events

Within the session span, key lifecycle events should be recorded:

- `session.start` -- with message preview
- `budget.compress` -- when token budget triggers compression
- `stuck.detected` -- when repeated tool call detected
- `error.transient` -- when retrying a transient LLM error
- `session.end` -- with final response preview and git commit SHA

### Content Capture Policy

Following OTel conventions, prompt/response content should be **opt-in** (not captured by default) to avoid bloating trace storage. A configuration flag `trace_content: bool = False` can enable it for debugging. When enabled, content goes into span events rather than attributes to avoid size limits.

---

## 4. Local SQLite Exporter

### Existing Implementations

**wperron/sqliteexporter** (Go, for the OTel Collector): Alpha-stage exporter that stores spans in SQLite with three tables: `spans`, `events`, `links`. Resource and Instrumentation Library data is denormalized (inlined) into the spans table for simpler querying. Attributes are stored as JSON strings, queryable via SQLite's JSON functions.

**sqlite-otel** (Collector binary): A lightweight, single-binary OTel Collector that stores traces, metrics, and logs in SQLite. Designed for edge deployments and development environments. Accepts OTLP over HTTP on port 4318. Default DB location: `~/.local/share/sqlite-otel/otel-collector.db`.

**No Python-native SQLite exporter exists.** This is a gap that picobot would need to fill with a custom `SpanExporter` implementation.

### Custom SpanExporter Implementation

The `SpanExporter` interface requires three methods:

```python
from opentelemetry.sdk.trace.export import SpanExporter, SpanExportResult
from opentelemetry.sdk.trace import ReadableSpan

class SQLiteSpanExporter(SpanExporter):
    def export(self, spans: Sequence[ReadableSpan]) -> SpanExportResult:
        """Write spans to SQLite. Called by BatchSpanProcessor."""
        ...
        return SpanExportResult.SUCCESS

    def shutdown(self) -> None:
        """Close DB connection."""
        ...

    def force_flush(self, timeout_millis: int = 30000) -> bool:
        """Ensure all buffered spans are written."""
        ...
```

### Proposed SQLite Schema

```sql
CREATE TABLE spans (
    trace_id        TEXT NOT NULL,
    span_id         TEXT NOT NULL,
    parent_span_id  TEXT,
    name            TEXT NOT NULL,
    kind            INTEGER NOT NULL,  -- 0=INTERNAL, 1=SERVER, 2=CLIENT, 3=PRODUCER, 4=CONSUMER
    start_time_ns   INTEGER NOT NULL,
    end_time_ns     INTEGER NOT NULL,
    status_code     INTEGER NOT NULL DEFAULT 0,  -- 0=UNSET, 1=OK, 2=ERROR
    status_message  TEXT,
    attributes      TEXT,  -- JSON object
    resource        TEXT,  -- JSON object (service.name, etc.)
    PRIMARY KEY (trace_id, span_id)
);

CREATE TABLE span_events (
    trace_id    TEXT NOT NULL,
    span_id     TEXT NOT NULL,
    name        TEXT NOT NULL,
    timestamp_ns INTEGER NOT NULL,
    attributes  TEXT,  -- JSON object
    FOREIGN KEY (trace_id, span_id) REFERENCES spans(trace_id, span_id)
);

CREATE TABLE span_links (
    trace_id        TEXT NOT NULL,
    span_id         TEXT NOT NULL,
    linked_trace_id TEXT NOT NULL,
    linked_span_id  TEXT NOT NULL,
    attributes      TEXT,  -- JSON object
    FOREIGN KEY (trace_id, span_id) REFERENCES spans(trace_id, span_id)
);

CREATE INDEX idx_spans_trace ON spans(trace_id);
CREATE INDEX idx_spans_name ON spans(name);
CREATE INDEX idx_spans_time ON spans(start_time_ns);
CREATE INDEX idx_events_span ON span_events(trace_id, span_id);
```

### Query Patterns

```sql
-- All spans in a trace, ordered as a tree
SELECT * FROM spans WHERE trace_id = ? ORDER BY start_time_ns;

-- Aggregate tool execution times
SELECT
    json_extract(attributes, '$.gen_ai.tool.name') as tool,
    COUNT(*) as calls,
    AVG(end_time_ns - start_time_ns) / 1e6 as avg_ms,
    SUM(end_time_ns - start_time_ns) / 1e6 as total_ms
FROM spans
WHERE name LIKE 'execute_tool%'
GROUP BY tool
ORDER BY total_ms DESC;

-- Token usage per session
SELECT
    json_extract(attributes, '$.gen_ai.conversation.id') as session,
    SUM(json_extract(attributes, '$.gen_ai.usage.input_tokens')) as input_tokens,
    SUM(json_extract(attributes, '$.gen_ai.usage.output_tokens')) as output_tokens
FROM spans
WHERE name LIKE 'chat%'
GROUP BY session;

-- Slowest tool calls
SELECT
    name,
    json_extract(attributes, '$.gen_ai.tool.name') as tool,
    (end_time_ns - start_time_ns) / 1e6 as duration_ms,
    json_extract(attributes, '$.gen_ai.conversation.id') as session
FROM spans
WHERE name LIKE 'execute_tool%'
ORDER BY duration_ms DESC
LIMIT 20;
```

### Storage Estimates

A typical picobot session with 5 iterations, 8 tool calls, and 5 LLM calls produces roughly 20 spans. At approximately 500 bytes per span row (with JSON attributes), that is roughly 10 KB per session. Even with 100 sessions per day, annual storage would be under 400 MB -- trivially manageable in SQLite.

---

## 5. Visualization Options for Local OTel Data

### Option A: Jaeger (All-in-One)

Jaeger provides a standalone binary with embedded storage (Badger/memory) and a web UI for trace visualization. Runs locally with no external dependencies.

- **Pros**: Purpose-built for trace visualization, excellent span tree rendering, search by service/operation/tags, comparison views
- **Cons**: Requires running a separate process, in-memory storage is ephemeral, Badger storage adds disk usage
- **Setup**: `docker run -p 16686:16686 jaegertracing/all-in-one` or download the binary

### Option B: Grafana + Tempo

Grafana Tempo is a high-scale distributed tracing backend. Combined with Grafana, it provides rich visualization. Local deployment via Docker Compose.

- **Pros**: Full-featured dashboards, can combine traces with metrics/logs, powerful query language (TraceQL)
- **Cons**: Heavier setup (3 containers: Collector, Tempo, Grafana), more suitable for production than personal use
- **Setup**: Docker Compose with OTel Collector, Tempo, and Grafana

### Option C: SQLite-Backed Custom Viewer

Build a lightweight viewer on top of the SQLite exporter, either as a TUI extension to picobot's existing dashboard or as a simple web page.

- **Pros**: Zero external dependencies, integrates with picobot's existing TUI dashboard, queryable via SQL, no running service needed
- **Cons**: Must build the visualization, limited compared to purpose-built tools
- **Implementation**: Extend picobot's existing FastAPI + HTMX web dashboard with a traces page, or add a `picobot traces` CLI command

### Option D: Console Exporter (Development)

The built-in `ConsoleSpanExporter` prints spans to stdout. Useful for development and debugging.

### Recommendation for Picobot

**Primary: SQLite exporter + custom viewer** (Option C). This aligns with picobot's philosophy of local-first, no external services. The existing web dashboard (FastAPI + HTMX) can be extended with a traces page. The existing TUI dashboard can show trace summaries.

**Secondary: Jaeger for deep debugging** (Option A). When detailed trace exploration is needed, the SQLite data can be re-exported to Jaeger via OTLP, or picobot can be configured to dual-export (SQLite + OTLP).

---

## 6. Sub-Agent Span Nesting and Context Propagation

### The Challenge

Picobot's sub-agents run as `asyncio.Task` instances within the same process. They share the same `TracerProvider` but need their own span hierarchy linked to the parent agent's trace.

### In-Process Context Propagation

Since sub-agents are in-process (not separate processes), context propagation is straightforward:

```python
# In AgentLoop.process_direct() or SubagentManager.spawn():
from opentelemetry.context import attach, detach, set_value
from opentelemetry import trace

# Capture current context (includes parent span)
parent_context = trace.get_current_span().get_span_context()
parent_link = trace.Link(parent_context)

# In the sub-agent task:
async def _run_subagent(self, task_id, task, label, depth):
    with tracer.start_as_current_span(
        f"invoke_agent {label}",
        links=[parent_link],  # Link back to parent
        attributes={
            "gen_ai.operation.name": "invoke_agent",
            "gen_ai.agent.name": label,
            "picobot.subagent.id": task_id,
            "picobot.subagent.depth": depth,
        }
    ) as span:
        # Sub-agent's iteration spans nest under this span
        ...
```

### Span Links vs. Parent-Child

Two options for connecting sub-agent traces to parent traces:

1. **Parent-child**: The sub-agent's root span is a child of the parent's spawn tool span. This creates a single, unified trace tree. However, since sub-agents run asynchronously and may complete long after the parent's `process_direct()` call ends, this can create artificially long parent spans.

2. **Span links** (recommended): The sub-agent starts a new root span but includes a `Link` to the parent span that spawned it. This preserves the causal relationship without requiring the parent span to remain open. The sub-agent gets its own trace or shares the parent's trace ID but with an independent span tree.

### Recommended Approach

Use **the same trace ID** but with **span links** rather than parent-child for async sub-agents:

```
Trace: abc123

Parent process_direct() span
  |-- iteration.1
  |     |-- llm.call
  |     +-- tool.spawn          <-- link source
  |-- iteration.2
  |     +-- llm.call (final)

Sub-agent span (linked to tool.spawn)    <-- link target
  |-- iteration.1
  |     |-- llm.call
  |     +-- tool.read_file
  |-- iteration.2
        +-- llm.call (final)
```

### Cross-Process Sub-Agents (Future)

If picobot ever moves to subprocess-based sub-agents, context propagation would use environment variables:

```python
carrier = {}
inject(carrier)  # Serialize current context
env["TRACEPARENT"] = carrier["traceparent"]
env["TRACESTATE"] = carrier.get("tracestate", "")
```

The child process extracts and continues the trace:

```python
carrier = {"traceparent": os.environ["TRACEPARENT"]}
ctx = extract(carrier)
with tracer.start_as_current_span("subagent", context=ctx):
    ...
```

This is not needed now but the architecture supports it.

---

## 7. Counter-Perspective: Is OpenTelemetry Overkill?

### Arguments Against OTel for Picobot

**Complexity cost**: OTel introduces new concepts (TracerProvider, SpanProcessor, Exporters, Propagators, Resources, Semantic Conventions) that add cognitive overhead. The existing `Tracer` class in `picobot/agent/trace.py` is 186 lines of simple, readable Python.

**Dependency cost**: Adding `opentelemetry-api` + `opentelemetry-sdk` + `opentelemetry-semantic-conventions` brings in 3 new packages (~240 KB total). Not heavy, but picobot currently has a lean dependency tree.

**Abstraction mismatch**: OTel is designed for distributed microservices. Picobot is a single-process agent. Many OTel concepts (propagators, baggage, cross-service correlation) are unnecessary.

**Existing solution works**: The current `Tracer` class captures exactly what picobot needs: per-turn token counts, tool call durations, and session summaries. The JSONL format is human-readable and grep-friendly.

### Arguments For OTel

**Standardization**: OTel semantic conventions for GenAI are being actively developed. Adopting them now means picobot's trace data is compatible with a growing ecosystem of tools.

**Visualization for free**: Any OTel-compatible backend (Jaeger, Grafana, Phoenix) can visualize picobot's traces without custom code.

**Span trees**: The current `Tracer` produces flat records (list of turns with nested tool calls). OTel provides proper span trees with parent-child relationships, timing waterfall views, and cross-span correlation.

**Sub-agent correlation**: Linking parent and sub-agent traces is a solved problem in OTel. The current system has no way to correlate a parent session's tool log with a sub-agent's execution.

**Future-proofing**: If picobot grows to support remote sub-agents, distributed tool execution, or multi-model routing, OTel's distributed tracing primitives become essential.

### Lighter Alternatives

1. **Structured logging with trace context**: Add a `trace_id` and `span_id` to loguru output. Use existing JSONL format but with hierarchical span IDs. No new dependencies.

2. **Custom span tree on the existing Tracer**: Extend `Trace`/`TurnTrace` dataclasses to support nesting and parent references. Add a tree renderer. Keeps the simple codebase but gains tree structure.

3. **Simple timing decorators**: A `@timed("operation_name")` decorator that records duration to the existing logger. Minimal intrusion.

4. **Hybrid approach**: Use the OTel API for span creation and context propagation (the lightweight part), but write a custom simple exporter instead of using the full SDK infrastructure. This gets the standard attribute names and span tree without the full BatchSpanProcessor machinery.

### Recommendation

**Adopt OTel, but minimally.** The value proposition for picobot is:

1. **Span trees** for understanding agent execution flow (the main gap in the current system)
2. **Sub-agent correlation** (currently missing entirely)
3. **Ecosystem compatibility** (visualize in Jaeger/Phoenix when needed)

The implementation should:

- Use `SimpleSpanProcessor` (not batch) for immediate writes -- picobot generates few spans
- Write a thin `SQLiteSpanExporter` (~100 lines) to replace JSONL
- Keep the existing `Tracer` API as a facade if desired, but backed by OTel internally
- Add the OTel packages as optional dependencies (`pip install picobot[tracing]`)
- Default to OTel disabled; enable via config flag

This gives picobot standardized traces with proper span trees while keeping the dependency optional and the implementation simple.

---

## 8. Framework-Adoption Recommendations (from cross-cutting research)

The [framework-adoption report](../framework-adoption/report.md) evaluated PydanticAI and alternatives, concluding with **Strategy E: Layered Adoption**. The OTel-specific recommendations reinforce and extend this report's findings:

### Confirmed: Native OTel Implementation (Strategy E, Phase 2)

The framework-adoption research confirms that PydanticAI's OTel integration — while production-grade and single-line (`Agent.instrument_all()`) — is tightly coupled to the Agent framework. Picobot should **implement OTel natively** (~200-300 LOC + ~50 LOC SQLite exporter) following the same **GenAI Semantic Conventions v1.37.0** that PydanticAI uses. This ensures ecosystem compatibility (traces work with Jaeger, SigNoz, Grafana Tempo, Langfuse, and any OTel-compatible backend) without the framework dependency.

Key attribute names to mirror from PydanticAI for ecosystem compatibility:
- `gen_ai.operation.name`, `gen_ai.request.model`, `gen_ai.usage.input_tokens`, `gen_ai.usage.output_tokens`
- `gen_ai.tool.name`, `gen_ai.tool.call.id`
- `gen_ai.agent.name`, `gen_ai.conversation.id`

This aligns exactly with the span attribute tables in Section 3 of this report — no design changes needed, just confirmation that these are the right conventions.

### FastMCP for MCP-OTel Correlation

When MCP client support arrives (Phase 8), MCP tool calls should produce OTel spans just like native tool calls. The framework-adoption report recommends **FastMCP** (independent package, `pip install fastmcp`, no PydanticAI dependency) as the MCP client library. The OTel instrumentation should wrap MCP tool proxy calls with the same `execute_tool` span structure used for native tools, with an additional `picobot.tool.source: "mcp"` attribute to distinguish provenance.

### Sub-Agent Tracing: Consistent with Top-Level

The framework-adoption report's Phase 4 (PydanticAI Agent for sub-agents) is **not being adopted** — picobot requires consistent mechanisms for knowledge, tools, and state management across top-level and sub-agents. This means sub-agent OTel tracing uses the same native instrumentation as the parent agent (as designed in Section 6 of this report), not a PydanticAI-delegated tracing model. The span link approach for async sub-agents remains the correct design.

### AG2 as Reference Implementation

The framework-adoption report's alternative frameworks comparison confirms AG2 (AutoGen successor) as the closest architectural reference for picobot's multi-agent OTel tracing. AG2's span type classification (`conversation`, `agent`, `llm`, `tool`, `code_execution`) maps well to picobot's proposed hierarchy. Worth studying AG2's `instrument_agent()` and `instrument_pattern()` functions when implementing Phase 2.

### Implementation Options

The framework-adoption research surfaces three viable implementation paths for OTel:

| Option | Description | Effort | Dependency |
|--------|-------------|--------|------------|
| **A: Native (recommended)** | Implement OTel directly using `opentelemetry-api` + `opentelemetry-sdk`, following GenAI Semantic Conventions v1.37.0 | ~250-350 LOC | OTel packages only (optional) |
| **B: PydanticAI InstrumentedModel** | Use PydanticAI's `InstrumentedModel` wrapper for LLM call tracing only | ~50 LOC | PydanticAI (couples to framework) |
| **C: OpenLLMetry auto-instrumentation** | Use Traceloop's `openllmetry` for automatic Anthropic SDK instrumentation | ~10 LOC setup | openllmetry package |

**Option A is recommended.** Option B couples picobot to PydanticAI for marginal LOC savings. Option C provides LLM call tracing for free but cannot instrument picobot's agent loop, tool execution, sub-agents, or custom events (budget compression, stuck detection). Option A is the only path that instruments the full agent lifecycle with picobot-specific spans.

Option C could complement Option A: use OpenLLMetry for automatic LLM SDK instrumentation as a safety net, while Option A instruments the agent-level concerns. This is a "belt and suspenders" approach that adds ~10 lines of setup for redundant LLM call coverage.

---

## 9. Implementation Roadmap for Picobot

> **Note**: This roadmap incorporates the framework-adoption recommendations above. The implementation is native OTel (Option A), using GenAI Semantic Conventions v1.37.0 for PydanticAI ecosystem compatibility without the framework dependency.

### Phase 1: Core Infrastructure

1. Add `opentelemetry-api`, `opentelemetry-sdk`, `opentelemetry-semantic-conventions` as optional dependencies
2. Create `picobot/agent/otel.py` with:
   - `SQLiteSpanExporter` class
   - `setup_tracing(db_path, service_name)` initialization function
   - `get_tracer(name)` convenience wrapper
3. Guard all OTel usage behind `OTEL_AVAILABLE` sentinel (like `PLAYWRIGHT_AVAILABLE`)

### Phase 2: Agent Loop Instrumentation

1. Instrument `process_direct()` with a root span
2. Wrap each ReAct iteration in a child span
3. Wrap `_call_llm()` in a span with token/cost attributes
4. Wrap tool execution in spans with tool name/duration attributes
5. Record span events for budget compression, stuck detection, transient errors

### Phase 3: Sub-Agent Tracing

1. Capture parent span context before `asyncio.create_task()`
2. Create sub-agent root spans with links to parent spawn tool span
3. Instrument the sub-agent's internal loop identically to the parent

### Phase 4: Visualization

1. Add `picobot traces` CLI command for listing and inspecting traces from SQLite
2. Extend the web dashboard with a traces page (span tree view, waterfall timeline)
3. Optional: support OTLP export to Jaeger/Phoenix via config

### Migration Path

The existing `Tracer` class and JSONL output can coexist with OTel tracing during migration. The `ToolCallLogger` continues to serve its purpose (per-session JSONL logs for git commit messages and session summaries). OTel traces provide the higher-level observability layer.

---

## 10. Key Findings Summary

| Finding | Detail |
|---------|--------|
| OTel Python SDK stability | Traces API/SDK are stable; GenAI semantic conventions are in development |
| Performance overhead | Negligible for picobot's scale (tens of spans per session) |
| Package size | ~240 KB for API + SDK + semconv |
| Best reference implementation | AG2's multi-agent OTel tracing (closest to picobot's architecture) |
| SQLite exporter | No Python implementation exists; must build custom (~100-150 lines) |
| Recommended span tree | session > iteration > llm_call / tool_call, with span links for sub-agents |
| Visualization | SQLite-backed custom viewer (primary) + Jaeger (secondary) |
| Sub-agent propagation | Same trace ID with span links (not parent-child) for async agents |
| Biggest win | Span trees + sub-agent correlation (gaps in current system) |
| Biggest risk | Over-engineering; mitigate by keeping OTel optional and minimal |
| Framework-adoption alignment | Native OTel (Strategy E Phase 2) confirmed; same GenAI conventions as PydanticAI, no framework dependency |
| Sub-agent consistency | Same native OTel instrumentation for top-level and sub-agents; PydanticAI sub-agent path rejected |
