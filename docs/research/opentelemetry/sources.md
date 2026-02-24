# Sources: OpenTelemetry Instrumentation for AI Agent Frameworks

**Date**: 2026-02-22

---

## Official OpenTelemetry Documentation

- [OpenTelemetry Python SDK](https://github.com/open-telemetry/opentelemetry-python) -- GitHub repository, API reference, and release history
- [Python Manual Instrumentation Guide](https://opentelemetry.io/docs/languages/python/instrumentation/) -- spans, attributes, events, context propagation
- [Python Exporters](https://opentelemetry.io/docs/languages/python/exporters/) -- exporter configuration and custom exporter interface
- [Python Benchmarks](https://opentelemetry.io/docs/languages/python/benchmarks/) -- per-commit performance tracking
- [OpenTelemetry Status Page](https://opentelemetry.io/status/) -- signal maturity status (traces, metrics, logs)
- [Versioning and Stability](https://opentelemetry.io/docs/specs/otel/versioning-and-stability/) -- stability guarantees and versioning policy
- [Context Propagation](https://opentelemetry.io/docs/concepts/context-propagation/) -- W3C TraceContext, inject/extract, cross-process
- [Traces Concepts](https://opentelemetry.io/docs/concepts/signals/traces/) -- spans, span context, links, events
- [Performance Benchmark Spec](https://opentelemetry.io/docs/specs/otel/performance-benchmark/) -- benchmark methodology
- [Tracing API Spec](https://opentelemetry.io/docs/specs/otel/trace/api/) -- tracer, span, context API specification
- [Stability Proposal Announcement (2025)](https://opentelemetry.io/blog/2025/stability-proposal-announcement/) -- evolving stabilization practices

## GenAI Semantic Conventions

- [Semantic Conventions for GenAI Agent Spans](https://opentelemetry.io/docs/specs/semconv/gen-ai/gen-ai-agent-spans/) -- create_agent, invoke_agent span conventions
- [Semantic Conventions for Generative AI Spans](https://opentelemetry.io/docs/specs/semconv/gen-ai/gen-ai-spans/) -- inference, embeddings, retrieval, tool execution spans
- [Semantic Conventions for GenAI Systems](https://opentelemetry.io/docs/specs/semconv/gen-ai/) -- overview of all GenAI conventions
- [Semantic Conventions for GenAI Metrics](https://opentelemetry.io/docs/specs/semconv/gen-ai/gen-ai-metrics/) -- token usage, duration, error rate metrics

## Python SDK Internals

- [SpanExporter Interface Source](https://github.com/open-telemetry/opentelemetry-python/blob/main/opentelemetry-sdk/src/opentelemetry/sdk/trace/export/__init__.py) -- SpanExporter, BatchSpanProcessor, SimpleSpanProcessor implementation
- [InMemorySpanExporter Source](https://github.com/open-telemetry/opentelemetry-python/blob/main/opentelemetry-sdk/src/opentelemetry/sdk/trace/export/in_memory_span_exporter.py) -- reference exporter implementation
- [opentelemetry-api on PyPI](https://pypi.org/project/opentelemetry-api/) -- package size and dependency information (65.8 kB)
- [opentelemetry-sdk on PyPI](https://pypi.org/project/opentelemetry-sdk/) -- package size and dependency information (171.5 kB)
- [Python SDK Releases](https://github.com/open-telemetry/opentelemetry-python/releases) -- changelog and version history
- [Spans and Context (DeepWiki)](https://deepwiki.com/open-telemetry/opentelemetry-python/3.1-spans-and-context) -- internal architecture documentation

## AI/LLM Observability Frameworks

- [OpenLLMetry (Traceloop)](https://github.com/traceloop/openllmetry) -- open-source LLM observability on top of OpenTelemetry (6.8k stars)
- [OpenInference (Arize)](https://github.com/Arize-ai/openinference) -- OpenTelemetry instrumentation for AI observability, span kind definitions
- [Arize Phoenix](https://github.com/Arize-ai/phoenix) -- AI observability and evaluation platform
- [LangSmith OpenTelemetry Support](https://blog.langchain.com/opentelemetry-langsmith/) -- LangChain's OTLP export integration
- [LangChain Trace with OpenTelemetry](https://docs.langchain.com/langsmith/trace-with-opentelemetry) -- configuration documentation
- [OpenLLMetry LangChain Instrumentation](https://github.com/traceloop/openllmetry/tree/main/packages/opentelemetry-instrumentation-langchain) -- LangChain-specific instrumentation package

## AG2 Multi-Agent Tracing

- [AG2 OpenTelemetry Tracing Blog Post](https://docs.ag2.ai/latest/docs/blog/2026/02/08/AG2-OpenTelemetry-Tracing/) -- span types, attributes, distributed tracing, instrumentation API

## SQLite Exporters

- [wperron/sqliteexporter](https://github.com/wperron/sqliteexporter) -- Go-based SQLite exporter for OTel Collector (schema design, JSON attributes)
- [SQLite OTEL Collector Documentation](https://dev.manishsinha.me/sqlite-otel/docs/) -- single-binary collector with embedded SQLite storage
- [OpenTelemetry SQLite3 Instrumentation](https://opentelemetry-python-contrib.readthedocs.io/en/latest/instrumentation/sqlite3/sqlite3.html) -- instrumenting SQLite3 operations (not exporting to SQLite)

## Visualization and Backends

- [Grafana Tempo](https://grafana.com/oss/tempo/) -- distributed tracing backend
- [How to Configure Grafana Tempo as OTel Backend](https://oneuptime.com/blog/post/2026-02-06-grafana-tempo-opentelemetry-trace-backend/view) -- setup guide
- [Top OpenTelemetry Backends](https://uptrace.dev/blog/opentelemetry-backend) -- comparison of storage and visualization options
- [OpenTelemetry vs Tempo](https://signoz.io/comparisons/opentelemetry-vs-tempo/) -- feature comparison

## Agent Tracing Patterns

- [How to Trace AI Agent Execution Flows with OpenTelemetry](https://oneuptime.com/blog/post/2026-02-06-trace-ai-agent-execution-flows-opentelemetry/view) -- span hierarchy, attribute conventions, multi-agent coordination
- [How to Trace Python Subprocess Calls with OpenTelemetry](https://oneuptime.com/blog/post/2026-02-06-trace-python-subprocess-calls-opentelemetry/view) -- context propagation via environment variables
- [AI Agents Observability with OpenTelemetry and VictoriaMetrics](https://victoriametrics.com/blog/ai-agents-observability/) -- auto-instrumentation approaches, deployment patterns
- [The AI Engineer's Guide to LLM Observability](https://agenta.ai/blog/the-ai-engineer-s-guide-to-llm-observability-with-opentelemetry) -- comprehensive guide to LLM observability concepts
- [LLM Observability Concepts (Agenta)](https://agenta.ai/docs/observability/concepts) -- span tree structures for LLM applications
- [OpenTelemetry Trace Semantic Conventions for the LLM Stack (LangTrace)](https://github.com/Scale3-Labs/langtrace/discussions/71) -- community discussion on LLM-specific conventions

## Comparisons and Decision Guides

- [OpenTelemetry vs Simple Application Logging](https://oneuptime.com/blog/post/2026-02-06-opentelemetry-vs-simple-application-logging/view) -- when each approach is appropriate, overhead analysis
- [Are There Alternatives to OpenTelemetry?](https://signoz.io/blog/opentelemetry-alternatives/) -- comparison with Prometheus, Jaeger, Zipkin
- [Best LLM Observability Tools (2025)](https://www.firecrawl.dev/blog/best-llm-observability-tools) -- tool comparison
- [Top Open-Source LLM Observability Tools (2025)](https://medium.com/@thepracticaldeveloper/top-open-source-llm-observability-tools-in-2025-d2d5cbf4b932) -- ecosystem overview
- [How to Minimize OpenTelemetry Performance Overhead](https://oneuptime.com/blog/post/2026-01-07-opentelemetry-performance-impact/view) -- production optimization strategies
- [OpenTelemetry 2026 Outlook](https://www.programming-helper.com/tech/opentelemetry-2026-observability-tracing-metrics-python-vendor-neutral) -- ecosystem trends and predictions

## Python SDK Tutorials

- [Manual Instrumentation with OpenTelemetry (Elastic)](https://www.elastic.co/observability-labs/blog/manual-instrumentation-python-apps-opentelemetry) -- step-by-step guide
- [Create Manual Spans in Python (SigNoz)](https://signoz.io/opentelemetry/manual-spans-in-python-application/) -- practical examples
- [OpenTelemetry Python Getting Started](https://opentelemetry.io/docs/languages/python/getting-started/) -- official tutorial
- [OpenTelemetry Python Cookbook](https://opentelemetry.io/docs/languages/python/cookbook/) -- common patterns and recipes
- [Python Propagation](https://opentelemetry.io/docs/languages/python/propagation/) -- context propagation in Python
- [Manual Tracing in Python (Adam Gardner)](https://agardner.net/manual-tracing-opentelemetry-python/) -- beginner-friendly guide
- [OpenTelemetry Python Tracing API (Uptrace)](https://uptrace.dev/opentelemetry/python-tracing.html) -- API reference with examples

## Performance

- [SDK Performance Discussion (#3374)](https://github.com/open-telemetry/opentelemetry-python/discussions/3374) -- community benchmarking discussion
- [OTel Component Performance Benchmarks (Blog)](https://opentelemetry.io/blog/2023/perf-testing/) -- benchmark methodology and results
- [Performance and Blocking of OpenTelemetry API](https://opentelemetry.io/docs/specs/otel/performance/) -- API performance guarantees
- [OpenTelemetry Python Span Attribute Filtering](https://johal.in/opentelemetry-python-traces-span-attribute-filtering-2026/) -- filtering patterns and overhead analysis
