"""Tests for the eval task runner."""

from __future__ import annotations

from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

from picobot.agent.loop import AgentLoop
from picobot.agent.result import AgentResult
from picobot.eval.runner import EvalRunner
from picobot.eval.schema import EvalResult, EvalTask, GraderConfig, SetupStep

TASKS_DIR = Path(__file__).parent.parent / "picobot" / "eval" / "tasks"


def _make_config(model: str = "test-model") -> MagicMock:
    config = MagicMock()
    config.agents.defaults.model = model
    config.agents.defaults.max_tokens = 4096
    config.agents.defaults.token_budget = 128000
    config.tools.web.search.api_key = ""
    config.tools.web.firecrawl.api_key = ""
    return config


def _make_runner(tasks_dir: Path | None = None) -> EvalRunner:
    return EvalRunner(
        provider=MagicMock(),
        config=_make_config(),
        tasks_dir=tasks_dir,
    )


# ---------------------------------------------------------------------------
# load_tasks
# ---------------------------------------------------------------------------


def test_load_tasks_all():
    runner = _make_runner(tasks_dir=TASKS_DIR)
    tasks = runner.load_tasks()
    assert len(tasks) >= 10


def test_load_tasks_filter_level():
    runner = _make_runner(tasks_dir=TASKS_DIR)
    tasks = runner.load_tasks(level=1)
    assert len(tasks) > 0
    assert all(t.level == 1 for t in tasks)


def test_load_tasks_filter_id():
    runner = _make_runner(tasks_dir=TASKS_DIR)
    tasks = runner.load_tasks(task_id="L1-web-fact")
    assert len(tasks) == 1
    assert tasks[0].id == "L1-web-fact"


def test_load_tasks_no_match():
    runner = _make_runner(tasks_dir=TASKS_DIR)
    tasks = runner.load_tasks(task_id="nonexistent-task-xyz")
    assert tasks == []


# ---------------------------------------------------------------------------
# _setup_workspace
# ---------------------------------------------------------------------------


def test_setup_workspace_creates_dirs():
    task = EvalTask(
        id="T-test",
        level=1,
        title="test",
        instruction="do something",
        grader=GraderConfig(type="exact_match", expected="ok"),
    )
    runner = _make_runner()
    workspace = runner._setup_workspace(task)
    try:
        assert workspace.exists()
        kb_dir = workspace / "knowledge"
        for topic in ["self", "user", "projects", "domains", "journal"]:
            assert (kb_dir / topic).exists()
    finally:
        import shutil
        shutil.rmtree(workspace, ignore_errors=True)


def test_setup_workspace_write_file():
    task = EvalTask(
        id="T-write",
        level=1,
        title="test",
        instruction="do something",
        grader=GraderConfig(type="file_exists", path="data/config.json"),
        setup=[
            SetupStep(type="write_file", path="data/config.json", content='{"key": "value"}'),
        ],
    )
    runner = _make_runner()
    workspace = runner._setup_workspace(task)
    try:
        target = workspace / "data" / "config.json"
        assert target.exists()
        assert target.read_text() == '{"key": "value"}'
    finally:
        import shutil
        shutil.rmtree(workspace, ignore_errors=True)


def test_setup_workspace_exec():
    task = EvalTask(
        id="T-exec",
        level=1,
        title="test",
        instruction="do something",
        grader=GraderConfig(type="file_exists", path="somedir"),
        setup=[
            SetupStep(type="exec", command="mkdir -p somedir"),
        ],
    )
    runner = _make_runner()
    workspace = runner._setup_workspace(task)
    try:
        assert (workspace / "somedir").exists()
    finally:
        import shutil
        shutil.rmtree(workspace, ignore_errors=True)


def test_setup_workspace_git_init():
    task = EvalTask(
        id="T-git",
        level=1,
        title="test",
        instruction="do something",
        grader=GraderConfig(type="exact_match", expected="ok"),
    )
    runner = _make_runner()
    workspace = runner._setup_workspace(task)
    try:
        assert (workspace / ".git").exists()
    finally:
        import shutil
        shutil.rmtree(workspace, ignore_errors=True)


# ---------------------------------------------------------------------------
# _aggregate
# ---------------------------------------------------------------------------


def test_aggregate_basic():
    results = [
        EvalResult(task_id="L1-foo", passed=True, total_tokens=100, cost_usd=0.01, elapsed_seconds=5.0),
        EvalResult(task_id="L1-bar", passed=False, total_tokens=200, cost_usd=0.02, elapsed_seconds=10.0),
        EvalResult(task_id="L1-baz", passed=True, total_tokens=150, cost_usd=0.015, elapsed_seconds=7.5),
    ]
    summary = EvalRunner._aggregate(results)
    assert summary["total_tasks"] == 3
    assert summary["passed"] == 2
    assert summary["failed"] == 1
    assert summary["pass_rate"] == pytest.approx(0.667, abs=0.001)
    assert summary["total_tokens"] == 450
    assert summary["total_cost_usd"] == pytest.approx(0.045, abs=0.0001)
    assert summary["mean_elapsed_seconds"] == pytest.approx(7.5, abs=0.01)


def test_aggregate_empty():
    summary = EvalRunner._aggregate([])
    assert summary == {}


def test_aggregate_per_level():
    results = [
        EvalResult(task_id="L1-foo", passed=True),
        EvalResult(task_id="L1-bar", passed=False),
        EvalResult(task_id="L2-baz", passed=True),
        EvalResult(task_id="L2-qux", passed=True),
    ]
    summary = EvalRunner._aggregate(results)
    per_level = summary["per_level"]
    assert "L1" in per_level
    assert "L2" in per_level
    assert per_level["L1"]["total"] == 2
    assert per_level["L1"]["passed"] == 1
    assert per_level["L1"]["pass_rate"] == 0.5
    assert per_level["L2"]["total"] == 2
    assert per_level["L2"]["passed"] == 2
    assert per_level["L2"]["pass_rate"] == 1.0


# ---------------------------------------------------------------------------
# _run_single_task (mocked)
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_run_single_task_mocked():
    runner = _make_runner()

    task = EvalTask(
        id="L1-write-file",
        level=1,
        title="test",
        instruction="Write 'hello picobot' to ~/workspace/output.txt",
        grader=GraderConfig(type="file_content", path="output.txt", expected="hello picobot"),
    )

    async def fake_process_direct(instruction: str, session_key: str | None = None, on_event=None) -> AgentResult:
        # Parse workspace path from the rewritten instruction
        # instruction will have actual workspace path substituted
        parts = instruction.split(" to ")
        if len(parts) == 2:
            file_path = Path(parts[1].strip())
            file_path.parent.mkdir(parents=True, exist_ok=True)
            file_path.write_text("hello picobot")
        return AgentResult(response="Done.", iterations=1)

    with patch.object(AgentLoop, "process_direct", side_effect=fake_process_direct):
        result = await runner._run_single_task(task)

    assert result.task_id == "L1-write-file"
    assert result.passed is True
    assert result.error is None
    assert "file_content" in result.grader_output
