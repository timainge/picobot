"""Baseline tracking and comparison for eval results."""

import json
import logging
from pathlib import Path

from picobot.eval.schema import EvalSuiteResult

logger = logging.getLogger(__name__)


def save_baseline(suite_result: EvalSuiteResult, path: Path) -> None:
    """Save eval results as a baseline for future comparison."""
    baseline = {
        "run_id": suite_result.run_id,
        "timestamp": suite_result.timestamp,
        "model": suite_result.model,
        "tasks": {},
    }

    for result in suite_result.results:
        baseline["tasks"][result.task_id] = {
            "passed": result.passed,
            "score": result.score,
            "total_tokens": result.total_tokens,
            "cost_usd": result.cost_usd,
            "elapsed_seconds": result.elapsed_seconds,
        }

    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(baseline, indent=2))
    logger.info(f"Baseline saved to {path} ({len(baseline['tasks'])} tasks)")


def load_baseline(path: Path) -> dict:
    """Load a baseline from file."""
    return json.loads(path.read_text())


class ComparisonReport:
    """Comparison between current run and a baseline."""

    def __init__(self):
        self.regressions: list[dict] = []      # was pass, now fail
        self.improvements: list[dict] = []     # was fail, now pass
        self.unchanged: list[dict] = []        # same status
        self.new_tasks: list[str] = []         # not in baseline
        self.metric_changes: list[dict] = []   # significant metric changes

    @property
    def has_regressions(self) -> bool:
        return len(self.regressions) > 0

    def to_dict(self) -> dict:
        """Return machine-readable comparison summary."""
        if self.regressions and self.improvements:
            verdict = "mixed"
        elif self.regressions:
            verdict = "regressed"
        elif self.improvements:
            verdict = "improved"
        else:
            verdict = "unchanged"

        return {
            "verdict": verdict,
            "regressions": len(self.regressions),
            "improvements": len(self.improvements),
            "unchanged": len(self.unchanged),
            "new_tasks": len(self.new_tasks),
            "regression_ids": [r["task_id"] for r in self.regressions],
            "improvement_ids": [i["task_id"] for i in self.improvements],
        }

    def summary(self) -> str:
        lines = []
        if self.regressions:
            lines.append(f"REGRESSIONS ({len(self.regressions)}):")
            for r in self.regressions:
                lines.append(f"  - {r['task_id']}: was PASS, now FAIL")
        if self.improvements:
            lines.append(f"IMPROVEMENTS ({len(self.improvements)}):")
            for i in self.improvements:
                lines.append(f"  + {i['task_id']}: was FAIL, now PASS")
        if self.metric_changes:
            lines.append(f"METRIC CHANGES ({len(self.metric_changes)}):")
            for m in self.metric_changes:
                lines.append(f"  ~ {m['task_id']}: {m['metric']} {m['change']}")
        if self.new_tasks:
            lines.append(f"NEW TASKS ({len(self.new_tasks)}): {', '.join(self.new_tasks)}")
        if not lines:
            lines.append("No changes from baseline.")
        return "\n".join(lines)


