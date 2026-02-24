# Enquiry 7: The "Wrap vs Adopt" Spectrum for PydanticAI

**Date**: 2026-02-22
**Question**: Could picobot use PydanticAI's tool system (Toolsets) and OTel integration without adopting its agent loop? Can you cherry-pick components, or is it all-or-nothing? What about using PydanticAI only for sub-agents while keeping picobot's custom main loop?

## Findings

```json
{
  "verdict": "partial_cherry_pick_possible",
  "cherry_pickable_components": {
    "model_abstraction": {
      "feasibility": "high",
      "mechanism": "pydantic_ai.direct module provides model_request/model_request_sync/model_request_stream without Agent",
      "effort": "low",
      "notes": "Can call any model directly with ToolDefinitions via ModelRequestParameters. This is the cleanest extraction point."
    },
    "otel_instrumentation": {
      "feasibility": "high",
      "mechanism": "logfire.instrument_pydantic_ai() or InstrumentedModel wrapper; follows OTel Semantic Conventions for GenAI",
      "effort": "low",
      "notes": "Fully optional, works with any OTel backend (not locked to Logfire). Can wrap individual models without Agent."
    },
    "pydantic_graph": {
      "feasibility": "high",
      "mechanism": "Separate package (pydantic-graph), no dependency on pydantic-ai",
      "effort": "low",
      "notes": "Pure state machine library. Could replace picobot's while-loop with typed graph nodes. Independent install."
    },
    "fastmcp": {
      "feasibility": "high",
      "mechanism": "Fully independent package (pip install fastmcp), no PydanticAI dependency",
      "effort": "low",
      "notes": "FastMCP 1.0 is in the official MCP SDK. Can build MCP servers and clients without any PydanticAI involvement."
    },
    "tool_definitions": {
      "feasibility": "medium",
      "mechanism": "ToolDefinition dataclass can be constructed standalone and passed to direct model requests",
      "effort": "medium",
      "notes": "The dataclass itself is simple (name, description, parameters_json_schema, strict, timeout, etc). Useful for schema generation."
    },
    "toolsets_full": {
      "feasibility": "low",
      "mechanism": "AbstractToolset requires RunContext which needs deps, model, usage — tightly coupled to Agent execution model",
      "effort": "high",
      "notes": "The composition patterns (FilteredToolset, PreparedToolset, ApprovalRequiredToolset) are excellent but RunContext is Agent-flavored."
    },
    "agent_for_subagents": {
      "feasibility": "high",
      "mechanism": "PydanticAI Agent can be used as a standalone callable for sub-agent tasks",
      "effort": "medium",
      "notes": "Sub-agents are simpler loops — PydanticAI Agent is well-suited. Main loop stays custom."
    }
  },
  "coupling_analysis": {
    "tightly_coupled": ["Toolsets <-> RunContext <-> Agent", "CallToolsNode <-> GraphAgentState <-> ModelRequestNode", "ToolManager <-> Agent graph state machine"],
    "loosely_coupled": ["Model abstraction (direct module)", "OTel/Logfire instrumentation", "pydantic-graph (separate package)", "FastMCP (separate package)", "ToolDefinition dataclass"],
    "coupling_boundary": "The Agent's internal graph (_agent_graph.py) is the tight coupling nexus. Everything inside the ModelRequestNode -> CallToolsNode -> ModelRequestNode cycle is deeply intertwined. Everything outside it is extractable."
  },
  "recommended_approach": "layered_adoption",
  "confidence": 0.85
}
```

## Detailed Analysis

### 1. The Direct Model API — The Key Extraction Point

PydanticAI provides a `pydantic_ai.direct` module that entirely bypasses the Agent class. This is the single most important finding for picobot's "wrap not adopt" strategy.

```python
from pydantic_ai import ModelRequest, ToolDefinition
from pydantic_ai.direct import model_request
from pydantic_ai.models import ModelRequestParameters

# Call any model with tools, no Agent involved
response = await model_request(
    'anthropic:claude-sonnet-4-20250514',
    [ModelRequest.user_text_prompt('...')],
    model_request_parameters=ModelRequestParameters(
        function_tools=[
            ToolDefinition(
                name='read_file',
                description='Read a file',
                parameters_json_schema={...},
            )
        ],
        allow_text_output=True,
    ),
)
```

