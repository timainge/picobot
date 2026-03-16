"""Failure diagnosis for eval results — classifies failures using an LLM judge."""

from __future__ import annotations

import json
import logging
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

from picobot.eval.schema import (
    DiagnosisResult,
    EvalSuiteResult,
    EvalTask,
    FailureDiagnosis,
)

logger = logging.getLogger(__name__)

DIAGNOSIS_SYSTEM_PROMPT = """\
You are an expert diagnostician for an AI agent system called picobot.

You will receive details about a failed eval task: the instruction given to the agent, \
the expected outcome, the agent's actual response, the tool call trace, and the grader output.

Your job is to classify the failure into exactly one category and suggest a targeted fix.

Categories:
- PROMPT_GAP: The agent's instructions (system prompt, workspace docs) didn't guide it correctly.
- TOOL_MISUSE: The agent chose the wrong tool or used wrong parameters.
- TOOL_BUG: A tool returned incorrect or unexpected results.
- PLANNING_ERROR: The agent's multi-step plan was flawed (wrong order, missing steps).
- HALLUCINATION: The agent fabricated information instead of using tools.
- CONTEXT_MISSING: The agent lacked necessary context to complete the task.
- FORMAT_MISMATCH: The agent produced a correct answer but in the wrong format for the grader.
- TIMEOUT: The agent ran out of time or iterations.

Fix targets should be one of:
- "AGENTS.md" — workspace guidance (instructions, personality, user profile)
- "tool:{name}" — a specific tool implementation (e.g. "tool:filesystem")
- "context" — the system prompt assembly (picobot/agent/context.py)
- "eval_task:{id}" — the eval task definition itself (only for FORMAT_MISMATCH)
- "tool_schema:{name}" — a tool's JSON schema definition
- "config" — agent configuration (timeouts, iteration limits)

Respond with ONLY valid JSON in this exact format:
{
    "reasoning": "Step-by-step analysis of what went wrong and why",
    "category": "TOOL_MISUSE",
    "summary": "Agent wrote to /tmp instead of workspace directory",
    "fix_target": "AGENTS.md",
    "fix_suggestion": "Add rule: always use ~/workspace/ prefix for file paths"
}
"""

DIAGNOSIS_USER_TEMPLATE = """\
## Task ID
{task_id}

## Task Instruction
{instruction}

## Expected Outcome
{expected}

## Agent Response
{agent_response}

## Tool Call Trace
{tool_trace}

## Grader Output
{grader_output}

Classify this failure and suggest a fix. Return JSON only."""


def load_session_log(logs_dir: Path, task_id: str) -> str:
    """Load a session JSONL log and extract tool calls into a readable trace.

    Returns a formatted string like:
        turn 1: read_file(path="data/config.json") -> "{"name": "picobot"...}" (150ms)
        turn 1: write_file(path="/tmp/output.txt") -> "OK" (50ms)
    """
    # The ToolCallLogger uses session_key "eval:{task_id}" and sanitizes
    # colons to underscores for the filename.
    safe_name = f"eval_{task_id}".replace(":", "_").replace("/", "_")
    log_path = logs_dir / f"{safe_name}.jsonl"

    if not log_path.exists():
        # Also try with the colon-based name in case of older format
        alt_path = logs_dir / f"eval:{task_id}.jsonl"
        if alt_path.exists():
            log_path = alt_path
        else:
            return "(no session log found)"

    lines = []
    try:
        with open(log_path, encoding="utf-8") as f:
            for raw_line in f:
                raw_line = raw_line.strip()
                if not raw_line:
                    continue
                try:
                    entry = json.loads(raw_line)
                except json.JSONDecodeError:
                    continue

                if entry.get("type") != "tool_call":
                    continue

                turn = entry.get("turn", "?")
                tool_name = entry.get("tool_name", "unknown")
                args = entry.get("arguments", {})
                result = entry.get("result", "")
                duration_ms = entry.get("duration_ms", 0)

                # Format arguments compactly
                arg_parts = []
                for k, v in args.items():
                    v_str = str(v)
                    if len(v_str) > 80:
                        v_str = v_str[:77] + "..."
                    arg_parts.append(f'{k}="{v_str}"')
                args_str = ", ".join(arg_parts)

                # Truncate result for readability
                result_str = str(result)
                if len(result_str) > 100:
                    result_str = result_str[:97] + "..."

                lines.append(
                    f'turn {turn}: {tool_name}({args_str}) -> "{result_str}" ({duration_ms}ms)'
                )
    except Exception as exc:
        return f"(error reading session log: {exc})"

    if not lines:
        return "(no tool calls in session log)"

    return "\n".join(lines)


def _extract_json(content: str) -> dict:
    """Extract a JSON object from LLM response text.

    Handles responses wrapped in code fences or with extra text around them.
    Reuses the same extraction pattern as llm_judge.py.
    """
    json_str = content
    if "```" in content:
        parts = content.split("```")
        for part in parts[1:]:
            cleaned = part.strip()
            if cleaned.startswith("json"):
                cleaned = cleaned[4:]
            cleaned = cleaned.strip()
            if cleaned.startswith("{"):
                json_str = cleaned
                break
    elif not content.strip().startswith("{"):
        start = content.find("{")
        end = content.rfind("}") + 1
        if start >= 0 and end > start:
            json_str = content[start:end]

    return json.loads(json_str)


