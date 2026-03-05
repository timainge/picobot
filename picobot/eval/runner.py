"""Eval task runner — loads tasks, executes agent, grades results."""

from __future__ import annotations

import asyncio
import logging
import os
import shutil
import subprocess
import tempfile
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import yaml

from picobot.agent.loop import AgentLoop
from picobot.eval.graders import get_grader
from picobot.eval.schema import (
    EvalResult,
    EvalSuiteResult,
    EvalTask,
    EvalTaskRunSet,
)

logger = logging.getLogger(__name__)

_GIT_ENV = {
    **os.environ,
    "GIT_AUTHOR_NAME": "eval",
    "GIT_AUTHOR_EMAIL": "eval@picobot",
    "GIT_COMMITTER_NAME": "eval",
    "GIT_COMMITTER_EMAIL": "eval@picobot",
}


class EvalRunner:
    # Bootstrap files to copy from workspace overlay into each task's temp workspace.
    # Matches ContextBuilder.BOOTSTRAP_FILES plus IDENTITY.md.
    _OVERLAY_FILES = ["IDENTITY.md", "AGENTS.md", "SOUL.md", "USER.md", "TOOLS.md"]

    def __init__(
        self,
        provider: Any,
        config: Any,
        tasks_dir: Path | None = None,
        output_path: Path | None = None,
        workspace_overlay: Path | None = None,
    ):
        self.provider = provider
        self.config = config
        self.tasks_dir = tasks_dir or Path(__file__).parent / "tasks"
        self.output_path = output_path
        self.workspace_overlay = workspace_overlay

    def load_tasks(self, level: int | None = None, task_id: str | None = None) -> list[EvalTask]:
        """Load task definitions from YAML files, with optional filtering."""
        tasks = []
        for yaml_file in sorted(self.tasks_dir.glob("*.yaml")):
            with open(yaml_file) as f:
                data = yaml.safe_load(f)
            for task_data in data.get("tasks", []):
                task = EvalTask.model_validate(task_data)
                tasks.append(task)

        if level is not None:
            tasks = [t for t in tasks if t.level == level]
        if task_id is not None:
            tasks = [t for t in tasks if t.id == task_id]

        tasks.sort(key=lambda t: t.level)
        return tasks

    def _setup_workspace(self, task: EvalTask) -> Path:
        """Create isolated temp workspace for a task."""
        workspace = Path(tempfile.mkdtemp(prefix=f"picobot-eval-{task.id}-"))

        # Create knowledge base structure
        kb_dir = workspace / "knowledge"
        for topic in ["self", "user", "projects", "domains", "journal"]:
            (kb_dir / topic).mkdir(parents=True, exist_ok=True)

        # Init git in workspace
        subprocess.run(["git", "init", str(workspace)], capture_output=True)
        subprocess.run(["git", "-C", str(workspace), "add", "."], capture_output=True)
        subprocess.run(
            ["git", "-C", str(workspace), "commit", "-m", "eval setup", "--allow-empty"],
            capture_output=True,
            env=_GIT_ENV,
        )

        # Execute setup steps
        for step in task.setup:
            if step.type == "write_file" and step.path and step.content is not None:
                file_path = workspace / step.path
                file_path.parent.mkdir(parents=True, exist_ok=True)
                file_path.write_text(step.content)
            elif step.type == "exec" and step.command:
                subprocess.run(
                    step.command,
                    shell=True,
                    cwd=str(workspace),
                    capture_output=True,
                    timeout=30,
                )

        # Commit setup files
        subprocess.run(["git", "-C", str(workspace), "add", "."], capture_output=True)
        subprocess.run(
            ["git", "-C", str(workspace), "commit", "-m", "eval setup files", "--allow-empty"],
            capture_output=True,
            env=_GIT_ENV,
        )

        # Apply workspace overlay (bootstrap files from e.g. a worktree)
        # after setup steps so overlay files take precedence
        self._apply_workspace_overlay(workspace)

        return workspace

    def _apply_workspace_overlay(self, workspace: Path) -> None:
        """Copy bootstrap files from the overlay directory into the workspace.

        When running evals on a worktree where workspace files (AGENTS.md,
        TOOLS.md, etc.) have been modified, this copies those modified files
        into the eval task's temp workspace so the agent sees the updated
        instructions.

        Only files that exist in the overlay directory are copied. Files are
        copied after setup steps so the overlay takes precedence over any
        setup-created bootstrap files.
        """
        if self.workspace_overlay is None:
            return

        overlay = Path(self.workspace_overlay)
        if not overlay.is_dir():
            logger.warning("Workspace overlay path does not exist: %s", overlay)
            return

        copied = []
        for filename in self._OVERLAY_FILES:
            src = overlay / filename
            if src.is_file():
                shutil.copy2(src, workspace / filename)
                copied.append(filename)

        if copied:
            logger.info("Applied workspace overlay: %s", ", ".join(copied))

    async def _run_single_task(self, task: EvalTask) -> EvalResult:
        """Run a single eval task and grade the result."""
        workspace = None
        try:
            workspace = self._setup_workspace(task)
            logger.info("Running task %s in %s", task.id, workspace)

            defaults = self.config.agents.defaults
            # Pass tool config so web_search, firecrawl etc. work in eval
            brave_key = self.config.tools.web.search.api_key or os.environ.get("BRAVE_API_KEY") or None
            firecrawl_key = self.config.tools.web.firecrawl.api_key or None
            agent_loop = AgentLoop(
                provider=self.provider,
                workspace=workspace,
                model=defaults.model,
                max_iterations=task.max_iterations,
                max_tokens=defaults.max_tokens,
                restrict_to_workspace=True,
                token_budget=defaults.token_budget,
                brave_api_key=brave_key,
                firecrawl_api_key=firecrawl_key,
                max_subagent_depth=1,
            )

            # Replace ~/workspace references with actual workspace path
            instruction = task.instruction.replace("~/workspace/", str(workspace) + "/")
            instruction = instruction.replace("~/workspace", str(workspace))

            start_time = time.monotonic()
            try:
                result = await asyncio.wait_for(
                    agent_loop.process_direct(instruction, session_key=f"eval:{task.id}"),
                    timeout=task.timeout_seconds,
                )
            except asyncio.TimeoutError:
                elapsed = round(time.monotonic() - start_time, 2)
                return EvalResult(
                    task_id=task.id,
                    passed=False,
                    score=0.0,
                    response="",
                    elapsed_seconds=elapsed,
                    error=f"Timeout after {task.timeout_seconds}s",
                    grader_output="TIMEOUT",
                )

            grader = get_grader(task.grader)
            grade = grader.grade(task, result, workspace)

            return EvalResult(
                task_id=task.id,
                passed=grade.passed,
                score=grade.score,
                response=str(result),
                prompt_tokens=result.prompt_tokens,
                completion_tokens=result.completion_tokens,
                total_tokens=result.total_tokens,
                cost_usd=result.cost_usd,
                tool_calls=result.tool_calls,
                elapsed_seconds=result.elapsed_seconds,
                grader_output=grade.detail,
            )

        except Exception as exc:
            logger.error("Task %s failed: %s", task.id, exc)
            return EvalResult(
                task_id=task.id,
                passed=False,
                score=0.0,
                error=str(exc),
                grader_output=f"ERROR: {exc}",
            )
        finally:
            if workspace and workspace.exists():
                shutil.rmtree(workspace, ignore_errors=True)

    async def run(
        self,
        level: int | None = None,
        task_id: str | None = None,
        runs: int = 1,
    ) -> EvalSuiteResult:
        """Run eval tasks and return aggregated results."""
        tasks = self.load_tasks(level=level, task_id=task_id)
        if not tasks:
            logger.warning("No tasks found matching criteria")
            return EvalSuiteResult()

        all_results = []
        run_sets = []

        for task in tasks:
            task_results = []
            for run_idx in range(runs):
                logger.info("Task %s run %d/%d", task.id, run_idx + 1, runs)
                result = await self._run_single_task(task)
                task_results.append(result)
                all_results.append(result)

            if runs > 1:
                run_set = EvalTaskRunSet(
                    task_id=task.id,
                    runs=task_results,
                    pass_at_k=any(r.passed for r in task_results),
                    pass_all_k=all(r.passed for r in task_results),
                    mean_tokens=sum(r.total_tokens for r in task_results) / len(task_results),
                    mean_cost=sum(r.cost_usd for r in task_results) / len(task_results),
                    mean_time=sum(r.elapsed_seconds for r in task_results) / len(task_results),
                )
                run_sets.append(run_set)

        run_id = str(uuid.uuid4())[:8]
        suite = EvalSuiteResult(
            results=all_results,
            run_sets=run_sets,
            run_id=run_id,
            timestamp=datetime.now(timezone.utc).isoformat(),
            model=self.config.agents.defaults.model,
            summary=self._aggregate(all_results, run_sets),
        )

        if self.output_path:
            self.output_path.parent.mkdir(parents=True, exist_ok=True)
            self.output_path.write_text(suite.model_dump_json(indent=2))

        return suite

    @staticmethod
    def _aggregate(results: list[EvalResult], run_sets: list[EvalTaskRunSet] | None = None) -> dict:
        """Compute summary stats from results."""
        if not results:
            return {}

        total = len(results)
        passed = sum(1 for r in results if r.passed)

        levels: dict[str, dict[str, int]] = {}
        for r in results:
            level_str = r.task_id.split("-")[0]  # "L1", "L2", etc.
            if level_str not in levels:
                levels[level_str] = {"total": 0, "passed": 0}
            levels[level_str]["total"] += 1
            if r.passed:
                levels[level_str]["passed"] += 1

        summary = {
            "total_tasks": total,
            "passed": passed,
            "failed": total - passed,
            "pass_rate": round(passed / total, 3) if total > 0 else 0.0,
            "total_tokens": sum(r.total_tokens for r in results),
            "total_cost_usd": round(sum(r.cost_usd for r in results), 4),
            "mean_elapsed_seconds": round(sum(r.elapsed_seconds for r in results) / total, 2) if total > 0 else 0.0,
            "per_level": {
                k: {**v, "pass_rate": round(v["passed"] / v["total"], 3)}
                for k, v in sorted(levels.items())
            },
        }

        if run_sets:
            summary["k_run_stats"] = {
                "total_tasks": len(run_sets),
                "pass_at_k": sum(1 for rs in run_sets if rs.pass_at_k),
                "pass_all_k": sum(1 for rs in run_sets if rs.pass_all_k),
                "pass_at_k_rate": round(sum(1 for rs in run_sets if rs.pass_at_k) / len(run_sets), 3),
            }

        return summary
