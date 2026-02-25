"""Tests for AgentResult dataclass."""

from picobot.agent.result import AgentResult


def test_str_returns_response():
    assert str(AgentResult(response="hello")) == "hello"


def test_bool_truthy():
    assert bool(AgentResult(response="hello")) is True


def test_bool_falsy():
    assert bool(AgentResult(response="")) is False


def test_defaults_zero():
    r = AgentResult(response="x")
    assert r.prompt_tokens == 0
    assert r.completion_tokens == 0
    assert r.total_tokens == 0
    assert r.cost_usd == 0.0
    assert r.tool_calls == 0
    assert r.failed_tool_calls == 0
    assert r.iterations == 0
    assert r.elapsed_seconds == 0.0


def test_fstring_compat():
    assert f"{AgentResult(response='hi')}" == "hi"


def test_equality_with_metrics():
    a = AgentResult(response="x", prompt_tokens=10, total_tokens=20)
    b = AgentResult(response="x", prompt_tokens=10, total_tokens=20)
    assert a == b


def test_print_compat():
    r = AgentResult(response="hello")
    print(r)  # should not raise
