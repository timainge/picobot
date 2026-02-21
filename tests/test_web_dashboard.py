"""Tests for the picobot web dashboard."""

import json
from unittest.mock import patch

from fastapi.testclient import TestClient

from picobot.web.app import app

client = TestClient(app)


# ------------------------------------------------------------------
# Fixtures: mock data for the dashboard data readers
# ------------------------------------------------------------------

MOCK_SUBAGENTS = [
    {
        "id": "abc12345",
        "label": "research",
        "task": "look up facts",
        "parent_session": "cli:default",
        "status": "completed",
        "result": "found stuff",
        "spawned_at": "2025-01-01T00:00:00+00:00",
        "completed_at": "2025-01-01T00:01:00+00:00",
        "delivered": False,
    },
    {
        "id": "def67890",
        "label": "writer",
        "task": "draft report",
        "parent_session": "cli:default",
        "status": "running",
        "result": None,
        "spawned_at": "2025-01-01T00:02:00+00:00",
        "completed_at": None,
        "delivered": False,
    },
]

MOCK_CRON_JOBS = [
    {
        "id": "cron0001",
        "name": "heartbeat",
        "enabled": True,
        "schedule": {"kind": "every", "everyMs": 1800000, "atMs": None, "expr": None, "tz": None},
        "payload": {"kind": "agent_turn", "message": "heartbeat check"},
        "state": {"nextRunAtMs": 1700000000000, "lastRunAtMs": None, "lastStatus": None, "lastError": None},
        "createdAtMs": 1699999000000,
        "updatedAtMs": 1699999000000,
        "deleteAfterRun": False,
    },
]

MOCK_LOGS = [
    {
        "type": "tool_call",
        "session_key": "cli:default",
        "turn": 1,
        "tool_name": "read_file",
        "arguments": {"path": "/tmp/test.txt"},
        "result": "file contents here",
        "duration_ms": 12,
        "timestamp": "2025-01-01T00:00:00+00:00",
    },
    {
        "type": "tool_call",
        "session_key": "cli:default",
        "turn": 2,
        "tool_name": "exec",
        "arguments": {"command": "ls"},
        "result": "file1\nfile2",
        "duration_ms": 250,
        "timestamp": "2025-01-01T00:01:00+00:00",
    },
]

MOCK_KB_TREE = [
    {"name": "domains", "entries": []},
    {"name": "journal", "entries": ["journal/note-one.md"]},
    {"name": "projects", "entries": []},
    {"name": "self", "entries": ["self/identity.md"]},
    {"name": "user", "entries": ["user/preferences.md"]},
]

MOCK_STATUS = {
    "config_exists": True,
    "workspace_exists": True,
    "subagent_count": 2,
    "cron_job_count": 1,
}

MOCK_TODO = "# TODOs\n\n- [ ] first task\n- [x] done task\n"


def _patch_all():
    """Return a list of mock patch context managers for all data readers."""
    return [
        patch("picobot.web.app.read_subagent_registry", return_value=MOCK_SUBAGENTS),
        patch("picobot.web.app.read_cron_jobs", return_value=MOCK_CRON_JOBS),
        patch("picobot.web.app.read_recent_logs", return_value=MOCK_LOGS),
        patch("picobot.web.app.read_kb_tree", return_value=MOCK_KB_TREE),
        patch("picobot.web.app.read_daemon_status", return_value=MOCK_STATUS),
        patch("picobot.web.app.read_todo", return_value=MOCK_TODO),
    ]


# ------------------------------------------------------------------
# Index page
# ------------------------------------------------------------------


def test_index_returns_html():
    """The index page should return valid HTML containing dashboard panels."""
    patches = _patch_all()
    for p in patches:
        p.start()
    try:
        resp = client.get("/")
        assert resp.status_code == 200
        assert "text/html" in resp.headers["content-type"]
        assert "picobot dashboard" in resp.text
    finally:
        for p in patches:
            p.stop()


