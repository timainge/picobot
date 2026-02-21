"""Structured tracing for agent loop execution."""

import json
import time
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path

from picobot.agent.events import LoopEvent, ToolCallDone, ToolCallStart


@dataclass
class ToolCallTrace:
    """Trace record for a single tool call."""
    name: str
    duration_ms: int = 0
    result_length: int = 0


@dataclass
class TurnTrace:
    """Trace record for one LLM turn in the ReAct loop."""
    turn_number: int
    prompt_tokens: int = 0
    completion_tokens: int = 0
    total_tokens: int = 0
    cost_usd: float = 0.0
    tool_calls: list[ToolCallTrace] = field(default_factory=list)
    llm_latency_ms: int = 0
    outcome: str = "text_response"  # "text_response", "tool_calls", "error"


@dataclass
class Trace:
    """Trace record for a complete process_direct() call."""
    trace_id: str = field(default_factory=lambda: str(uuid.uuid4()))
    start_time: str = ""
    end_time: str = ""
    duration_ms: int = 0
    turns: list[TurnTrace] = field(default_factory=list)


class Tracer:
    """
    Records per-loop-execution traces as an event subscriber.

    Usage:
        tracer = Tracer(traces_dir)
        tracer.start()

        # For each LLM turn:
        tracer.start_turn(turn_number)
        tracer.record_llm_response(prompt_tokens, completion_tokens, total_tokens, cost_usd, outcome)

        # Events from the loop callback:
        await tracer.handle_event(event)

        tracer.finish()  # writes trace to JSONL
    """

    def __init__(self, traces_dir: Path | None = None):
        if traces_dir is None:
            traces_dir = Path.home() / ".picobot" / "data" / "traces"
        self.traces_dir = traces_dir
        self.traces_dir.mkdir(parents=True, exist_ok=True)
        self._trace: Trace | None = None
        self._current_turn: TurnTrace | None = None
        self._pending_tool_calls: dict[str, float] = {}  # call_id -> start_time
        self._turn_start_time: float = 0.0

    def start(self) -> str:
        """Begin a new trace. Returns the trace_id."""
        self._trace = Trace(
            start_time=datetime.now(timezone.utc).isoformat(),
        )
        return self._trace.trace_id

    def start_turn(self, turn_number: int) -> None:
        """Begin a new LLM turn within the current trace."""
        self._current_turn = TurnTrace(turn_number=turn_number)
        self._turn_start_time = time.monotonic()

    def record_llm_response(
        self,
        prompt_tokens: int = 0,
        completion_tokens: int = 0,
        total_tokens: int = 0,
        cost_usd: float = 0.0,
        outcome: str = "text_response",
    ) -> None:
        """Record LLM response metadata for the current turn."""
        if self._current_turn is None:
            return
        self._current_turn.prompt_tokens = prompt_tokens
        self._current_turn.completion_tokens = completion_tokens
        self._current_turn.total_tokens = total_tokens
        self._current_turn.cost_usd = cost_usd
        self._current_turn.outcome = outcome
        self._current_turn.llm_latency_ms = round((time.monotonic() - self._turn_start_time) * 1000)

    def end_turn(self) -> None:
        """Finalize the current turn and add it to the trace."""
        if self._trace is not None and self._current_turn is not None:
            self._trace.turns.append(self._current_turn)
        self._current_turn = None

    async def handle_event(self, event: LoopEvent) -> None:
        """Event subscriber for ToolCallStart/ToolCallDone events."""
        if isinstance(event, ToolCallStart):
            self._pending_tool_calls[event.id] = time.monotonic()
        elif isinstance(event, ToolCallDone):
            start_time = self._pending_tool_calls.pop(event.id, None)
            duration_ms = 0
            if start_time is not None:
                duration_ms = round((time.monotonic() - start_time) * 1000)
            tc_trace = ToolCallTrace(
                name=event.name,
                duration_ms=duration_ms,
                result_length=len(event.result),
            )
            if self._current_turn is not None:
                self._current_turn.tool_calls.append(tc_trace)

    def finish(self) -> Trace | None:
        """Finalize the trace, write to JSONL, and return it."""
        if self._trace is None:
            return None
        self._trace.end_time = datetime.now(timezone.utc).isoformat()
        # Calculate total duration from turns
        total_ms = sum(t.llm_latency_ms for t in self._trace.turns)
        for t in self._trace.turns:
            total_ms += sum(tc.duration_ms for tc in t.tool_calls)
        self._trace.duration_ms = total_ms

        self._write_trace(self._trace)
        trace = self._trace
        self._trace = None
        return trace

    def _write_trace(self, trace: Trace) -> None:
        """Append trace as a single JSONL line."""
        trace_file = self.traces_dir / "traces.jsonl"
        entry = {
            "trace_id": trace.trace_id,
            "start_time": trace.start_time,
            "end_time": trace.end_time,
            "duration_ms": trace.duration_ms,
            "turns": [
                {
                    "turn_number": t.turn_number,
                    "prompt_tokens": t.prompt_tokens,
                    "completion_tokens": t.completion_tokens,
                    "total_tokens": t.total_tokens,
                    "cost_usd": t.cost_usd,
                    "tool_calls": [
                        {
                            "name": tc.name,
                            "duration_ms": tc.duration_ms,
                            "result_length": tc.result_length,
                        }
                        for tc in t.tool_calls
                    ],
                    "llm_latency_ms": t.llm_latency_ms,
                    "outcome": t.outcome,
                }
                for t in trace.turns
            ],
        }
        with open(trace_file, "a", encoding="utf-8") as f:
            f.write(json.dumps(entry, ensure_ascii=False) + "\n")

    def format_summary(self) -> str:
        """Format a one-line trace summary for --verbose output."""
        if self._trace is None:
            return ""
        turns = self._trace.turns
        n_turns = len(turns)
        total_tokens = sum(t.total_tokens for t in turns)
        total_cost = sum(t.cost_usd for t in turns)
        duration_s = self._trace.duration_ms / 1000.0 if self._trace.duration_ms else 0.0

        # Format tokens with comma separators
        tokens_str = f"{total_tokens:,}"
        return f"[trace] {n_turns} turn{'s' if n_turns != 1 else ''}, {tokens_str} tokens, ${total_cost:.4f}, {duration_s:.1f}s total"
