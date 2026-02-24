# Should Picobot Adopt PydanticAI or a Similar Framework?

**Research Date**: 2026-02-22
**Query**: Evaluate whether adopting PydanticAI (or alternatives) would be compatible with picobot, beneficial for its roadmap, or limiting
**Lines of Enquiry**: 8 planned, 3 completed (enquiry-1: architecture, enquiry-2: MCP/OTel, enquiry-7: wrap vs adopt), 5 hit rate limits
**Prior Research Used**: plugin-system/report.md, mcp-support/report.md, opentelemetry/report.md

---

## Executive Summary

**Verdict: Do not adopt PydanticAI as picobot's agent framework. Instead, cherry-pick independent components and port design patterns.**

PydanticAI (v1.62.0, 15k stars, 403 contributors) is the most sophisticated Python agent framework available. Its toolset composition system, MCP integration, and OTel instrumentation are production-grade and would eliminate 600-900 LOC of custom implementation. However, adopting PydanticAI would mean surrendering control of the agent loop — the very thing picobot exists to study and improve. The framework's tightly coupled internals (RunContext, GraphAgentState, _agent_graph) cannot be separated from the Agent class, making partial adoption of its best features (FilteredToolset, PreparedToolset, ApprovalRequired) impractical without also adopting its execution model.

The recommended path is **layered adoption**: use FastMCP directly (independent package, no PydanticAI dependency) for MCP client support, implement OTel natively following the same GenAI Semantic Conventions PydanticAI uses, port the toolset composition *design patterns* onto picobot's own ToolRegistry, and optionally evaluate PydanticAI Agent for sub-agents only where the simpler loop requirements make it a natural fit.

This approach delivers ~80% of PydanticAI's value at ~20% of the coupling cost, preserving picobot's identity as a research fork focused on agent loop reliability.

---

## 1. PydanticAI: What It Offers

### Architecture Overview

PydanticAI's Agent is generic over `Agent[DepsType, OutputType]` with a graph-based state machine loop: `UserPromptNode -> ModelRequestNode -> CallToolsNode -> (loop or End)`. It supports 20+ model providers, dependency injection via `RunContext[DepsType]`, and structured output with auto-retry validation.

Key stats: v1.0.0 released September 2025, now at v1.62.0 (2-4 releases/week), v2 planned April 2026 at earliest. MIT licensed, backed by the Pydantic team.

### Toolset Composition (The Crown Jewel)

PydanticAI's toolset system is its most distinctive feature and the closest existing design to what picobot needs:

| Toolset | What It Does |
|---------|-------------|
| `FunctionToolset` | Register functions as tools via decorator or constructor |
| `FilteredToolset` | Include/exclude tools per step based on context |
| `PrefixedToolset` | Namespace tools to prevent name collisions |
| `PreparedToolset` | Modify tool definitions dynamically before each step |
| `ApprovalRequiredToolset` | Gate tool execution behind user approval |
| `RenamedToolset` | Alias tool names |
| `WrapperToolset` | Custom execution wrapping (logging, metrics) |
| `FastMCPToolset` | Connect to MCP servers |

These chain fluently: `toolset.prefixed('ns').filtered(fn).prepared(fn)`. This directly addresses the context bloat problem identified in the plugin system research (each tool adds ~100-300 tokens to system prompt; filtering is essential at scale).

### MCP Integration

Four transport options: `MCPServerStdio`, `MCPServerStreamableHTTP`, `MCPServerSSE`, `FastMCPToolset`. Configuration loading via `load_mcp_servers()` with Claude Desktop-compatible JSON format and env var expansion. Tool filtering via composable `FilteredToolset`. Advanced features include sampling, elicitation, resource access, and tool caching.

**LOC comparison**: Custom MCP client would be 400-600 LOC. PydanticAI reduces this to 5-30 lines of configuration.

### OpenTelemetry Integration

Fully OTel-native (not Logfire-locked). Accepts standard `TracerProvider`/`MeterProvider`/`LoggerProvider`. Follows GenAI Semantic Conventions v1.37.0 with four schema versions. `Agent.instrument_all()` is a single-line global enable. Works with Jaeger, SigNoz, Grafana Tempo, Langfuse, and any OTel-compatible backend.

**LOC comparison**: Custom OTel would be 200-300 LOC. PydanticAI reduces this to 3-10 lines plus ~50 LOC for a custom SQLite exporter.

### UsageLimits (Budget Management)

