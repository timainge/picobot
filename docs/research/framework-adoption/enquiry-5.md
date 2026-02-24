# Enquiry 5: Migration Cost and Architectural Compatibility — Picobot to PydanticAI

```json
{
  "question": "What is the migration cost and architectural compatibility of moving picobot from its custom agent loop to PydanticAI?",
  "answer": "HIGH migration cost. PydanticAI's architecture is fundamentally different — it uses a graph-based state machine, function-signature-derived tool schemas, dependency injection via RunContext, and its own model abstraction layer. Picobot's ~1,600 lines of core loop infrastructure (loop.py, context.py, events.py, budget.py, providers/) would be replaced, but the ~1,570 lines of tool implementations could be adapted through a custom AbstractToolset bridge. The critical blockers are: (1) PydanticAI controls the agent loop internally with no hooks for picobot's stuck detection, consecutive error tracking, sub-agent result injection, or workspace git commits; (2) picobot's LiteLLM provider would need replacement with PydanticAI's model classes; (3) streaming architecture is incompatible — picobot's EventCallback system vs PydanticAI's AgentStreamEvents. A realistic migration would rewrite 60-70% of the agent core while preserving tool logic via an adapter layer.",
  "confidence": 0.90,
  "sources": [
    "https://ai.pydantic.dev/tools/",
    "https://ai.pydantic.dev/toolsets/",
    "https://ai.pydantic.dev/api/agent/",
    "https://ai.pydantic.dev/api/toolsets/",
    "https://ai.pydantic.dev/tools-advanced/",
    "https://ai.pydantic.dev/agent/",
    "https://deepwiki.com/pydantic/pydantic-ai/2.1-agent-run-lifecycle",
    "https://deepwiki.com/pydantic/pydantic-ai/2.2-tools-system",
    "https://github.com/pydantic/pydantic-ai/issues/850"
  ],
  "methodology": "Source code analysis of picobot agent core (loop.py, context.py, tools/, providers/, events.py, budget.py, subagent.py) cross-referenced with PydanticAI documentation for Agent, Toolset, Tool, and Model APIs"
}
```

## 1. Component-by-Component Mapping

### 1.1 Tool System: Tool ABC vs PydanticAI Tools

**Picobot's current pattern** (in `picobot/agent/tools/base.py`, 102 lines):

```python
class Tool(ABC):
    @property
    def name(self) -> str: ...
    @property
    def description(self) -> str: ...
    @property
    def parameters(self) -> dict[str, Any]: ...  # Hand-written JSON Schema
    async def execute(self, **kwargs) -> str: ...
    def validate_params(self, params) -> list[str]: ...
    def to_schema(self) -> dict[str, Any]: ...  # OpenAI function format
```

**PydanticAI's pattern**: Tools are plain Python functions where parameter schemas are derived automatically from type annotations and docstrings. The `Tool` class wraps a callable with metadata. There is no ABC to subclass — PydanticAI extracts schemas from function signatures.

**Compatibility assessment**: LOW direct compatibility. Every picobot tool hand-writes its JSON schema as a `parameters` property dict. PydanticAI generates schemas from function signatures and Pydantic models. The 13 tool classes (1,571 lines across `picobot/agent/tools/`) would each need conversion.

**Bridge option**: PydanticAI's `AbstractToolset` allows implementing `get_tools()` (returns `list[ToolDefinition]`) and `call_tool()` (executes by name). A `PicobotToolsetAdapter` could wrap the existing `ToolRegistry`:

```python
class PicobotToolsetAdapter(AbstractToolset):
    def __init__(self, registry: ToolRegistry):
        self._registry = registry

    async def get_tools(self, ctx):
        return [
            ToolDefinition(
                name=tool.name,
                description=tool.description,
                parameters=tool.parameters,
            )
            for tool in self._registry._tools.values()
        ]

    async def call_tool(self, name, tool_args, ctx, tool):
        return await self._registry.execute(name, tool_args)
```