Four functions are available: `model_request`, `model_request_sync`, `model_request_stream`, `model_request_stream_sync`. These are thin wrappers around the Model implementations with no orchestration logic.

**Implication for picobot**: `loop.py` could replace `self.provider.chat()` with `model_request()` and gain PydanticAI's model abstraction (multi-provider support, standardized message format) without touching the ReAct loop logic. The `ToolDefinition` dataclass maps cleanly to picobot's `Tool.to_schema()` output.

### 2. Toolsets — Excellent Design, But Tightly Coupled to RunContext

PydanticAI's toolset system is the most sophisticated tool composition system in any agent framework. The hierarchy:

| Toolset | Purpose |
|---------|---------|
| `AbstractToolset` | Base class: `get_tools()` and `call_tool()` |
| `FunctionToolset` | Register Python functions as tools |
| `CombinedToolset` | Merge multiple toolsets |
| `FilteredToolset` | Context-aware tool filtering per step |
| `PrefixedToolset` | Namespace tools to avoid conflicts |
| `RenamedToolset` | Alias tool names |
| `PreparedToolset` | Modify tool definitions before each step |
| `ApprovalRequiredToolset` | Human-in-the-loop approval |
| `WrapperToolset` | Custom execution wrapping |
| `ExternalToolset` | Tools defined by frontend/upstream |

**The problem**: Both `get_tools()` and `call_tool()` require a `RunContext` parameter. RunContext is a dataclass requiring `deps`, `model`, and `usage` — all of which are Agent execution concepts. While you *can* construct a RunContext manually:

```python
RunContext(
    deps=my_deps,
    model=some_model_instance,
    usage=RunUsage(),
)
```

...this defeats the purpose. The toolset composition patterns (FilteredToolset checking context, PreparedToolset modifying definitions per-step) were designed to operate within the Agent's iteration cycle. Using them outside that cycle means you lose the contextual benefits that make them valuable.

**Verdict**: You can use `ToolDefinition` standalone (it is just a dataclass). You cannot practically use the full Toolset composition system without also adopting RunContext and effectively re-creating the Agent's execution model.

### 3. OTel/Logfire — Cleanly Separable

PydanticAI's observability integration is the most cleanly separable component:

- **Zero coupling**: If `logfire` is not installed, there is "virtually no overhead and nothing is sent"
- **Standard OTel**: Follows OpenTelemetry Semantic Conventions for GenAI systems — works with any OTel backend
- **Three instrumentation modes**: per-agent (`InstrumentationSettings`), global (`Agent.instrument_all()`), or model-level (`InstrumentedModel` wrapper)
- **Backend agnostic**: Can use raw OTel SDK, Logfire SDK pointing to custom endpoint, or environment variable configuration

For picobot, the most useful approach would be wrapping the model layer with `InstrumentedModel` — this works with `model_request()` directly and adds OTel spans/traces without touching the loop.

Alternatively, since picobot already has its own `ToolCallLogger` producing NDJSON logs, it might be simpler to implement OTel directly (prior research estimated 200-300 LOC) rather than pulling in the logfire dependency.

### 4. pydantic-graph — Independent State Machine Library

`pydantic-graph` is a separate package that has **no dependency on pydantic-ai**. It is a typed, async state machine library where nodes are dataclasses with `run()` methods that return the next node.

Key feature for picobot: `GraphRun.next(node)` lets you drive iteration manually, passing whichever node you want to run next. You can modify or selectively skip nodes.

This could replace picobot's `while iteration < self.max_iterations` loop with a typed graph where ModelRequest, ToolExecution, BudgetCheck, and StuckDetection are explicit nodes. However, picobot's loop is only ~180 lines — the typing benefits may not justify the added dependency.

### 5. FastMCP — Fully Independent

