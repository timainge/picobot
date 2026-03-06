"""Tests for streaming events and tool use display."""

from types import SimpleNamespace
from typing import Any

import pytest

from picobot.agent.events import (
    ReasoningDelta,
    TextDelta,
    ToolCallDone,
    ToolCallStart,
)
from picobot.providers.base import LLMProvider, LLMResponse, ToolCallRequest

# ---------------------------------------------------------------------------
# Event dataclass tests
# ---------------------------------------------------------------------------


def test_text_delta_frozen():
    td = TextDelta(text="hello")
    assert td.text == "hello"
    with pytest.raises(AttributeError):
        td.text = "world"


def test_reasoning_delta_frozen():
    rd = ReasoningDelta(text="thinking...")
    assert rd.text == "thinking..."
    with pytest.raises(AttributeError):
        rd.text = "nope"


def test_tool_call_start_frozen():
    tc = ToolCallStart(id="1", name="kb", arguments={"action": "search"})
    assert tc.name == "kb"
    assert tc.arguments == {"action": "search"}
    with pytest.raises(AttributeError):
        tc.name = "other"


def test_tool_call_done_frozen():
    td = ToolCallDone(id="1", name="kb", result="Found 3 results")
    assert td.result == "Found 3 results"


# ---------------------------------------------------------------------------
# Mock provider helpers
# ---------------------------------------------------------------------------


def _make_chunk(
    content: str | None = None,
    reasoning: str | None = None,
    tool_calls: list | None = None,
    finish_reason: str | None = None,
):
    """Build a mock streaming chunk matching OpenAI format."""
    delta = SimpleNamespace(
        content=content,
        reasoning_content=reasoning,
        tool_calls=tool_calls,
    )
    choice = SimpleNamespace(delta=delta, finish_reason=finish_reason)
    return SimpleNamespace(choices=[choice])


def _make_tool_call_delta(index: int, id: str | None = None, name: str | None = None, arguments: str | None = None):
    """Build a mock tool call delta."""
    fn = SimpleNamespace(name=name, arguments=arguments)
    return SimpleNamespace(index=index, id=id, function=fn)


class MockStreamProvider(LLMProvider):
    """Provider that yields pre-configured chunks for streaming tests."""

    def __init__(self, chunks: list, chat_response: LLMResponse | None = None):
        super().__init__()
        self._chunks = chunks
        self._chat_response = chat_response or LLMResponse(content="fallback", finish_reason="stop")

    async def chat(self, messages: list[dict[str, Any]], **kwargs) -> LLMResponse:
        return self._chat_response

    async def chat_stream(self, messages: list[dict[str, Any]], **kwargs):
        for chunk in self._chunks:
            yield chunk

    def get_default_model(self) -> str:
        return "mock/model"


class NonStreamProvider(LLMProvider):
    """Provider that does NOT support streaming (default base behavior)."""

    def __init__(self, response: LLMResponse):
        super().__init__()
        self._response = response

    async def chat(self, messages: list[dict[str, Any]], **kwargs) -> LLMResponse:
        return self._response

    def get_default_model(self) -> str:
        return "mock/model"


# ---------------------------------------------------------------------------
# _stream_turn tests
# ---------------------------------------------------------------------------


async def test_stream_turn_text_only(tmp_path):
    """Streaming text-only response assembles into LLMResponse."""
    from picobot.agent.loop import AgentLoop

    chunks = [
        _make_chunk(content="Hello "),
        _make_chunk(content="world!"),
        _make_chunk(finish_reason="stop"),
    ]
    provider = MockStreamProvider(chunks)
    loop = AgentLoop(provider=provider, workspace=tmp_path)

    events = []

    async def on_event(e):
        events.append(e)

    response = await loop._stream_turn([], on_event)

    assert response.content == "Hello world!"
    assert not response.has_tool_calls
    assert response.finish_reason == "stop"
    assert len([e for e in events if isinstance(e, TextDelta)]) == 2
    assert events[0] == TextDelta(text="Hello ")
    assert events[1] == TextDelta(text="world!")


async def test_stream_turn_reasoning(tmp_path):
    """Reasoning content is accumulated and emitted."""
    from picobot.agent.loop import AgentLoop

    chunks = [
        _make_chunk(reasoning="Let me think"),
        _make_chunk(reasoning="...about this"),
        _make_chunk(content="Here's my answer"),
        _make_chunk(finish_reason="stop"),
    ]
    provider = MockStreamProvider(chunks)
    loop = AgentLoop(provider=provider, workspace=tmp_path)

    events = []

    async def on_event(e):
        events.append(e)

    response = await loop._stream_turn([], on_event)

    assert response.content == "Here's my answer"
    assert response.reasoning_content == "Let me think...about this"
    reasoning_events = [e for e in events if isinstance(e, ReasoningDelta)]
    assert len(reasoning_events) == 2


async def test_stream_turn_tool_calls(tmp_path):
    """Tool call deltas are accumulated into ToolCallRequest objects."""
    from picobot.agent.loop import AgentLoop

    chunks = [
        _make_chunk(content="Let me search"),
        _make_chunk(tool_calls=[
            _make_tool_call_delta(0, id="call_abc", name="kb", arguments='{"act'),
        ]),
        _make_chunk(tool_calls=[
            _make_tool_call_delta(0, arguments='ion": "search", "query": "test"}'),
        ]),
        _make_chunk(finish_reason="stop"),
    ]
    provider = MockStreamProvider(chunks)
    loop = AgentLoop(provider=provider, workspace=tmp_path)

    events = []

    async def on_event(e):
        events.append(e)

    response = await loop._stream_turn([], on_event)

    assert response.content == "Let me search"
    assert response.has_tool_calls
    assert len(response.tool_calls) == 1
    tc = response.tool_calls[0]
    assert tc.id == "call_abc"
    assert tc.name == "kb"
    assert tc.arguments == {"action": "search", "query": "test"}


