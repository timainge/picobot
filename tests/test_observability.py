"""Tests for observability features: token/cost tracking and structured tracing."""

import json
import time

from picobot.agent.events import ToolCallDone, ToolCallStart
from picobot.agent.trace import ToolCallTrace, Trace, Tracer, TurnTrace
from picobot.providers.base import LLMResponse
from picobot.workspace.tracker import ToolCallLogger


def _read_log(logger_instance: ToolCallLogger) -> list[dict]:
    return [json.loads(line) for line in logger_instance.log_path.read_text().splitlines()]


# ---------------------------------------------------------------------------
# LLMResponse token/cost fields
# ---------------------------------------------------------------------------


def test_llm_response_default_token_fields():
    """LLMResponse has zero-value token/cost fields by default."""
    resp = LLMResponse(content="hello")
    assert resp.prompt_tokens == 0
    assert resp.completion_tokens == 0
    assert resp.total_tokens == 0
    assert resp.cost_usd == 0.0


def test_llm_response_with_token_fields():
    """LLMResponse accepts token/cost values."""
    resp = LLMResponse(
        content="hello",
        prompt_tokens=100,
        completion_tokens=50,
        total_tokens=150,
        cost_usd=0.0023,
    )
    assert resp.prompt_tokens == 100
    assert resp.completion_tokens == 50
    assert resp.total_tokens == 150
    assert resp.cost_usd == 0.0023


def test_llm_response_has_tool_calls_unchanged():
    """has_tool_calls property still works after adding token fields."""
    resp = LLMResponse(content="hi")
    assert resp.has_tool_calls is False
    from picobot.providers.base import ToolCallRequest
    resp2 = LLMResponse(
        content=None,
        tool_calls=[ToolCallRequest(id="c1", name="foo", arguments={})],
    )
    assert resp2.has_tool_calls is True


# ---------------------------------------------------------------------------
# ToolCallLogger token tracking
# ---------------------------------------------------------------------------


async def test_logger_record_turn_usage(tmp_path):
    """record_turn_usage writes turn_usage entries to the log."""
    tcl = ToolCallLogger("test:tokens", tmp_path)
    tcl.write_session_start()
    tcl.set_turn(1)
    tcl.record_turn_usage(
        prompt_tokens=500,
        completion_tokens=200,
        total_tokens=700,
        cost_usd=0.005,
    )

    entries = _read_log(tcl)
    usage_entry = next(e for e in entries if e["type"] == "turn_usage")
    assert usage_entry["turn"] == 1
    assert usage_entry["tokens"]["prompt"] == 500
    assert usage_entry["tokens"]["completion"] == 200
    assert usage_entry["tokens"]["total"] == 700
    assert usage_entry["tokens"]["cost_usd"] == 0.005


async def test_logger_session_totals(tmp_path):
    """session_totals accumulates across multiple turns."""
    tcl = ToolCallLogger("test:totals", tmp_path)

    tcl.set_turn(1)
    tcl.record_turn_usage(100, 50, 150, 0.001)
    tcl.set_turn(2)
    tcl.record_turn_usage(200, 100, 300, 0.003)
    tcl.set_turn(3)
    tcl.record_turn_usage(300, 150, 450, 0.005)

    totals = tcl.session_totals()
    assert totals["prompt_tokens"] == 600
    assert totals["completion_tokens"] == 300
    assert totals["total_tokens"] == 900
    assert abs(totals["cost_usd"] - 0.009) < 1e-9


async def test_logger_session_end_includes_tokens(tmp_path):
    """session_end entry includes cumulative token totals."""
    tcl = ToolCallLogger("test:end_tokens", tmp_path)
    tcl.write_session_start()
    tcl.set_turn(1)
    tcl.record_turn_usage(100, 50, 150, 0.002)
    tcl.write_session_end(commit_sha="abc1234")

    entries = _read_log(tcl)
    end_entry = next(e for e in entries if e["type"] == "session_end")
    assert end_entry["tokens"]["prompt"] == 100
    assert end_entry["tokens"]["completion"] == 50
    assert end_entry["tokens"]["total"] == 150
    assert end_entry["tokens"]["cost_usd"] == 0.002


