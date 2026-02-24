# Enquiry 1: PydanticAI Architecture, Maturity, and API Surface

**Research date:** 2026-02-22
**Parent query:** Should picobot adopt PydanticAI or a similar agent framework instead of maintaining its own agent loop?

## Findings (JSON)

```json
{
  "framework": "PydanticAI",
  "current_version": "1.62.0",
  "release_date": "2026-02-19",
  "v1_release": "2025-09",
  "v2_planned": "2026-04 (earliest)",
  "python_requires": ">=3.10",
  "license": "MIT",
  "github_stars": 15005,
  "github_forks": 1662,
  "contributors": 403,
  "release_cadence": "~2-4 releases per week during active development",
  "stability": "v1 semver commitment, no intentional breaking changes until v2",
  "maturity": "production-grade (v1 since Sep 2025, 62 minor releases in 5 months)",
  "agent_loop_type": "graph-based state machine (not classic ReAct, but functionally similar)",
  "node_types": ["UserPromptNode", "ModelRequestNode", "CallToolsNode", "End"],
  "supported_providers": [
    "OpenAI", "Anthropic", "Google Gemini", "xAI/Grok", "Amazon Bedrock",
    "Azure AI Foundry", "Google Vertex AI", "Cohere", "Groq", "Mistral",
    "Ollama", "LiteLLM", "OpenRouter", "Together AI", "Fireworks AI",
    "Hugging Face", "SambaNova", "Nebius", "Cerebras", "Outlines"
  ],
  "key_abstractions": {
    "Agent": "generic over DepsType and OutputType, primary interface",
    "FunctionToolset": "register plain functions as tools with decorator or constructor",
    "RunContext": "typed dependency injection container, first arg to tools/prompts/validators",
    "UsageLimits": "request_limit, total_tokens_limit, tool_calls_limit",
    "Graph": "pydantic-graph state machine for custom multi-step workflows",
    "ModelSettings": "three-tier config (model-level, agent-level, run-level)"
  },
  "toolset_composability": [
    "FunctionToolset", "CombinedToolset", "PrefixedToolset", "FilteredToolset",
    "PreparedToolset", "RenamedToolset", "ApprovalRequiredToolset",
    "WrapperToolset", "ExternalToolset", "FastMCPToolset"
  ],
  "execution_methods": ["run()", "run_sync()", "run_stream()", "run_stream_events()", "iter()"],
  "protocols_supported": ["MCP (Model Context Protocol)", "A2A (Agent2Agent)", "UI event streams"],
  "durability_integrations": ["Temporal", "DBOS", "Prefect"],
  "observability": "Pydantic Logfire (OpenTelemetry-based)"
}
```

## Findings

### Agent Class and Core API

PydanticAI's primary interface is the `Agent` class, which is generic over two type parameters: `Agent[DepsType, OutputType]`. The constructor accepts a model identifier string (e.g., `'openai:gpt-5.2'`, `'anthropic:claude-sonnet-4'`), along with `deps_type`, `output_type`, `system_prompt`, `instructions`, `tools`, `toolsets`, `model_settings`, `retries`, and `metadata`. System prompts can be static strings passed at construction, dynamic functions decorated with `@agent.system_prompt` that receive `RunContext[DepsType]`, or overridden per-run via the `instructions` parameter. The Agent provides five execution methods: `run()` (async), `run_sync()` (blocking wrapper), `run_stream()` (async streaming context manager), `run_stream_events()` (fine-grained event stream), and `iter()` (node-by-node graph iteration). The `iter()` method exposes the underlying state machine, returning an `AgentRun` that yields `UserPromptNode`, `ModelRequestNode`, `CallToolsNode`, or `End` nodes, allowing callers to inspect, modify, or skip nodes during execution. This level of control goes beyond what most agent frameworks offer. ([Source: ai.pydantic.dev/agent](https://ai.pydantic.dev/agent/))

### Toolset System and Composability

PydanticAI's toolset system is one of its most distinctive features. The base unit is `FunctionToolset`, which turns plain Python functions into tools via the `@toolset.tool` decorator, the `tools` constructor parameter, or `add_function()`/`add_tool()` methods. Tools can optionally receive `RunContext[DepsType]` as their first argument for dependency injection. On top of `FunctionToolset`, PydanticAI provides a composable stack of wrapper toolsets: `PrefixedToolset` adds a namespace prefix to prevent name collisions; `FilteredToolset` conditionally includes/excludes tools per step based on a filter function that receives `RunContext` and `ToolDefinition`; `PreparedToolset` allows modifying tool definitions (descriptions, schemas) dynamically before each step; `RenamedToolset` remaps tool names via a dictionary; and `ApprovalRequiredToolset` gates tool execution behind a user-defined approval function. These wrappers chain fluently: `toolset.prefixed('ns').filtered(fn).prepared(fn).approval_required(fn)`. For external integrations, `FastMCPToolset` connects to MCP servers, `ExternalToolset` supports deferred execution patterns, and `LangChainToolset` bridges LangChain community tools. The `CombinedToolset` merges multiple toolsets into one with conflict detection. Additionally, `WrapperToolset` is an abstract base class for building custom toolsets that override `call_tool()` for logging, metrics, or transformation. ([Source: ai.pydantic.dev/toolsets](https://ai.pydantic.dev/toolsets/), [API ref: ai.pydantic.dev/api/toolsets](https://ai.pydantic.dev/api/toolsets/))

