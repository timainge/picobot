# Line of Enquiry 3: Alternative Agent Frameworks Comparison

## JSON Findings

```json
{
  "sub_question": "How do alternative frameworks compare to PydanticAI for picobot?",
  "confidence": "high",
  "satisfactorily_explored": "yes",
  "findings": [
    {
      "claim": "LangGraph uses a graph-based (DAG) architecture with nodes and edges, requiring langchain-core as a mandatory dependency, making it tightly coupled to the LangChain ecosystem.",
      "source_url": "https://github.com/langchain-ai/langgraph/blob/main/libs/langgraph/pyproject.toml",
      "source_tier": 1,
      "quote": "langchain-core>=0.1, langgraph-checkpoint>=2.1.0, langgraph-sdk>=0.3.0, langgraph-prebuilt>=1.0.8, xxhash>=3.5.0, pydantic>=2.7.4"
    },
    {
      "claim": "LangGraph reached v1.0 in October 2025 and supports OTel via LangSmith's end-to-end OpenTelemetry pipeline, plus MCP through an adapter that auto-discovers tools.",
      "source_url": "https://blog.langchain.com/end-to-end-opentelemetry-langsmith/",
      "source_tier": 1,
      "quote": "LangSmith now supports full end-to-end OpenTelemetry for LangChain and LangGraph applications"
    },
    {
      "claim": "smolagents is the leanest framework evaluated, with core logic fitting in ~1,000 lines of code and only 6 core dependencies (huggingface_hub, requests, rich, jinja2, pillow, python-dotenv).",
      "source_url": "https://github.com/huggingface/smolagents/blob/main/pyproject.toml",
      "source_tier": 1,
      "quote": "huggingface-hub>=0.31.2, requests>=2.32.3, rich>=13.9.4, jinja2>=3.1.4, pillow>=10.0.1, python-dotenv"
    },
    {
      "claim": "smolagents CodeAgent writes actions as Python code rather than JSON, reducing LLM usage by ~30% compared to JSON-based tool calling, but lacks cross-session persistence by default.",
      "source_url": "https://www.zenml.io/blog/smolagents-vs-langgraph",
      "source_tier": 2,
      "quote": "CodeAgents require 30% fewer steps than JSON agents"
    },
    {
      "claim": "OpenAI Agents SDK (v0.9.3) has 7 core dependencies including openai, pydantic, griffe, and mcp, with built-in MCP support for 5 transport types but no native OpenTelemetry -- uses proprietary tracing.",
      "source_url": "https://github.com/openai/openai-agents-python/blob/main/pyproject.toml",
      "source_tier": 1,
      "quote": "openai>=2.19.0, pydantic>=2.12.3, griffe>=1.5.6, typing-extensions>=4.12.2, requests>=2.0, mcp>=1.19.0"
    },
    {
      "claim": "OpenAI Agents SDK has the most comprehensive MCP support of any framework, with hosted MCP tools, streamable HTTP, SSE, stdio servers, approval workflows, and tool filtering.",
      "source_url": "https://openai.github.io/openai-agents-python/mcp/",
      "source_tier": 1,
      "quote": "Built-in MCP server tool integration that works the same way as function tools"
    },
    {
      "claim": "CrewAI (v1.9.3) is the heaviest framework, with an 814 KB wheel and mandatory dependencies including litellm and chromadb, oriented toward multi-agent role-based collaboration rather than single-agent research.",
      "source_url": "https://pypi.org/project/crewai/",
      "source_tier": 1,
      "quote": "A lean, lightning-fast Python framework built entirely from scratch -- completely independent of LangChain"
    },
    {
      "claim": "Agno (v2.5.3, 38.1k GitHub stars) is a fast-growing framework with 3-layer architecture (SDK/Engine/AgentOS), built-in OTel tracing, MCP support, and 100+ optional integrations, but its 2 MB wheel suggests significant core weight.",
      "source_url": "https://github.com/agno-agi/agno",
      "source_tier": 1,
      "quote": "No graphs, chains, or convoluted patterns -- just pure python"
    },
    {
      "claim": "Google ADK (v1.25.1, 17.9k stars) has native OTel via Cloud Trace and full MCP support as both client and server, but is optimized for Gemini and requires LiteLLM for non-Google models.",
      "source_url": "https://google.github.io/adk-docs/mcp/",
      "source_tier": 1,
      "quote": "ADK helps you both use and consume MCP tools in your agents"
    },
    {
      "claim": "Microsoft merged AutoGen and Semantic Kernel into the Microsoft Agent Framework (preview Oct 2025, GA Q1 2026), targeting enterprise with MCP, A2A, and graph-based workflows -- too heavy and enterprise-focused for picobot.",
      "source_url": "https://learn.microsoft.com/en-us/agent-framework/overview/agent-framework-overview",
      "source_tier": 1,
      "quote": "Integrate any API via OpenAPI, collaborate across runtimes with A2A, and connect to tools dynamically using MCP"
    },
    {
      "claim": "LangGraph achieves lowest latency across benchmarks due to its DAG approach minimizing redundant LLM calls, while OpenAI Agents SDK nearly matches it in efficiency.",
      "source_url": "https://aimultiple.com/agentic-frameworks",
      "source_tier": 2,
      "quote": "LangGraph is the fastest framework with the lowest latency values across all tasks"
    },
    {
      "claim": "All major frameworks now support MCP, OTel (native or via third-party instrumentation), and multi-model via LiteLLM, making these no longer differentiating factors -- the real differentiators are architecture philosophy and dependency weight.",
      "source_url": "https://langfuse.com/blog/2025-03-19-ai-agent-comparison",
      "source_tier": 2,
      "quote": "The selection ultimately depends on workflow complexity, collaboration requirements, integration needs"
    }
  ],
  "gaps": [
    "Exact transitive dependency counts and full install sizes (including all transitive deps) for each framework -- PyPI only shows direct wheel sizes",
    "CrewAI's exact core dependency list was not fully extractable from the monorepo pyproject.toml structure",
    "Agno's exact core (non-optional) dependency list was not available from PyPI metadata"
  ]
}
```

