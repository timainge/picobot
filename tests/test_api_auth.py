"""Tests for API authentication middleware."""

from __future__ import annotations

import time
from unittest.mock import patch

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from picobot.api.auth import (
    _RATE_LIMIT,
    _WINDOW_SECONDS,
    _check_rate_limit,
    _rate_state,
    generate_token,
    load_or_create_token,
    require_auth,
    rotate_token,
    validate_ws_token,
)

# ------------------------------------------------------------------
# Token management
# ------------------------------------------------------------------


def test_generate_token(tmp_path):
    """Token is generated with pico_ prefix and stored with 0o600 perms."""
    token_path = tmp_path / "api_token"
    with patch("picobot.api.auth.TOKEN_PATH", token_path):
        token = generate_token()
    assert token.startswith("pico_")
    assert len(token) == 5 + 64  # "pico_" + 32 hex bytes = 64 chars
    assert token_path.exists()
    assert oct(token_path.stat().st_mode & 0o777) == "0o600"
    assert token_path.read_text() == token


def test_load_or_create_token_creates_when_missing(tmp_path):
    """Creates a new token if the file doesn't exist."""
    token_path = tmp_path / "api_token"
    with patch("picobot.api.auth.TOKEN_PATH", token_path):
        token = load_or_create_token()
    assert token.startswith("pico_")
    assert token_path.exists()


def test_load_or_create_token_reads_existing(tmp_path):
    """Reads an existing token from disk."""
    token_path = tmp_path / "api_token"
    token_path.write_text("pico_existing_token")
    with patch("picobot.api.auth.TOKEN_PATH", token_path):
        token = load_or_create_token()
    assert token == "pico_existing_token"


def test_rotate_token(tmp_path):
    """Rotate generates a new token and overwrites the file."""
    token_path = tmp_path / "api_token"
    token_path.write_text("pico_old")
    with patch("picobot.api.auth.TOKEN_PATH", token_path):
        new_token = rotate_token()
    assert new_token != "pico_old"
    assert new_token.startswith("pico_")
    assert token_path.read_text() == new_token


# ------------------------------------------------------------------
# WebSocket token validation
# ------------------------------------------------------------------


def test_validate_ws_token_valid(tmp_path):
    """Valid token returns True."""
    token_path = tmp_path / "api_token"
    token_path.write_text("pico_test123")
    with patch("picobot.api.auth.TOKEN_PATH", token_path):
        assert validate_ws_token("pico_test123") is True


def test_validate_ws_token_invalid(tmp_path):
    """Wrong token returns False."""
    token_path = tmp_path / "api_token"
    token_path.write_text("pico_test123")
    with patch("picobot.api.auth.TOKEN_PATH", token_path):
        assert validate_ws_token("pico_wrong") is False


def test_validate_ws_token_none():
    """None token returns False."""
    assert validate_ws_token(None) is False


def test_validate_ws_token_empty():
    """Empty string returns False."""
    assert validate_ws_token("") is False


# ------------------------------------------------------------------
# REST auth dependency (via test app)
# ------------------------------------------------------------------


@pytest.fixture
def auth_app(tmp_path):
    """Create a test FastAPI app with auth-protected endpoint."""
    token_path = tmp_path / "api_token"
    token_path.write_text("pico_testtoken")

    app = FastAPI()

    @app.get("/protected")
    async def protected(auth=pytest.importorskip("fastapi").Depends(require_auth)):
        return {"ok": True}

    # Clear rate limit state
    _rate_state.clear()

    with patch("picobot.api.auth.TOKEN_PATH", token_path):
        with TestClient(app) as c:
            yield c


def test_auth_valid_token(auth_app):
    """Valid Bearer token returns 200."""
    resp = auth_app.get("/protected", headers={"Authorization": "Bearer pico_testtoken"})
    assert resp.status_code == 200
    assert resp.json() == {"ok": True}


def test_auth_missing_header(auth_app):
    """Missing Authorization header returns 401."""
    resp = auth_app.get("/protected")
    assert resp.status_code == 401


def test_auth_wrong_token(auth_app):
    """Wrong token returns 401."""
    resp = auth_app.get("/protected", headers={"Authorization": "Bearer pico_wrong"})
    assert resp.status_code == 401


def test_auth_malformed_header(auth_app):
    """Malformed Authorization header (no Bearer prefix) returns 401."""
    resp = auth_app.get("/protected", headers={"Authorization": "pico_testtoken"})
    assert resp.status_code == 401


# ------------------------------------------------------------------
# Rate limiting
# ------------------------------------------------------------------


def test_rate_limit_allows_under_limit():
    """Requests under the limit are allowed."""
    _rate_state.clear()
    # Should not raise
    for _ in range(5):
        _check_rate_limit("10.0.0.1")


def test_rate_limit_blocks_over_limit():
    """Exceeding the limit raises HTTPException(429)."""
    from fastapi import HTTPException

    _rate_state.clear()
    for _ in range(_RATE_LIMIT):
        _check_rate_limit("10.0.0.2")

    with pytest.raises(HTTPException) as exc_info:
        _check_rate_limit("10.0.0.2")
    assert exc_info.value.status_code == 429


def test_rate_limit_resets_after_window():
    """Rate limit resets after the time window elapses."""
    _rate_state.clear()
    # Fill up the limit
    for _ in range(_RATE_LIMIT):
        _check_rate_limit("10.0.0.3")

    # Simulate window expiry by manipulating state
    _rate_state["10.0.0.3"] = (_RATE_LIMIT, time.monotonic() - _WINDOW_SECONDS - 1)

    # Should not raise — window has elapsed
    _check_rate_limit("10.0.0.3")


def test_rate_limit_per_ip():
    """Rate limiting is per-IP."""
    _rate_state.clear()
    for _ in range(_RATE_LIMIT):
        _check_rate_limit("10.0.0.4")

    # Different IP should still be allowed
    _check_rate_limit("10.0.0.5")