FastMCP is a standalone package (`pip install fastmcp`) with no PydanticAI dependency whatsoever. It provides both MCP server and client capabilities. PydanticAI offers a `FastMCPToolset` that wraps FastMCP's client, but this wrapper is not required — you can use FastMCP directly.

For picobot's MCP needs (prior research: 400-600 LOC for client), FastMCP's client could be used directly without any PydanticAI involvement. If picobot later adopts PydanticAI more deeply, `FastMCPToolset` provides a bridge.

### 6. Agent for Sub-Agents Only — The Hybrid Approach

This is the most practical "partial adoption" strategy. PydanticAI's Agent is well-suited for sub-agent execution because:

- Sub-agents have simpler requirements: no budget management, no stuck detection, no session persistence
- Agent provides automatic tool calling loop with retry logic
- Structured output via `output_type` is useful for sub-agent result formatting
- `agent.iter()` provides visibility into each step if needed

**Concrete implementation**:

```python
# In picobot's subagent.py — replace the manual loop with PydanticAI Agent
from pydantic_ai import Agent
from pydantic_ai.tools import FunctionToolset

sub_agent = Agent(
    'anthropic:claude-sonnet-4-20250514',
    system_prompt='You are a focused sub-agent...',
    toolsets=[sub_tools],
)
result = await sub_agent.run(task_description)
```

The main `AgentLoop.process_direct()` stays entirely custom, with all of picobot's specialized logic (budget management, stuck detection, workspace git commits, session handling, streaming, subagent result injection). Only the sub-agent execution path uses PydanticAI.

**Trade-off**: This introduces PydanticAI as a dependency but only exercises a small surface area. Sub-agent results would need to be converted from PydanticAI's `AgentRunResult` back to picobot's format.

### 7. The Coupling Boundary Map

```
LOOSELY COUPLED (extractable)          TIGHTLY COUPLED (all-or-nothing)
─────────────────────────────          ─────────────────────────────────
pydantic_ai.direct.model_request  <->  Agent.__init__
pydantic_ai.tools.ToolDefinition  <->  AbstractToolset.get_tools(RunContext)
pydantic_ai.models.Model         <->  AbstractToolset.call_tool(RunContext)
InstrumentedModel                 <->  _agent_graph.ModelRequestNode
pydantic-graph (separate pkg)     <->  _agent_graph.CallToolsNode
fastmcp (separate pkg)            <->  GraphAgentState
logfire (optional)                <->  ToolManager
pydantic-ai-slim (modular deps)   <->  AgentRun iteration cycle
```

The boundary is clear: everything inside the `_agent_graph.py` module (the ModelRequestNode -> CallToolsNode cycle) is tightly coupled. Everything outside it — the model interface, the schema definitions, the instrumentation, the graph library — can be used independently.

## Evaluation of Adoption Strategies

### Strategy A: Full Adoption (Replace loop.py with Agent)
- **Effort**: High (rewrite process_direct, port all tools to Toolset pattern, adapt sessions/budget/stuck-detection)
- **Gain**: Full toolset composition, built-in retry, structured output, agent.iter() for custom control
- **Risk**: Loss of control over budget management, stuck detection, session handling, streaming format
- **Verdict**: Not recommended until picobot's specialized loop logic can be expressed as pydantic-graph nodes

### Strategy B: Model Layer Only (Replace provider.chat with model_request)
- **Effort**: Low (adapter layer between picobot's LLMProvider and PydanticAI's Model)
- **Gain**: Multi-provider model support, standardized message format, OTel instrumentation
- **Risk**: Minimal — the direct API is a thin wrapper
- **Verdict**: Good first step, but picobot already has its own provider abstraction. Benefit is marginal unless picobot wants to support many providers without writing adapters.

### Strategy C: Sub-Agents Only (PydanticAI Agent for spawn, custom main loop)
- **Effort**: Medium (rewrite SubagentManager.spawn to use Agent, convert result formats)
- **Gain**: Cleaner sub-agent code, structured output for sub-agent results, built-in tool loop
- **Risk**: Dependency on PydanticAI for a non-critical path; version coupling
- **Verdict**: Practical and low-risk. Sub-agents are isolated and simple enough that PydanticAI's defaults work well.