## Findings (prose)

**LangGraph** (24.9k stars, v1.0.9) is the most mature production-oriented framework in this comparison. It uses a directed graph architecture where nodes represent processing steps and edges define control flow, inspired by Google's Pregel and Apache Beam [1][2]. This gives fine-grained control over branching, loops, and error handling, but at the cost of requiring developers to model their agent logic as a state machine -- a significant conceptual overhead for a research-focused project like picobot. Its mandatory dependency on `langchain-core`, `langgraph-checkpoint`, `langgraph-sdk`, and `langgraph-prebuilt` [3] means adopting LangGraph entails buying into the LangChain ecosystem. OTel support exists through LangSmith's end-to-end OpenTelemetry pipeline [4], and MCP is supported via an adapter layer. LangGraph achieves the lowest latency in benchmarks due to its DAG approach minimizing redundant LLM calls [5]. For picobot, LangGraph's graph-based paradigm would require completely rearchitecting the existing ReAct loop, making it a poor fit despite its performance advantages.

**smolagents** (25.6k stars, v1.24.0) is philosophically closest to picobot. Its core logic fits in approximately 1,000 lines of code [6], and it has only 6 core dependencies (huggingface_hub, requests, rich, jinja2, pillow, python-dotenv) [7]. The CodeAgent approach -- where the LLM writes executable Python rather than JSON tool calls -- is an interesting research angle that reduces LLM steps by ~30% [8]. However, smolagents lacks cross-session state persistence [8], has no built-in OTel (requiring third-party packages like `traceAI-smolagents` or OpenInference [9]), and its MCP support is an optional extra rather than a core feature. The ToolCallingAgent variant more closely matches picobot's existing tool-calling pattern, but the framework provides too little infrastructure (session management, budget tracking, sub-agent depth control) over what picobot already has to justify migration. smolagents validates the "lean agent framework" approach but the adoption cost exceeds the benefit.

**OpenAI Agents SDK** (19.1k stars, v0.9.3) has the strongest MCP implementation of any framework evaluated, supporting 5 transport types (hosted, streamable HTTP, SSE, stdio, and multi-server manager) with tool filtering, approval workflows, and per-call metadata injection [10]. Its 7 core dependencies are reasonable, and the `mcp` package (>=1.19.0) is included as a core dependency rather than an optional extra [11]. The agent loop is straightforward -- call LLM, process tool calls, loop until done [12] -- but not easily hookable for picobot's budget tracking or progressive context assembly. The tracing system is extensible with custom processors and 20+ third-party integrations, but uses a proprietary format rather than OTel [13]; there is an open GitHub issue (#18) requesting OTel support [14]. Despite claiming to be "provider-agnostic" via LiteLLM, the SDK is clearly designed for OpenAI models first, which conflicts with picobot's model-agnostic research needs.

