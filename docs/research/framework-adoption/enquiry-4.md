# Enquiry 4: Could Picobot's Unique Features Survive PydanticAI Adoption?

## Question

Could picobot's unique features survive adoption of PydanticAI -- specifically: progressive knowledge base with git sync, sub-agent spawning with depth tracking, cron scheduling, NDJSON stdin/stdout protocol, session management with workspace git commits, token budget management, stuck detection, and streaming with tool visibility?

## Findings

```json
{
  "verdict": "mostly_survivable_with_significant_adaptation",
  "confidence": 0.8,
  "feature_compatibility": {
    "progressive_kb_with_git_sync": {
      "survives": true,
      "effort": "low",
      "mechanism": "dependency injection + custom toolset",
      "notes": "KnowledgeBase becomes a dep injected via RunContext. KBTool becomes a PydanticAI tool function taking RunContext[Deps]. Git sync is orthogonal to the agent framework -- stays as-is."
    },
    "subagent_spawning_with_depth_tracking": {
      "survives": true,
      "effort": "medium",
      "mechanism": "tool that calls agent.run() + dep-carried depth counter",
      "notes": "PydanticAI supports agents calling agents via tools. Depth tracked via deps. Background spawning (asyncio.create_task) and registry persistence are custom code that stays outside the framework."
    },
    "cron_scheduling": {
      "survives": true,
      "effort": "none",
      "mechanism": "orthogonal -- cron service unchanged",
      "notes": "CronTool becomes a PydanticAI tool. CronService stays as-is. No interaction with agent loop internals."
    },
    "ndjson_protocol": {
      "survives": "partial",
      "effort": "medium-high",
      "mechanism": "custom adapter wrapping PydanticAI's event stream",
      "notes": "PydanticAI has its own message format (ModelMessage dataclasses, not raw dicts). NDJSON channel would need to translate between PydanticAI events and picobot's wire protocol. The event_stream_handler or run_stream_events() API can feed tool_call_start/done/text_delta events, but the message shapes differ."
    },
    "session_management_with_git_commits": {
      "survives": "partial",
      "effort": "medium",
      "mechanism": "message_history parameter + history_processors + external persistence",
      "notes": "PydanticAI supports passing message_history to continue conversations and provides all_messages()/new_messages() after runs. But picobot's JSONL session format and WorkspaceGit commit-at-boundary pattern must stay as custom code outside PydanticAI. History trimming maps to PydanticAI's history_processors."
    },
    "token_budget_management": {
      "survives": true,
      "effort": "low",
      "mechanism": "UsageLimits + history_processors",
      "notes": "PydanticAI has UsageLimits with request_limit, input_tokens_limit, output_tokens_limit, total_tokens_limit. history_processors can access ctx.usage.total_tokens for compression decisions. The chars/4 heuristic in picobot's TokenBudget would be replaced by actual token counts from PydanticAI's Usage tracking."
    },
    "stuck_detection": {
      "survives": "partial",
      "effort": "medium-high",
      "mechanism": "agent.iter() node inspection or WrapperToolset",
      "notes": "PydanticAI does not have built-in stuck detection. Using agent.iter(), you can inspect CallToolsNode before execution and compare tool signatures. Alternatively, a WrapperToolset could track consecutive identical calls and inject a system message. But injecting a system-role message mid-run requires message manipulation that PydanticAI's API does not cleanly support -- you would need to modify the internal message list between iterations via agent.iter()."
    },
    "streaming_with_tool_visibility": {
      "survives": true,
      "effort": "low-medium",
      "mechanism": "run_stream_events() or event_stream_handler",
      "notes": "PydanticAI emits FunctionToolCallEvent and FunctionToolResultEvent during streaming via run_stream_events(). This maps directly to picobot's ToolCallStart/ToolCallDone events. TextDelta maps to PartDeltaEvent. The main adaptation is translating PydanticAI event types to picobot's event dataclasses."
    }
  },
  "overall_risk": "medium",
  "key_concern": "Loop-level control for stuck detection and mid-iteration message injection is the hardest gap. PydanticAI's agent.iter() provides node-level visibility but not clean mutation points between model calls."
}
```

## Detailed Analysis

### 1. Progressive Knowledge Base with Git Sync

**Verdict: Fully survivable (low effort)**

The KB is already cleanly separated from the agent loop. `KnowledgeBase` lives in `knowledge.py` and is accessed via `KBTool`. Under PydanticAI:

- `KnowledgeBase` becomes part of a deps dataclass injected via `RunContext[Deps]`
- `KBTool` becomes a PydanticAI tool function: `@agent.tool async def kb(ctx: RunContext[Deps], action: str, ...) -> str`
- The KB README injection into system prompts maps to PydanticAI's `@agent.system_prompt` decorator, which can read `ctx.deps.kb.get_context_summary()`
- Git sync, YAML frontmatter, two-phase search, duplicate detection -- all untouched. They are data-layer concerns, not agent-loop concerns.

