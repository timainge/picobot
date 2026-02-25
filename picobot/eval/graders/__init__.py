"""Grader registry and dispatch for the picobot eval framework."""

from __future__ import annotations

from picobot.eval.graders.deterministic import (
    CompositeGrader,
    ContainsGrader,
    ExactMatchGrader,
    FileContentGrader,
    FileExistsGrader,
    Grader,
    GradeResult,
    KBEntryExistsGrader,
)
from picobot.eval.graders.llm_judge import LLMJudgeGrader
from picobot.eval.schema import GraderConfig

__all__ = [
    "GradeResult",
    "Grader",
    "get_grader",
    "configure_llm_judge",
    "ExactMatchGrader",
    "ContainsGrader",
    "FileExistsGrader",
    "FileContentGrader",
    "KBEntryExistsGrader",
    "CompositeGrader",
    "LLMJudgeGrader",
]

_llm_judge = LLMJudgeGrader()

_GRADERS: dict[str, Grader] = {
    "exact_match": ExactMatchGrader(),
    "contains": ContainsGrader(),
    "file_exists": FileExistsGrader(),
    "file_content": FileContentGrader(),
    "kb_entry_exists": KBEntryExistsGrader(),
    "composite": CompositeGrader(),
    "llm_judge": _llm_judge,
}


def get_grader(config: GraderConfig) -> Grader:
    """Return the grader instance for the given config type."""
    grader = _GRADERS.get(config.type)
    if grader is None:
        raise ValueError(f"Unknown grader type: {config.type}")
    return grader


def configure_llm_judge(provider, model: str | None = None) -> None:
    """Configure the LLM judge grader with a provider."""
    _llm_judge.provider = provider
    if model:
        _llm_judge._model = model
