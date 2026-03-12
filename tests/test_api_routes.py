"""Tests for REST API routes."""

from __future__ import annotations

from datetime import datetime
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from picobot.api.routes import router

# ------------------------------------------------------------------
# Fixtures
# ------------------------------------------------------------------


@pytest.fixture
def mock_services(tmp_path):
    """Create mock services attached to a test app."""
    # Mock session manager
    session_mgr = MagicMock()
    session_mgr.list_sessions.return_value = [
        {
            "key": "cli:test1",
            "created_at": "2024-01-01T00:00:00",
            "updated_at": "2024-01-02T00:00:00",
            "metadata": {"message_count": 5},
        }
    ]

    mock_session = MagicMock()
    mock_session.key = "cli:test1"
    mock_session.created_at = datetime(2024, 1, 1)
    mock_session.updated_at = datetime(2024, 1, 2)
    mock_session.messages = [
        {"role": "user", "content": "hello", "timestamp": "2024-01-01T00:00:00"},
        {"role": "assistant", "content": "hi", "timestamp": "2024-01-01T00:00:01"},
    ]
    session_mgr.get_or_create.return_value = mock_session
    session_mgr._load.return_value = mock_session
    session_mgr.delete.return_value = True

    # Mock KB
    kb = MagicMock()
    kb.base = tmp_path / "knowledge"
    kb.base.mkdir()
    (kb.base / "self").mkdir()
    (kb.base / "journal").mkdir()
    # Create a mock KB entry file that store endpoint will read back
    entry_file = kb.base / "self" / "test.md"
    entry_file.write_text("---\ntitle: Test Entry\ntopic: self\ntags: [test]\ncreated: '2024-01-01'\nupdated: '2024-01-01'\n---\nSome content\n")
    kb.store.return_value = "Stored: self/test.md"
    kb.search.return_value = "Phase 1 (frontmatter): 1 result\n  self/test.md: Test Entry (score: 0.90)\n    snippet here"
    kb.sync.return_value = "Synced OK"

    # Mock cron
    cron_service = MagicMock()
    cron_service.list_jobs.return_value = []

    # Mock agent loop
    agent_loop = MagicMock()
    agent_loop.tools = MagicMock()
    agent_loop.tools.tool_names = ["shell", "read_file"]
    agent_loop.tools.get_definitions.return_value = [
        {"name": "shell", "description": "Run commands", "parameters": {"cmd": {"type": "string"}}},
    ]

    # Mock config
    config = MagicMock()
    config.workspace_path = tmp_path / "workspace"
    config.workspace_path.mkdir()
    config.agents.defaults.model = "gpt-4"
    config.agents.defaults.token_budget = 128000
    config.agents.defaults.max_tool_iterations = 200
    config.model_dump.return_value = {
        "agents": {"defaults": {"model": "gpt-4"}},
        "providers": {"openai": {"api_key": "sk-1234567890abcdef"}},
    }

    return SimpleNamespace(
        session_manager=session_mgr,
        kb=kb,
        cron_service=cron_service,
        agent_loop=agent_loop,
        config=config,
    )


@pytest.fixture
def client(mock_services):
    """Test client with mocked services and no auth."""
    app = FastAPI()
    app.include_router(router)

    # Attach mock services
    app.state.session_manager = mock_services.session_manager
    app.state.kb = mock_services.kb
    app.state.cron_service = mock_services.cron_service
    app.state.agent_loop = mock_services.agent_loop
    app.state.config = mock_services.config
    app.state.event_bus = MagicMock()

    with TestClient(app) as c:
        yield c


# ------------------------------------------------------------------
# Status endpoints
# ------------------------------------------------------------------


def test_get_status(client):
    """GET /api/v1/status returns a StatusResponse-shaped dict."""
    resp = client.get("/api/v1/status")
    assert resp.status_code == 200
    data = resp.json()
    assert "daemon" in data
    assert "agent" in data
    assert "sessions" in data


# ------------------------------------------------------------------
# Session endpoints
# ------------------------------------------------------------------