async def diagnose_failures(
    suite_result: EvalSuiteResult,
    tasks: list[EvalTask],
    provider,
    model: str | None = None,
    logs_dir: Path | None = None,
) -> DiagnosisResult:
    """Diagnose failures in an eval suite result using an LLM judge.

    Args:
        suite_result: The eval suite result containing pass/fail results.
        tasks: The full list of EvalTask definitions (used to look up instructions).
        provider: An LLM provider instance (must implement ``chat()``).
        model: Model to use for diagnosis. Defaults to the provider's default model.
        logs_dir: Directory containing session JSONL logs. If provided, tool call
            traces are loaded from ``{logs_dir}/eval_{task_id}.jsonl``.

    Returns:
        A DiagnosisResult with classified failures and category counts.
    """
    diag_model = model or getattr(provider, "default_model", None) or getattr(provider, "get_default_model", lambda: None)()

    # Build a task lookup by id
    task_map: dict[str, EvalTask] = {t.id: t for t in tasks}

    # Identify failed results
    failed_results = [r for r in suite_result.results if not r.passed]

    failures: list[FailureDiagnosis] = []

    for result in failed_results:
        task = task_map.get(result.task_id)
        if task is None:
            logger.warning("Task %s not found in task list, skipping diagnosis", result.task_id)
            continue

        # Load tool call trace if logs_dir is available
        tool_trace = "(no logs directory provided)"
        if logs_dir is not None:
            tool_trace = load_session_log(logs_dir, result.task_id)

        # Determine expected outcome from task/grader config
        expected = task.expected or ""
        if not expected and task.grader.expected:
            expected = task.grader.expected
        if not expected and task.grader.rubric:
            expected = f"Rubric: {task.grader.rubric}"
        if not expected:
            expected = "(no explicit expected output defined)"

        # Truncate agent response for the prompt
        agent_response = result.response
        if len(agent_response) > 2000:
            agent_response = agent_response[:2000] + "\n... (truncated)"

        # Handle timeout as a known category without LLM call
        if result.error and "timeout" in result.error.lower():
            failures.append(FailureDiagnosis(
                task_id=result.task_id,
                category="TIMEOUT",
                summary=result.error,
                fix_target="config",
                fix_suggestion=f"Increase timeout (currently {task.timeout_seconds}s) or max_iterations (currently {task.max_iterations})",
                tool_trace_summary=tool_trace,
                agent_response=agent_response[:500],
            ))
            continue

        # Build the diagnosis prompt
        user_msg = DIAGNOSIS_USER_TEMPLATE.format(
            task_id=result.task_id,
            instruction=task.instruction,
            expected=expected,
            agent_response=agent_response,
            tool_trace=tool_trace,
            grader_output=result.grader_output or "(no grader output)",
        )

        messages = [
            {"role": "system", "content": DIAGNOSIS_SYSTEM_PROMPT},
            {"role": "user", "content": user_msg},
        ]

        try:
            response = await provider.chat(
                messages=messages,
                model=diag_model,
                temperature=0.0,
            )

            content = response.content or ""
            logger.debug("Diagnosis LLM response for %s: %s", result.task_id, content[:500])

            parsed = _extract_json(content)
            logger.debug("Parsed diagnosis JSON for %s: %s", result.task_id, parsed)

            if not parsed:
                logger.warning("Empty diagnosis JSON for %s — LLM returned: %s", result.task_id, content[:200])

            category = parsed.get("category", "PROMPT_GAP")
            # Validate category
            valid_categories = {
                "PROMPT_GAP", "TOOL_MISUSE", "TOOL_BUG", "PLANNING_ERROR",
                "HALLUCINATION", "CONTEXT_MISSING", "FORMAT_MISMATCH", "TIMEOUT",
            }
            if category not in valid_categories:
                category = "PROMPT_GAP"

            failures.append(FailureDiagnosis(
                task_id=result.task_id,
                category=category,
                summary=parsed.get("summary", "No summary provided"),
                fix_target=parsed.get("fix_target", "AGENTS.md"),
                fix_suggestion=parsed.get("fix_suggestion", "No suggestion provided"),
                reasoning=parsed.get("reasoning", ""),
                tool_trace_summary=tool_trace,
                agent_response=agent_response[:500],
            ))

        except Exception as exc:
            logger.error("Diagnosis failed for task %s: %s", result.task_id, exc)
            failures.append(FailureDiagnosis(
                task_id=result.task_id,
                category="PROMPT_GAP",
                summary=f"Diagnosis LLM call failed: {exc}",
                fix_target="AGENTS.md",
                fix_suggestion="Manual review needed — LLM diagnosis was unavailable",
                tool_trace_summary=tool_trace,
                agent_response=agent_response[:500],
            ))

    # Tally category counts
    category_counts = dict(Counter(f.category for f in failures))

    total_tasks = len(suite_result.results)
    passed = sum(1 for r in suite_result.results if r.passed)
    pass_rate = round(passed / total_tasks, 3) if total_tasks > 0 else 0.0

    return DiagnosisResult(
        run_id=suite_result.run_id,
        timestamp=datetime.now(timezone.utc).isoformat(),
        pass_rate=pass_rate,
        total_tasks=total_tasks,
        failures=failures,
        category_counts=category_counts,
    )
