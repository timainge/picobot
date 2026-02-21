"""Tests for JSON-over-stdio channel."""

import json
from typing import Any
from unittest.mock import AsyncMock, MagicMock

from picobot.agent.events import (
    ReasoningDelta,
    TextDelta,
    ToolCallDone,
    ToolCallStart,
)
from picobot.channels.json_channel import (
    JsonChannel,
    _event_to_progress,
    _format_attachments,
)

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _make_mock_loop(response: str = "Mock response.") -> MagicMock:
    """Create a mock AgentLoop with async process_direct."""
    loop = MagicMock()
    loop.process_direct = AsyncMock(return_value=response)
    return loop


def _collect_output(channel: JsonChannel) -> list[dict[str, Any]]:
    """Collect all JSON lines emitted by a channel via _emit."""
    output = []
    original_emit = channel._emit

    def capturing_emit(obj):
        output.append(obj)
        original_emit(obj)

    channel._emit = capturing_emit
    return output


async def _feed_lines(channel: JsonChannel, lines: list[str]) -> list[dict[str, Any]]:
    """Feed JSON lines into a channel and collect output.

    Replaces _read_stdin with a generator yielding the provided lines,
    and captures all _emit calls.
    """
    output = []

    def capturing_emit(obj):
        output.append(obj)

    channel._emit = capturing_emit

    async def fake_stdin():
        for line in lines:
            yield line + "\n"

    channel._read_stdin = fake_stdin
    await channel.run()
    return output


# ---------------------------------------------------------------------------
# _event_to_progress conversion tests
# ---------------------------------------------------------------------------


def test_event_to_progress_tool_call_start():
    event = ToolCallStart(id="1", name="web_search", arguments={"query": "test"})
    result = _event_to_progress(event)
    assert result["type"] == "progress"
    assert result["event"] == "tool_call_start"
    assert result["tool"] == "web_search"
    assert result["args"] == {"query": "test"}


def test_event_to_progress_tool_call_done():
    event = ToolCallDone(id="1", name="web_search", result="Found 3 results for test query")
    result = _event_to_progress(event)
    assert result["type"] == "progress"
    assert result["event"] == "tool_call_done"
    assert result["tool"] == "web_search"
    assert result["result_preview"] == "Found 3 results for test query"


def test_event_to_progress_tool_call_done_truncates():
    long_result = "x" * 500
    event = ToolCallDone(id="1", name="kb", result=long_result)
    result = _event_to_progress(event)
    assert len(result["result_preview"]) == 200


def test_event_to_progress_text_delta():
    event = TextDelta(text="token")
    result = _event_to_progress(event)
    assert result == {"type": "progress", "event": "text_delta", "text": "token"}


def test_event_to_progress_reasoning_delta():
    event = ReasoningDelta(text="thinking...")
    result = _event_to_progress(event)
    assert result == {"type": "progress", "event": "reasoning_delta", "text": "thinking..."}


# ---------------------------------------------------------------------------
# _format_attachments tests
# ---------------------------------------------------------------------------


def test_format_attachments_text():
    attachments = [
        {"type": "text", "name": "data.csv", "content": "a,b,c\n1,2,3"},
    ]
    result = _format_attachments(attachments)
    assert "[Attachment: data.csv]" in result
    assert "a,b,c" in result
    assert "[/Attachment]" in result


def test_format_attachments_multiple():
    attachments = [
        {"type": "text", "name": "a.txt", "content": "alpha"},
        {"type": "text", "name": "b.txt", "content": "beta"},
    ]
    result = _format_attachments(attachments)
    assert "[Attachment: a.txt]" in result
    assert "[Attachment: b.txt]" in result
    assert "alpha" in result
    assert "beta" in result


def test_format_attachments_skips_non_text():
    attachments = [
        {"type": "image", "name": "pic.png", "content": "binary"},
        {"type": "text", "name": "notes.txt", "content": "hello"},
    ]
    result = _format_attachments(attachments)
    assert "pic.png" not in result
    assert "notes.txt" in result