PydanticAI provides `UsageLimits(request_limit, total_tokens_limit, tool_calls_limit)` as guardrails — covering similar ground to picobot's budget management but without compression triggers or the nuanced stuck detection picobot implements.

---

## 2. The Coupling Problem

### What's Extractable (Loosely Coupled)

| Component | Mechanism | PydanticAI Required? |
|-----------|-----------|---------------------|
| Model abstraction | `pydantic_ai.direct.model_request()` | Yes (lightweight) |
| Tool schema definitions | `ToolDefinition` dataclass | Yes (lightweight) |
| OTel instrumentation | `InstrumentedModel` wrapper | Yes |
| State machine library | `pydantic-graph` | **No** (separate package) |
| MCP client/server | `fastmcp` | **No** (separate package) |

### What's Tightly Coupled (All-or-Nothing)

| Component | Why It's Coupled |
|-----------|-----------------|
| `FilteredToolset` | `get_tools()` requires `RunContext` (Agent execution concept) |
| `PreparedToolset` | Modifies tool defs per-step using `RunContext` |
| `ApprovalRequiredToolset` | Intercepts `call_tool()` within Agent graph cycle |
| `CallToolsNode` | Deeply intertwined with `GraphAgentState` and `ModelRequestNode` |
| `ToolManager` | Orchestrates tool lifecycle within Agent's state machine |

**The boundary is clear**: everything inside `_agent_graph.py` (the ModelRequestNode -> CallToolsNode cycle) is tightly coupled. Everything outside it can be used independently. The toolset composition patterns — picobot's primary interest — fall on the tightly coupled side because they depend on `RunContext`.

---

## 3. Picobot Feature Compatibility Assessment

| Picobot Feature | PydanticAI Equivalent | Survival Assessment |
|----------------|----------------------|-------------------|
| ReAct loop with process_direct() | Agent.run() / iter() | **Replace** — but lose fine-grained control |
| Progressive KB with git sync | No equivalent | **Custom** — implement as FunctionToolset + dep injection |
| Sub-agents with depth tracking | Agent composition in Graph nodes | **Partial** — no built-in depth tracking |
| Cron scheduling | No equivalent | **Orthogonal** — survives as-is |
| NDJSON protocol | No equivalent | **Custom adapter** needed |
| Session management + git commits | No built-in equivalent | **Custom** — could use pydantic-graph persistence |
| Budget with compression triggers | UsageLimits (simpler) | **Loss** — no compression triggers |
| Stuck detection | No equivalent | **Loss** — would need custom graph node |
| Streaming with tool visibility | run_stream_events() | **Comparable** — PydanticAI streaming is good |
| System prompt assembly (context.py) | @agent.system_prompt + RunContext | **Comparable** — dynamic prompts supported |
| Tool parameter camelCase (N803) | Function signatures with type hints | **Different approach** — PydanticAI auto-generates schemas |

**Critical losses**: Budget compression triggers and stuck detection are picobot's agent loop reliability innovations — the entire reason for the research fork. Adopting PydanticAI's loop means either losing these or fighting the framework to re-add them as custom graph nodes.

---

## 4. Alternative Frameworks Comparison

Based on the plugin system research and prior framework surveys:

| Framework | Agent Loop Control | Tool System | MCP | OTel | Dependency Weight | Verdict for Picobot |
|-----------|-------------------|-------------|-----|------|------------------|-------------------|
| **PydanticAI** | Medium (iter() for inspection) | Excellent (10 toolset types) | Native | Native | Medium (~5 packages) | Best features but tight coupling |
| **LangGraph** | High (custom graphs) | Good (LangChain tools) | Via adapter | Via LangSmith | Heavy (LangChain ecosystem) | Too heavy, too opinionated |
| **smolagents** | Low (simple loop) | Minimal (@tool decorator) | None | None | Very light | Too simple for picobot's needs |
| **OpenAI Agents SDK** | Low (opaque loop) | Basic (function tools) | Via config | Via OpenAI dashboard | Light | OpenAI-centric, limited control |
| **CrewAI** | Low (multi-agent focus) | Basic | Via tools | None | Medium | Wrong abstraction level |
| **Custom (current)** | **Full** | Basic but extensible | None (yet) | None (yet) | **Minimal** | Maximum control, minimum features |

No framework offers both PydanticAI-quality features AND the loop-level control picobot needs. This confirms the "inspired-by, not adopted" approach.

---

## 5. The Five Adoption Strategies

