"""Eval-and-improve orchestration loop.

Runs eval → diagnoses failures → invokes Claude Code to make fixes on a
git worktree → re-evals → compares → proposes improvements if better.
"""

from __future__ import annotations

import json
import logging
import os
import shutil
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from picobot.eval.baseline import compare_results
from picobot.eval.diagnose import diagnose_failures
from picobot.eval.runner import EvalRunner
from picobot.eval.schema import DiagnosisResult, EvalSuiteResult, IterationRecord

logger = logging.getLogger(__name__)

# Fixed directory name inside worktrees for workspace bootstrap files.
# Claude Code edits files here; eval runner reads them as overlay.
_WORKSPACE_DIR = ".eval-workspace"


class EvalImproveLoop:
    """Orchestrates the eval-diagnose-improve-reeval loop."""

    _WORKSPACE_FILES = ["IDENTITY.md", "AGENTS.md", "SOUL.md", "USER.md", "TOOLS.md"]

    def __init__(
        self,
        provider: Any,
        config: Any,
        level: int | None = None,
        task_id: str | None = None,
        runs: int = 1,
        max_tries: int = 5,
        output_dir: Path | None = None,
        workspace: Path | None = None,
        auto_accept: bool = False,
        model: str = "sonnet",
    ):
        self.provider = provider
        self.config = config
        self.level = level
        self.task_id = task_id
        self.runs = runs
        self.max_tries = max_tries
        self.output_dir = output_dir or Path(f"results/eval-improve-{datetime.now().strftime('%Y%m%d-%H%M%S')}")
        self.workspace = workspace or Path("~/.picobot/workspace").expanduser()
        self.repo_root = Path(__file__).parent.parent.parent.resolve()
        self.auto_accept = auto_accept
        self.model = model

        self.output_dir.mkdir(parents=True, exist_ok=True)

    async def run(self, on_status=None, on_accept=None) -> list[IterationRecord]:
        """Execute the full improve loop.

        Args:
            on_status: Optional callback ``(str) -> None`` for status messages.
            on_accept: Optional callback ``(IterationRecord) -> bool`` that decides
                whether to accept an improvement. Called when verdict is "improved".
                Return True to accept, False to reject. If None, uses auto_accept flag.

        Returns:
            List of IterationRecord for each iteration attempted.
        """
        def status(msg: str) -> None:
            if on_status:
                on_status(msg)
            logger.info(msg)

        iterations: list[IterationRecord] = []
        no_improvement_streak = 0

        # 1. Run baseline eval
        status("[baseline] Running eval...")
        baseline_suite = await self._run_eval()
        baseline_rate = baseline_suite.summary.get("pass_rate", 0.0)
        status(f"[baseline] Pass rate: {baseline_rate:.1%}")

        self._save_result(baseline_suite, "baseline.json")

        if baseline_rate >= 1.0:
            status("[baseline] Already at 100% — nothing to improve.")
            return iterations

        # Load tasks for diagnosis
        runner = EvalRunner(provider=self.provider, config=self.config)
        all_tasks = runner.load_tasks(level=self.level, task_id=self.task_id)

        # 2. Iterate
        current_baseline = baseline_suite
        for try_num in range(1, self.max_tries + 1):
            status(f"\n[iter {try_num}] Diagnosing failures...")

            # 2a. Diagnose
            logs_dir = Path("~/.picobot/data/logs").expanduser()
            diagnosis = await diagnose_failures(
                suite_result=current_baseline,
                tasks=all_tasks,
                provider=self.provider,
                logs_dir=logs_dir if logs_dir.is_dir() else None,
            )

            if not diagnosis.failures:
                status(f"[iter {try_num}] No failures to diagnose — 100% pass rate.")
                break

            self._save_diagnosis(diagnosis, f"diag-{try_num}.json")
            categories = ", ".join(f"{k}:{v}" for k, v in diagnosis.category_counts.items())
            status(f"[iter {try_num}] {len(diagnosis.failures)} failure(s): {categories}")

            # 2b. Create worktree
            worktree_path, branch_name = self._create_worktree(try_num)
            if worktree_path is None:
                status(f"[iter {try_num}] Failed to create worktree, skipping.")
                no_improvement_streak += 1
                continue

            try:
                # 2c. Copy workspace files into worktree's .eval-workspace/
                ws_dir = self._setup_worktree_workspace(worktree_path)

                # 2d. Invoke Claude Code with eval-improve skill
                status(f"[iter {try_num}] Claude Code improving...")
                cc_success = self._invoke_claude_code(
                    diagnosis, worktree_path, ws_dir,
                    try_num=try_num, tasks=all_tasks, baseline=current_baseline,
                )

                if not cc_success:
                    status(f"[iter {try_num}] Claude Code invocation failed, discarding.")
                    no_improvement_streak += 1
                    continue

                # 2e. Re-eval with worktree overlay + source code
                status(f"[iter {try_num}] Re-evaluating with changes (subprocess)...")
                candidate_suite = await self._run_eval(
                    workspace_overlay=ws_dir,
                    worktree_path=worktree_path,
                )
                candidate_rate = candidate_suite.summary.get("pass_rate", 0.0)

                self._save_result(candidate_suite, f"candidate-{try_num}.json")

                # 2f. Compare
                comparison = compare_results(current_baseline, candidate_suite)
                comp_dict = comparison.to_dict()
                verdict = comp_dict["verdict"]

                status(f"[iter {try_num}] Pass rate: {candidate_rate:.1%} (was {baseline_rate:.1%}) — {verdict.upper()}")

                # 2g. Build iteration record
                changes = self._get_worktree_changes(worktree_path)
                record = IterationRecord(
                    iter=try_num,
                    timestamp=datetime.now(timezone.utc).isoformat(),
                    baseline_pass_rate=current_baseline.summary.get("pass_rate", 0.0),
                    candidate_pass_rate=candidate_rate,
                    verdict=verdict,
                    changes=changes,
                    failures_diagnosed=len(diagnosis.failures),
                    categories=diagnosis.category_counts,
                )

                if verdict == "improved":
                    # Determine acceptance
                    if on_accept:
                        accepted = on_accept(record)
                    else:
                        accepted = self.auto_accept

                    record.accepted = accepted
                    iterations.append(record)

                    if accepted:
                        self._apply_worktree_changes(worktree_path, ws_dir)
                        current_baseline = candidate_suite
                        baseline_rate = candidate_rate
                        no_improvement_streak = 0

                        status(f"[iter {try_num}] Changes accepted.")
                        if candidate_rate >= 1.0:
                            status(f"[iter {try_num}] Reached 100% — stopping.")
                            break
                    else:
                        no_improvement_streak += 1
                        status(f"[iter {try_num}] Changes rejected by user.")
                else:
                    record.accepted = False
                    iterations.append(record)
                    no_improvement_streak += 1

                    if verdict == "regressed":
                        status(f"[iter {try_num}] Regression detected — discarding changes.")
                    else:
                        status(f"[iter {try_num}] No improvement — discarding changes.")

                # Early stop on diminishing returns
                if no_improvement_streak >= 3:
                    status(f"[iter {try_num}] 3 consecutive non-improvements — stopping early.")
                    break

            finally:
                self._cleanup_worktree(worktree_path, branch_name)

        # Save iteration log
        self._save_iterations(iterations)
        return iterations

    async def _run_eval(self, workspace_overlay: Path | None = None, worktree_path: Path | None = None) -> EvalSuiteResult:
        """Run the eval suite.

        Args:
            workspace_overlay: Path to workspace bootstrap file overlay.
            worktree_path: If set, run eval as a subprocess with this path
                prepended to PYTHONPATH so modified source code takes effect.
        """
        if worktree_path is not None:
            return self._run_eval_subprocess(workspace_overlay, worktree_path)

        runner = EvalRunner(
            provider=self.provider,
            config=self.config,
            workspace_overlay=workspace_overlay,
        )
        return await runner.run(level=self.level, task_id=self.task_id, runs=self.runs)

    def _run_eval_subprocess(self, workspace_overlay: Path | None, worktree_path: Path) -> EvalSuiteResult:
        """Run eval as a subprocess so worktree source code modifications take effect.

        The subprocess gets PYTHONPATH prepended with the worktree path, so
        ``import picobot`` resolves to the worktree's modified code rather
        than the installed editable package.
        """
        output_file = self.output_dir / f"_subprocess_result_{int(time.time())}.json"

        cmd = [
            sys.executable, "-m", "picobot.eval._subprocess_eval",
            "--output", str(output_file),
        ]
        if self.level is not None:
            cmd.extend(["--level", str(self.level)])
        if self.task_id is not None:
            cmd.extend(["--task", self.task_id])
        if self.runs != 1:
            cmd.extend(["--runs", str(self.runs)])
        if workspace_overlay is not None:
            cmd.extend(["--workspace-overlay", str(workspace_overlay)])

        env = os.environ.copy()
        # Prepend worktree path so its picobot/ package takes precedence
        env["PYTHONPATH"] = str(worktree_path) + os.pathsep + env.get("PYTHONPATH", "")

        timeout = 600  # 10 minutes max for subprocess eval
        try:
            result = subprocess.run(
                cmd,
                env=env,
                capture_output=True,
                text=True,
                timeout=timeout,
            )

            if not output_file.exists():
                logger.error("Subprocess eval produced no output file. stderr: %s", result.stderr[:500])
                return EvalSuiteResult()

            raw = json.loads(output_file.read_text(encoding="utf-8"))

            if "error" in raw and "results" not in raw:
                logger.error("Subprocess eval failed: %s", raw["error"])
                return EvalSuiteResult()

            return EvalSuiteResult.model_validate(raw)

        except subprocess.TimeoutExpired:
            logger.error("Subprocess eval timed out after %ds", timeout)
            return EvalSuiteResult()
        except Exception as exc:
            logger.error("Subprocess eval error: %s", exc)
            return EvalSuiteResult()
        finally:
            # Clean up temp result file
            if output_file.exists():
                output_file.unlink(missing_ok=True)

    def _save_result(self, suite: EvalSuiteResult, filename: str) -> None:
        path = self.output_dir / filename
        path.write_text(suite.model_dump_json(indent=2))

    def _save_diagnosis(self, diagnosis: DiagnosisResult, filename: str) -> None:
        path = self.output_dir / filename
        path.write_text(diagnosis.model_dump_json(indent=2))

    def _save_iterations(self, iterations: list[IterationRecord]) -> None:
        path = self.output_dir / "iterations.jsonl"
        with open(path, "a", encoding="utf-8") as f:
            for record in iterations:
                f.write(record.model_dump_json() + "\n")

    def _create_worktree(self, try_num: int) -> tuple[Path | None, str]:
        """Create a git worktree for this iteration."""
        branch_name = f"eval-improve-{try_num}-{int(time.time())}"
        worktree_dir = self.repo_root / ".worktrees"
        worktree_dir.mkdir(exist_ok=True)
        worktree_path = worktree_dir / branch_name

        try:
            subprocess.run(
                ["git", "worktree", "add", str(worktree_path), "-b", branch_name],
                cwd=str(self.repo_root),
                capture_output=True,
                check=True,
            )
            return worktree_path, branch_name
        except subprocess.CalledProcessError as exc:
            logger.error("Failed to create worktree: %s", exc.stderr.decode() if exc.stderr else exc)
            return None, branch_name

    def _setup_worktree_workspace(self, worktree_path: Path) -> Path:
        """Copy workspace bootstrap files into .eval-workspace/ in the worktree.

        Returns the absolute path to the workspace dir inside the worktree.
        """
        ws_dir = worktree_path / _WORKSPACE_DIR
        ws_dir.mkdir(parents=True, exist_ok=True)

        for filename in self._WORKSPACE_FILES:
            src = self.workspace / filename
            if src.is_file():
                shutil.copy2(src, ws_dir / filename)

        return ws_dir

    def _invoke_claude_code(
        self, diagnosis: DiagnosisResult, worktree_path: Path, ws_dir: Path,
        try_num: int = 0, tasks: list | None = None, baseline: EvalSuiteResult | None = None,
    ) -> bool:
        """Invoke Claude Code with the eval-improve skill on the worktree.

        Returns True if the invocation succeeded (Claude Code exited 0).
        """
        # Build context sections to front-load into the prompt
        diagnosis_json = diagnosis.model_dump_json(indent=2)

        # Include workspace file contents so the agent doesn't waste turns reading them
        ws_contents = self._read_workspace_contents(ws_dir)

        # Include eval task definitions for failed tasks
        task_context = self._build_task_context(diagnosis, tasks, baseline)

        # Build target path map
        ws_rel = _WORKSPACE_DIR
        target_map = "\n".join(
            f"  - {name} -> {ws_rel}/{name}" for name in self._WORKSPACE_FILES
        )

        prompt = f"""You are improving picobot — a ReAct-loop AI agent framework with structured
knowledge base, tool system, and workspace bootstrap files.

## What picobot is

picobot is a general-purpose AI agent. It has a ReAct loop that processes user
messages by calling tools (filesystem, shell, web search, knowledge base, etc.)
and returning a text response. Workspace bootstrap files (AGENTS.md, TOOLS.md,
SOUL.md, IDENTITY.md, USER.md) are injected into every system prompt as the
agent's persistent instructions — they apply to ALL tasks and users.

## Failed eval tasks

These eval tasks failed. For each, you see the task instruction, what the agent
actually did, and what the grader said:

{task_context}

## Diagnosis

The diagnosis system classified each failure:

{diagnosis_json}

## Current workspace file contents

These are the files you may need to edit. They are at .eval-workspace/ in your cwd:

{ws_contents}

## Rules

Read the eval-improve skill at .claude/skills/eval-improve/SKILL.md for detailed
target resolution and edit rules.

Key principles:
- Every fix must be a GENERAL-PURPOSE improvement, not a task-specific hack.
- When editing workspace docs, write instructions that would make sense to a human
  who has never seen the eval tasks.
- When editing tool code, fix the underlying bug — don't add special-case logic.
- Prefer improving clarity of existing instructions over adding new rules.
- Make the MINIMUM edit needed. One or two well-placed sentences > a new section.

## File paths

Workspace bootstrap files: .eval-workspace/ (not ~/.picobot/workspace/).
{target_map}
Tool implementations: picobot/agent/tools/ (relative to cwd).

Make targeted fixes, then summarize what you changed."""

        try:
            result = subprocess.run(
                [
                    "claude",
                    "--print",
                    "--model", self.model,
                    "--output-format", "json",
                    "--dangerously-skip-permissions",
                    prompt,
                ],
                cwd=str(worktree_path),
                capture_output=True,
                text=True,
                timeout=300,
            )

            # Save full output for debugging — JSON format includes tool calls
            output_file = self.output_dir / f"claude-output-{try_num}.json"
            with open(output_file, "w", encoding="utf-8") as f:
                f.write(result.stdout)

            # Also save prompt and stderr for reference
            meta_file = self.output_dir / f"claude-meta-{try_num}.txt"
            with open(meta_file, "w", encoding="utf-8") as f:
                f.write(f"=== PROMPT ({len(prompt)} chars) ===\n{prompt[:5000]}\n\n")
                if result.stderr:
                    f.write(f"=== STDERR ===\n{result.stderr}\n\n")
                f.write(f"=== EXIT CODE: {result.returncode} ===\n")

            if result.returncode != 0:
                logger.error("Claude Code failed (exit %d): %s", result.returncode, result.stderr[:500])
                return False

            logger.info("Claude Code output saved to %s", output_file)
            return True

        except subprocess.TimeoutExpired:
            logger.error("Claude Code timed out after 300s")
            return False
        except FileNotFoundError:
            logger.error("'claude' command not found — is Claude Code installed?")
            return False

    def _read_workspace_contents(self, ws_dir: Path) -> str:
        """Read workspace bootstrap files and format them for the prompt."""
        sections = []
        for filename in self._WORKSPACE_FILES:
            path = ws_dir / filename
            if path.is_file():
                content = path.read_text(encoding="utf-8")
                # Truncate very large files
                if len(content) > 3000:
                    content = content[:3000] + "\n... (truncated)"
                sections.append(f"### {filename}\n```\n{content}\n```")
            else:
                sections.append(f"### {filename}\n(file not found)")
        return "\n\n".join(sections)

    def _build_task_context(
        self, diagnosis: DiagnosisResult, tasks: list | None, baseline: EvalSuiteResult | None,
    ) -> str:
        """Build context about failed eval tasks including instruction, response, and grader output."""
        if not tasks or not baseline:
            return "(no task context available)"

        task_map = {t.id: t for t in tasks}
        result_map = {r.task_id: r for r in baseline.results}

        sections = []
        for failure in diagnosis.failures:
            task = task_map.get(failure.task_id)
            result = result_map.get(failure.task_id)
            if not task:
                continue

            lines = [f"### {failure.task_id}: {task.title}"]
            lines.append(f"**Instruction**: {task.instruction}")

            if result:
                # Truncate long responses
                response = result.response
                if len(response) > 1000:
                    response = response[:1000] + "\n... (truncated)"
                lines.append(f"**Agent response**: {response}")
                lines.append(f"**Grader output**: {result.grader_output}")
                lines.append(f"**Tool calls**: {result.tool_calls}")

            if failure.tool_trace_summary:
                trace = failure.tool_trace_summary
                if len(trace) > 1500:
                    trace = trace[:1500] + "\n... (truncated)"
                lines.append(f"**Tool trace**:\n```\n{trace}\n```")

            sections.append("\n".join(lines))

        return "\n\n".join(sections) if sections else "(no failures to show)"

    def _get_worktree_changes(self, worktree_path: Path) -> list[dict]:
        """Get list of changed files in the worktree."""
        try:
            result = subprocess.run(
                ["git", "diff", "--name-only", "HEAD"],
                cwd=str(worktree_path),
                capture_output=True,
                text=True,
            )
            files = [f.strip() for f in result.stdout.strip().splitlines() if f.strip()]

            # Also include untracked files
            result2 = subprocess.run(
                ["git", "ls-files", "--others", "--exclude-standard"],
                cwd=str(worktree_path),
                capture_output=True,
                text=True,
            )
            untracked = [f.strip() for f in result2.stdout.strip().splitlines() if f.strip()]
            files.extend(untracked)

            return [{"file": f, "summary": ""} for f in files]
        except Exception:
            return []

    def _apply_worktree_changes(self, worktree_path: Path, ws_dir: Path) -> None:
        """Copy improved files from worktree back to real locations."""
        # 1. Workspace bootstrap files: .eval-workspace/ -> ~/.picobot/workspace/
        for filename in self._WORKSPACE_FILES:
            src = ws_dir / filename
            if not src.is_file():
                continue
            dst = self.workspace / filename
            src_text = src.read_text(encoding="utf-8")
            dst_text = dst.read_text(encoding="utf-8") if dst.is_file() else ""
            if src_text != dst_text:
                shutil.copy2(src, dst)
                logger.info("Updated workspace file: %s", filename)

        # 2. Source code files: worktree -> repo root
        try:
            result = subprocess.run(
                ["git", "diff", "--name-only", "HEAD"],
                cwd=str(worktree_path),
                capture_output=True,
                text=True,
            )
            for rel_path in result.stdout.strip().splitlines():
                rel_path = rel_path.strip()
                if not rel_path:
                    continue
                # Skip the workspace overlay dir — already handled above
                if rel_path.startswith(_WORKSPACE_DIR):
                    continue
                # Only copy allowed source files back
                if rel_path.startswith("picobot/agent/tools/") or rel_path == "picobot/agent/context.py":
                    src = worktree_path / rel_path
                    dst = self.repo_root / rel_path
                    if src.is_file():
                        shutil.copy2(src, dst)
                        logger.info("Updated source file: %s", rel_path)
        except Exception as exc:
            logger.warning("Failed to copy source changes: %s", exc)

    def _cleanup_worktree(self, worktree_path: Path | None, branch_name: str) -> None:
        """Remove the git worktree and branch."""
        if worktree_path is None:
            return

        try:
            subprocess.run(
                ["git", "worktree", "remove", str(worktree_path), "--force"],
                cwd=str(self.repo_root),
                capture_output=True,
            )
        except Exception:
            if worktree_path.exists():
                shutil.rmtree(worktree_path, ignore_errors=True)

        try:
            subprocess.run(
                ["git", "branch", "-D", branch_name],
                cwd=str(self.repo_root),
                capture_output=True,
            )
        except Exception:
            pass

    def get_diff_summary(self) -> str:
        """Get a summary of all pending changes in the workspace."""
        try:
            result = subprocess.run(
                ["git", "diff", "--stat"],
                cwd=str(self.repo_root),
                capture_output=True,
                text=True,
            )
            return result.stdout.strip() or "(no changes)"
        except Exception:
            return "(unable to generate diff)"