The main adaptation is converting picobot's `Tool` base class (`name`, `description`, `parameters`, `execute()`) into PydanticAI's function-based or `AbstractToolset` tool registration. PydanticAI infers parameter schemas from type annotations, so the explicit JSON schema definitions in picobot become unnecessary.

### 2. Sub-Agent Spawning with Depth Tracking

**Verdict: Survivable with medium effort**

PydanticAI supports agents calling agents as a first-class pattern. The documented approach is to call `await delegate_agent.run()` inside a tool function. Picobot's `SubagentManager.spawn()` pattern maps to this, with important nuances:

**What maps cleanly:**
- Tool-based delegation: PydanticAI's multi-agent docs show exactly this pattern
- Shared dependencies: `ctx.deps` passes through to sub-agents
- Usage tracking: Pass `ctx.usage` to share a `RunUsage` accumulator across agents

**What requires custom code outside PydanticAI:**
- Background execution via `asyncio.create_task()` -- picobot spawns sub-agents non-blocking. PydanticAI's `await agent.run()` is synchronous-within-the-tool. Background spawning stays as custom asyncio code.
- `SubagentRegistry` with persistent JSON tracking, `delivered` flags, and result injection on next turn -- entirely custom. PydanticAI provides no equivalent.
- TODO.md anchoring -- custom workspace integration, untouched by framework choice.
- Depth tracking via `current_depth` / `max_depth` -- carried in deps, with conditional tool registration (sub-agents at max depth do not get the spawn tool). PydanticAI's `PreparedToolset` or dynamic toolset decorator could handle this: conditionally omit the spawn tool when `ctx.deps.depth >= max_depth`.

**Third-party option:** The `subagents-pydantic-ai` package (vstorm-co) adds nested sub-agents with auto sync/async mode selection. However, it does not provide picobot's specific features (background execution, persistent registry, TODO anchoring), so it would be supplementary at best.

### 3. Cron Scheduling

**Verdict: Fully survivable (zero effort)**

Cron is orthogonal to the agent framework. `CronService` runs on a timer and feeds messages into the agent loop. Under PydanticAI, `CronService` would call `await agent.run(message)` instead of `await loop.process_direct(message)`. The `CronTool` becomes a PydanticAI tool. No structural change needed.

### 4. NDJSON stdin/stdout Protocol

**Verdict: Partially survivable (medium-high effort)**

Picobot's `JsonChannel` reads NDJSON from stdin, calls `process_direct()`, and emits structured progress events and responses to stdout. Under PydanticAI:

**What works:**
- PydanticAI's `event_stream_handler` or `run_stream_events()` emits events during execution: `PartStartEvent`, `PartDeltaEvent`, `FunctionToolCallEvent`, `FunctionToolResultEvent`. These can be translated to picobot's wire protocol (`text_delta`, `tool_call_start`, `tool_call_done`).
- The stdin reading loop and stdout emission are framework-independent.

**What requires adaptation:**
- PydanticAI uses its own message types (`ModelMessage`, `ModelRequest`, `ModelResponse`) rather than raw OpenAI-format dicts. The `JsonChannel` would need a translation layer.
- PydanticAI's `all_messages_json()` provides JSON serialization, but the format differs from picobot's current wire protocol.
- Attachments handling (prepending context blocks) stays as custom code.
- Session routing (`json:{session_id}`) integrates with PydanticAI's `message_history` parameter.

The overall structure of `JsonChannel` stays, but the internal wiring changes significantly. The event translation is the main cost.

### 5. Session Management with Workspace Git Commits

**Verdict: Partially survivable (medium effort)**

Picobot's session management has two components: conversation history persistence (JSONL files) and workspace git commits at session boundaries.

**Conversation history:**
- PydanticAI provides `result.all_messages()` and `result.new_messages()` after each run
- `message_history` parameter on `agent.run()` continues conversations
- `history_processors` allow trimming/compression before model calls
- PydanticAI messages are `ModelMessage` dataclasses with JSON serialization (`all_messages_json()`)

The adaptation: picobot's `SessionManager` would store PydanticAI's message format (or convert to/from it). The JSONL storage mechanism stays, but the message shape changes. `Session.get_history()` would return `list[ModelMessage]` instead of `list[dict]`.

**Workspace git commits:**
- `WorkspaceGit.commit()` at the end of `process_direct()` is framework-independent
- Under PydanticAI, this becomes a post-run hook: call `workspace_git.commit()` after `agent.run()` completes
- `ToolCallLogger` can be adapted to use PydanticAI's `event_stream_handler` instead of picobot's `EventCallback`

