"""Tests for LLM-as-judge grader."""
from __future__ import annotations

import json
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock

from picobot.agent.result import AgentResult
from picobot.eval.graders.llm_judge import JUDGE_SYSTEM_PROMPT, LLMJudgeGrader
from picobot.eval.schema import EvalTask, GraderConfig
from picobot.providers.base import LLMResponse


def _make_task(rubric="research_report.yaml"):
    return EvalTask(
        id="test-judge",
        level=4,
        title="Test judge task",
        instruction="Research Python and write a report",
        grader=GraderConfig(type="llm_judge", rubric=rubric),
    )


def _make_result(response="Python was created by Guido van Rossum in 1991."):
    return AgentResult(response=response)


def _mock_provider(verdict="pass", score=2, reasoning="Good output"):
    provider = AsyncMock()
    judge_response = json.dumps({
        "reasoning": reasoning,
        "verdict": verdict,
        "score": score,
    })
    provider.chat = AsyncMock(return_value=LLMResponse(content=judge_response))
    return provider


def test_judge_pass():
    provider = _mock_provider(verdict="pass", score=2)
    grader = LLMJudgeGrader(provider=provider)
    result = grader.grade(_make_task(), _make_result(), Path("/tmp"))
    assert result.passed
    assert result.score == 1.0  # 2/2
    assert "Good output" in result.detail


def test_judge_fail():
    provider = _mock_provider(verdict="fail", score=0, reasoning="Missing info")
    grader = LLMJudgeGrader(provider=provider)
    result = grader.grade(_make_task(), _make_result(), Path("/tmp"))
    assert not result.passed
    assert result.score == 0.0


def test_judge_partial_score():
    provider = _mock_provider(verdict="pass", score=1)
    grader = LLMJudgeGrader(provider=provider)
    result = grader.grade(_make_task(), _make_result(), Path("/tmp"))
    assert result.passed
    assert result.score == 0.5  # 1/2


def test_judge_no_provider():
    grader = LLMJudgeGrader(provider=None)
    result = grader.grade(_make_task(), _make_result(), Path("/tmp"))
    assert not result.passed
    assert "no provider" in result.detail.lower()


def test_judge_json_in_code_block():
    """Handle LLM response wrapped in markdown code block."""
    provider = AsyncMock()
    response_text = '```json\n{"reasoning": "ok", "verdict": "pass", "score": 2}\n```'
    provider.chat = AsyncMock(return_value=LLMResponse(content=response_text))
    grader = LLMJudgeGrader(provider=provider)
    result = grader.grade(_make_task(), _make_result(), Path("/tmp"))
    assert result.passed


def test_judge_api_error():
    """Handle provider raising exception."""
    provider = AsyncMock()
    provider.chat = AsyncMock(side_effect=RuntimeError("API timeout"))
    grader = LLMJudgeGrader(provider=provider)
    result = grader.grade(_make_task(), _make_result(), Path("/tmp"))
    assert not result.passed
    assert "Judge error" in result.detail


def test_rubric_loading():
    """Verify rubric loads from YAML file."""
    grader = LLMJudgeGrader()
    rubric_text = grader._load_rubric("research_report.yaml")
    assert "research_report" in rubric_text
    assert "completeness" in rubric_text


def test_rubric_inline():
    """Inline rubric text is returned as-is."""
    grader = LLMJudgeGrader()
    rubric_text = grader._load_rubric("Check if output is helpful")
    assert rubric_text == "Check if output is helpful"


def test_grader_dispatch_includes_llm_judge():
    """Verify llm_judge is registered in grader dispatch."""
    from picobot.eval.graders import get_grader
    grader = get_grader(GraderConfig(type="llm_judge", rubric="test"))
    assert isinstance(grader, LLMJudgeGrader)


def test_configure_llm_judge():
    """Verify configure_llm_judge sets provider."""
    from picobot.eval.graders import _llm_judge, configure_llm_judge
    mock_provider = MagicMock()
    configure_llm_judge(mock_provider, model="test/model")
    assert _llm_judge.provider is mock_provider
    assert _llm_judge._model == "test/model"


def test_judge_system_prompt_present():
    """Smoke test: JUDGE_SYSTEM_PROMPT is non-empty."""
    assert len(JUDGE_SYSTEM_PROMPT) > 100
