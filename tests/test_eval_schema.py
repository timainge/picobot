"""Tests for the eval framework schema models."""

from picobot.eval.schema import (
    EvalResult,
    EvalSuiteResult,
    EvalTask,
    EvalTaskRunSet,
    GraderConfig,
    SetupStep,
)


def test_setup_step_write_file():
    step = SetupStep(type="write_file", path="test.txt", content="hello")
    assert step.type == "write_file"
    assert step.path == "test.txt"
    assert step.content == "hello"
    assert step.command is None


def test_setup_step_exec():
    step = SetupStep(type="exec", command="echo hi")
    assert step.type == "exec"
    assert step.command == "echo hi"
    assert step.path is None
    assert step.content is None


def test_grader_config_exact_match():
    grader = GraderConfig(type="exact_match", expected="1991")
    assert grader.type == "exact_match"
    assert grader.expected == "1991"
    assert grader.tolerance is None
    assert grader.graders == []


def test_grader_config_composite():
    inner1 = GraderConfig(type="exact_match", expected="foo")
    inner2 = GraderConfig(type="file_exists", path="/tmp/out.txt")
    composite = GraderConfig(type="composite", graders=[inner1, inner2], mode="all")
    assert composite.type == "composite"
    assert len(composite.graders) == 2
    assert composite.mode == "all"
    assert composite.graders[0].expected == "foo"
    assert composite.graders[1].path == "/tmp/out.txt"


def test_eval_task_minimal():
    grader = GraderConfig(type="exact_match", expected="42")
    task = EvalTask(
        id="t-001",
        level=1,
        title="Simple arithmetic",
        instruction="What is 6 times 7?",
        grader=grader,
    )
    assert task.id == "t-001"
    assert task.level == 1
    assert task.title == "Simple arithmetic"
    assert task.instruction == "What is 6 times 7?"
    assert task.timeout_seconds == 120
    assert task.max_iterations == 200
    assert task.tags == []
    assert task.setup == []
    assert task.teardown == []
    assert task.expected is None


def test_eval_task_full():
    grader = GraderConfig(type="contains", expected="hello")
    setup = [
        SetupStep(type="write_file", path="input.txt", content="data"),
        SetupStep(type="exec", command="mkdir -p /tmp/testdir"),
    ]
    task = EvalTask(
        id="t-002",
        level=3,
        title="Full task",
        instruction="Read input.txt and say hello",
        grader=grader,
        timeout_seconds=60,
        max_iterations=10,
        tags=["file", "read"],
        setup=setup,
        teardown=["rm -rf /tmp/testdir"],
        expected="hello",
    )
    assert task.timeout_seconds == 60
    assert task.max_iterations == 10
    assert task.tags == ["file", "read"]
    assert len(task.setup) == 2
    assert task.setup[0].type == "write_file"
    assert task.teardown == ["rm -rf /tmp/testdir"]
    assert task.expected == "hello"


def test_eval_result_defaults():
    result = EvalResult(task_id="t1", passed=True)
    assert result.task_id == "t1"
    assert result.passed is True
    assert result.score is None
    assert result.response == ""
    assert result.prompt_tokens == 0
    assert result.completion_tokens == 0
    assert result.total_tokens == 0
    assert result.cost_usd == 0.0
    assert result.tool_calls == 0
    assert result.elapsed_seconds == 0.0
    assert result.grader_output == ""
    assert result.error is None
    assert result.judge_cost_usd == 0.0
    assert result.judge_tokens == 0


def test_eval_suite_result():
    r1 = EvalResult(task_id="t1", passed=True, score=1.0)
    r2 = EvalResult(task_id="t2", passed=False, score=0.0)
    suite = EvalSuiteResult(
        results=[r1, r2],
        run_id="run-abc",
        timestamp="2026-02-25T00:00:00Z",
        model="anthropic/claude-haiku-4-5-20251001",
        summary={"total": 2, "passed": 1},
    )
    assert len(suite.results) == 2
    assert suite.run_id == "run-abc"
    assert suite.model == "anthropic/claude-haiku-4-5-20251001"
    assert suite.summary["passed"] == 1
    assert suite.run_sets == []


def test_eval_task_from_dict():
    data = {
        "id": "t-003",
        "level": 2,
        "title": "Dict loading",
        "instruction": "Do something",
        "grader": {"type": "file_exists", "path": "/tmp/result.txt"},
        "tags": ["smoke"],
    }
    task = EvalTask.model_validate(data)
    assert task.id == "t-003"
    assert task.level == 2
    assert task.grader.type == "file_exists"
    assert task.grader.path == "/tmp/result.txt"
    assert task.tags == ["smoke"]


def test_grader_config_self_referential():
    """Verify nested GraderConfig in composite validates correctly."""
    data = {
        "type": "composite",
        "mode": "any",
        "graders": [
            {"type": "exact_match", "expected": "yes"},
            {"type": "contains", "expected": "success"},
            {
                "type": "composite",
                "mode": "all",
                "graders": [
                    {"type": "file_exists", "path": "/out.txt"},
                    {"type": "kb_entry_exists", "title": "Result", "topic": "projects/"},
                ],
            },
        ],
    }
    grader = GraderConfig.model_validate(data)
    assert grader.type == "composite"
    assert grader.mode == "any"
    assert len(grader.graders) == 3
    nested = grader.graders[2]
    assert nested.type == "composite"
    assert len(nested.graders) == 2
    assert nested.graders[1].title == "Result"


def test_eval_task_run_set():
    r1 = EvalResult(task_id="t1", passed=True, total_tokens=100, cost_usd=0.01, elapsed_seconds=5.0)
    r2 = EvalResult(task_id="t1", passed=False, total_tokens=200, cost_usd=0.02, elapsed_seconds=10.0)
    run_set = EvalTaskRunSet(
        task_id="t1",
        runs=[r1, r2],
        pass_at_k=True,
        pass_all_k=False,
        mean_tokens=150.0,
        mean_cost=0.015,
        mean_time=7.5,
    )
    assert run_set.task_id == "t1"
    assert len(run_set.runs) == 2
    assert run_set.pass_at_k is True
    assert run_set.pass_all_k is False
    assert run_set.mean_tokens == 150.0
    assert run_set.mean_cost == 0.015
    assert run_set.mean_time == 7.5
