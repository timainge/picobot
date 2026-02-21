"""Tests for the picobot dashboard data readers and widgets."""

import json

from picobot.dashboard.data import (
    read_cron_jobs,
    read_daemon_status,
    read_kb_tree,
    read_recent_logs,
    read_subagent_registry,
    read_todo,
)

# ---------------------------------------------------------------------------
# read_subagent_registry
# ---------------------------------------------------------------------------


def test_registry_reads_valid_file(tmp_path):
    """Reads a well-formed registry.json and returns entries."""
    registry = tmp_path / "registry.json"
    entries = [
        {"id": "t1", "label": "Research", "status": "completed", "delivered": False},
        {"id": "t2", "label": "Fetch", "status": "running", "delivered": False},
    ]
    registry.write_text(json.dumps(entries))

    result = read_subagent_registry(registry)
    assert len(result) == 2
    assert result[0]["label"] == "Research"
    assert result[1]["status"] == "running"


def test_registry_missing_file(tmp_path):
    """Returns empty list when registry file does not exist."""
    result = read_subagent_registry(tmp_path / "nonexistent.json")
    assert result == []


def test_registry_malformed_json(tmp_path):
    """Returns empty list for invalid JSON."""
    registry = tmp_path / "registry.json"
    registry.write_text("{bad json!!!")
    result = read_subagent_registry(registry)
    assert result == []


def test_registry_non_list_json(tmp_path):
    """Returns empty list when JSON is not a list."""
    registry = tmp_path / "registry.json"
    registry.write_text('{"unexpected": "object"}')
    result = read_subagent_registry(registry)
    assert result == []


# ---------------------------------------------------------------------------
# read_cron_jobs
# ---------------------------------------------------------------------------


def test_cron_jobs_reads_valid_file(tmp_path):
    """Reads a well-formed jobs.json and returns job list."""
    jobs_file = tmp_path / "jobs.json"
    data = {
        "version": 1,
        "jobs": [
            {
                "id": "abc123",
                "name": "heartbeat",
                "enabled": True,
                "schedule": {"kind": "every", "everyMs": 1800000},
                "payload": {"kind": "agent_turn", "message": "check heartbeat"},
                "state": {"lastStatus": "ok"},
                "createdAtMs": 1000,
                "updatedAtMs": 2000,
            },
            {
                "id": "def456",
                "name": "cleanup",
                "enabled": False,
                "schedule": {"kind": "cron", "expr": "0 9 * * *"},
                "payload": {"kind": "agent_turn", "message": "do cleanup"},
                "state": {"lastStatus": "error", "lastError": "boom"},
                "createdAtMs": 3000,
                "updatedAtMs": 4000,
            },
        ],
    }
    jobs_file.write_text(json.dumps(data))

    result = read_cron_jobs(jobs_file)
    assert len(result) == 2
    assert result[0]["name"] == "heartbeat"
    assert result[0]["schedule"]["everyMs"] == 1800000
    assert result[1]["enabled"] is False


def test_cron_jobs_missing_file(tmp_path):
    """Returns empty list when jobs file does not exist."""
    result = read_cron_jobs(tmp_path / "nope.json")
    assert result == []


def test_cron_jobs_malformed_json(tmp_path):
    """Returns empty list for invalid JSON."""
    jobs_file = tmp_path / "jobs.json"
    jobs_file.write_text("not json")
    result = read_cron_jobs(jobs_file)
    assert result == []


def test_cron_jobs_missing_jobs_key(tmp_path):
    """Returns empty list when 'jobs' key is absent."""
    jobs_file = tmp_path / "jobs.json"
    jobs_file.write_text('{"version": 1}')
    result = read_cron_jobs(jobs_file)
    assert result == []


# ---------------------------------------------------------------------------
# read_recent_logs
# ---------------------------------------------------------------------------


def test_logs_reads_tool_calls(tmp_path):
    """Reads tool_call entries from JSONL log files."""
    log_file = tmp_path / "session_one.jsonl"
    entries = [
        {"type": "session_start", "timestamp": "2025-01-01T00:00:00"},
        {"type": "tool_call", "tool_name": "read_file", "arguments": {"path": "a.md"}, "result": "ok", "timestamp": "2025-01-01T00:01:00"},
        {"type": "tool_call", "tool_name": "exec", "arguments": {"command": "ls"}, "result": "files", "timestamp": "2025-01-01T00:02:00"},
        {"type": "session_end", "timestamp": "2025-01-01T00:03:00"},
    ]
    log_file.write_text("\n".join(json.dumps(e) for e in entries))

    result = read_recent_logs(n=50, logs_dir=tmp_path)
    assert len(result) == 2
    assert result[0]["tool_name"] == "read_file"
    assert result[1]["tool_name"] == "exec"


def test_logs_missing_dir(tmp_path):
    """Returns empty list when logs directory does not exist."""
    result = read_recent_logs(logs_dir=tmp_path / "nonexistent")
    assert result == []


def test_logs_respects_limit(tmp_path):
    """Only returns the last N entries."""
    log_file = tmp_path / "big.jsonl"
    lines = []
    for i in range(100):
        lines.append(json.dumps({
            "type": "tool_call",
            "tool_name": f"tool_{i}",
            "arguments": {},
            "result": "ok",
            "timestamp": f"2025-01-01T00:{i:02d}:00",
        }))
    log_file.write_text("\n".join(lines))

    result = read_recent_logs(n=5, logs_dir=tmp_path)
    assert len(result) == 5
    # Should be the last 5 (most recent), returned in chronological order
    assert result[0]["tool_name"] == "tool_95"
    assert result[4]["tool_name"] == "tool_99"


