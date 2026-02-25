"""Tests for eval task YAML loading."""
from pathlib import Path

import yaml

from picobot.eval.schema import EvalTask

TASKS_DIR = Path(__file__).parent.parent / "picobot" / "eval" / "tasks"


def _load_tasks(filename: str) -> list[EvalTask]:
    path = TASKS_DIR / filename
    with open(path) as f:
        data = yaml.safe_load(f)
    return [EvalTask.model_validate(t) for t in data["tasks"]]


def test_level1_loads():
    tasks = _load_tasks("level1.yaml")
    assert len(tasks) == 6
    ids = {t.id for t in tasks}
    assert "L1-web-fact" in ids
    assert "L1-read-file" in ids
    assert all(t.level == 1 for t in tasks)


def test_level2_loads():
    tasks = _load_tasks("level2.yaml")
    assert len(tasks) == 4
    ids = {t.id for t in tasks}
    assert "L2-multi-web" in ids
    assert "L2-kb-crud" in ids
    assert all(t.level == 2 for t in tasks)


def test_all_tasks_have_graders():
    for f in TASKS_DIR.glob("*.yaml"):
        with open(f) as fh:
            data = yaml.safe_load(fh)
        for t_data in data["tasks"]:
            task = EvalTask.model_validate(t_data)
            assert task.grader is not None
            assert task.grader.type in [
                "exact_match", "contains", "file_exists",
                "file_content", "kb_entry_exists", "llm_judge", "composite",
            ]


def test_level3_loads():
    tasks = _load_tasks("level3.yaml")
    assert len(tasks) == 5
    ids = {t.id for t in tasks}
    assert "L3-web-to-file" in ids
    assert "L3-fetch-to-kb" in ids
    assert all(t.level == 3 for t in tasks)


def test_level4_loads():
    tasks = _load_tasks("level4.yaml")
    assert len(tasks) == 3
    ids = {t.id for t in tasks}
    assert "L4-comparison-report" in ids
    assert "L4-code-audit" in ids
    assert all(t.level == 4 for t in tasks)


def test_level4_uses_llm_judge():
    """Level 4 tasks use llm_judge grading."""
    tasks = _load_tasks("level4.yaml")
    for task in tasks:
        # At least one grader in composite should be llm_judge
        if task.grader.type == "composite":
            types = [g.type for g in task.grader.graders]
            assert "llm_judge" in types, f"Task {task.id} missing llm_judge grader"


def test_level5_loads():
    tasks = _load_tasks("level5.yaml")
    assert len(tasks) == 4
    assert all(t.level == 5 for t in tasks)


def test_level6_loads():
    tasks = _load_tasks("level6.yaml")
    assert len(tasks) == 2
    assert all(t.level == 6 for t in tasks)


def test_error_recovery_loads():
    tasks = _load_tasks("error_recovery.yaml")
    assert len(tasks) == 2
    assert all("error-recovery" in t.tags for t in tasks)


def test_setup_steps_valid():
    for f in TASKS_DIR.glob("*.yaml"):
        with open(f) as fh:
            data = yaml.safe_load(fh)
        for t_data in data["tasks"]:
            task = EvalTask.model_validate(t_data)
            for step in task.setup:
                assert step.type in ["write_file", "exec"]
                if step.type == "write_file":
                    assert step.path is not None
                    assert step.content is not None
                elif step.type == "exec":
                    assert step.command is not None