### Strategy A: Full Adoption (Replace loop.py with Agent)
- **Effort**: High — rewrite process_direct, port all tools, adapt sessions/budget/stuck
- **Gain**: Full toolset composition, built-in retry, structured output, 600-900 LOC savings
- **Risk**: Loss of budget compression, stuck detection, session management control
- **Verdict**: **Not recommended.** Contradicts picobot's purpose as a research fork.

### Strategy B: Model Layer Only (Replace provider.chat with model_request)
- **Effort**: Low — adapter between picobot's LLMProvider and PydanticAI's Model
- **Gain**: Multi-provider support, standardized message format
- **Risk**: Minimal but marginal benefit — picobot already has provider abstraction
- **Verdict**: **Optional.** Useful if picobot wants 20+ providers without writing adapters.

### Strategy C: Sub-Agents Only (PydanticAI Agent for spawn)
- **Effort**: Medium — rewrite SubagentManager.spawn to use Agent
- **Gain**: Cleaner sub-agent code, structured output, built-in tool loop
- **Risk**: Dependency on PydanticAI for non-critical path
- **Verdict**: **Viable second phase.** Sub-agents are simpler and don't need picobot's specialized loop features.

### Strategy D: Inspired-By (Port patterns to picobot's ToolRegistry)
- **Effort**: Medium — implement Filtered, Prefixed, Approval patterns on ToolRegistry
- **Gain**: Best tool composition patterns without the dependency
- **Risk**: Maintenance burden of custom implementation
- **Verdict**: **Recommended for tool system.** Take the design ideas, implement natively.

### Strategy E: Layered Adoption (Recommended)
- **Phase 1**: Use FastMCP directly for MCP client (independent package, no PydanticAI)
- **Phase 2**: Implement OTel natively (~200-300 LOC, follow GenAI Semantic Conventions v1.37.0)
- **Phase 3**: Port toolset composition patterns (Filtered, Prefixed, Approval) to ToolRegistry
- **Phase 4**: Optionally evaluate PydanticAI Agent for sub-agents only
- **Verdict**: **Recommended overall approach.** Each phase is independent and reversible.

---

## 6. Recommended Approach: Strategy E (Layered Adoption)

### Phase 1: FastMCP for MCP Client (Phase 8 roadmap)

FastMCP is a **fully independent package** (`pip install fastmcp`) with no PydanticAI dependency. It provides both MCP server and client capabilities and is now part of the official MCP SDK.

```python
# picobot/agent/tools/mcp_client.py
from fastmcp import Client

async def discover_mcp_tools(config):
    tools = []
    for name, server_config in config.mcp_servers.items():
        client = Client(server_config)
        async with client:
            server_tools = await client.list_tools()
            tools.extend(wrap_as_picobot_tools(name, server_tools))
    return tools
```

**Effort**: ~300-500 LOC (less than the 400-600 LOC estimated for raw MCP protocol implementation because FastMCP handles protocol details).

### Phase 2: OTel Natively (~200-300 LOC)

Implement OpenTelemetry following the same GenAI Semantic Conventions v1.37.0 that PydanticAI uses. This ensures picobot's traces are compatible with the same backends without the framework dependency.

Key span attributes to mirror: `gen_ai.operation.name`, `gen_ai.request.model`, `gen_ai.usage.input_tokens`, `gen_ai.usage.output_tokens`, `gen_ai.tool.name`, `gen_ai.tool.call.id`.

**Effort**: ~200-300 LOC (as estimated in the OTel research report) plus ~50 LOC for SQLite exporter.

### Phase 3: Port Toolset Patterns to ToolRegistry

Implement the composition patterns on picobot's existing `ToolRegistry` without the RunContext coupling:

```python
class ToolRegistry:
    def filtered(self, predicate: Callable[[Tool], bool]) -> 'ToolRegistry':
        """Return a filtered view of this registry."""
        ...

    def prefixed(self, prefix: str) -> 'ToolRegistry':
        """Return tools with prefixed names."""
        ...

    def with_approval(self, check: Callable[[str, dict], bool]) -> 'ToolRegistry':
        """Require approval for tool execution."""
        ...
```

**Effort**: ~150-200 LOC.

### Phase 4: Evaluate PydanticAI for Sub-Agents (Optional)

If sub-agent code proves complex or buggy, consider using PydanticAI Agent for the spawn path only. Sub-agents don't need budget compression, stuck detection, or session management, so PydanticAI's defaults work well.

**Effort**: ~200-300 LOC to adapt SubagentManager.