This adapter would preserve all existing tool implementations unchanged. Estimated effort: ~50 lines of adapter code, 0 changes to existing tools.

### 1.2 ToolRegistry vs PydanticAI's FunctionToolset

**Picobot** (`picobot/agent/tools/registry.py`, 73 lines): Simple dict of `name -> Tool`, with `register()`, `get_definitions()` (returns OpenAI format), and `execute()`.

**PydanticAI**: `FunctionToolset` manages tools registered via decorators or `add_function()`/`add_tool()`. All toolsets are combined into a `CombinedToolset` internally.

**Mapping**: The `ToolRegistry` could be preserved wholesale behind the `AbstractToolset` adapter described above. PydanticAI does not require you to use `FunctionToolset` — custom toolsets are first-class. The registry pattern maps cleanly to `AbstractToolset.get_tools()` + `AbstractToolset.call_tool()`.

### 1.3 AgentLoop.process_direct() vs PydanticAI Agent.run()

**Picobot** (`picobot/agent/loop.py`, 503 lines): Implements a ReAct loop with:
- Custom iteration management (max 20 iterations)
- Token budget checking and history compression (`TokenBudget`)
- Transient error retry with backoff (2s, max 1 retry)
- Consecutive error tracking (max 3)
- Stuck detection (same tool+args hash twice in a row)
- Sub-agent result injection (prefix to user message)
- Streaming via `_stream_turn()` with custom event accumulation
- Tool call logging via `ToolCallLogger`
- Workspace git commit on completion
- Session persistence via `SessionManager`

**PydanticAI**: `Agent.run()` executes a graph-based state machine with `ModelRequestNode -> CallToolsNode -> (loop or End)`. It provides:
- Automatic tool retry with configurable `max_retries`
- Concurrent tool execution via `asyncio.gather()`
- `UsageLimits` for capping tool calls
- `history_processors` for message transformation
- `event_stream_handler` for streaming events

**Critical gaps — picobot features with no PydanticAI equivalent**:

| Picobot Feature | PydanticAI Support | Migration Impact |
|---|---|---|
| Stuck detection (same tool+args) | None | Must implement as WrapperToolset or abandon |
| Consecutive LLM error tracking | Built-in retries only | Partial — retries exist but no cumulative tracking |
| Sub-agent result injection | None | Must hook into message history pre-processing |
| Token budget compression | `history_processors` | Could implement as a history processor |
| Workspace git commit on completion | None | Must add as post-run hook |
| Tool call logging (JSONL) | OpenTelemetry instrumentation | Different paradigm — OTEL vs custom JSONL |
| Session persistence | Message history pass-through | Must manage externally, pass via `message_history` |

**Estimated effort**: The `process_direct()` method would be entirely replaced by `Agent.run()` with custom hooks. The 503-line loop.py would shrink to ~150 lines of orchestration around PydanticAI's Agent, but the custom behaviors (stuck detection, sub-agent injection, git commits) would need to be reimplemented as middleware or post-run hooks. ~3-4 days of work.

### 1.4 Streaming: EventCallback vs AgentStreamEvents

**Picobot** (`picobot/agent/events.py`, 37 lines + `_stream_turn()` in loop.py, ~90 lines):

```python
# Four event types
TextDelta(text: str)
ReasoningDelta(text: str)
ToolCallStart(id, name, arguments)
ToolCallDone(id, name, result)

EventCallback = Callable[[LoopEvent], Awaitable[None]] | None
```

The `_stream_turn()` method accumulates OpenAI-format streaming chunks, reassembles tool call deltas by index, and falls back to non-streaming if the provider raises `NotImplementedError`.

**PydanticAI**: Uses `Agent.iter()` for graph-level iteration, `Agent.run_stream()` for output streaming, or `run_stream_events()` for raw `AgentStreamEvent` objects (PartStartEvent, PartDeltaEvent). Events are debounced by default (0.1s).