def test_logs_skips_malformed_lines(tmp_path):
    """Skips lines that are not valid JSON."""
    log_file = tmp_path / "messy.jsonl"
    log_file.write_text(
        '{"type": "tool_call", "tool_name": "good", "timestamp": "2025-01-01T00:00:00"}\n'
        'not valid json\n'
        '{"type": "tool_call", "tool_name": "also_good", "timestamp": "2025-01-01T00:01:00"}\n'
    )

    result = read_recent_logs(logs_dir=tmp_path)
    assert len(result) == 2


# ---------------------------------------------------------------------------
# read_kb_tree
# ---------------------------------------------------------------------------


def test_kb_tree_counts_entries(tmp_path):
    """Counts .md files per topic directory, excluding README.md."""
    kb = tmp_path / "knowledge"
    kb.mkdir()

    for topic in ["self", "user", "projects", "domains", "journal"]:
        topic_dir = kb / topic
        topic_dir.mkdir()
        (topic_dir / "README.md").write_text("# Index")

    # Add entries
    (kb / "self" / "patterns.md").write_text("content")
    (kb / "self" / "preferences.md").write_text("content")
    (kb / "self" / "skills.md").write_text("content")
    (kb / "journal" / "2025-01-01.md").write_text("content")

    result = read_kb_tree(kb)
    assert result["self"] == 3
    assert result["user"] == 0
    assert result["projects"] == 0
    assert result["domains"] == 0
    assert result["journal"] == 1


def test_kb_tree_missing_dir(tmp_path):
    """Returns empty dict when knowledge directory does not exist."""
    result = read_kb_tree(tmp_path / "nonexistent")
    assert result == {}


def test_kb_tree_skips_hidden_dirs(tmp_path):
    """Skips directories starting with a dot."""
    kb = tmp_path / "knowledge"
    kb.mkdir()
    (kb / ".git").mkdir()
    (kb / "self").mkdir()
    (kb / "self" / "entry.md").write_text("content")

    result = read_kb_tree(kb)
    assert ".git" not in result
    assert result["self"] == 1


# ---------------------------------------------------------------------------
# read_daemon_status
# ---------------------------------------------------------------------------


def test_daemon_status_no_pid_file(tmp_path):
    """Returns not running when pid file is missing."""
    result = read_daemon_status(tmp_path / "daemon.pid")
    assert result["running"] is False
    assert result["pid"] is None


def test_daemon_status_stale_pid(tmp_path):
    """Returns not running for a non-existent PID."""
    pid_file = tmp_path / "daemon.pid"
    pid_file.write_text("999999999")
    result = read_daemon_status(pid_file)
    assert result["running"] is False
    assert result["pid"] == 999999999


def test_daemon_status_current_process(tmp_path):
    """Returns running when PID matches a live process (self)."""
    import os
    pid_file = tmp_path / "daemon.pid"
    pid_file.write_text(str(os.getpid()))
    result = read_daemon_status(pid_file)
    assert result["running"] is True
    assert result["pid"] == os.getpid()


def test_daemon_status_invalid_pid(tmp_path):
    """Returns not running when pid file has non-numeric content."""
    pid_file = tmp_path / "daemon.pid"
    pid_file.write_text("not-a-pid")
    result = read_daemon_status(pid_file)
    assert result["running"] is False
    assert result["pid"] is None


# ---------------------------------------------------------------------------
# read_todo
# ---------------------------------------------------------------------------


def test_todo_reads_content(tmp_path):
    """Reads TODO.md content."""
    todo_file = tmp_path / "TODO.md"
    todo_file.write_text("# TODOs\n\n- [ ] Do something\n- [x] Done thing\n")

    result = read_todo(todo_file)
    assert "- [ ] Do something" in result
    assert "- [x] Done thing" in result


def test_todo_missing_file(tmp_path):
    """Returns empty string when TODO.md is missing."""
    result = read_todo(tmp_path / "TODO.md")
    assert result == ""


# ---------------------------------------------------------------------------
# Widget rendering (smoke tests)
# ---------------------------------------------------------------------------


def test_format_tool_summary():
    """_format_tool_summary produces compact output for known tool types."""
    from picobot.dashboard.widgets import _format_tool_summary

    assert _format_tool_summary("read_file", {"path": "/home/user/project/file.md"}) == "file.md"
    assert _format_tool_summary("exec", {"command": "ls -la"}) == "ls -la"
    assert _format_tool_summary("kb", {"action": "search", "topic": "self"}) == "search self"
    assert _format_tool_summary("web_search", {"query": "python textual tutorial"}) == "python textual tutorial"
    assert _format_tool_summary("spawn", {"label": "research-task"}) == "research-task"


def test_format_tool_summary_truncation():
    """Long values are truncated."""
    from picobot.dashboard.widgets import _format_tool_summary

    long_cmd = "x" * 100
    result = _format_tool_summary("exec", {"command": long_cmd})
    assert len(result) <= 43  # 40 + "..."
    assert result.endswith("...")


def test_format_tool_summary_generic():
    """Unknown tool types use first arg value."""
    from picobot.dashboard.widgets import _format_tool_summary

    assert _format_tool_summary("custom_tool", {"arg1": "value1"}) == "value1"
    assert _format_tool_summary("custom_tool", {}) == ""


# ---------------------------------------------------------------------------
# Dashboard app instantiation
# ---------------------------------------------------------------------------


def test_dashboard_app_instantiates():
    """PicobotDashboard can be created without errors."""
    from picobot.dashboard.app import PicobotDashboard

    dash = PicobotDashboard()
    assert dash is not None
    assert dash.TITLE == "picobot dashboard"