### Strategy D: Inspired-By (Port toolset patterns to picobot's ToolRegistry)
- **Effort**: Medium (implement FilteredToolset, PrefixedToolset, ApprovalRequired patterns on picobot's Tool/ToolRegistry)
- **Gain**: Best tool composition patterns without the dependency
- **Risk**: Maintenance burden of custom implementation
- **Verdict**: Most aligned with picobot's research-fork philosophy. Take the design ideas, implement them natively.

### Strategy E: Layered Adoption (recommended)
- **Phase 1**: Use FastMCP directly for MCP client support (no PydanticAI dependency)
- **Phase 2**: Implement OTel instrumentation natively (200-300 LOC, follow the same OTel Semantic Conventions PydanticAI uses)
- **Phase 3**: Port toolset composition patterns (Filtered, Prefixed, Approval) to picobot's ToolRegistry natively
- **Phase 4**: Optionally use PydanticAI Agent for sub-agents if the simpler loop proves beneficial
- **Effort**: Spread over time, each phase is independent
- **Gain**: Best ideas from PydanticAI without framework lock-in
- **Risk**: Lowest — each phase can be evaluated independently
- **Verdict**: Recommended approach. Takes what is valuable, leaves what is coupled.

## Key Insight

PydanticAI is best understood as two things packaged together:

1. **A library of model/tool/schema primitives** (ToolDefinition, Model interface, direct module, pydantic-graph, FastMCP) — these are loosely coupled and extractable
2. **A framework for agent execution** (Agent, RunContext, _agent_graph, Toolsets with context-dependent behavior) — this is tightly coupled and all-or-nothing

Picobot can freely use category 1 without touching category 2. The Toolset composition patterns live in category 2 but their *design ideas* (filtering, prefixing, approval, preparation) can be implemented on picobot's simpler ToolRegistry without the RunContext coupling.

The `pydantic-ai-slim` package with optional dependency groups (`pip install 'pydantic-ai-slim[anthropic,logfire]'`) supports this selective approach — you do not need to install the full package.

## Sources

- [Direct Model Requests](https://ai.pydantic.dev/direct/) — model_request API without Agent
- [Toolsets](https://ai.pydantic.dev/toolsets/) — AbstractToolset, composition patterns, FilteredToolset, PreparedToolset
- [Toolsets API](https://ai.pydantic.dev/api/toolsets/) — AbstractToolset method signatures, RunContext requirements
- [Tools API](https://ai.pydantic.dev/api/tools/) — ToolDefinition dataclass, RunContext fields
- [Model Base API](https://ai.pydantic.dev/api/models/base/) — Model abstract class, request() signature
- [Graph](https://ai.pydantic.dev/graph/) — pydantic-graph as separate package, GraphRun.next() manual iteration
- [Logfire/OTel Integration](https://ai.pydantic.dev/logfire/) — optional instrumentation, OTel Semantic Conventions, backend-agnostic
- [Instrumented Model API](https://ai.pydantic.dev/api/models/instrumented/) — InstrumentedModel wrapper
- [Multi-Agent Patterns](https://ai.pydantic.dev/multi-agent-applications/) — agent delegation, programmatic handoff
- [Installation](https://ai.pydantic.dev/install/) — pydantic-ai-slim with optional dependency groups
- [FastMCP GitHub](https://github.com/jlowin/fastmcp) — standalone MCP package
- [FastMCP PyPI](https://pypi.org/project/fastmcp/) — independent installation
- [PydanticAI Tool System (DeepWiki)](https://deepwiki.com/pydantic/pydantic-ai/2.2-tools-system) — CallToolsNode internals, coupling analysis
- [Agent Run Lifecycle (DeepWiki)](https://deepwiki.com/pydantic/pydantic-ai/2.1-agent-run-lifecycle) — AgentRun, node iteration
- [Agents](https://ai.pydantic.dev/agent/) — agent.iter(), AgentRun, manual node control