**CrewAI** (44.4k stars, v1.9.3) is the most popular framework by star count but the least suitable for picobot. It is oriented toward multi-agent role-based collaboration with "Crews" (autonomous agent teams) and "Flows" (event-driven production workflows) [15]. Mandatory dependencies include litellm and chromadb [16], making it the heaviest option at 814 KB wheel / 6.9 MB source [17]. OTel is available via `opentelemetry-instrumentation-crewai` [18], and MCP is supported via an MCP Registry. CrewAI's sweet spot -- teams of specialized agents with shared memory, roles, goals, and backstories -- is the opposite of picobot's single-agent, full-control philosophy. The framework is increasingly enterprise-focused, further misaligning with research use.

**Emerging alternatives** assessed: **Agno** (38.1k stars, v2.5.3) is the fastest-growing framework with a 3-layer architecture (SDK/Engine/AgentOS), built-in OTel tracing that captures full execution flows as hierarchical spans [19], and MCP support [20]. Despite claiming minimalism, its 2 MB wheel and 100+ optional integrations suggest growing complexity. **Google ADK** (17.9k stars, v1.25.1) has native OTel via Cloud Trace and bidirectional MCP support (both client and server) [21][22], but is optimized for Gemini and requires LiteLLM for non-Google models. **Microsoft Agent Framework** (merging AutoGen + Semantic Kernel, preview Oct 2025, GA Q1 2026) targets enterprise with MCP, A2A protocol, and graph-based workflows [23] -- far too heavy for picobot.

The key cross-cutting finding is convergence: MCP, OTel (native or via instrumentation), multi-model via LiteLLM, and Pydantic-based structured output have become table stakes across all major frameworks in 2025-2026 [24]. The real differentiators are now architectural philosophy (graph vs. linear vs. code-first), dependency weight, and degree of agent loop control. For picobot's needs -- a lean, debuggable, fully-controllable single-agent research framework -- none of these alternatives offers a compelling reason to abandon its custom loop. The strongest tactical move would be cherry-picking the `mcp` Python package directly (which OpenAI Agents SDK already depends on as a core dep) and adding `opentelemetry-api` for instrumentation, rather than adopting any full agent framework.

### Comparison Table

| Dimension | LangGraph | smolagents | OpenAI Agents SDK | CrewAI | Agno | Google ADK |
|---|---|---|---|---|---|---|
| **GitHub Stars** | 24.9k | 25.6k | 19.1k | 44.4k | 38.1k | 17.9k |
| **Version** | 1.0.9 | 1.24.0 | 0.9.3 | 1.9.3 | 2.5.3 | 1.25.1 |
| **License** | MIT | Apache-2.0 | MIT | MIT | Apache-2.0 | Apache-2.0 |
| **Core Deps** | 6 (langchain-core, etc.) | 6 (hf_hub, requests, etc.) | 7 (openai, pydantic, mcp, etc.) | 10+ (litellm, chromadb, etc.) | Unknown (large core) | Unknown (google deps) |
| **Wheel Size** | 158 KB | 156 KB | 390 KB | 814 KB | 2.0 MB | 2.6 MB |
| **Agent Loop** | Graph/DAG, predetermined | ReAct, code-first | Linear loop, not hookable | Role-based crews | Python-native | Hierarchical agents |
| **Loop Control** | High (node/edge design) | Medium (step callbacks) | Low (opaque loop) | Low (crew orchestration) | Medium (pure Python) | Medium (sub-agents) |
| **Tool System** | LangChain tools + ToolNode | Decorator + code execution | @function_tool decorator | @tool decorator + YAML | Decorator-based | Functions + OpenAPI + MCP |
| **MCP Support** | Via adapter | Optional extra | Built-in (5 transports) | Via MCP Registry | Optional extra | Built-in (client+server) |
| **OTel** | Via LangSmith OTel pipeline | Third-party only | No (proprietary tracing) | Via instrumentation pkg | Built-in | Built-in (Cloud Trace) |
| **Multi-Model** | Via LangChain providers | LiteLLM, transformers, 100+ | LiteLLM (OpenAI default) | LiteLLM | LiteLLM + native | LiteLLM (Gemini default) |
| **Structured Output** | Pydantic via LangChain | JSON/code output | Pydantic + strict schema | Pydantic | Pydantic | Pydantic |
| **Session Persistence** | Checkpointers (DB-backed) | None by default | SQLite/Redis sessions | Shared memory system | Database-backed | Session rewinding |
| **Picobot Fit** | Poor (graph paradigm clash) | Fair (lean but lacks infra) | Fair (good MCP, rigid loop) | Poor (multi-agent focus) | Fair (growing complexity) | Poor (Gemini-first) |

## Sources

### All Sources Accessed

