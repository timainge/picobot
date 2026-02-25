"""Tests for deterministic graders."""

from __future__ import annotations

from unittest.mock import patch

import pytest

from picobot.agent.result import AgentResult
from picobot.eval.graders import (
    ContainsGrader,
    ExactMatchGrader,
    FileContentGrader,
    FileExistsGrader,
    KBEntryExistsGrader,
    get_grader,
)
from picobot.eval.schema import EvalTask, GraderConfig


def make_task(grader_type: str, **grader_kwargs) -> EvalTask:
    return EvalTask(
        id="t1",
        level=1,
        title="test",
        instruction="test",
        grader=GraderConfig(type=grader_type, **grader_kwargs),
    )


def make_result(response: str) -> AgentResult:
    return AgentResult(response=response)


# ---------------------------------------------------------------------------
# ExactMatchGrader
# ---------------------------------------------------------------------------


def test_exact_match_pass(tmp_path):
    task = make_task("exact_match", expected="1991")
    result = make_result("1991")
    gr = ExactMatchGrader().grade(task, result, tmp_path)
    assert gr.passed
    assert gr.score == 1.0


def test_exact_match_case_insensitive(tmp_path):
    task = make_task("exact_match", expected="hello")
    result = make_result("Hello")
    gr = ExactMatchGrader().grade(task, result, tmp_path)
    assert gr.passed
    assert gr.score == 1.0


def test_exact_match_whitespace(tmp_path):
    task = make_task("exact_match", expected="42")
    result = make_result("  42  ")
    gr = ExactMatchGrader().grade(task, result, tmp_path)
    assert gr.passed
    assert gr.score == 1.0


def test_exact_match_numeric_tolerance(tmp_path):
    task = make_task("exact_match", expected="3.14", tolerance=0.01)
    result = make_result("3.141")
    gr = ExactMatchGrader().grade(task, result, tmp_path)
    assert gr.passed
    assert gr.score == 1.0


def test_exact_match_numeric_tolerance_fail(tmp_path):
    task = make_task("exact_match", expected="3.14", tolerance=0.001)
    result = make_result("3.15")
    gr = ExactMatchGrader().grade(task, result, tmp_path)
    assert not gr.passed
    assert gr.score == 0.0


def test_exact_match_fail(tmp_path):
    task = make_task("exact_match", expected="1991")
    result = make_result("1992")
    gr = ExactMatchGrader().grade(task, result, tmp_path)
    assert not gr.passed
    assert gr.score == 0.0


# ---------------------------------------------------------------------------
# ContainsGrader
# ---------------------------------------------------------------------------


def test_contains_pass(tmp_path):
    task = make_task("contains", expected="Python")
    result = make_result("Python was released in 1991")
    gr = ContainsGrader().grade(task, result, tmp_path)
    assert gr.passed
    assert gr.score == 1.0


def test_contains_case_insensitive(tmp_path):
    task = make_task("contains", expected="python")
    result = make_result("Python was released in 1991")
    gr = ContainsGrader().grade(task, result, tmp_path)
    assert gr.passed


def test_contains_fail(tmp_path):
    task = make_task("contains", expected="Ruby")
    result = make_result("Python was released in 1991")
    gr = ContainsGrader().grade(task, result, tmp_path)
    assert not gr.passed
    assert gr.score == 0.0


# ---------------------------------------------------------------------------
# FileExistsGrader
# ---------------------------------------------------------------------------


def test_file_exists_pass(tmp_path):
    (tmp_path / "output.txt").write_text("hello")
    task = make_task("file_exists", path="output.txt")
    result = make_result("")
    gr = FileExistsGrader().grade(task, result, tmp_path)
    assert gr.passed
    assert gr.score == 1.0


def test_file_exists_fail(tmp_path):
    task = make_task("file_exists", path="missing.txt")
    result = make_result("")
    gr = FileExistsGrader().grade(task, result, tmp_path)
    assert not gr.passed
    assert gr.score == 0.0


def test_file_exists_no_path(tmp_path):
    task = make_task("file_exists")
    result = make_result("")
    gr = FileExistsGrader().grade(task, result, tmp_path)
    assert not gr.passed


# ---------------------------------------------------------------------------
# FileContentGrader
# ---------------------------------------------------------------------------


def test_file_content_exact(tmp_path):
    (tmp_path / "result.txt").write_text("The answer is 42")
    task = make_task("file_content", path="result.txt", expected="The answer is 42")
    result = make_result("")
    gr = FileContentGrader().grade(task, result, tmp_path)
    assert gr.passed
    assert gr.score == 1.0


def test_file_content_exact_fail(tmp_path):
    (tmp_path / "result.txt").write_text("The answer is 43")
    task = make_task("file_content", path="result.txt", expected="The answer is 42")
    result = make_result("")
    gr = FileContentGrader().grade(task, result, tmp_path)
    assert not gr.passed
    assert gr.score == 0.0


def test_file_content_regex(tmp_path):
    (tmp_path / "output.txt").write_text("Status: OK\nCode: 200")
    task = make_task("file_content", path="output.txt", pattern=r"Code:\s*\d+")
    result = make_result("")
    gr = FileContentGrader().grade(task, result, tmp_path)
    assert gr.passed
    assert gr.score == 1.0


