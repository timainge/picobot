"""Deterministic grader implementations for the picobot eval framework."""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

from picobot.agent.result import AgentResult
from picobot.eval.schema import EvalTask, GraderConfig


@dataclass
class GradeResult:
    passed: bool
    score: float
    detail: str


class Grader(Protocol):
    def grade(self, task: EvalTask, result: AgentResult, workspace: Path) -> GradeResult: ...


def _expected(task: EvalTask, grader: GraderConfig) -> str:
    """Resolve expected value from grader config or task fallback."""
    return grader.expected or task.expected or ""


class ExactMatchGrader:
    def grade(self, task: EvalTask, result: AgentResult, workspace: Path) -> GradeResult:
        expected = _expected(task, task.grader)
        actual = str(result).strip()
        grader = task.grader

        if grader.tolerance is not None:
            try:
                exp_f = float(expected)
                act_f = float(actual)
                passed = abs(exp_f - act_f) <= grader.tolerance
                detail = f"numeric {act_f} vs {exp_f} (tolerance {grader.tolerance}): {'pass' if passed else 'fail'}"
                return GradeResult(passed=passed, score=1.0 if passed else 0.0, detail=detail)
            except ValueError:
                pass  # fall through to string comparison

        passed = actual.lower() == expected.lower()
        detail = f"exact_match: {actual!r} vs {expected!r}: {'pass' if passed else 'fail'}"
        return GradeResult(passed=passed, score=1.0 if passed else 0.0, detail=detail)


class ContainsGrader:
    def grade(self, task: EvalTask, result: AgentResult, workspace: Path) -> GradeResult:
        expected = _expected(task, task.grader)
        actual = str(result)
        passed = expected.lower() in actual.lower()
        detail = f"contains: {expected!r} in response: {'pass' if passed else 'fail'}"
        return GradeResult(passed=passed, score=1.0 if passed else 0.0, detail=detail)


class FileExistsGrader:
    def grade(self, task: EvalTask, result: AgentResult, workspace: Path) -> GradeResult:
        grader = task.grader
        if not grader.path:
            return GradeResult(passed=False, score=0.0, detail="file_exists: no path configured")
        target = workspace / grader.path
        passed = target.exists()
        detail = f"file_exists: {grader.path}: {'pass' if passed else 'fail'}"
        return GradeResult(passed=passed, score=1.0 if passed else 0.0, detail=detail)


class FileContentGrader:
    def grade(self, task: EvalTask, result: AgentResult, workspace: Path) -> GradeResult:
        grader = task.grader
        if not grader.path:
            return GradeResult(passed=False, score=0.0, detail="file_content: no path configured")
        target = workspace / grader.path
        if not target.exists():
            return GradeResult(passed=False, score=0.0, detail=f"file_content: file not found: {grader.path}")

        content = target.read_text(encoding="utf-8")

        if grader.pattern:
            match = re.search(grader.pattern, content, re.DOTALL)
            passed = match is not None
            detail = f"file_content: pattern {grader.pattern!r} in {grader.path}: {'pass' if passed else 'fail'}"
            return GradeResult(passed=passed, score=1.0 if passed else 0.0, detail=detail)

        expected = _expected(task, grader)
        passed = expected in content
        detail = f"file_content: {expected!r} in {grader.path}: {'pass' if passed else 'fail'}"
        return GradeResult(passed=passed, score=1.0 if passed else 0.0, detail=detail)


class KBEntryExistsGrader:
    def grade(self, task: EvalTask, result: AgentResult, workspace: Path) -> GradeResult:
        from picobot.agent.knowledge import KnowledgeBase

        grader = task.grader
        query = grader.title or _expected(task, grader)
        if not query:
            return GradeResult(passed=False, score=0.0, detail="kb_entry_exists: no title or expected to search for")

        kb = KnowledgeBase(workspace=workspace)
        search_result = kb.search(query)

        if search_result == "No results found.":
            return GradeResult(passed=False, score=0.0, detail=f"kb_entry_exists: {query!r} not found in KB")

        # Check that results contain the expected title/topic/tags
        result_lower = search_result.lower()
        query_lower = query.lower()

        # Check title match
        if query_lower in result_lower:
            passed = True
        elif grader.tags:
            # Check if any expected tag appears in results
            passed = any(tag.lower() in result_lower for tag in grader.tags)
        else:
            passed = True  # found some results, consider it a pass

        detail = f"kb_entry_exists: {query!r}: {'pass' if passed else 'fail'}"
        return GradeResult(passed=passed, score=1.0 if passed else 0.0, detail=detail)


class CompositeGrader:
    def grade(self, task: EvalTask, result: AgentResult, workspace: Path) -> GradeResult:
        from picobot.eval.graders import get_grader

        grader = task.grader
        sub_configs = grader.graders
        mode = grader.mode

        if not sub_configs:
            return GradeResult(passed=True, score=1.0, detail="composite: no sub-graders")

        sub_results: list[GradeResult] = []
        for sub_config in sub_configs:
            # Build a synthetic task with the sub-grader config
            sub_task = task.model_copy(update={"grader": sub_config})
            sub_grader = get_grader(sub_config)
            sub_results.append(sub_grader.grade(sub_task, result, workspace))

        scores = [r.score for r in sub_results]
        details = [r.detail for r in sub_results]
        mean_score = sum(scores) / len(scores)

        if mode == "all":
            passed = all(r.passed for r in sub_results)
        else:  # "any"
            passed = any(r.passed for r in sub_results)

        detail = f"composite({mode}): " + " | ".join(details)
        return GradeResult(passed=passed, score=mean_score, detail=detail)