def test_list_sessions(client, mock_services):
    """GET /api/v1/sessions returns session list."""
    resp = client.get("/api/v1/sessions")
    assert resp.status_code == 200
    data = resp.json()
    assert "sessions" in data
    assert data["total"] >= 0


def test_get_session_detail(client, mock_services):
    """GET /api/v1/sessions/{key} returns session detail."""
    resp = client.get("/api/v1/sessions/cli:test1")
    assert resp.status_code == 200
    data = resp.json()
    assert data["key"] == "cli:test1"
    assert "messages" in data


def test_get_session_messages(client, mock_services):
    """GET /api/v1/sessions/{key}/messages returns paginated messages."""
    resp = client.get("/api/v1/sessions/cli:test1/messages")
    assert resp.status_code == 200
    data = resp.json()
    assert isinstance(data, list)


def test_delete_session(client, mock_services):
    """DELETE /api/v1/sessions/{key} deletes a session."""
    resp = client.delete("/api/v1/sessions/cli:test1")
    assert resp.status_code == 200
    assert resp.json()["deleted"] is True
    mock_services.session_manager.delete.assert_called_once()


# ------------------------------------------------------------------
# KB endpoints
# ------------------------------------------------------------------


def test_list_kb_topics(client, mock_services):
    """GET /api/v1/kb/topics returns topic list."""
    resp = client.get("/api/v1/kb/topics")
    assert resp.status_code == 200
    data = resp.json()
    assert isinstance(data, list)


def test_store_kb_entry(client, mock_services):
    """POST /api/v1/kb/entries stores a new KB entry by writing a file directly."""
    resp = client.post("/api/v1/kb/entries", json={
        "topic": "self",
        "title": "New Entry",
        "content": "Some content",
        "tags": ["test"],
    })
    assert resp.status_code == 200
    # Endpoint writes files directly (no kb.store() call); verify file exists
    entry_file = mock_services.kb.base / "self" / "new-entry.md"
    assert entry_file.exists()


def test_search_kb(client, mock_services):
    """POST /api/v1/kb/search searches the knowledge base."""
    resp = client.post("/api/v1/kb/search", json={"query": "test"})
    assert resp.status_code == 200


def test_sync_kb(client, mock_services):
    """POST /api/v1/kb/sync triggers KB sync."""
    resp = client.post("/api/v1/kb/sync")
    assert resp.status_code == 200


# ------------------------------------------------------------------
# Cron endpoints
# ------------------------------------------------------------------


def test_list_cron_jobs(client):
    """GET /api/v1/cron returns cron jobs."""
    resp = client.get("/api/v1/cron")
    assert resp.status_code == 200
    assert isinstance(resp.json(), list)


# ------------------------------------------------------------------
# Tools endpoints
# ------------------------------------------------------------------


def test_list_tools(client, mock_services):
    """GET /api/v1/tools returns tool definitions."""
    resp = client.get("/api/v1/tools")
    assert resp.status_code == 200
    data = resp.json()
    assert "tools" in data


# ------------------------------------------------------------------
# Config endpoints
# ------------------------------------------------------------------


def test_get_config_redacts_keys(client, mock_services):
    """GET /api/v1/config redacts API keys."""
    resp = client.get("/api/v1/config")
    assert resp.status_code == 200
    data = resp.json()
    # The api_key should be redacted
    providers = data.get("providers", {})
    if "openai" in providers:
        key = providers["openai"].get("api_key", "")
        if key:
            assert "..." in key or len(key) <= 10


# ------------------------------------------------------------------
# Workspace endpoints
# ------------------------------------------------------------------


def test_get_workspace_todo(client):
    """GET /api/v1/workspace/todo returns TODO content."""
    resp = client.get("/api/v1/workspace/todo")
    assert resp.status_code == 200
    assert "content" in resp.json()


def test_get_workspace_status(client):
    """GET /api/v1/workspace/status returns workspace status."""
    resp = client.get("/api/v1/workspace/status")
    assert resp.status_code == 200
    data = resp.json()
    assert "path" in data
