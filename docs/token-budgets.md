# Token Tracking & Budget Management

**Status**: Spec (not yet implemented)
**Date**: 2026-02-25

---

## Problem

Token counts and costs are extracted from LLM API responses by the LiteLLM provider but discarded in the agent loop. The infrastructure exists at both ends — `LLMResponse` carries `prompt_tokens`, `completion_tokens`, `total_tokens`, `cost_usd`, and `ToolCallLogger` has `record_turn_usage()` ready to persist them — but nothing connects the two. `process_direct()` returns a bare `str`, so callers (CLI, eval runner, daemon) have no visibility into resource consumption.

There's also a `Tracer` class at `picobot/agent/trace.py` with per-turn `TurnTrace` dataclass (prompt_tokens, completion_tokens, cost_usd, llm_latency_ms, per-tool-call timing) and JSONL output to `~/.picobot/data/traces/traces.jsonl` — but it's imported nowhere. This is a third piece of disconnected plumbing that should be wired alongside the `ToolCallLogger`.

This blocks three things:
1. **Eval framework** — can't measure tokens/cost per task without metrics from the loop
2. **Session cost monitoring** — users can't see what a session cost
3. **Agent/sub-agent budgets** — can't enforce token limits on tasks or sub-agents

---

## Current State

### What works

| Component | Location | Status |
|-----------|----------|--------|
| LiteLLM extracts `prompt_tokens`, `completion_tokens`, `cost_usd` | `providers/litellm_provider.py:98-130` | Working |
| `LLMResponse` dataclass carries token/cost fields | `providers/base.py:18-28` | Working |
| `ToolCallLogger.record_turn_usage()` persists to JSONL | `workspace/tracker.py:54-71` | Exists, never called |
| `ToolCallLogger.session_totals()` returns cumulative counts | `workspace/tracker.py:73-80` | Exists, never called |
| `ToolCallLogger.write_session_end()` includes token summary | `workspace/tracker.py:82-96` | Writes zeros (no data fed in) |
| `TokenBudget` soft compression at 80% of context window | `agent/budget.py:40-47` | Working, but uses chars/4 heuristic |

### What's broken

| Gap | Location | Impact |
|-----|----------|--------|
| `process_direct()` never calls `record_turn_usage()` | `agent/loop.py:399` (after `_call_llm`) | All token data lost |
| `process_direct()` returns `str`, not metrics | `agent/loop.py:327` | Callers blind to cost |
| `TokenBudget` ignores real token counts from API | `agent/budget.py:19-38` | Compression based on guess, not reality |
| Sub-agents have no token tracking at all | `agent/subagent.py:139-175` | No visibility into sub-agent cost |
| Streaming responses don't capture usage | `agent/loop.py` `_call_llm_stream` path | Tokens unavailable in stream mode |
| No per-task or per-agent budget limits | — | Can't constrain resource use |

---

## Design

Three layers, each building on the previous.

### Layer 1: Wire Token Tracking (prerequisite for everything)

Connect the existing plumbing so token data flows from LLM responses through to the log and callers.

#### 1a. Record turn usage in the loop

After each `_call_llm()` / `_call_llm_stream()` in `process_direct()`, call `record_turn_usage()`:

```python
response = await self._call_llm(messages, ...)
tc_logger.record_turn_usage(
    response.prompt_tokens,
    response.completion_tokens,
    response.total_tokens,
    response.cost_usd,
)
```

This is ~4 lines. The logger already accumulates totals and writes JSONL.

For streaming: LiteLLM provides usage in the final chunk for some providers. `_call_llm_stream()` currently returns an `LLMResponse` with zero tokens (line 315-320). Options:
- **Option A**: After stream completes, make a lightweight token-counting call. Adds latency and cost — not worth it.
- **Option B**: Parse the final stream chunk for usage data (LiteLLM `stream_options={"include_usage": True}`). Zero overhead, provider-dependent.
- **Option C**: Fall back to chars/4 estimate for streamed responses. Always available, rough.

Recommend **Option B with C as fallback**. Set `stream_options={"include_usage": True}` in the streaming call, parse the final chunk, fall back to estimate if the provider doesn't include it.

#### 1b. Enrich `process_direct()` return type

Replace `-> str` with a result dataclass:

```python
@dataclass
class AgentResult:
    """Result from process_direct()."""
    response: str
    prompt_tokens: int = 0
    completion_tokens: int = 0
    total_tokens: int = 0
    cost_usd: float = 0.0
    tool_calls: int = 0
    failed_tool_calls: int = 0
    iterations: int = 0
    elapsed_seconds: float = 0.0

    def __str__(self) -> str:
        """Backwards compatibility: str(result) returns the response text."""
        return self.response
```

The `__str__` method means existing callers that do `print(result)` or string concatenation keep working. Callers that need metrics access them as attributes.

Populate from `tc_logger.session_totals()` + a wall-clock timer at the end of `process_direct()`.

#### 1c. Feed real counts into TokenBudget

After each LLM call, update a running total of actual tokens consumed. Use this to inform compression decisions instead of (or alongside) the chars/4 heuristic.

```python
# In the loop, after each LLM call:
self.budget.record_actual(response.total_tokens)

# In TokenBudget:
def record_actual(self, tokens: int) -> None:
    self._actual_total += tokens

def should_compress(self, messages):
    # Use actual count if available, fall back to estimate
    estimated = self._actual_total or self.estimate_tokens(messages)
    return estimated > int(self.budget * 0.8)
```

Note: `_actual_total` tracks cumulative tokens sent to the API across all turns, not the current message list size. The chars/4 estimate of the current message list is still useful for deciding *when* to compress — actual API token counts tell you what you've spent, but the message list estimate tells you what the *next* call will cost. Keep both. Use the estimate for compression decisions, actual counts for reporting.