**Compatibility**: LOW. The event types are structurally different. Picobot's events are domain-specific dataclasses consumed by the TUI dashboard and CLI. PydanticAI's events are graph-node-level. A translation layer would need to convert PydanticAI's `PartStartEvent`/`PartDeltaEvent` into picobot's `TextDelta`/`ToolCallStart`/`ToolCallDone`. The `ReasoningDelta` (for DeepSeek-R1/Kimi thinking tokens) may not have a direct PydanticAI equivalent depending on model support.

**Estimated effort**: ~200 lines of event translation adapter, plus updates to all streaming consumers (CLI, TUI dashboard). ~2 days.

### 1.5 Context Assembly: context.py vs PydanticAI System Prompts

**Picobot** (`picobot/agent/context.py`, 244 lines): Assembles system prompt from:
- Identity template (IDENTITY.md with Handlebars-style `{{timestamp}}` replacement)
- Bootstrap files (AGENTS.md, SOUL.md, USER.md, TOOLS.md)
- Knowledge base context summary (KB README.md)
- Pending TODOs (TODO.md)
- Skills (always-loaded + summary of available)

Also manages message list construction: `build_messages()`, `add_tool_result()`, `add_assistant_message()`.

**PydanticAI**: System prompts via constructor parameter, `@agent.system_prompt` decorator (supports `RunContext`), and `instructions` parameter. Dynamic system prompts can access dependencies.

**Mapping strategy**: The `build_system_prompt()` method maps directly to a dynamic system prompt function:

```python
agent = Agent(
    model='...',
    system_prompt=context_builder.build_system_prompt,  # Already returns str
)
# Or via decorator:
@agent.system_prompt
async def system_prompt(ctx: RunContext[PicobotDeps]) -> str:
    return ctx.deps.context_builder.build_system_prompt()
```

The message construction helpers (`add_tool_result`, `add_assistant_message`) would be eliminated — PydanticAI manages message history internally.

**Compatibility**: MEDIUM. The system prompt assembly is highly compatible. The message management code (~80 lines) would be deleted since PydanticAI handles this. The `ContextBuilder` class could survive with minor changes.

### 1.6 Provider Abstraction: LLMProvider vs PydanticAI Models

**Picobot** (`picobot/providers/`, 258 lines): Abstract `LLMProvider` with `chat()` and `chat_stream()` methods, implemented by `LiteLLMProvider` using the `litellm` library for multi-provider support.

**PydanticAI**: Uses its own model abstraction (`Model` base class) with concrete implementations: `OpenAIChatModel`, `AnthropicModel`, `GoogleModel`, etc. Also supports OpenAI-compatible APIs via custom providers.

**Impact**: The entire provider layer would be replaced. PydanticAI has native support for OpenAI and Anthropic. For other providers (vLLM, ollama, lmstudio) that picobot currently accesses through LiteLLM, PydanticAI supports OpenAI-compatible endpoints. However, picobot would lose LiteLLM's unified interface and its automatic cost tracking (`response_cost` in hidden params).

**Estimated effort**: Delete `providers/` entirely. Configure PydanticAI models instead. ~1 day, but with a loss of LiteLLM's cost tracking and `reasoning_content` passthrough for thinking models.

### 1.7 Sub-agent System

**Picobot** (`picobot/agent/subagent.py`, 319 lines): Spawns background `asyncio.Task` instances that run independent agent loops with isolated tool registries. Tracks results in a persistent JSON registry. Delivers results on the parent's next turn via message prefix injection.

**PydanticAI**: Supports multi-agent patterns but with a different model — agents can call other agents as tools, or use "agent delegation" patterns. There is no built-in concept of background sub-agents with result delivery.

**Impact**: The sub-agent system is the hardest component to migrate. It depends on:
1. Creating independent agent loops dynamically (would need to create PydanticAI `Agent` instances on the fly)
2. Background `asyncio.Task` execution with result tracking
3. TODO.md anchoring (picobot-specific)
4. Depth-limited tool registration (sub-agents at max depth lose the spawn tool)

Most of this logic would need to be reimplemented outside PydanticAI's patterns. The `SubagentManager` and `SpawnTool` could remain largely unchanged if the inner agent loop is refactored to use PydanticAI's `Agent.run()` instead of the manual ReAct loop.