def compare_baseline(
    current: EvalSuiteResult,
    baseline_path: Path,
    token_threshold: float = 0.2,
    cost_threshold: float = 0.2,
    time_threshold: float = 0.3,
) -> ComparisonReport:
    """Compare current results against a baseline.

    Args:
        current: Current eval suite results
        baseline_path: Path to baseline JSON
        token_threshold: Flag if tokens change by more than this fraction (default 20%)
        cost_threshold: Flag if cost changes by more than this fraction (default 20%)
        time_threshold: Flag if time changes by more than this fraction (default 30%)
    """
    baseline = load_baseline(baseline_path)
    baseline_tasks = baseline.get("tasks", {})
    report = ComparisonReport()

    for result in current.results:
        task_id = result.task_id
        if task_id not in baseline_tasks:
            report.new_tasks.append(task_id)
            continue

        prev = baseline_tasks[task_id]

        # Status comparison
        if prev["passed"] and not result.passed:
            report.regressions.append({"task_id": task_id, "prev": prev, "current": result})
        elif not prev["passed"] and result.passed:
            report.improvements.append({"task_id": task_id, "prev": prev, "current": result})
        else:
            report.unchanged.append({"task_id": task_id})

        # Metric comparison (only flag if baseline had non-zero values)
        if prev.get("total_tokens", 0) > 0:
            token_change = (result.total_tokens - prev["total_tokens"]) / prev["total_tokens"]
            if abs(token_change) > token_threshold:
                direction = "increased" if token_change > 0 else "decreased"
                report.metric_changes.append({
                    "task_id": task_id,
                    "metric": "tokens",
                    "change": f"{direction} {abs(token_change):.0%} ({prev['total_tokens']} -> {result.total_tokens})",
                })

        if prev.get("cost_usd", 0) > 0:
            cost_change = (result.cost_usd - prev["cost_usd"]) / prev["cost_usd"]
            if abs(cost_change) > cost_threshold:
                direction = "increased" if cost_change > 0 else "decreased"
                report.metric_changes.append({
                    "task_id": task_id,
                    "metric": "cost",
                    "change": f"{direction} {abs(cost_change):.0%}",
                })

        if prev.get("elapsed_seconds", 0) > 0:
            time_change = (result.elapsed_seconds - prev["elapsed_seconds"]) / prev["elapsed_seconds"]
            if abs(time_change) > time_threshold:
                direction = "increased" if time_change > 0 else "decreased"
                report.metric_changes.append({
                    "task_id": task_id,
                    "metric": "time",
                    "change": f"{direction} {abs(time_change):.0%}",
                })

    return report


def compare_results(
    baseline: EvalSuiteResult,
    candidate: EvalSuiteResult,
    token_threshold: float = 0.2,
    cost_threshold: float = 0.2,
    time_threshold: float = 0.3,
) -> ComparisonReport:
    """Compare two EvalSuiteResult objects directly.

    This avoids having to save/load baseline files when doing
    in-memory comparisons during the improve loop.

    Args:
        baseline: The baseline eval suite results
        candidate: The candidate eval suite results to compare
        token_threshold: Flag if tokens change by more than this fraction (default 20%)
        cost_threshold: Flag if cost changes by more than this fraction (default 20%)
        time_threshold: Flag if time changes by more than this fraction (default 30%)
    """
    # Build a temporary baseline dict from the baseline EvalSuiteResult
    baseline_tasks = {}
    for result in baseline.results:
        baseline_tasks[result.task_id] = {
            "passed": result.passed,
            "score": result.score,
            "total_tokens": result.total_tokens,
            "cost_usd": result.cost_usd,
            "elapsed_seconds": result.elapsed_seconds,
        }

    report = ComparisonReport()

    for result in candidate.results:
        task_id = result.task_id
        if task_id not in baseline_tasks:
            report.new_tasks.append(task_id)
            continue

        prev = baseline_tasks[task_id]

        # Status comparison
        if prev["passed"] and not result.passed:
            report.regressions.append({"task_id": task_id, "prev": prev, "current": result})
        elif not prev["passed"] and result.passed:
            report.improvements.append({"task_id": task_id, "prev": prev, "current": result})
        else:
            report.unchanged.append({"task_id": task_id})

        # Metric comparison (only flag if baseline had non-zero values)
        if prev.get("total_tokens", 0) > 0:
            token_change = (result.total_tokens - prev["total_tokens"]) / prev["total_tokens"]
            if abs(token_change) > token_threshold:
                direction = "increased" if token_change > 0 else "decreased"
                report.metric_changes.append({
                    "task_id": task_id,
                    "metric": "tokens",
                    "change": f"{direction} {abs(token_change):.0%} ({prev['total_tokens']} -> {result.total_tokens})",
                })

        if prev.get("cost_usd", 0) > 0:
            cost_change = (result.cost_usd - prev["cost_usd"]) / prev["cost_usd"]
            if abs(cost_change) > cost_threshold:
                direction = "increased" if cost_change > 0 else "decreased"
                report.metric_changes.append({
                    "task_id": task_id,
                    "metric": "cost",
                    "change": f"{direction} {abs(cost_change):.0%}",
                })

        if prev.get("elapsed_seconds", 0) > 0:
            time_change = (result.elapsed_seconds - prev["elapsed_seconds"]) / prev["elapsed_seconds"]
            if abs(time_change) > time_threshold:
                direction = "increased" if time_change > 0 else "decreased"
                report.metric_changes.append({
                    "task_id": task_id,
                    "metric": "time",
                    "change": f"{direction} {abs(time_change):.0%}",
                })

    return report