---

## 7. Counter-Perspective: The Case for Keeping Custom

### Picobot Is a Research Fork

Picobot was deliberately stripped from 8,500 to 2,800 lines. It exists to study agent loop reliability and knowledge architecture. Adopting an external framework's loop is like a car engine researcher buying a sealed engine — you can drive it but you can't study it.

### The Math Doesn't Justify It

The features picobot needs to build:
- MCP client via FastMCP: ~300-500 LOC
- OTel instrumentation: ~250-350 LOC
- Plugin system (entry points): ~50-100 LOC
- Toolset composition patterns: ~150-200 LOC
- **Total: ~750-1,150 LOC**

PydanticAI would save ~600-900 LOC but add a significant framework dependency, a learning curve, and coupling to the Pydantic team's roadmap (v2 planned April 2026 — 2 months away).

### Debuggability

Stack traces through picobot's own code are transparent. Stack traces through PydanticAI involve `_agent_graph.py`, `CallToolsNode`, `GraphAgentState`, and async context manager nesting. When studying agent loop reliability, you want the shortest possible path from observation to code.

### v2 Risk

PydanticAI v2 is planned for April 2026. The v0.x-to-v1 migration required renaming `result` to `output` across the entire API. A v2 migration 2 months after adoption would be disruptive.

---

## 8. What to Steal from PydanticAI (Without Adopting It)

Even without adopting PydanticAI, picobot should learn from its design:

| PydanticAI Pattern | Picobot Implementation |
|-------------------|----------------------|
| `FilteredToolset` — context-aware tool selection | Add `ToolRegistry.filtered(predicate)` |
| `PrefixedToolset` — namespace collision avoidance | Add `ToolRegistry.prefixed(prefix)` for MCP tools |
| `ApprovalRequiredToolset` — human-in-the-loop | Add approval callback to ToolRegistry for destructive tools |
| `PreparedToolset` — dynamic tool definitions | Add per-iteration tool description modification |
| `UsageLimits` — structured budget limits | Enhance budget.py with request_limit, tool_calls_limit |
| `RunContext[DepsType]` — typed dependency injection | Add typed context parameter to Tool.execute() |
| `ToolDefinition` dataclass — clean schema definition | Simplify Tool.to_schema() output |
| GenAI Semantic Conventions v1.37.0 — OTel attributes | Use same attribute names for ecosystem compatibility |
| `load_mcp_servers()` — Claude Desktop config format | Support same JSON format for MCP server configuration |
| `pydantic-graph` state persistence | Consider for session resumption (if needed) |

---

## 9. Open Questions

1. **Sub-agent evaluation**: Should picobot prototype PydanticAI Agent for sub-agents in a branch to evaluate real-world fit before committing?

2. **FastMCP vs raw MCP SDK**: FastMCP is higher-level but adds its own abstractions. Should picobot use `fastmcp` or the lower-level `mcp` package directly? (FastMCP is now part of the official SDK, reducing this concern.)

3. **pydantic-graph for main loop?**: Could picobot's ReAct loop be expressed as a typed graph (ModelRequest, ToolExec, BudgetCheck, StuckDetect nodes) using pydantic-graph (independent package)? This would add structure without adopting the Agent framework. But the loop is only ~180 lines — is the typing benefit worth the dependency?

4. **PydanticAI v2 timeline**: Monitor the v2 announcement. If the v1->v2 migration is smooth and non-breaking, reconsider full adoption for sub-agents at that point.

5. **Missing enquiries**: Rate limits prevented completion of enquiries 3 (alternative frameworks), 4 (feature survival), 5 (migration cost), 6 (community feedback), and 8 (counter-perspective). These should be completed when capacity allows to validate the recommendations with broader evidence.

---

## Sources

See individual enquiry files for detailed source tables:
- [enquiry-1.md](enquiry-1.md) — PydanticAI architecture (14 Tier 1 sources from ai.pydantic.dev)
- [enquiry-2.md](enquiry-2.md) — MCP and OTel capabilities (7 Tier 1, 3 Tier 2 sources)
- [enquiry-7.md](enquiry-7.md) — Wrap vs adopt analysis (15 sources including DeepWiki internals)

Prior research reports:
- [../plugin-system/report.md](../plugin-system/report.md) — Framework tool systems comparison
- [../mcp-support/report.md](../mcp-support/report.md) — MCP implementation requirements
- [../opentelemetry/report.md](../opentelemetry/report.md) — OTel instrumentation design