**Estimated effort**: ~2-3 days to restructure sub-agent execution around PydanticAI.

## 2. Files Impact Summary

### Would be DELETED (replaced by PydanticAI internals):

| File | Lines | Reason |
|---|---|---|
| `agent/loop.py` | 503 | Replaced by `Agent.run()` + orchestration wrapper |
| `agent/events.py` | 37 | Replaced by PydanticAI's AgentStreamEvents (with adapter) |
| `providers/base.py` | 92 | Replaced by PydanticAI's Model abstraction |
| `providers/litellm_provider.py` | 166 | Replaced by PydanticAI's built-in model support |
| **Total deleted** | **798** | |

### Would be REWRITTEN significantly:

| File | Lines | Changes Needed |
|---|---|---|
| `agent/context.py` | 244 | Remove message management (~80 lines), keep system prompt assembly. Becomes ~160 lines. |
| `agent/subagent.py` | 319 | Inner loop replaced by PydanticAI Agent.run(), result tracking and TODO anchoring preserved. |
| `agent/budget.py` | 106 | Refactored as a PydanticAI `history_processor`. Core logic preserved, interface changes. |
| **Total rewritten** | **669** | |

### Would STAY largely unchanged (via adapter):

| File | Lines | Notes |
|---|---|---|
| `agent/tools/base.py` | 102 | Preserved behind AbstractToolset adapter |
| `agent/tools/registry.py` | 73 | Preserved behind AbstractToolset adapter |
| `agent/tools/filesystem.py` | 234 | No changes |
| `agent/tools/shell.py` | 142 | No changes |
| `agent/tools/web.py` | 163 | No changes |
| `agent/tools/knowledge.py` | 105 | No changes |
| `agent/tools/browser.py` | 314 | No changes |
| `agent/tools/cron.py` | 106 | No changes |
| `agent/tools/spawn.py` | 52 | Minor changes (manager interface) |
| `agent/tools/firecrawl.py` | 115 | No changes |
| `agent/tools/pathguard.py` | 68 | No changes |
| `agent/tools/subagent_status.py` | 91 | No changes |
| **Total preserved** | **1,565** | |

### NEW files needed:

| File | Est. Lines | Purpose |
|---|---|---|
| `agent/adapter.py` | ~50 | `PicobotToolsetAdapter(AbstractToolset)` |
| `agent/orchestrator.py` | ~150 | Replaces loop.py — wraps PydanticAI Agent with picobot-specific hooks |
| `agent/event_bridge.py` | ~80 | Translates PydanticAI stream events to picobot events |
| **Total new** | **~280** | |

### Test impact:

All tests that mock `LLMProvider`, `AgentLoop`, or streaming chunks would need rewriting. Key files affected:
- `tests/test_loop_reliability.py` (612 lines) — full rewrite
- `tests/test_streaming.py` (356 lines) — full rewrite
- `tests/test_basics.py` (336 lines) — significant rewrite
- `tests/test_subagent_enhancements.py` (543 lines) — partial rewrite

Estimated test rewrite: ~1,200 lines of the total 5,804 test lines (21%).

## 3. Wrapping vs Restructuring

### Option A: Wrap PydanticAI (use internally)

Picobot would use PydanticAI's `Agent.run()` as the inner loop engine while keeping its own external interface (`process_direct()` signature, EventCallback streaming, session management).

**Architecture**:
```
process_direct(content, session_key, on_event)
  -> inject sub-agent results
  -> build PydanticAI Agent with dynamic system prompt
  -> attach PicobotToolsetAdapter
  -> Agent.run(content, message_history=session.history)
  -> translate events via event_bridge
  -> workspace git commit
  -> session.save()
```

**Pros**: Preserves picobot's external API. Tools unchanged. Gradual migration possible.
**Cons**: Two abstraction layers. PydanticAI's retry/error handling may conflict with picobot's. Stuck detection requires WrapperToolset overhead.