async def test_stream_turn_multiple_tool_calls(tmp_path):
    """Multiple tool calls interleaved by index are accumulated correctly."""
    from picobot.agent.loop import AgentLoop

    chunks = [
        _make_chunk(tool_calls=[
            _make_tool_call_delta(0, id="call_1", name="kb", arguments='{"action": "search"}'),
        ]),
        _make_chunk(tool_calls=[
            _make_tool_call_delta(1, id="call_2", name="read_file", arguments='{"path": "test.md"}'),
        ]),
        _make_chunk(finish_reason="stop"),
    ]
    provider = MockStreamProvider(chunks)
    loop = AgentLoop(provider=provider, workspace=tmp_path)

    events = []

    async def on_event(e):
        events.append(e)

    response = await loop._stream_turn([], on_event)

    assert len(response.tool_calls) == 2
    assert response.tool_calls[0].name == "kb"
    assert response.tool_calls[1].name == "read_file"


async def test_stream_turn_fallback(tmp_path):
    """Falls back to non-streaming chat() when provider doesn't support streaming."""
    from picobot.agent.loop import AgentLoop

    response = LLMResponse(
        content="I'm not streaming",
        reasoning_content="But I thought about it",
        finish_reason="stop",
    )
    provider = NonStreamProvider(response)
    loop = AgentLoop(provider=provider, workspace=tmp_path)

    events = []

    async def on_event(e):
        events.append(e)

    result = await loop._stream_turn([], on_event)

    assert result.content == "I'm not streaming"
    assert result.reasoning_content == "But I thought about it"
    assert len(events) == 2
    assert isinstance(events[0], ReasoningDelta)
    assert isinstance(events[1], TextDelta)


# ---------------------------------------------------------------------------
# process_direct with on_event
# ---------------------------------------------------------------------------


async def test_process_direct_tool_events(tmp_path):
    """on_event receives ToolCallStart/ToolCallDone around tool execution."""
    from picobot.agent.loop import AgentLoop

    # First call: LLM wants to call a tool, second call: LLM returns text
    call_count = 0

    class TwoTurnProvider(LLMProvider):
        async def chat(self, messages, **kwargs):
            nonlocal call_count
            call_count += 1
            if call_count == 1:
                return LLMResponse(
                    content=None,
                    tool_calls=[ToolCallRequest(id="call_1", name="kb", arguments={"action": "topics"})],
                )
            return LLMResponse(content="Here are the topics.", finish_reason="stop")

        def get_default_model(self):
            return "mock/model"

    provider = TwoTurnProvider()
    loop = AgentLoop(provider=provider, workspace=tmp_path)

    events = []

    async def on_event(e):
        events.append(e)

    response = await loop.process_direct("list topics", "test", on_event=on_event)

    assert str(response) == "Here are the topics."
    tool_starts = [e for e in events if isinstance(e, ToolCallStart)]
    tool_dones = [e for e in events if isinstance(e, ToolCallDone)]
    assert len(tool_starts) == 1
    assert tool_starts[0].name == "kb"
    assert len(tool_dones) == 1
    assert tool_dones[0].name == "kb"


async def test_process_direct_no_event_unchanged(tmp_path):
    """Without on_event, process_direct behaves as before."""
    from picobot.agent.loop import AgentLoop

    class SimpleProvider(LLMProvider):
        async def chat(self, messages, **kwargs):
            return LLMResponse(content="Simple response.", finish_reason="stop")

        def get_default_model(self):
            return "mock/model"

    provider = SimpleProvider()
    loop = AgentLoop(provider=provider, workspace=tmp_path)

    response = await loop.process_direct("hello", "test")
    assert str(response) == "Simple response."


# ---------------------------------------------------------------------------
# Event handler factory tests
# ---------------------------------------------------------------------------


def test_make_event_handler_none_when_both_off():
    """Handler always returned now (reads DisplayMode live); verify it's callable."""
    from picobot.cli.commands import _make_event_handler
    from picobot.cli.repl_commands import DisplayMode
    handler = _make_event_handler(DisplayMode(show_tools=False, stream=False))
    assert handler is not None
    assert callable(handler)


def test_make_event_handler_returns_callable():
    """Returns an async callable when either flag is on."""
    from picobot.cli.commands import _make_event_handler
    from picobot.cli.repl_commands import DisplayMode
    handler = _make_event_handler(DisplayMode(show_tools=True, stream=False))
    assert handler is not None
    assert callable(handler)


async def test_event_handler_show_tools_only():
    """show_tools handler processes ToolCallStart/Done, ignores TextDelta."""
    from picobot.cli.commands import _make_event_handler
    from picobot.cli.repl_commands import DisplayMode
    handler = _make_event_handler(DisplayMode(show_tools=True, stream=False))

    # Should not raise for text (just ignores it)
    await handler(TextDelta(text="hello"))

    # Should not raise for tool events
    await handler(ToolCallStart(id="1", name="kb", arguments={"action": "search"}))
    await handler(ToolCallDone(id="1", name="kb", result="Found 3 results"))


async def test_event_handler_stream_only():
    """stream handler processes TextDelta/ReasoningDelta, ignores tool events."""
    from picobot.cli.commands import _make_event_handler
    from picobot.cli.repl_commands import DisplayMode
    handler = _make_event_handler(DisplayMode(show_tools=False, stream=True))

    await handler(TextDelta(text="streaming..."))
    await handler(ReasoningDelta(text="thinking..."))
    # Tool events should not raise
    await handler(ToolCallStart(id="1", name="kb", arguments={}))
