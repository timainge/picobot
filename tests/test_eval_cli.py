"""Tests for picobot eval CLI commands."""
from typer.testing import CliRunner

from picobot.cli.commands import app

runner = CliRunner()


def test_eval_list():
    """eval list prints a table of tasks."""
    result = runner.invoke(app, ["eval", "list"])
    assert result.exit_code == 0
    assert "L1-web-fact" in result.output
    assert "Eval Tasks" in result.output


def test_eval_list_level_filter():
    """eval list --level 1 only shows level 1 tasks."""
    result = runner.invoke(app, ["eval", "list", "--level", "1"])
    assert result.exit_code == 0
    assert "L1-" in result.output
    # Level 2 tasks should not appear
    assert "L2-multi-web" not in result.output


def test_eval_list_no_tasks():
    """eval list --level 99 shows empty."""
    result = runner.invoke(app, ["eval", "list", "--level", "99"])
    assert result.exit_code == 0
    assert "0 tasks" in result.output


def test_eval_run_no_tasks():
    """eval run with impossible filter exits with error."""
    result = runner.invoke(app, ["eval", "run", "--task", "nonexistent"])
    # Should exit with error since no tasks match
    assert result.exit_code != 0 or "No tasks" in result.output
