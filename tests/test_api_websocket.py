"""Tests for WebSocket conversation and observation."""

from __future__ import annotations

from datetime import datetime
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from fastapi import FastAPI
from starlette.testclient import TestClient

from picobot.api.events import EventBus
from picobot.api.websocket import websocket_handler

# ------------------------------------------------------------------
# Fixtures
# ------------------------------------------------------------------


@pytest.fixture
def event_bus():
    return EventBus()


@pytest.fixture
def mock_agent_loop():
    loop = MagicMock()
    loop.process_direct = AsyncMock(return_value="Hello from agent!")
    return loop


@pytest.fixture
def mock_session_manager():
    mgr = MagicMock()
    mock_session = MagicMock()
    mock_session.key = "ws:test"
    mock_session.messages = []
    mock_session.created_at = datetime.now()
    mock_session.updated_at = datetime.now()
    mgr.get_or_create.return_value = mock_session
    return mgr


@pytest.fixture
def ws_app(mock_agent_loop, mock_session_manager, event_bus, tmp_path):
    """FastAPI app with WebSocket endpoint and mocked services."""
    token_path = tmp_path / "api_token"
    token_path.write_text("pico_wstest")

    app = FastAPI()
    app.add_api_websocket_route("/ws", websocket_handler)

    app.state.agent_loop = mock_agent_loop
    app.state.session_manager = mock_session_manager
    app.state.event_bus = event_bus

    with patch("picobot.api.auth.TOKEN_PATH", token_path):
        with TestClient(app) as c:
            yield c


# ------------------------------------------------------------------
# Auth tests
# ------------------------------------------------------------------


def test_ws_rejects_without_token(ws_app):
    """WebSocket without token is rejected (close code 4001)."""
    with pytest.raises(Exception):
        with ws_app.websocket_connect("/ws"):
            pass


def test_ws_rejects_wrong_token(ws_app):
    """WebSocket with wrong token is rejected."""
    with pytest.raises(Exception):
        with ws_app.websocket_connect("/ws?token=pico_wrong"):
            pass


# ------------------------------------------------------------------
# Conversation tests
# ------------------------------------------------------------------


def test_ws_connect_with_session(ws_app, mock_session_manager):
    """WebSocket with session param sends session_started event."""
    with ws_app.websocket_connect("/ws?token=pico_wstest&session=test-session") as ws:
        data = ws.receive_json()
        assert data["type"] == "session_started"
        assert data["session"] == "test-session"


def test_ws_ping_pong(ws_app):
    """WebSocket ping/pong works."""
    with ws_app.websocket_connect("/ws?token=pico_wstest") as ws:
        ws.send_json({"type": "ping"})
        data = ws.receive_json()
        assert data["type"] == "pong"


def test_ws_connect_without_session(ws_app):
    """WebSocket connects OK without session param (observation-only or lazy session)."""
    with ws_app.websocket_connect("/ws?token=pico_wstest") as ws:
        # Should be able to ping without a session
        ws.send_json({"type": "ping"})
        data = ws.receive_json()
        assert data["type"] == "pong"