async def test_logger_session_totals_empty(tmp_path):
    """session_totals returns zeros when no usage recorded."""
    tcl = ToolCallLogger("test:empty", tmp_path)
    totals = tcl.session_totals()
    assert totals["prompt_tokens"] == 0
    assert totals["completion_tokens"] == 0
    assert totals["total_tokens"] == 0
    assert totals["cost_usd"] == 0.0


# ---------------------------------------------------------------------------
# Tracer dataclasses
# ---------------------------------------------------------------------------


def test_tool_call_trace():
    """ToolCallTrace holds name, duration, result length."""
    tc = ToolCallTrace(name="read_file", duration_ms=42, result_length=1024)
    assert tc.name == "read_file"
    assert tc.duration_ms == 42
    assert tc.result_length == 1024


def test_turn_trace_defaults():
    """TurnTrace has sensible defaults."""
    tt = TurnTrace(turn_number=1)
    assert tt.turn_number == 1
    assert tt.prompt_tokens == 0
    assert tt.tool_calls == []
    assert tt.outcome == "text_response"
    assert tt.llm_latency_ms == 0


def test_trace_has_uuid():
    """Trace generates a UUID trace_id."""
    trace = Trace()
    assert len(trace.trace_id) == 36  # UUID format
    assert "-" in trace.trace_id


# ---------------------------------------------------------------------------
# Tracer lifecycle
# ---------------------------------------------------------------------------


async def test_tracer_start_finish(tmp_path):
    """Tracer start/finish creates a trace with correct structure."""
    tracer = Tracer(traces_dir=tmp_path)
    trace_id = tracer.start()
    assert len(trace_id) == 36

    tracer.start_turn(1)
    tracer.record_llm_response(
        prompt_tokens=100,
        completion_tokens=50,
        total_tokens=150,
        cost_usd=0.002,
        outcome="text_response",
    )
    tracer.end_turn()

    trace = tracer.finish()
    assert trace is not None
    assert trace.trace_id == trace_id
    assert len(trace.turns) == 1
    assert trace.turns[0].turn_number == 1
    assert trace.turns[0].prompt_tokens == 100
    assert trace.turns[0].total_tokens == 150
    assert trace.turns[0].outcome == "text_response"
    assert trace.start_time != ""
    assert trace.end_time != ""


async def test_tracer_writes_jsonl(tmp_path):
    """Tracer writes trace to JSONL file on finish."""
    tracer = Tracer(traces_dir=tmp_path)
    tracer.start()

    tracer.start_turn(1)
    tracer.record_llm_response(200, 100, 300, 0.004, "tool_calls")
    tracer.end_turn()

    tracer.finish()

    trace_file = tmp_path / "traces.jsonl"
    assert trace_file.exists()
    lines = trace_file.read_text().splitlines()
    assert len(lines) == 1
    data = json.loads(lines[0])
    assert "trace_id" in data
    assert len(data["turns"]) == 1
    assert data["turns"][0]["outcome"] == "tool_calls"
    assert data["turns"][0]["total_tokens"] == 300


async def test_tracer_multiple_turns(tmp_path):
    """Tracer records multiple turns correctly."""
    tracer = Tracer(traces_dir=tmp_path)
    tracer.start()

    for i in range(3):
        tracer.start_turn(i + 1)
        tracer.record_llm_response(100, 50, 150, 0.001, "tool_calls" if i < 2 else "text_response")
        tracer.end_turn()

    trace = tracer.finish()
    assert trace is not None
    assert len(trace.turns) == 3
    assert trace.turns[0].outcome == "tool_calls"
    assert trace.turns[2].outcome == "text_response"


async def test_tracer_handle_event_tool_calls(tmp_path):
    """Tracer records tool calls from events."""
    tracer = Tracer(traces_dir=tmp_path)
    tracer.start()
    tracer.start_turn(1)

    await tracer.handle_event(ToolCallStart(id="c1", name="read_file", arguments={"path": "test.md"}))
    await tracer.handle_event(ToolCallDone(id="c1", name="read_file", result="file contents here"))

    tracer.record_llm_response(100, 50, 150, 0.001, "tool_calls")
    tracer.end_turn()

    trace = tracer.finish()
    assert trace is not None
    assert len(trace.turns[0].tool_calls) == 1
    tc = trace.turns[0].tool_calls[0]
    assert tc.name == "read_file"
    assert tc.result_length == len("file contents here")
    assert tc.duration_ms >= 0