### Dependency Injection

PydanticAI uses `RunContext[DepsType]` as its dependency injection mechanism. The agent is parameterized with a dependency type at construction (`Agent('model', deps_type=MyDeps)`), and a concrete instance is passed at run time (`agent.run(prompt, deps=my_deps_instance)`). Any function registered as a tool, system prompt, or output validator can declare `ctx: RunContext[DepsType]` as its first parameter to receive the injected dependencies via `ctx.deps`. This is fully type-checked: if the type annotation on `RunContext` does not match the agent's `deps_type`, static type checkers raise errors. Dependencies are typically dataclasses holding database connections, HTTP clients, API keys, or user context. The `agent.override(deps=...)` method allows substituting dependencies for testing without modifying application code. Non-async functions that access dependencies are automatically run in a thread pool via `run_in_executor`. This pattern is simpler than framework-specific DI containers: it leverages Python's own type system and dataclasses rather than introducing registries or service locators. ([Source: ai.pydantic.dev/dependencies](https://ai.pydantic.dev/dependencies/))

### Internal Agent Loop (Graph-Based State Machine)

PydanticAI's agent loop is not a textbook ReAct loop but achieves the same effect via a graph-based state machine powered by the `pydantic-graph` library. The execution cycle is: `UserPromptNode -> ModelRequestNode -> CallToolsNode -> (loop back to ModelRequestNode or End)`. `UserPromptNode` gathers system prompts (static and dynamic), prepares the initial `ModelRequest`, and handles deferred tool results when resuming. `ModelRequestNode` prepares tool definitions via `ToolManager`, processes message history, invokes the model (streaming or non-streaming), updates usage statistics, and appends the `ModelResponse`. `CallToolsNode` processes the response: if tool calls are present, it validates arguments, executes tools (in parallel via `asyncio.gather()` by default, or sequentially), wraps results in `ToolReturnPart`, and loops back to `ModelRequestNode`. If no tool calls are present (final output), it validates the output against the `output_type` schema and returns `End[FinalResult]`. Loop termination occurs when: (1) no tool calls in the response, (2) max retries exceeded, (3) deferred execution requested (approval workflows), or (4) `UsageLimits` exceeded. `UsageLimits` provides `request_limit`, `total_tokens_limit`, and `tool_calls_limit` as guardrails. Two state objects track execution: `GraphAgentState` (mutable: message history, usage stats, retry counts, step number) and `GraphAgentDeps` (immutable: user deps, model instance, settings, tool manager). ([Source: deepwiki.com/pydantic/pydantic-ai/2.2-tools-system](https://deepwiki.com/pydantic/pydantic-ai/2.2-tools-system), [ai.pydantic.dev/agent](https://ai.pydantic.dev/agent/))

### Structured Output and Validation

Structured output in PydanticAI is defined by passing a Pydantic `BaseModel` subclass (or other supported type) as `output_type` to the Agent constructor. The framework instructs the model to produce JSON conforming to the schema, then validates the response with Pydantic. If validation fails, a `RetryPromptPart` containing the error details is injected into the message history and the model is asked to try again, up to the configured retry limit. Output validators can also be defined via `@agent.output_validator` decorators, which receive `RunContext` and can raise `ModelRetry` to trigger re-prompting. The `ToolReturn` class allows tools to return rich multi-modal content (images, audio, video) alongside structured return values. Streaming supports partial validation via `allow_partial=True`. ([Source: ai.pydantic.dev/agent](https://ai.pydantic.dev/agent/), [ai.pydantic.dev/tools-advanced](https://ai.pydantic.dev/tools-advanced/))

### Multi-Model Support and Provider Architecture

PydanticAI supports over 20 model providers through a model-agnostic architecture. Models are specified as string identifiers (`'openai:gpt-5.2'`, `'anthropic:claude-sonnet-4'`, `'google-gla:gemini-3-flash-preview'`) or as model class instances for fine-grained configuration. The model can be set at the agent level, overridden per-run, or left unset at construction for late binding. `ModelSettings` provides three-tier precedence (model-level defaults, agent-level, run-time override) for parameters like `temperature`, `max_tokens`, and `timeout`, with provider-specific extensions (e.g., `GoogleModelSettings.gemini_safety_settings`). The framework also supports custom model implementations for unlisted providers. ([Source: ai.pydantic.dev](https://ai.pydantic.dev/))

### Graph/Workflow System (pydantic-graph)

Beyond the implicit graph that powers every agent run, PydanticAI exposes `pydantic-graph` as a standalone library for building custom workflows. Nodes are dataclasses with an async `run()` method, parameterized over `StateT`, `DepsT`, and `RunEndT`. State is a persistent object (dataclass or Pydantic model) passed through nodes and mutated during execution. The `Graph` class composes node types and provides `iter()` for async iteration, `next()` for manual stepping, and `mermaid_code()`/`mermaid_image()` for visualization. State persistence is supported via `SimpleStatePersistence` (in-memory), `FullStatePersistence` (in-memory history), `FileStatePersistence` (JSON files), or custom backends. This enables interrupted/resumed execution and human-in-the-loop workflows. Multi-agent orchestration patterns use graph nodes that each contain their own `Agent` instances, maintaining separate message histories in graph state. ([Source: ai.pydantic.dev/graph](https://ai.pydantic.dev/graph/))

### Maturity and Ecosystem

PydanticAI reached v1.0.0 in September 2025 and is now at v1.62.0 (released 2026-02-19), with 2-4 releases per week. The project has 15,005 GitHub stars, 1,662 forks, and 403 contributors. The v1 stability commitment means no intentional breaking changes until v2 (planned April 2026 at earliest), with deprecated features preserved through the v1 lifecycle. The upgrade from v0.x to v1 involved renaming `result` to `output` across the API, dropping Python 3.9, and switching to keyword-only dataclass arguments. The framework is MIT-licensed, backed by the Pydantic team (Samuel Colvin et al.), and integrates with the broader Pydantic ecosystem including Pydantic Logfire for observability. In production benchmarks, PydanticAI's type safety reportedly caught 23 bugs during development that surfaced as production errors in competing frameworks. Third-party ecosystem includes `pydantic-ai-skills`, `pydantic-ai-todo`, `pydantic-ai-filesystem-sandbox`, and MCP server integrations. ([Source: pypi.org/project/pydantic-ai](https://pypi.org/project/pydantic-ai/), [ai.pydantic.dev/version-policy](https://ai.pydantic.dev/version-policy/), [GitHub: pydantic/pydantic-ai](https://github.com/pydantic/pydantic-ai))

## Sources

### Tier 1: Official Documentation and Repository

| Source | URL | Accessed | Content |
|--------|-----|----------|---------|
| PydanticAI Homepage | https://ai.pydantic.dev/ | 2026-02-22 | Feature list, model support, high-level architecture |
| Agents Documentation | https://ai.pydantic.dev/agent/ | 2026-02-22 | Agent class API, execution methods, graph iteration |
| Toolsets Documentation | https://ai.pydantic.dev/toolsets/ | 2026-02-22 | Full toolset system: FunctionToolset, composition wrappers |
| Toolsets API Reference | https://ai.pydantic.dev/api/toolsets/ | 2026-02-22 | Class signatures, method parameters, return types |
| Function Tools Documentation | https://ai.pydantic.dev/tools/ | 2026-02-22 | Tool registration, RunContext, parameter schemas |
| Advanced Tool Features | https://ai.pydantic.dev/tools-advanced/ | 2026-02-22 | ToolReturn, prepare, retries, timeouts, execution modes |
| Dependencies Documentation | https://ai.pydantic.dev/dependencies/ | 2026-02-22 | Dependency injection, RunContext, override/testing patterns |
| Graph Documentation | https://ai.pydantic.dev/graph/ | 2026-02-22 | pydantic-graph, nodes, state, persistence, visualization |
| Version Policy | https://ai.pydantic.dev/version-policy/ | 2026-02-22 | Semver commitment, v2 timeline, deprecation policy |
| Upgrade Guide | https://ai.pydantic.dev/changelog/ | 2026-02-22 | v0.x to v1 migration, breaking changes history |
| PyPI Package | https://pypi.org/project/pydantic-ai/ | 2026-02-22 | Version 1.62.0, metadata, dependencies |
| GitHub Repository | https://github.com/pydantic/pydantic-ai | 2026-02-22 | Stars, forks, contributors, activity |
| GitHub Releases | https://github.com/pydantic/pydantic-ai/releases | 2026-02-22 | Release cadence and version history |

### Tier 2: Technical Analysis

| Source | URL | Accessed | Content |
|--------|-----|----------|---------|
| DeepWiki: Execution Flow | https://deepwiki.com/pydantic/pydantic-ai/2.2-tools-system | 2026-02-22 | Internal state machine, node types, loop termination logic |
| Nextbuild: AI Frameworks Benchmarked | https://nextbuild.co/blog/ai-agent-frameworks-benchmarked-pydanticai | 2026-02-22 | 90-day production benchmark, cost comparison |

### Tier 3: Community Sources

| Source | URL | Accessed | Content |
|--------|-----|----------|---------|
| MarkTechPost: PydanticAI Workflows | https://www.marktechpost.com/2026/02/19/... | 2026-02-22 | Implementation patterns, schema enforcement |
| Genta.dev: Top 10 AI Frameworks 2026 | https://genta.dev/resources/best-ai-agent-frameworks-2026 | 2026-02-22 | Framework landscape comparison |

## Evaluation

### Relevance to Picobot

PydanticAI's architecture maps closely to picobot's existing design:

| Picobot Concept | PydanticAI Equivalent | Gap/Fit |
|-----------------|----------------------|---------|
| `process_direct()` ReAct loop | `Agent.run()` graph state machine | Near-identical semantics (prompt -> model -> tools -> loop/end) |
| `Tool` ABC + `ToolRegistry` | `FunctionToolset` + `CombinedToolset` | PydanticAI is more composable (prefix, filter, prepare, approve) |
| JSON schema from `input_schema()` | Auto-generated from function signatures + docstrings | PydanticAI eliminates boilerplate schema definition |
| `ExecToolConfig` | `RunContext[DepsType]` | PydanticAI's DI is more type-safe and testable |
| Token budget management | `UsageLimits(request_limit, total_tokens_limit, tool_calls_limit)` | PydanticAI covers same surface with less custom code |
| Sub-agents with depth tracking | `Agent` composition in Graph nodes; no built-in depth tracking | Picobot's depth tracking would need custom implementation |
| Progressive KB / memory | No built-in equivalent | Would remain picobot-specific, implementable as custom toolset |
| Structured output | `output_type=PydanticModel` with auto-retry | PydanticAI is more mature here |
| System prompt assembly | Static + dynamic `@agent.system_prompt` with `RunContext` | Comparable, PydanticAI is slightly more ergonomic |
| Streaming | `run_stream()`, `run_stream_events()` | PydanticAI offers more granular streaming control |

### Key Strengths for Picobot's Use Case

1. **Eliminates ~500-800 lines of loop/tool infrastructure** — the ReAct loop, tool registry, JSON schema generation, and retry logic are all handled by PydanticAI.
2. **Type safety** — `Agent[DepsType, OutputType]` and `RunContext[DepsType]` provide compile-time guarantees picobot currently lacks.
3. **Toolset composability** — picobot's flat `ToolRegistry` would gain namespacing, filtering, approval gates, and MCP integration for free.
4. **Multi-model support** — picobot currently targets specific providers; PydanticAI abstracts 20+ providers behind a uniform interface.
5. **Production durability** — Temporal/DBOS integration for long-running workflows is beyond picobot's current scope but would come free.

### Key Risks and Gaps

1. **Sub-agent depth tracking** — PydanticAI has no built-in equivalent; picobot's `spawn` tool with depth limits would need custom reimplementation.
2. **Progressive KB** — PydanticAI has no built-in knowledge/memory system; the KB would remain picobot-specific as a custom `FunctionToolset`.
3. **Rapid release cadence** — 62 minor releases in 5 months is both a strength (active development) and a risk (API churn, though v1 semver mitigates this).
4. **v2 migration** — Planned for April 2026, which could introduce breaking changes 2 months from now.
5. **Dependency weight** — PydanticAI pulls in `pydantic-graph`, `httpx`, and optional provider SDKs, increasing the dependency footprint.
6. **Control granularity** — While `iter()` exposes the state machine, deeply customizing the loop (e.g., injecting KB context between steps, modifying tool results before returning to model) requires working with PydanticAI's node types rather than simple Python code.

### Confidence Assessment

- **Agent class API**: High confidence. Multiple official docs pages cross-referenced.
- **Toolset system**: High confidence. Official docs + API reference + DeepWiki analysis.
- **Dependency injection**: High confidence. Official docs with code examples.
- **Internal loop**: High confidence. DeepWiki source code analysis + official `iter()` docs.
- **Multi-model support**: High confidence. Official homepage + PyPI metadata.
- **Maturity/versioning**: High confidence. Version policy page + PyPI + GitHub releases.
- **Graph system**: Medium-high confidence. Official docs, but fewer real-world usage reports.