def test_file_content_regex_fail(tmp_path):
    (tmp_path / "output.txt").write_text("Status: OK")
    task = make_task("file_content", path="output.txt", pattern=r"Code:\s*\d+")
    result = make_result("")
    gr = FileContentGrader().grade(task, result, tmp_path)
    assert not gr.passed
    assert gr.score == 0.0


def test_file_content_missing_file(tmp_path):
    task = make_task("file_content", path="nope.txt", expected="anything")
    result = make_result("")
    gr = FileContentGrader().grade(task, result, tmp_path)
    assert not gr.passed


# ---------------------------------------------------------------------------
# KBEntryExistsGrader
# ---------------------------------------------------------------------------


def test_kb_entry_exists_pass(tmp_path):
    task = make_task("kb_entry_exists", title="Python history")
    result = make_result("")
    with patch("picobot.agent.knowledge.KnowledgeBase.search") as mock_search:
        mock_search.return_value = "Found 1 result(s):\n\n- **Python history** (domains/python-history.md)"
        gr = KBEntryExistsGrader().grade(task, result, tmp_path)
    assert gr.passed
    assert gr.score == 1.0


def test_kb_entry_exists_fail(tmp_path):
    task = make_task("kb_entry_exists", title="Ruby history")
    result = make_result("")
    with patch("picobot.agent.knowledge.KnowledgeBase.search") as mock_search:
        mock_search.return_value = "No results found."
        gr = KBEntryExistsGrader().grade(task, result, tmp_path)
    assert not gr.passed
    assert gr.score == 0.0


def test_kb_entry_exists_returns_string(tmp_path):
    """KB search always returns a string — grader handles it without crashing."""
    task = make_task("kb_entry_exists", title="anything")
    result = make_result("")
    with patch("picobot.agent.knowledge.KnowledgeBase.search") as mock_search:
        mock_search.return_value = "No results found."
        gr = KBEntryExistsGrader().grade(task, result, tmp_path)
    assert isinstance(gr.detail, str)
    assert isinstance(gr.score, float)


# ---------------------------------------------------------------------------
# CompositeGrader
# ---------------------------------------------------------------------------


def test_composite_all_pass(tmp_path):
    task = EvalTask(
        id="t1",
        level=1,
        title="test",
        instruction="test",
        grader=GraderConfig(
            type="composite",
            mode="all",
            graders=[
                GraderConfig(type="exact_match", expected="hello"),
                GraderConfig(type="contains", expected="hello"),
            ],
        ),
    )
    result = make_result("hello")
    gr = get_grader(task.grader).grade(task, result, tmp_path)
    assert gr.passed
    assert gr.score == 1.0


def test_composite_all_fail(tmp_path):
    task = EvalTask(
        id="t1",
        level=1,
        title="test",
        instruction="test",
        grader=GraderConfig(
            type="composite",
            mode="all",
            graders=[
                GraderConfig(type="exact_match", expected="hello"),
                GraderConfig(type="exact_match", expected="world"),
            ],
        ),
    )
    result = make_result("hello")
    gr = get_grader(task.grader).grade(task, result, tmp_path)
    assert not gr.passed
    assert gr.score == 0.5  # one pass, one fail


def test_composite_any_pass(tmp_path):
    task = EvalTask(
        id="t1",
        level=1,
        title="test",
        instruction="test",
        grader=GraderConfig(
            type="composite",
            mode="any",
            graders=[
                GraderConfig(type="exact_match", expected="hello"),
                GraderConfig(type="exact_match", expected="world"),
            ],
        ),
    )
    result = make_result("hello")
    gr = get_grader(task.grader).grade(task, result, tmp_path)
    assert gr.passed
    assert gr.score == 0.5  # mean of [1.0, 0.0]


def test_composite_any_fail(tmp_path):
    task = EvalTask(
        id="t1",
        level=1,
        title="test",
        instruction="test",
        grader=GraderConfig(
            type="composite",
            mode="any",
            graders=[
                GraderConfig(type="exact_match", expected="hello"),
                GraderConfig(type="exact_match", expected="world"),
            ],
        ),
    )
    result = make_result("goodbye")
    gr = get_grader(task.grader).grade(task, result, tmp_path)
    assert not gr.passed
    assert gr.score == 0.0


# ---------------------------------------------------------------------------
# Dispatch
# ---------------------------------------------------------------------------


def test_get_grader_dispatch():
    assert isinstance(get_grader(GraderConfig(type="exact_match")), ExactMatchGrader)
    assert isinstance(get_grader(GraderConfig(type="contains")), ContainsGrader)
    assert isinstance(get_grader(GraderConfig(type="file_exists")), FileExistsGrader)
    assert isinstance(get_grader(GraderConfig(type="file_content")), FileContentGrader)
    assert isinstance(get_grader(GraderConfig(type="kb_entry_exists")), KBEntryExistsGrader)


def test_get_grader_unknown():
    # Use model_construct to bypass pydantic validation for a truly unknown type
    config = GraderConfig.model_construct(type="no_such_grader")
    with pytest.raises(ValueError, match="Unknown grader type"):
        get_grader(config)