def test_format_attachments_empty():
    assert _format_attachments([]) == ""


def test_format_attachments_missing_fields():
    attachments = [{"type": "text"}]
    result = _format_attachments(attachments)
    assert "[Attachment: attachment]" in result


# ---------------------------------------------------------------------------
# Ready message on startup
# ---------------------------------------------------------------------------


async def test_ready_on_startup():
    """Channel emits a ready message immediately on run()."""
    loop = _make_mock_loop()
    channel = JsonChannel(loop, stream=False)
    output = await _feed_lines(channel, [json.dumps({"type": "shutdown"})])
    assert output[0] == {"type": "ready"}


# ---------------------------------------------------------------------------
# Ping / pong
# ---------------------------------------------------------------------------


async def test_ping_pong():
    loop = _make_mock_loop()
    channel = JsonChannel(loop, stream=False)
    output = await _feed_lines(channel, [
        json.dumps({"type": "ping"}),
        json.dumps({"type": "shutdown"}),
    ])
    # ready, pong
    assert output[0] == {"type": "ready"}
    assert output[1] == {"type": "pong"}


# ---------------------------------------------------------------------------
# Shutdown
# ---------------------------------------------------------------------------


async def test_shutdown_stops_loop():
    loop = _make_mock_loop()
    channel = JsonChannel(loop, stream=False)
    output = await _feed_lines(channel, [
        json.dumps({"type": "shutdown"}),
        json.dumps({"type": "ping"}),  # should not be reached
    ])
    # Only ready — no pong because shutdown came first
    assert len(output) == 1
    assert output[0] == {"type": "ready"}


# ---------------------------------------------------------------------------
# Message handling
# ---------------------------------------------------------------------------


async def test_message_basic():
    """Basic message produces a response."""
    loop = _make_mock_loop("Hello back!")
    channel = JsonChannel(loop, stream=False)
    output = await _feed_lines(channel, [
        json.dumps({"type": "message", "content": "Hello"}),
        json.dumps({"type": "shutdown"}),
    ])
    # ready, response
    assert output[0] == {"type": "ready"}
    response = output[1]
    assert response["type"] == "response"
    assert response["content"] == "Hello back!"
    assert response["session"] is None

    # Verify process_direct was called correctly
    loop.process_direct.assert_awaited_once()
    call_args = loop.process_direct.call_args
    assert call_args.args[0] == "Hello"
    assert call_args.kwargs["session_key"] == "json:default"


async def test_message_with_session():
    """Session ID is passed through to the response."""
    loop = _make_mock_loop("response")
    channel = JsonChannel(loop, stream=False)
    output = await _feed_lines(channel, [
        json.dumps({"type": "message", "content": "Hi", "session": "sess-42"}),
        json.dumps({"type": "shutdown"}),
    ])
    response = output[1]
    assert response["type"] == "response"
    assert response["session"] == "sess-42"

    call_args = loop.process_direct.call_args
    assert call_args.kwargs["session_key"] == "json:sess-42"


async def test_message_with_attachments():
    """Text attachments are prepended to message content."""
    loop = _make_mock_loop("analyzed")
    channel = JsonChannel(loop, stream=False)
    msg = {
        "type": "message",
        "content": "Analyze this",
        "attachments": [
            {"type": "text", "name": "data.csv", "content": "a,b\n1,2"},
        ],
    }
    output = await _feed_lines(channel, [
        json.dumps(msg),
        json.dumps({"type": "shutdown"}),
    ])

    call_args = loop.process_direct.call_args
    sent_content = call_args.args[0]
    assert "[Attachment: data.csv]" in sent_content
    assert "a,b" in sent_content
    assert "Analyze this" in sent_content

    response = output[1]
    assert response["type"] == "response"
    assert response["content"] == "analyzed"


