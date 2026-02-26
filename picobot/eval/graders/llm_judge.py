"""LLM-as-judge grader for open-ended eval tasks."""

from __future__ import annotations

import json
import logging
from pathlib import Path

import yaml

from picobot.agent.result import AgentResult
from picobot.eval.graders.deterministic import GradeResult
from picobot.eval.schema import EvalTask

logger = logging.getLogger(__name__)

JUDGE_SYSTEM_PROMPT = """You are an expert evaluator assessing an AI agent's output.

You will be given:
1. The task instruction the agent was given
2. The agent's output
3. A scoring rubric with criteria

Evaluate the agent's output against each criterion. Think step by step.

Respond with ONLY valid JSON in this exact format:
{
    "reasoning": "Your detailed reasoning about how well the agent performed",
    "verdict": "pass" or "fail",
    "score": <integer 0 to 2>
}

Score guide:
- 2 = Excellent: fully meets all criteria
- 1 = Acceptable: meets most criteria with minor issues
- 0 = Failing: does not meet key criteria"""

JUDGE_USER_TEMPLATE = """## Task Instruction
{instruction}

## Agent Output
{output}

## Scoring Rubric
{rubric_text}

Evaluate the agent's output against the rubric criteria. Return JSON only."""


class LLMJudgeGrader:
    """Grader that uses an LLM to judge open-ended task output."""

    def __init__(self, provider=None, model: str | None = None):
        self._provider = provider
        self._model = model  # resolved at grade time from provider if None

    @property
    def provider(self):
        return self._provider

    @provider.setter
    def provider(self, value):
        self._provider = value

    def _load_rubric(self, rubric_ref: str) -> str:
        """Load rubric text from YAML file path or return inline rubric."""
        rubric_path = Path(__file__).parent.parent / "rubrics" / rubric_ref
        if rubric_path.exists():
            with open(rubric_path) as f:
                rubric_data = yaml.safe_load(f)
            lines = [f"Family: {rubric_data.get('family', 'unknown')}"]
            lines.append(f"Scoring: {rubric_data.get('scoring', 'binary')}")
            for c in rubric_data.get("criteria", []):
                lines.append(f"\nCriterion: {c['name']} (weight: {c.get('weight', 1.0)})")
                lines.append(f"Description: {c['description']}")
                for level, desc in c.get("levels", {}).items():
                    lines.append(f"  {level}: {desc}")
            return "\n".join(lines)
        return rubric_ref

    @staticmethod
    def _parse_judge_json(content: str) -> dict:
        """Extract the judge's JSON verdict from LLM response.

        Handles code fences, extra text around JSON, and responses where the
        agent output itself contains JSON (which would confuse naive rfind).
        """
        # 1. Try code-fenced JSON blocks first
        if "```" in content:
            parts = content.split("```")
            for part in parts[1:]:
                cleaned = part.strip()
                if cleaned.startswith("json"):
                    cleaned = cleaned[4:]
                cleaned = cleaned.strip()
                if cleaned.startswith("{"):
                    try:
                        parsed = json.loads(cleaned)
                        if "verdict" in parsed:
                            return parsed
                    except json.JSONDecodeError:
                        continue

        # 2. Try the whole content as JSON
        stripped = content.strip()
        if stripped.startswith("{"):
            try:
                return json.loads(stripped)
            except json.JSONDecodeError:
                pass

        # 3. Find all { ... } candidates and pick the one with "verdict"
        # Walk through brace-balanced substrings
        for i, ch in enumerate(content):
            if ch != "{":
                continue
            depth = 0
            for j in range(i, len(content)):
                if content[j] == "{":
                    depth += 1
                elif content[j] == "}":
                    depth -= 1
                if depth == 0:
                    candidate = content[i:j + 1]
                    try:
                        parsed = json.loads(candidate)
                        if "verdict" in parsed:
                            return parsed
                    except json.JSONDecodeError:
                        break  # this opening brace didn't work, try next
                    break

        # 4. Last resort: original rfind approach
        start = content.find("{")
        end = content.rfind("}") + 1
        if start >= 0 and end > start:
            return json.loads(content[start:end])

        raise json.JSONDecodeError("No valid judge JSON found", content, 0)

    def grade(self, task: EvalTask, result: AgentResult, workspace: Path) -> GradeResult:
        """Grade using LLM judge. Runs synchronously via asyncio."""
        import asyncio

        if self._provider is None:
            return GradeResult(
                passed=False,
                score=0.0,
                detail="LLM judge grader has no provider configured",
            )

        rubric_text = self._load_rubric(task.grader.rubric or "No specific rubric provided.")

        user_msg = JUDGE_USER_TEMPLATE.format(
            instruction=task.instruction,
            output=str(result),
            rubric_text=rubric_text,
        )

        messages = [
            {"role": "system", "content": JUDGE_SYSTEM_PROMPT},
            {"role": "user", "content": user_msg},
        ]

        model = task.grader.judge_model or self._model or getattr(self._provider, "default_model", None) or getattr(self._provider, "get_default_model", lambda: None)()

        try:
            try:
                asyncio.get_running_loop()
                # We're inside a running event loop — run in a thread
                import concurrent.futures
                with concurrent.futures.ThreadPoolExecutor() as pool:
                    response = pool.submit(
                        asyncio.run,
                        self._provider.chat(messages=messages, model=model, temperature=0.0),
                    ).result(timeout=60)
            except RuntimeError:
                # No running loop — safe to call asyncio.run directly
                response = asyncio.run(
                    self._provider.chat(messages=messages, model=model, temperature=0.0),
                )

            content = response.content or ""
            parsed = self._parse_judge_json(content)
            verdict = parsed.get("verdict", "fail")
            score = parsed.get("score", 0)
            reasoning = parsed.get("reasoning", "No reasoning provided")

            max_score = 2
            normalized_score = score / max_score if max_score > 0 else 0.0

            return GradeResult(
                passed=verdict == "pass",
                score=normalized_score,
                detail=reasoning,
            )

        except Exception as exc:
            logger.error(f"LLM judge failed: {exc}")
            return GradeResult(
                passed=False,
                score=0.0,
                detail=f"Judge error: {exc}",
            )