### Layer 2: Session Cost Monitoring

Surface token/cost data to users during and after sessions.

#### 2a. Session summary on exit

When a session ends (CLI exit, daemon session close), print a summary:

```
Session: 14 turns, 23 tool calls
Tokens: 45,231 in / 12,847 out (58,078 total)
Cost: $0.087
```

Data source: `tc_logger.session_totals()` (already accumulated if Layer 1 is wired).

#### 2b. JSONL log enrichment

`write_session_end()` already writes token totals — once Layer 1 feeds real data in, the JSONL logs become a complete cost record with no additional work. Structure already defined:

```json
{
  "type": "session_end",
  "tokens": {"prompt": N, "completion": N, "total": N, "cost_usd": X},
  "turns": N,
  "tool_calls": N
}
```

#### 2c. Cost dashboard (optional, lower priority)

Extend the TUI dashboard or add a CLI command (`picobot cost [--since 7d]`) that reads JSONL logs and aggregates:
- Cost per session
- Cost per day/week
- Cost by model
- Running total

This is a read-only view over existing log files — no new data collection needed once Layer 1 is in place.

### Layer 3: Budget Enforcement

Allow setting token/cost limits on agents and sub-agents, with configurable enforcement (warn, soft-stop, hard-stop).

#### 3a. Config schema additions

```python
class BudgetConfig(BaseModel):
    """Token/cost budget for an agent."""
    max_tokens: int | None = None       # Total tokens (in+out) before action
    max_cost_usd: float | None = None   # Dollar cost before action
    action: str = "warn"                # "warn" | "stop" | "none"

class AgentDefaults(BaseModel):
    # ... existing fields ...
    budget: BudgetConfig = Field(default_factory=BudgetConfig)

class SubagentConfig(BaseModel):
    """Sub-agent specific limits."""
    max_iterations: int = 15            # Already exists (hardcoded)
    budget: BudgetConfig = Field(default_factory=BudgetConfig)
```

#### 3b. Budget checking in the loop

After each LLM call in `process_direct()`, check against the budget:

```python
totals = tc_logger.session_totals()
if self.budget_config.max_tokens and totals["total_tokens"] > self.budget_config.max_tokens:
    if self.budget_config.action == "stop":
        final_content = f"Token budget exceeded ({totals['total_tokens']} / {self.budget_config.max_tokens}). Stopping."
        break
    elif self.budget_config.action == "warn":
        logger.warning(f"Token budget exceeded: {totals['total_tokens']} / {self.budget_config.max_tokens}")
        # Continue but warn — agent sees this in next system message
```

Same pattern for `max_cost_usd`.

#### 3c. Sub-agent budgets

Sub-agents currently have no token awareness. Changes:

1. Pass a `BudgetConfig` to `SubagentManager.spawn()` — caller specifies per-task limits
2. Inside `_run_subagent()`, create a local `ToolCallLogger` and check budget after each LLM call
3. Default sub-agent budget: inherit from parent config's `subagent.budget`, overridable per-spawn
4. Surface sub-agent cost in the registry entry so parent sees what each sub-agent spent

```python
# In SubagentRegistry entry (after completion):
{
    "id": "abc123",
    "status": "completed",
    "result": "...",
    "tokens": {"prompt": N, "completion": N, "total": N, "cost_usd": X}
}
```

#### 3d. Eval framework integration

The eval runner uses budgets differently from interactive sessions:

- **Observe, don't enforce**: Default for evals is `action: "none"` — record tokens/cost but don't stop the agent. The eval framework compares actual usage against expected budgets in post-processing.
- **Hard limits for runaway prevention**: Set a generous max (e.g., 500k tokens) as a safety net to kill tasks that enter infinite loops, not as a capability test.
- **Budget as a metric, not a gate**: The eval results JSON includes token/cost data per task. Whether the agent was "efficient" is a separate analysis from whether it succeeded.

---

## Implementation Order

| Step | Layer | Effort | Blocks |
|------|-------|--------|--------|
| Wire `record_turn_usage()` in loop | 1a | ~10 lines | Everything |
| `AgentResult` return type | 1b | ~50 lines + caller updates | Eval framework metrics |
| Streaming token capture | 1a | ~20 lines | Accurate stream metrics |
| Real counts in `TokenBudget` | 1c | ~15 lines | Better compression |
| Session summary on exit | 2a | ~15 lines | — |
| Cost CLI command | 2c | ~100 lines | — |
| `BudgetConfig` in schema | 3a | ~20 lines | Budget enforcement |
| Budget checking in loop | 3b | ~30 lines | — |
| Sub-agent budget tracking | 3c | ~60 lines | Sub-agent cost visibility |
| Sub-agent budget enforcement | 3c | ~30 lines | — |

Layer 1 (1a + 1b) is the critical path. Everything else is incremental.

---

## Callers Affected by `AgentResult` Change

| Caller | File | Current usage | Migration |
|--------|------|---------------|-----------|
| CLI `agent` command | `cli/commands.py` | `print(result)` | Works via `__str__` |
| CLI `message` flag | `cli/commands.py` | `print(result)` | Works via `__str__` |
| Daemon message handler | `daemon/server.py` | Returns `result` as string | Use `str(result)` or access `.response` |
| Sub-agent result storage | `agent/subagent.py:174` | `final_result = response.content` | No change (sub-agent calls provider directly, not `process_direct`) |
| Session history save | `agent/loop.py:500` | `session.add_message("assistant", final_content)` | Use `final_content` (local var, not the return value) |
| **Eval runner** (new) | `eval/runner.py` | Will access all fields | Primary consumer of metrics |

The `__str__` fallback means no caller breaks. Only the eval runner (new code) needs to access the metric fields.