# ---------------------------------------------------------------------------
# Streaming / progress events
# ---------------------------------------------------------------------------


async def test_progress_events_when_streaming():
    """With stream=True, progress events are emitted during processing."""
    captured_on_event = None

    async def fake_process_direct(content, session_key=None, on_event=None):
        nonlocal captured_on_event
        captured_on_event = on_event
        # Simulate the loop emitting events
        if on_event:
            await on_event(TextDelta(text="Hello "))
            await on_event(TextDelta(text="world"))
            await on_event(ToolCallStart(id="c1", name="kb", arguments={"action": "search"}))
            await on_event(ToolCallDone(id="c1", name="kb", result="Found stuff"))
        return "Final answer"

    loop = MagicMock()
    loop.process_direct = AsyncMock(side_effect=fake_process_direct)
    channel = JsonChannel(loop, stream=True)

    output = await _feed_lines(channel, [
        json.dumps({"type": "message", "content": "test"}),
        json.dumps({"type": "shutdown"}),
    ])

    assert captured_on_event is not None

    # ready, 4x progress, response
    assert output[0] == {"type": "ready"}

    progress_events = [o for o in output if o["type"] == "progress"]
    assert len(progress_events) == 4

    assert progress_events[0]["event"] == "text_delta"
    assert progress_events[0]["text"] == "Hello "
    assert progress_events[1]["event"] == "text_delta"
    assert progress_events[1]["text"] == "world"
    assert progress_events[2]["event"] == "tool_call_start"
    assert progress_events[2]["tool"] == "kb"
    assert progress_events[3]["event"] == "tool_call_done"
    assert progress_events[3]["tool"] == "kb"

    response = output[-1]
    assert response["type"] == "response"
    assert response["content"] == "Final answer"


async def test_no_progress_events_when_not_streaming():
    """With stream=False, on_event is None — no progress events."""
    async def fake_process_direct(content, session_key=None, on_event=None):
        assert on_event is None
        return "Response"

    loop = MagicMock()
    loop.process_direct = AsyncMock(side_effect=fake_process_direct)
    channel = JsonChannel(loop, stream=False)

    output = await _feed_lines(channel, [
        json.dumps({"type": "message", "content": "test"}),
        json.dumps({"type": "shutdown"}),
    ])

    progress_events = [o for o in output if o["type"] == "progress"]
    assert len(progress_events) == 0


# ---------------------------------------------------------------------------
# Error handling
# ---------------------------------------------------------------------------


async def test_invalid_json():
    """Malformed JSON produces an error message, doesn't crash."""
    loop = _make_mock_loop()
    channel = JsonChannel(loop, stream=False)
    output = await _feed_lines(channel, [
        "not valid json {{{",
        json.dumps({"type": "shutdown"}),
    ])
    # ready, error
    assert output[0] == {"type": "ready"}
    assert output[1]["type"] == "error"
    assert output[1]["code"] == "parse_error"
    assert "Invalid JSON" in output[1]["message"]


async def test_unknown_message_type():
    """Unknown message type produces an error message."""
    loop = _make_mock_loop()
    channel = JsonChannel(loop, stream=False)
    output = await _feed_lines(channel, [
        json.dumps({"type": "foobar"}),
        json.dumps({"type": "shutdown"}),
    ])
    assert output[1]["type"] == "error"
    assert output[1]["code"] == "unknown_type"
    assert "foobar" in output[1]["message"]


async def test_agent_error():
    """Exception in process_direct produces an error message, doesn't crash."""
    loop = MagicMock()
    loop.process_direct = AsyncMock(side_effect=RuntimeError("LLM API timeout"))
    channel = JsonChannel(loop, stream=False)

    output = await _feed_lines(channel, [
        json.dumps({"type": "message", "content": "test"}),
        json.dumps({"type": "shutdown"}),
    ])

    # ready, error
    assert output[0] == {"type": "ready"}
    error = output[1]
    assert error["type"] == "error"
    assert error["code"] == "agent_error"
    assert "Internal error" in error["message"]