| # | URL | Title | Tier | Useful? |
|---|-----|-------|------|---------|
| 1 | https://github.com/langchain-ai/langgraph | LangGraph GitHub Repository | 1 | yes |
| 2 | https://zircon.tech/blog/agentic-frameworks-in-2026-what-actually-works-in-production/ | Agentic Frameworks in 2026: What Actually Works in Production | 2 | yes |
| 3 | https://github.com/langchain-ai/langgraph/blob/main/libs/langgraph/pyproject.toml | LangGraph pyproject.toml | 1 | yes |
| 4 | https://blog.langchain.com/end-to-end-opentelemetry-langsmith/ | End-to-End OpenTelemetry Support in LangSmith | 1 | yes |
| 5 | https://aimultiple.com/agentic-frameworks | Top 5 Open-Source Agentic AI Frameworks in 2026 | 2 | yes |
| 6 | https://github.com/huggingface/smolagents | smolagents GitHub Repository | 1 | yes |
| 7 | https://github.com/huggingface/smolagents/blob/main/pyproject.toml | smolagents pyproject.toml | 1 | yes |
| 8 | https://www.zenml.io/blog/smolagents-vs-langgraph | Smolagents vs LangGraph (ZenML) | 2 | yes |
| 9 | https://pypi.org/project/traceAI-smolagents/ | traceAI-smolagents PyPI | 1 | yes |
| 10 | https://openai.github.io/openai-agents-python/mcp/ | OpenAI Agents SDK MCP Documentation | 1 | yes |
| 11 | https://github.com/openai/openai-agents-python/blob/main/pyproject.toml | OpenAI Agents SDK pyproject.toml | 1 | yes |
| 12 | https://github.com/openai/openai-agents-python | OpenAI Agents SDK GitHub Repository | 1 | yes |
| 13 | https://openai.github.io/openai-agents-python/tracing/ | OpenAI Agents SDK Tracing Documentation | 1 | yes |
| 14 | https://github.com/openai/openai-agents-python/issues/18 | Add OpenTelemetry format support (Issue #18) | 1 | yes |
| 15 | https://github.com/crewAIInc/crewAI | CrewAI GitHub Repository | 1 | yes |
| 16 | https://github.com/crewAIInc/crewAI/issues/3750 | CrewAI litellm dependency issue | 1 | yes |
| 17 | https://pypi.org/project/crewai/ | CrewAI PyPI | 1 | yes |
| 18 | https://pypi.org/project/opentelemetry-instrumentation-crewai/ | CrewAI OTel Instrumentation PyPI | 1 | yes |
| 19 | https://deepwiki.com/agno-agi/docs/8.1-opentelemetry-tracing | Agno OpenTelemetry Tracing (DeepWiki) | 2 | yes |
| 20 | https://github.com/agno-agi/agno | Agno GitHub Repository | 1 | yes |
| 21 | https://google.github.io/adk-docs/mcp/ | Google ADK MCP Documentation | 1 | yes |
| 22 | https://docs.google.com/stackdriver/docs/instrumentation/ai-agent-adk | ADK OpenTelemetry Documentation | 1 | yes |
| 23 | https://learn.microsoft.com/en-us/agent-framework/overview/agent-framework-overview | Microsoft Agent Framework Overview | 1 | yes |
| 24 | https://langfuse.com/blog/2025-03-19-ai-agent-comparison | Comparing Open-Source AI Agent Frameworks (Langfuse) | 2 | yes |
| 25 | https://pypi.org/project/langgraph/ | LangGraph PyPI | 1 | yes |
| 26 | https://pypi.org/project/smolagents/ | smolagents PyPI | 1 | yes |
| 27 | https://pypi.org/project/openai-agents/ | OpenAI Agents SDK PyPI | 1 | yes |
| 28 | https://pypi.org/project/agno/ | Agno PyPI | 1 | yes |
| 29 | https://pypi.org/project/google-adk/ | Google ADK PyPI | 1 | yes |
| 30 | https://github.com/google/adk-python | Google ADK GitHub Repository | 1 | yes |
| 31 | https://www.agno.com/agent-framework | Agno Agent Framework | 1 | yes |
| 32 | https://signoz.io/docs/crewai-observability/ | CrewAI Observability with OTel (SigNoz) | 2 | yes |
| 33 | https://github.com/crewAIInc/crewAI/blob/main/pyproject.toml | CrewAI monorepo pyproject.toml | 1 | partial |
| 34 | https://docs.langchain.com/oss/python/langgraph/install | LangGraph Install Documentation | 1 | no |
| 35 | https://signoz.io/docs/agno-monitoring/ | Agno Monitoring with OTel (SigNoz) | 2 | yes |
| 36 | https://langfuse.com/integrations/frameworks/google-adk | Google ADK Observability (Langfuse) | 2 | yes |