async def test_tracer_handle_event_multiple_tool_calls(tmp_path):
    """Tracer records multiple tool calls in one turn."""
    tracer = Tracer(traces_dir=tmp_path)
    tracer.start()
    tracer.start_turn(1)

    await tracer.handle_event(ToolCallStart(id="c1", name="read_file", arguments={}))
    await tracer.handle_event(ToolCallDone(id="c1", name="read_file", result="abc"))
    await tracer.handle_event(ToolCallStart(id="c2", name="write_file", arguments={}))
    await tracer.handle_event(ToolCallDone(id="c2", name="write_file", result="ok"))

    tracer.record_llm_response(200, 100, 300, 0.003, "tool_calls")
    tracer.end_turn()

    trace = tracer.finish()
    assert len(trace.turns[0].tool_calls) == 2
    assert trace.turns[0].tool_calls[0].name == "read_file"
    assert trace.turns[0].tool_calls[1].name == "write_file"


async def test_tracer_finish_without_start(tmp_path):
    """Tracer.finish() returns None if start() was never called."""
    tracer = Tracer(traces_dir=tmp_path)
    assert tracer.finish() is None


async def test_tracer_format_summary(tmp_path):
    """format_summary produces the expected one-liner."""
    tracer = Tracer(traces_dir=tmp_path)
    tracer.start()

    tracer.start_turn(1)
    tracer.record_llm_response(1000, 500, 1500, 0.005, "tool_calls")
    tracer.end_turn()

    tracer.start_turn(2)
    tracer.record_llm_response(1000, 521, 1521, 0.005, "tool_calls")
    tracer.end_turn()

    tracer.start_turn(3)
    tracer.record_llm_response(1200, 300, 1500, 0.0035, "text_response")
    tracer.end_turn()

    # Must finish before format_summary uses duration_ms
    tracer.finish()
    # Re-create tracer context for format_summary — format_summary reads _trace
    # After finish, _trace is cleared. Let's test it before finish.
    tracer2 = Tracer(traces_dir=tmp_path)
    tracer2.start()
    tracer2.start_turn(1)
    tracer2.record_llm_response(2000, 1000, 3000, 0.01, "tool_calls")
    tracer2.end_turn()
    tracer2.start_turn(2)
    tracer2.record_llm_response(1000, 521, 1521, 0.005, "text_response")
    tracer2.end_turn()

    summary = tracer2.format_summary()
    assert "[trace]" in summary
    assert "2 turns" in summary
    assert "4,521 tokens" in summary
    assert "$0.0150" in summary


async def test_tracer_format_summary_single_turn(tmp_path):
    """format_summary uses singular 'turn' for 1 turn."""
    tracer = Tracer(traces_dir=tmp_path)
    tracer.start()
    tracer.start_turn(1)
    tracer.record_llm_response(100, 50, 150, 0.001, "text_response")
    tracer.end_turn()

    summary = tracer.format_summary()
    assert "1 turn," in summary
    assert "150 tokens" in summary


async def test_tracer_format_summary_no_trace(tmp_path):
    """format_summary returns empty string when no trace active."""
    tracer = Tracer(traces_dir=tmp_path)
    assert tracer.format_summary() == ""


async def test_tracer_duration_includes_tool_calls(tmp_path):
    """Trace duration_ms sums LLM latency and tool call durations."""
    tracer = Tracer(traces_dir=tmp_path)
    tracer.start()
    tracer.start_turn(1)

    # Simulate a tool call with some delay
    await tracer.handle_event(ToolCallStart(id="c1", name="exec", arguments={}))
    time.sleep(0.01)  # 10ms
    await tracer.handle_event(ToolCallDone(id="c1", name="exec", result="ok"))

    tracer.record_llm_response(100, 50, 150, 0.001, "tool_calls")
    tracer.end_turn()

    trace = tracer.finish()
    assert trace is not None
    assert trace.duration_ms > 0
    # duration should include both llm latency and tool call duration
    tc_duration = trace.turns[0].tool_calls[0].duration_ms
    assert tc_duration >= 5  # at least ~10ms for the sleep


