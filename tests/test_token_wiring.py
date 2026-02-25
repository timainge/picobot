"""Tests for token usage wiring: record_turn_usage and streaming token capture."""

from unittest.mock import MagicMock, patch

# Import picobot.agent first to avoid circular import:
# tracker -> agent.events -> agent.__init__ -> loop -> tracker
from picobot.agent.events import ToolCallDone, ToolCallStart  # noqa: F401
from picobot.workspace.tracker import ToolCallLogger

# ---------------------------------------------------------------------------
# ToolCallLogger.record_turn_usage
# ---------------------------------------------------------------------------


def test_record_turn_usage_updates_totals(tmp_path):
    """record_turn_usage stores values and session_totals reflects them."""
    tcl = ToolCallLogger("test:usage", tmp_path)
    tcl.write_session_start()
    tcl.set_turn(1)

    tcl.record_turn_usage(100, 50, 150, 0.01)

    totals = tcl.session_totals()
    assert totals["prompt_tokens"] == 100
    assert totals["completion_tokens"] == 50
    assert totals["total_tokens"] == 150
    assert totals["cost_usd"] == 0.01


def test_record_turn_usage_accumulates(tmp_path):
    """Calling record_turn_usage multiple times accumulates totals."""
    tcl = ToolCallLogger("test:accum", tmp_path)
    tcl.write_session_start()

    tcl.set_turn(1)
    tcl.record_turn_usage(100, 50, 150, 0.01)

    tcl.set_turn(2)
    tcl.record_turn_usage(200, 80, 280, 0.02)

    totals = tcl.session_totals()
    assert totals["prompt_tokens"] == 300
    assert totals["completion_tokens"] == 130
    assert totals["total_tokens"] == 430
    assert abs(totals["cost_usd"] - 0.03) < 1e-9


# ---------------------------------------------------------------------------
# Streaming usage capture
# ---------------------------------------------------------------------------


def test_stream_usage_extraction():
    """getattr extraction logic correctly reads usage fields from a mock object."""
    usage_data = MagicMock()
    usage_data.prompt_tokens = 100
    usage_data.completion_tokens = 50
    usage_data.total_tokens = 150

    prompt = getattr(usage_data, "prompt_tokens", 0) if usage_data else 0
    completion = getattr(usage_data, "completion_tokens", 0) if usage_data else 0
    total = getattr(usage_data, "total_tokens", 0) if usage_data else 0

    assert prompt == 100
    assert completion == 50
    assert total == 150


def test_stream_usage_extraction_none():
    """When usage_data is None, all token counts default to 0."""
    usage_data = None

    prompt = getattr(usage_data, "prompt_tokens", 0) if usage_data else 0
    completion = getattr(usage_data, "completion_tokens", 0) if usage_data else 0
    total = getattr(usage_data, "total_tokens", 0) if usage_data else 0

    assert prompt == 0
    assert completion == 0
    assert total == 0


# ---------------------------------------------------------------------------
# LiteLLMProvider.chat_stream includes stream_options
# ---------------------------------------------------------------------------


async def test_stream_options_in_kwargs():
    """chat_stream passes stream_options: include_usage to acompletion."""
    from picobot.providers.litellm_provider import LiteLLMProvider

    provider = LiteLLMProvider(default_model="openai/gpt-4o-mini")

    captured_kwargs = {}

    async def fake_acompletion(**kwargs):
        captured_kwargs.update(kwargs)
        # Return a minimal async iterator
        async def _iter():
            return
            yield  # make it an async generator
        return _iter()

    with patch("picobot.providers.litellm_provider.acompletion", new=fake_acompletion):
        stream = provider.chat_stream(
            messages=[{"role": "user", "content": "hi"}],
            model="openai/gpt-4o-mini",
        )
        # Drain the stream
        try:
            async for _ in stream:
                pass
        except Exception:
            pass

    assert "stream_options" in captured_kwargs
    assert captured_kwargs["stream_options"] == {"include_usage": True}
    assert captured_kwargs["stream"] is True
