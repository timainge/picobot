# Sources: Should picobot adopt PydanticAI or a similar framework?

All sources cited across 3 completed lines of enquiry + 3 prior research reports.

## Tier 1: Official Documentation

| # | URL | Title | Cited In |
|---|-----|-------|----------|
| 1 | https://ai.pydantic.dev/ | PydanticAI Homepage | enquiry-1 |
| 2 | https://ai.pydantic.dev/agent/ | Agents Documentation | enquiry-1, enquiry-7 |
| 3 | https://ai.pydantic.dev/toolsets/ | Toolsets Documentation | enquiry-1, enquiry-2, enquiry-7 |
| 4 | https://ai.pydantic.dev/api/toolsets/ | Toolsets API Reference | enquiry-1, enquiry-7 |
| 5 | https://ai.pydantic.dev/tools/ | Function Tools Documentation | enquiry-1 |
| 6 | https://ai.pydantic.dev/tools-advanced/ | Advanced Tool Features | enquiry-1 |
| 7 | https://ai.pydantic.dev/dependencies/ | Dependencies Documentation | enquiry-1 |
| 8 | https://ai.pydantic.dev/graph/ | Graph Documentation | enquiry-1, enquiry-7 |
| 9 | https://ai.pydantic.dev/version-policy/ | Version Policy | enquiry-1 |
| 10 | https://ai.pydantic.dev/mcp/client/ | MCP Client Documentation | enquiry-2 |
| 11 | https://ai.pydantic.dev/mcp/overview/ | MCP Overview | enquiry-2 |
| 12 | https://ai.pydantic.dev/mcp/fastmcp-client/ | FastMCP Client Documentation | enquiry-2 |
| 13 | https://ai.pydantic.dev/api/mcp/ | MCP API Reference | enquiry-2 |
| 14 | https://ai.pydantic.dev/logfire/ | Logfire/OTel Integration | enquiry-2, enquiry-7 |
| 15 | https://ai.pydantic.dev/api/models/instrumented/ | InstrumentedModel API | enquiry-2, enquiry-7 |
| 16 | https://ai.pydantic.dev/direct/ | Direct Model Requests | enquiry-7 |
| 17 | https://ai.pydantic.dev/api/tools/ | Tools API (ToolDefinition) | enquiry-7 |
| 18 | https://ai.pydantic.dev/api/models/base/ | Model Base API | enquiry-7 |
| 19 | https://ai.pydantic.dev/multi-agent-applications/ | Multi-Agent Patterns | enquiry-7 |
| 20 | https://ai.pydantic.dev/install/ | Installation (pydantic-ai-slim) | enquiry-7 |
| 21 | https://github.com/pydantic/pydantic-ai | GitHub Repository | enquiry-1 |
| 22 | https://pypi.org/project/pydantic-ai/ | PyPI Package | enquiry-1 |
| 23 | https://github.com/jlowin/fastmcp | FastMCP GitHub | enquiry-7 |

## Tier 2: Technical Analysis

| # | URL | Title | Cited In |
|---|-----|-------|----------|
| 24 | https://deepwiki.com/pydantic/pydantic-ai/2.2-tools-system | DeepWiki: Tool System Internals | enquiry-1, enquiry-7 |
| 25 | https://deepwiki.com/pydantic/pydantic-ai/2.1-agent-run-lifecycle | DeepWiki: Agent Run Lifecycle | enquiry-7 |
| 26 | https://signoz.io/docs/pydantic-ai-observability/ | SigNoz PydanticAI Observability | enquiry-2 |
| 27 | https://langfuse.com/integrations/frameworks/pydantic-ai/ | Langfuse Integration | enquiry-2 |
| 28 | http://blog.pamelafox.org/2025/09/filter-tools-from-mcp-servers.html | Filter MCP Tools Blog | enquiry-2 |
| 29 | https://nextbuild.co/blog/ai-agent-frameworks-benchmarked-pydanticai | AI Frameworks Benchmarked | enquiry-1 |

## Prior Research Reports (Internal)

| # | Path | Topic | Key Finding Used |
|---|------|-------|-----------------|
| 30 | docs/research/plugin-system/report.md | Plugin System Design | PydanticAI toolset comparison, context bloat analysis |
| 31 | docs/research/mcp-support/report.md | MCP Implementation | 400-600 LOC estimate, security requirements |
| 32 | docs/research/opentelemetry/report.md | OTel Instrumentation | 200-300 LOC estimate, span tree design, AG2 reference |