def test_index_contains_panels():
    """Index HTML should include key dashboard panels."""
    patches = _patch_all()
    for p in patches:
        p.start()
    try:
        resp = client.get("/")
        body = resp.text
        assert "Sub-agents" in body
        assert "Cron Jobs" in body
        assert "Activity Log" in body
        assert "Knowledge Base" in body
        assert "TODO" in body
    finally:
        for p in patches:
            p.stop()


# ------------------------------------------------------------------
# JSON API endpoints
# ------------------------------------------------------------------


def test_api_subagents_returns_json():
    with patch("picobot.web.app.read_subagent_registry", return_value=MOCK_SUBAGENTS):
        resp = client.get("/api/subagents")
    assert resp.status_code == 200
    data = resp.json()
    assert isinstance(data, list)
    assert len(data) == 2
    assert data[0]["id"] == "abc12345"
    assert data[1]["status"] == "running"


def test_api_cron_returns_json():
    with patch("picobot.web.app.read_cron_jobs", return_value=MOCK_CRON_JOBS):
        resp = client.get("/api/cron")
    assert resp.status_code == 200
    data = resp.json()
    assert isinstance(data, list)
    assert len(data) == 1
    assert data[0]["name"] == "heartbeat"


def test_api_logs_returns_json():
    with patch("picobot.web.app.read_recent_logs", return_value=MOCK_LOGS):
        resp = client.get("/api/logs")
    assert resp.status_code == 200
    data = resp.json()
    assert isinstance(data, list)
    assert len(data) == 2
    assert data[0]["tool_name"] == "read_file"


def test_api_logs_accepts_n_param():
    with patch("picobot.web.app.read_recent_logs", return_value=[MOCK_LOGS[0]]) as mock_fn:
        resp = client.get("/api/logs?n=1")
    assert resp.status_code == 200
    mock_fn.assert_called_once_with(1)


def test_api_kb_returns_json():
    with patch("picobot.web.app.read_kb_tree", return_value=MOCK_KB_TREE):
        resp = client.get("/api/kb")
    assert resp.status_code == 200
    data = resp.json()
    assert isinstance(data, list)
    assert len(data) == 5
    topic_names = [t["name"] for t in data]
    assert "journal" in topic_names
    assert "self" in topic_names


def test_api_status_returns_json():
    with patch("picobot.web.app.read_daemon_status", return_value=MOCK_STATUS):
        resp = client.get("/api/status")
    assert resp.status_code == 200
    data = resp.json()
    assert data["config_exists"] is True
    assert data["workspace_exists"] is True
    assert data["subagent_count"] == 2
    assert data["cron_job_count"] == 1


def test_api_todo_returns_json():
    with patch("picobot.web.app.read_todo", return_value=MOCK_TODO):
        resp = client.get("/api/todo")
    assert resp.status_code == 200
    data = resp.json()
    assert "content" in data
    assert "first task" in data["content"]


# ------------------------------------------------------------------
# HTMX partial endpoints
# ------------------------------------------------------------------


def test_partial_subagents_returns_html():
    with patch("picobot.web.app.read_subagent_registry", return_value=MOCK_SUBAGENTS):
        resp = client.get("/partials/subagents")
    assert resp.status_code == 200
    assert "text/html" in resp.headers["content-type"]
    assert "research" in resp.text
    assert "completed" in resp.text
    assert "running" in resp.text


def test_partial_subagents_empty():
    with patch("picobot.web.app.read_subagent_registry", return_value=[]):
        resp = client.get("/partials/subagents")
    assert resp.status_code == 200
    assert "No sub-agents" in resp.text


def test_partial_cron_returns_html():
    with patch("picobot.web.app.read_cron_jobs", return_value=MOCK_CRON_JOBS):
        resp = client.get("/partials/cron")
    assert resp.status_code == 200
    assert "text/html" in resp.headers["content-type"]
    assert "heartbeat" in resp.text


def test_partial_cron_empty():
    with patch("picobot.web.app.read_cron_jobs", return_value=[]):
        resp = client.get("/partials/cron")
    assert resp.status_code == 200
    assert "No cron jobs" in resp.text


