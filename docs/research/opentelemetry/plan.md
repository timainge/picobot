# Research Plan: OpenTelemetry Instrumentation for AI Agent Frameworks

**Date**: 2026-02-22
**Mode**: deep
**Agent count**: 7

## Lines of Enquiry

1. What is the current state of OpenTelemetry Python SDK — stability, performance overhead, API patterns for custom span creation?
2. How are other AI/LLM frameworks instrumenting with OpenTelemetry (LangSmith/LangFuse, Arize Phoenix, OpenLLMetry, Traceloop)? What span structures do they use for agent loops?
3. What should the span tree look like for a ReAct agent — session > iteration > LLM call / tool call / sub-agent? What attributes should be captured (tokens, latency, tool names, errors)?
4. How does the local SQLite exporter work — existing implementations (opentelemetry-exporter-sqlite), schema design, query patterns for trace analysis?
5. What visualization options exist for local OTel data — Jaeger local, Grafana + Tempo, custom TUI/web viewers, SQLite-backed dashboards?
6. How should sub-agent spans nest — distributed tracing context propagation between parent and child agents, trace ID inheritance, cross-process span linking?
7. Counter-perspective: Is OpenTelemetry overkill for a personal AI agent? What are lighter alternatives (structured logging, custom trace format, simple timing decorators)? What is the dependency/complexity cost of OTel?

## Project Context Detected

Picobot already has: JSONL trace logging, tool call logs, session tracking, sub-agent registry. OTel would replace or augment these with standardized trace format.