async def test_tracer_appends_to_jsonl(tmp_path):
    """Multiple traces append to the same JSONL file."""
    for i in range(3):
        tracer = Tracer(traces_dir=tmp_path)
        tracer.start()
        tracer.start_turn(1)
        tracer.record_llm_response(100, 50, 150, 0.001, "text_response")
        tracer.end_turn()
        tracer.finish()

    trace_file = tmp_path / "traces.jsonl"
    lines = trace_file.read_text().splitlines()
    assert len(lines) == 3
    # Each line is valid JSON with a unique trace_id
    ids = set()
    for line in lines:
        data = json.loads(line)
        ids.add(data["trace_id"])
    assert len(ids) == 3


async def test_tracer_record_without_start_turn(tmp_path):
    """record_llm_response is a no-op when no turn is active."""
    tracer = Tracer(traces_dir=tmp_path)
    tracer.start()
    # Call record without start_turn — should not crash
    tracer.record_llm_response(100, 50, 150, 0.001, "text_response")
    trace = tracer.finish()
    assert trace is not None
    assert len(trace.turns) == 0


async def test_tracer_event_without_turn(tmp_path):
    """handle_event for ToolCallDone without a current turn doesn't crash."""
    tracer = Tracer(traces_dir=tmp_path)
    tracer.start()
    # No start_turn called
    await tracer.handle_event(ToolCallStart(id="c1", name="foo", arguments={}))
    await tracer.handle_event(ToolCallDone(id="c1", name="foo", result="bar"))
    trace = tracer.finish()
    assert trace is not None


# ---------------------------------------------------------------------------
# LiteLLM provider _parse_response token extraction
# ---------------------------------------------------------------------------


def test_litellm_parse_response_extracts_tokens():
    """_parse_response extracts token counts and cost from LiteLLM response."""
    from unittest.mock import MagicMock

    from picobot.providers.litellm_provider import LiteLLMProvider

    provider = LiteLLMProvider(api_key="test-key")

    mock_response = MagicMock()
    mock_response.choices = [MagicMock()]
    mock_response.choices[0].message.content = "Hello"
    mock_response.choices[0].message.tool_calls = None
    mock_response.choices[0].finish_reason = "stop"
    mock_response.choices[0].message.reasoning_content = None

    mock_response.usage.prompt_tokens = 100
    mock_response.usage.completion_tokens = 50
    mock_response.usage.total_tokens = 150

    mock_response._hidden_params = {"response_cost": 0.0023}

    result = provider._parse_response(mock_response)
    assert result.prompt_tokens == 100
    assert result.completion_tokens == 50
    assert result.total_tokens == 150
    assert result.cost_usd == 0.0023
    assert result.usage["prompt_tokens"] == 100


def test_litellm_parse_response_no_usage():
    """_parse_response handles missing usage gracefully."""
    from unittest.mock import MagicMock

    from picobot.providers.litellm_provider import LiteLLMProvider

    provider = LiteLLMProvider(api_key="test-key")

    mock_response = MagicMock()
    mock_response.choices = [MagicMock()]
    mock_response.choices[0].message.content = "Hello"
    mock_response.choices[0].message.tool_calls = None
    mock_response.choices[0].finish_reason = "stop"
    mock_response.choices[0].message.reasoning_content = None
    mock_response.usage = None
    mock_response._hidden_params = {}

    result = provider._parse_response(mock_response)
    assert result.prompt_tokens == 0
    assert result.completion_tokens == 0
    assert result.total_tokens == 0
    assert result.cost_usd == 0.0


def test_litellm_parse_response_no_hidden_params():
    """_parse_response handles missing _hidden_params gracefully."""
    from unittest.mock import MagicMock

    from picobot.providers.litellm_provider import LiteLLMProvider

    provider = LiteLLMProvider(api_key="test-key")

    mock_response = MagicMock()
    mock_response.choices = [MagicMock()]
    mock_response.choices[0].message.content = "Hello"
    mock_response.choices[0].message.tool_calls = None
    mock_response.choices[0].finish_reason = "stop"
    mock_response.choices[0].message.reasoning_content = None
    mock_response.usage.prompt_tokens = 10
    mock_response.usage.completion_tokens = 5
    mock_response.usage.total_tokens = 15

    # Simulate no _hidden_params attribute
    del mock_response._hidden_params

    result = provider._parse_response(mock_response)
    assert result.prompt_tokens == 10
    assert result.cost_usd == 0.0