**Key concern:** PydanticAI's `history_processors` replace picobot's `trim_history()` function. But `trim_history` carefully preserves the system message + first exchange + recent tail. PydanticAI's history processors receive the full message list and must ensure tool call/result pairing. Picobot's trimming logic would need to be reimplemented as a PydanticAI history processor -- straightforward but requires understanding PydanticAI's message pairing constraints.

### 6. Token Budget Management

**Verdict: Fully survivable (low effort)**

PydanticAI's `UsageLimits` is a superset of picobot's `TokenBudget`:

| Picobot | PydanticAI |
|---------|-----------|
| `budget` (128000 total) | `total_tokens_limit` |
| `should_compress()` at 80% | `count_tokens_before_request=True` + history_processor |
| `compress_history()` | Custom `history_processor` |
| `estimate_tokens()` (chars/4 heuristic) | Actual token counts from model responses via `ctx.usage.total_tokens` |
| `truncate_tool_result()` | WrapperToolset or inline truncation in tool functions |

PydanticAI's approach is strictly better: it tracks actual token usage reported by the model, not estimates. The `UsageLimits.check_before_request()` and `check_tokens()` methods enforce limits automatically, raising `UsageLimitExceeded`. Picobot's compression logic (keep system + first 2 pairs + newest that fit) maps to a history processor function.

`truncate_tool_result()` can be implemented in a `WrapperToolset` that truncates all tool results, or applied inline within each tool function.

### 7. Stuck Detection

**Verdict: Partially survivable (medium-high effort) -- this is the hardest feature**

Picobot's stuck detection works by comparing consecutive tool call signatures (name + args hash). When a duplicate is detected, it injects a system message: "You appear stuck -- try a different approach."

PydanticAI does not have built-in stuck detection. The adaptation options:

**Option A: WrapperToolset**
Subclass `WrapperToolset` to override `call_tool()`. Track the last tool signature. If duplicate, return a modified result string ("You appear stuck...") instead of executing the tool. This avoids the need to inject a system message but changes the mechanism (tool result instead of system message).

**Option B: agent.iter() with node inspection**
Use `agent.iter()` to manually step through nodes. Before executing a `CallToolsNode`, inspect its tool calls and compare signatures. If stuck, you would need to somehow inject guidance. But PydanticAI's `AgentRun.next(node)` executes the node as-is -- there is no documented way to modify the node's parameters or inject additional messages between iterations without dropping to internal APIs.

**Option C: Tool preparation function**
Use PydanticAI's `prepare` function on tools. The prepare function runs before each step and can modify tool definitions or exclude tools. You could track call history in deps and use prepare to temporarily disable a tool that was called with identical args. This is creative but fragile.

**Assessment:** Stuck detection requires mid-loop intervention that PydanticAI's public API does not cleanly support. The WrapperToolset approach (Option A) is the most practical but changes the feedback mechanism from system message to tool result. This may be less effective since models treat system messages differently from tool results.

### 8. Streaming with Tool Visibility

**Verdict: Fully survivable (low-medium effort)**

PydanticAI's streaming infrastructure maps well to picobot's needs:

| Picobot Event | PydanticAI Event |
|---------------|-----------------|
| `TextDelta(text=...)` | `PartDeltaEvent` (text part) |
| `ReasoningDelta(text=...)` | No direct equivalent (model-specific) |
| `ToolCallStart(id, name, args)` | `FunctionToolCallEvent` |
| `ToolCallDone(id, name, result)` | `FunctionToolResultEvent` |

PydanticAI's `run_stream_events()` or `event_stream_handler` parameter provides the event stream. The main adaptation:

- Write a translator from PydanticAI events to picobot's `LoopEvent` dataclasses
- `ReasoningDelta` may require model-specific handling. PydanticAI does not have a standardized reasoning/thinking event type. This may need to be extracted from raw model responses if the provider supports it (e.g., DeepSeek-R1, Kimi).
- Picobot's `_stream_turn()` manually accumulates OpenAI-format streaming chunks. PydanticAI handles this internally, so the accumulation code disappears -- a net simplification.

## Features That Stay Entirely Outside PydanticAI

These features are orthogonal to the agent framework and require zero adaptation:

1. **Workspace git tracking** (`WorkspaceGit`) -- filesystem/git operations
2. **Tool call logging** (`ToolCallLogger`) -- JSONL audit trail (adapts to PydanticAI events but stays custom)
3. **Bootstrap file loading** (AGENTS.md, SOUL.md, USER.md, TOOLS.md) -- maps to `@agent.system_prompt`
4. **Skills loader** -- maps to dynamic toolset registration
5. **Path guarding** (`PathGuard`) -- stays in tool implementations
6. **Browser tool** (Playwright) -- stays as a PydanticAI tool with optional dependency
7. **Daemon service** (launchd/systemd) -- process management, not agent logic

## The Real Costs

### What You Gain