### Option B: Restructure around PydanticAI

Picobot adopts PydanticAI patterns wholesale: tools become decorated functions, system prompts use `@agent.system_prompt`, dependencies use `RunContext[PicobotDeps]`.

**Architecture**:
```
Agent(
    model='openai:gpt-5.2',
    system_prompt=build_system_prompt,
    toolsets=[PicobotToolset(workspace, guard, ...)],
    deps_type=PicobotDeps,
)
```

**Pros**: Cleaner long-term. Full access to PydanticAI features (output types, structured responses, OTEL instrumentation). Smaller codebase.
**Cons**: Every tool rewritten (~1,500 lines). All tests rewritten. 2-3 week effort. Loss of picobot-specific behaviors (stuck detection, consecutive error tracking).

### Recommendation: Option A (wrapping)

Wrapping preserves the most value (tools, tests, external API) while gaining PydanticAI's model abstraction and agent loop robustness. The wrapper approach is estimated at 1-2 weeks of work vs 3-4 weeks for full restructuring.

## 4. Quantitative Summary

| Metric | Value |
|---|---|
| Lines of picobot agent core | ~3,200 (loop + context + tools + providers + events + budget + subagent) |
| Lines deleted | ~800 (25%) |
| Lines rewritten | ~670 (21%) |
| Lines preserved | ~1,565 (49%) |
| New lines added | ~280 (adapter + orchestrator + event bridge) |
| Test lines affected | ~1,200 of 5,804 (21%) |
| Estimated effort (wrapping approach) | 8-12 person-days |
| Estimated effort (full restructure) | 18-25 person-days |
| Risk of regression | MEDIUM-HIGH (streaming, sub-agents, session management all touched) |

## 5. Key Risks and Blockers

1. **Streaming fidelity**: PydanticAI's streaming debounces events (0.1s default) and uses different event granularity. The TUI dashboard and CLI depend on picobot's real-time `TextDelta`/`ToolCallStart`/`ToolCallDone` events. Translation may introduce latency or lose information.

2. **Reasoning content**: Picobot explicitly handles `reasoning_content` for thinking models (DeepSeek-R1, Kimi). PydanticAI's support for these model-specific fields is unclear and may require custom model implementations.

3. **LiteLLM cost tracking**: Picobot currently gets per-call cost via LiteLLM's `_hidden_params.response_cost`. PydanticAI's model layer does not expose this. Would need a separate cost-tracking solution.

4. **Sub-agent isolation**: PydanticAI's Agent instances are typically long-lived with static tool configurations. Picobot's sub-agents create ephemeral agent loops with depth-dependent tool registries. This dynamic creation pattern may conflict with PydanticAI's design assumptions.

5. **camelCase tool parameters**: Picobot tools use camelCase parameter names to match JSON schema conventions (why N803 is suppressed in ruff). PydanticAI derives parameter names from Python function signatures, which use snake_case by convention. A migration to native PydanticAI tools would require either renamed parameters or custom schema overrides via `Tool.from_schema()`.

## 6. Evaluation

The migration is technically feasible but costly relative to picobot's current codebase size. The wrapping approach (Option A) is the pragmatic choice if PydanticAI adoption is desired — it preserves 49% of code unchanged, limits test rewrites to 21%, and can be done incrementally. However, the 8-12 day estimate assumes no unexpected issues with streaming event translation or sub-agent lifecycle management, both of which are high-risk areas.

The strongest argument for migration is gaining PydanticAI's structured output validation, OpenTelemetry instrumentation, and multi-model support without maintaining a custom provider layer. The strongest argument against is that picobot's custom loop features (stuck detection, consecutive error tracking, sub-agent result injection, workspace git commits) have no PydanticAI equivalents and would need to be reimplemented as middleware, partially negating the maintenance savings.

**Bottom line**: If picobot's agent loop is working well and the primary maintenance burden is elsewhere, the migration ROI is negative. If the goal is to add structured output types, better model support, or OTEL observability, PydanticAI provides those features at significant migration cost.