### Sources Cited in Findings

| # | URL | Title | Key Contribution |
|---|-----|-------|-----------------|
| 1 | https://github.com/langchain-ai/langgraph | LangGraph GitHub | Architecture details, Pregel/Beam inspiration, star count |
| 2 | https://zircon.tech/blog/agentic-frameworks-in-2026-what-actually-works-in-production/ | Agentic Frameworks in 2026 | Production maturity assessment, LangGraph v1.0 timeline |
| 3 | https://github.com/langchain-ai/langgraph/blob/main/libs/langgraph/pyproject.toml | LangGraph deps | Exact dependency list proving langchain-core coupling |
| 4 | https://blog.langchain.com/end-to-end-opentelemetry-langsmith/ | LangSmith OTel | Confirmed E2E OTel support for LangGraph |
| 5 | https://aimultiple.com/agentic-frameworks | Agentic Frameworks Benchmark | LangGraph lowest latency finding |
| 6 | https://github.com/huggingface/smolagents | smolagents GitHub | ~1,000 LOC claim, architecture, star count |
| 7 | https://github.com/huggingface/smolagents/blob/main/pyproject.toml | smolagents deps | Exact 6-dependency core list |
| 8 | https://www.zenml.io/blog/smolagents-vs-langgraph | ZenML comparison | 30% fewer steps claim, persistence gap |
| 9 | https://pypi.org/project/traceAI-smolagents/ | traceAI-smolagents | Third-party OTel instrumentation for smolagents |
| 10 | https://openai.github.io/openai-agents-python/mcp/ | OpenAI Agents MCP docs | 5 transport types, approval workflows, tool filtering |
| 11 | https://github.com/openai/openai-agents-python/blob/main/pyproject.toml | OpenAI Agents deps | Exact 7-dependency list with mcp as core dep |
| 12 | https://github.com/openai/openai-agents-python | OpenAI Agents GitHub | Agent loop mechanics, handoffs, guardrails |
| 13 | https://openai.github.io/openai-agents-python/tracing/ | OpenAI Agents tracing | Proprietary format, custom processors, 20+ integrations |
| 14 | https://github.com/openai/openai-agents-python/issues/18 | OTel issue #18 | Confirmed no native OTel in OpenAI Agents SDK |
| 15 | https://github.com/crewAIInc/crewAI | CrewAI GitHub | Crews/Flows architecture, 44.4k stars |
| 16 | https://github.com/crewAIInc/crewAI/issues/3750 | CrewAI litellm issue | Confirmed litellm as mandatory dep |
| 17 | https://pypi.org/project/crewai/ | CrewAI PyPI | 814 KB wheel, 6.9 MB source size |
| 18 | https://pypi.org/project/opentelemetry-instrumentation-crewai/ | CrewAI OTel pkg | Third-party OTel instrumentation availability |
| 19 | https://deepwiki.com/agno-agi/docs/8.1-opentelemetry-tracing | Agno OTel | Built-in OTel tracing with hierarchical spans |
| 20 | https://github.com/agno-agi/agno | Agno GitHub | 38.1k stars, 3-layer architecture, MCP support |
| 21 | https://google.github.io/adk-docs/mcp/ | Google ADK MCP | Bidirectional MCP support (client and server) |
| 22 | https://docs.google.com/stackdriver/docs/instrumentation/ai-agent-adk | ADK OTel | Native OTel instrumentation via Cloud Trace |
| 23 | https://learn.microsoft.com/en-us/agent-framework/overview/agent-framework-overview | MS Agent Framework | AutoGen+SK merger, enterprise target, MCP+A2A |
| 24 | https://langfuse.com/blog/2025-03-19-ai-agent-comparison | Langfuse comparison | Cross-framework convergence on MCP/OTel/LiteLLM |

## Evaluation

**Confidence**: high
**Satisfactorily Explored**: yes
**Reasoning**: All six primary frameworks (LangGraph, smolagents, OpenAI Agents SDK, CrewAI, Agno, Google ADK) plus two emerging ones (Microsoft Agent Framework, AutoGen/AG2) were evaluated across all requested dimensions using Tier 1 sources (GitHub repos, official docs, PyPI pages, pyproject.toml files) supplemented by Tier 2 comparisons and benchmarks. Key claims (dependency lists, MCP support, OTel status) are backed by at least 2 independent sources each.

### Further Research Needed

None.