async def test_agent_error_does_not_stop_loop():
    """After an agent error, the channel continues processing further messages."""
    call_count = 0

    async def process_with_error(content, session_key=None, on_event=None):
        nonlocal call_count
        call_count += 1
        if call_count == 1:
            raise RuntimeError("Boom")
        return "Recovered"

    loop = MagicMock()
    loop.process_direct = AsyncMock(side_effect=process_with_error)
    channel = JsonChannel(loop, stream=False)

    output = await _feed_lines(channel, [
        json.dumps({"type": "message", "content": "will fail"}),
        json.dumps({"type": "message", "content": "will succeed"}),
        json.dumps({"type": "shutdown"}),
    ])

    # ready, error, response
    types = [o["type"] for o in output]
    assert types == ["ready", "error", "response"]
    assert output[2]["content"] == "Recovered"


# ---------------------------------------------------------------------------
# Empty lines are skipped
# ---------------------------------------------------------------------------


async def test_empty_lines_skipped():
    """Blank lines in stdin are silently skipped."""
    loop = _make_mock_loop()
    channel = JsonChannel(loop, stream=False)
    output = await _feed_lines(channel, [
        "",
        "   ",
        json.dumps({"type": "ping"}),
        "",
        json.dumps({"type": "shutdown"}),
    ])
    # ready, pong
    assert [o["type"] for o in output] == ["ready", "pong"]


# ---------------------------------------------------------------------------
# Multiple messages in sequence
# ---------------------------------------------------------------------------


async def test_multiple_messages():
    """Multiple messages are processed in sequence."""
    responses = iter(["First", "Second", "Third"])

    async def sequential_response(content, session_key=None, on_event=None):
        return next(responses)

    loop = MagicMock()
    loop.process_direct = AsyncMock(side_effect=sequential_response)
    channel = JsonChannel(loop, stream=False)

    output = await _feed_lines(channel, [
        json.dumps({"type": "message", "content": "one"}),
        json.dumps({"type": "message", "content": "two"}),
        json.dumps({"type": "message", "content": "three"}),
        json.dumps({"type": "shutdown"}),
    ])

    responses_out = [o for o in output if o["type"] == "response"]
    assert len(responses_out) == 3
    assert responses_out[0]["content"] == "First"
    assert responses_out[1]["content"] == "Second"
    assert responses_out[2]["content"] == "Third"


# ---------------------------------------------------------------------------
# Import smoke test
# ---------------------------------------------------------------------------


def test_import_channel():
    """JsonChannel is importable from the package."""
    from picobot.channels import JsonChannel as JsonChannelImport
    assert JsonChannelImport is JsonChannel


# ---------------------------------------------------------------------------
# _emit writes to stdout
# ---------------------------------------------------------------------------


def test_emit_writes_json_line(capsys):
    """_emit writes a JSON line to stdout and flushes."""
    loop = _make_mock_loop()
    channel = JsonChannel(loop, stream=False)
    channel._emit({"type": "pong"})
    captured = capsys.readouterr()
    assert captured.out == '{"type": "pong"}\n'
    parsed = json.loads(captured.out.strip())
    assert parsed == {"type": "pong"}


# ---------------------------------------------------------------------------
# Message with missing content field
# ---------------------------------------------------------------------------


async def test_message_missing_content():
    """A message with no content field uses empty string."""
    loop = _make_mock_loop("ok")
    channel = JsonChannel(loop, stream=False)
    output = await _feed_lines(channel, [
        json.dumps({"type": "message"}),
        json.dumps({"type": "shutdown"}),
    ])
    response = output[1]
    assert response["type"] == "response"

    call_args = loop.process_direct.call_args
    assert call_args.args[0] == ""