1. **Actual token tracking** instead of chars/4 heuristic
2. **Structured usage limits** with automatic enforcement
3. **Type-safe dependency injection** with IDE support
4. **Built-in history management** with processors
5. **pydantic-graph state persistence** -- could enable session resume from snapshots
6. **Model-agnostic message format** with JSON serialization
7. **Parallel tool execution** modes (parallel, sequential, parallel_ordered_events)
8. **Tool preparation** functions for dynamic tool modification per step

### What You Lose or Must Rebuild

1. **Direct loop control** -- picobot's `while iteration < max_iterations` loop gives line-by-line visibility and mutation points. PydanticAI's `agent.iter()` provides node-level access but not the same granularity within a node.
2. **System message injection mid-run** -- stuck detection relies on this. PydanticAI does not expose a clean way to inject system messages between iterations.
3. **Custom retry logic** -- picobot's `_call_llm()` has bespoke transient-error detection and retry. PydanticAI has its own retry mechanism but may not match picobot's keyword-based detection.
4. **Sub-agent result injection** -- prepending pending results to the next user message is a custom pattern that must wrap PydanticAI's `run()` call.
5. **NDJSON wire protocol** -- requires translation layer for PydanticAI's message types.

### Migration Complexity Assessment

| Component | Lines of Code | Migration Effort |
|-----------|--------------|-----------------|
| `loop.py` (503 lines) | Fully replaced by PydanticAI Agent | High -- most custom logic must be re-expressed |
| `context.py` (245 lines) | Partially replaced by `@agent.system_prompt` | Medium -- bootstrap files, KB context injection |
| `budget.py` (107 lines) | Replaced by `UsageLimits` + history_processor | Low -- net improvement |
| `subagent.py` (320 lines) | Partially replaced by multi-agent pattern | Medium -- background spawning stays custom |
| `knowledge.py` (631 lines) | Unchanged -- becomes a dep | None |
| `events.py` (37 lines) | Replaced by PydanticAI event types | Low -- thin translation layer |
| `session/manager.py` (294 lines) | Adapted to PydanticAI message format | Medium |
| `channels/json_channel.py` (184 lines) | Adapted to PydanticAI event stream | Medium-High |
| Tools (all files) | Converted to PydanticAI tool functions | Medium -- mechanical but broad |

**Total estimated effort: 2-3 weeks of focused work** for a developer familiar with both codebases.

## Conclusion

Seven of eight picobot features can survive PydanticAI adoption, though several require adaptation rather than direct mapping. The progressive KB, cron scheduling, and token budget management map cleanly. Sub-agent spawning, session management, and streaming require medium effort. The NDJSON protocol needs a translation layer.

**Stuck detection is the one feature with genuine risk.** It depends on the ability to inject system messages into the conversation mid-loop, which PydanticAI's public API does not cleanly support. The WrapperToolset workaround changes the feedback mechanism and may be less effective. This is not a dealbreaker, but it is a real degradation.

The overall picture: PydanticAI can host picobot's features, but picobot would lose the directness and simplicity of owning its own loop. The custom `while` loop in `loop.py` is ~120 lines of straightforward Python. Replacing it with PydanticAI's graph-based execution adds abstraction without adding capability that picobot needs. The features PydanticAI provides (actual token counting, type-safe deps, parallel tool execution) are genuine improvements, but they could also be adopted independently without taking on the full framework.

## Sources

- [PydanticAI Agents documentation](https://ai.pydantic.dev/agent/) -- Agent.iter(), run_stream(), UsageLimits, EndStrategy
- [PydanticAI Dependencies documentation](https://ai.pydantic.dev/dependencies/) -- RunContext, deps injection pattern
- [PydanticAI Message History documentation](https://ai.pydantic.dev/message-history/) -- history_processors, conversation continuation
- [PydanticAI Multi-Agent Patterns](https://ai.pydantic.dev/multi-agent-applications/) -- agent delegation, programmatic routing
- [PydanticAI Toolsets documentation](https://ai.pydantic.dev/toolsets/) -- AbstractToolset, WrapperToolset, dynamic registration
- [PydanticAI Usage API](https://ai.pydantic.dev/api/usage/) -- UsageLimits fields, RunUsage tracking
- [PydanticAI Agent API reference](https://ai.pydantic.dev/api/agent/) -- Agent.iter() signature, AgentRun methods
- [PydanticAI Graph overview](https://ai.pydantic.dev/graph/) -- pydantic-graph, state persistence, custom nodes
- [Streaming Tool Calls issue #640](https://github.com/pydantic/pydantic-ai/issues/640) -- streaming tool call status
- [pydantic-deepagents](https://github.com/vstorm-co/pydantic-deepagents) -- lifecycle hooks built on PydanticAI
- [subagents-pydantic-ai](https://github.com/vstorm-co/subagents-pydantic-ai) -- sub-agent delegation framework
