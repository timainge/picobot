"""Integration tests for AgentResult return from process_direct()."""
from unittest.mock import AsyncMock

from picobot.agent.result import AgentResult


async def test_process_direct_returns_agent_result(tmp_path):
    """process_direct() returns AgentResult, not str."""
    from picobot.agent.loop import AgentLoop
    from picobot.providers.base import LLMResponse

    provider = AsyncMock()
    provider.chat = AsyncMock(return_value=LLMResponse(
        content="Hello world",
        prompt_tokens=100,
        completion_tokens=50,
        total_tokens=150,
        cost_usd=0.01,
    ))
    provider.chat_stream = AsyncMock(side_effect=NotImplementedError)
    provider.get_default_model = lambda: "mock/model"

    loop = AgentLoop(
        provider=provider,
        workspace=tmp_path,
        model="test-model",
        max_iterations=5,
    )

    result = await loop.process_direct("test message", session_key="test:result")

    # It's an AgentResult
    assert isinstance(result, AgentResult)
    # str() still works (backwards compat)
    assert str(result) == "Hello world"
    assert result.response == "Hello world"
    # Metrics populated
    assert result.prompt_tokens == 100
    assert result.completion_tokens == 50
    assert result.total_tokens == 150
    assert result.cost_usd == 0.01
    assert result.iterations == 1
    assert result.elapsed_seconds > 0


async def test_process_direct_result_in_fstring(tmp_path):
    """AgentResult works seamlessly in f-strings."""
    from picobot.agent.loop import AgentLoop
    from picobot.providers.base import LLMResponse

    provider = AsyncMock()
    provider.chat = AsyncMock(return_value=LLMResponse(content="Hi"))
    provider.chat_stream = AsyncMock(side_effect=NotImplementedError)
    provider.get_default_model = lambda: "mock/model"

    loop = AgentLoop(
        provider=provider,
        workspace=tmp_path,
        model="test-model",
    )

    result = await loop.process_direct("hello", session_key="test:fstring")
    assert f"Agent said: {result}" == "Agent said: Hi"