def test_partial_logs_returns_html():
    with patch("picobot.web.app.read_recent_logs", return_value=MOCK_LOGS):
        resp = client.get("/partials/logs")
    assert resp.status_code == 200
    assert "text/html" in resp.headers["content-type"]
    assert "read_file" in resp.text
    assert "exec" in resp.text


def test_partial_logs_empty():
    with patch("picobot.web.app.read_recent_logs", return_value=[]):
        resp = client.get("/partials/logs")
    assert resp.status_code == 200
    assert "No activity logged" in resp.text


def test_partial_kb_returns_html():
    with patch("picobot.web.app.read_kb_tree", return_value=MOCK_KB_TREE):
        resp = client.get("/partials/kb")
    assert resp.status_code == 200
    assert "text/html" in resp.headers["content-type"]
    assert "journal/" in resp.text
    assert "self/" in resp.text


def test_partial_kb_empty():
    with patch("picobot.web.app.read_kb_tree", return_value=[]):
        resp = client.get("/partials/kb")
    assert resp.status_code == 200
    assert "Knowledge base not initialized" in resp.text


def test_partial_todo_returns_html():
    with patch("picobot.web.app.read_todo", return_value=MOCK_TODO):
        resp = client.get("/partials/todo")
    assert resp.status_code == 200
    assert "text/html" in resp.headers["content-type"]
    assert "first task" in resp.text


def test_partial_todo_empty():
    with patch("picobot.web.app.read_todo", return_value=""):
        resp = client.get("/partials/todo")
    assert resp.status_code == 200
    assert "No TODOs" in resp.text


def test_partial_status_returns_html():
    with patch("picobot.web.app.read_daemon_status", return_value=MOCK_STATUS):
        resp = client.get("/partials/status")
    assert resp.status_code == 200
    assert "text/html" in resp.headers["content-type"]
    assert "config" in resp.text
    assert "workspace" in resp.text


# ------------------------------------------------------------------
# SSE endpoint
# ------------------------------------------------------------------


async def test_sse_events_endpoint_returns_event_source():
    """The /events endpoint should return an EventSourceResponse."""
    from sse_starlette.sse import EventSourceResponse

    patches = [
        patch("picobot.web.app.read_subagent_registry", return_value=MOCK_SUBAGENTS),
        patch("picobot.web.app.read_cron_jobs", return_value=MOCK_CRON_JOBS),
        patch("picobot.web.app.read_daemon_status", return_value=MOCK_STATUS),
    ]
    for p in patches:
        p.start()
    try:
        from picobot.web.app import events
        result = await events()
        assert isinstance(result, EventSourceResponse)
    finally:
        for p in patches:
            p.stop()


# ------------------------------------------------------------------
# Data layer unit tests
# ------------------------------------------------------------------


def test_data_read_subagent_registry_missing_file(tmp_path):
    """read_subagent_registry returns [] when file does not exist."""
    with patch("picobot.dashboard.data.DATA_DIR", tmp_path / "data"):
        from picobot.dashboard.data import read_subagent_registry
        assert read_subagent_registry() == []


def test_data_read_subagent_registry_valid(tmp_path):
    """read_subagent_registry parses a valid registry file."""
    reg_dir = tmp_path / "data" / "subagents"
    reg_dir.mkdir(parents=True)
    (reg_dir / "registry.json").write_text(json.dumps(MOCK_SUBAGENTS))
    with patch("picobot.dashboard.data.DATA_DIR", tmp_path / "data"):
        from picobot.dashboard.data import read_subagent_registry
        result = read_subagent_registry()
        assert len(result) == 2
        assert result[0]["id"] == "abc12345"


def test_data_read_cron_jobs_missing_file(tmp_path):
    """read_cron_jobs returns [] when file does not exist."""
    with patch("picobot.dashboard.data.DATA_DIR", tmp_path / "data"):
        from picobot.dashboard.data import read_cron_jobs
        assert read_cron_jobs() == []


def test_data_read_cron_jobs_valid(tmp_path):
    """read_cron_jobs parses a valid cron store."""
    cron_dir = tmp_path / "data" / "cron"
    cron_dir.mkdir(parents=True)
    (cron_dir / "jobs.json").write_text(json.dumps({"version": 1, "jobs": MOCK_CRON_JOBS}))
    with patch("picobot.dashboard.data.DATA_DIR", tmp_path / "data"):
        from picobot.dashboard.data import read_cron_jobs
        result = read_cron_jobs()
        assert len(result) == 1
        assert result[0]["name"] == "heartbeat"


def test_data_read_recent_logs_missing_dir(tmp_path):
    """read_recent_logs returns [] when logs dir does not exist."""
    with patch("picobot.dashboard.data.DATA_DIR", tmp_path / "data"):
        from picobot.dashboard.data import read_recent_logs
        assert read_recent_logs() == []


def test_data_read_recent_logs_valid(tmp_path):
    """read_recent_logs reads JSONL files and returns tool_call entries."""
    logs_dir = tmp_path / "data" / "logs"
    logs_dir.mkdir(parents=True)
    lines = "\n".join(json.dumps(e) for e in MOCK_LOGS)
    (logs_dir / "session.jsonl").write_text(lines)
    with patch("picobot.dashboard.data.DATA_DIR", tmp_path / "data"):
        from picobot.dashboard.data import read_recent_logs
        result = read_recent_logs()
        assert len(result) == 2
        # Should be sorted by timestamp descending
        assert result[0]["tool_name"] == "exec"


def test_data_read_kb_tree_missing_dir(tmp_path):
    """read_kb_tree returns [] when knowledge dir does not exist."""
    with patch("picobot.dashboard.data.WORKSPACE_DIR", tmp_path / "workspace"):
        from picobot.dashboard.data import read_kb_tree
        assert read_kb_tree() == []


def test_data_read_kb_tree_valid(tmp_path):
    """read_kb_tree lists topic directories and their entries."""
    kb_dir = tmp_path / "workspace" / "knowledge"
    (kb_dir / "journal").mkdir(parents=True)
    (kb_dir / "journal" / "README.md").write_text("# Journal")
    (kb_dir / "journal" / "note.md").write_text("# Note")
    (kb_dir / "self").mkdir(parents=True)
    (kb_dir / "self" / "README.md").write_text("# Self")
    with patch("picobot.dashboard.data.WORKSPACE_DIR", tmp_path / "workspace"):
        from picobot.dashboard.data import read_kb_tree
        result = read_kb_tree()
        assert len(result) == 2
        names = [t["name"] for t in result]
        assert "journal" in names
        assert "self" in names
        journal = next(t for t in result if t["name"] == "journal")
        assert len(journal["entries"]) == 1
        assert "journal/note.md" in journal["entries"][0]


def test_data_read_daemon_status(tmp_path):
    """read_daemon_status returns a status dict."""
    with patch("picobot.dashboard.data.PICOBOT_HOME", tmp_path):
        with patch("picobot.dashboard.data.WORKSPACE_DIR", tmp_path / "workspace"):
            with patch("picobot.dashboard.data.DATA_DIR", tmp_path / "data"):
                from picobot.dashboard.data import read_daemon_status
                result = read_daemon_status()
                assert result["config_exists"] is False
                assert result["workspace_exists"] is False
                assert result["subagent_count"] == 0
                assert result["cron_job_count"] == 0


def test_data_read_todo_missing(tmp_path):
    """read_todo returns '' when TODO.md does not exist."""
    with patch("picobot.dashboard.data.WORKSPACE_DIR", tmp_path / "workspace"):
        from picobot.dashboard.data import read_todo
        assert read_todo() == ""


def test_data_read_todo_valid(tmp_path):
    """read_todo returns TODO.md contents."""
    ws = tmp_path / "workspace"
    ws.mkdir()
    (ws / "TODO.md").write_text("# TODOs\n- [ ] do stuff\n")
    with patch("picobot.dashboard.data.WORKSPACE_DIR", ws):
        from picobot.dashboard.data import read_todo
        result = read_todo()
        assert "do stuff" in result
