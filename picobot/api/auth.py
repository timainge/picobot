"""Bearer token authentication middleware for the picobot universal API."""

from __future__ import annotations

import os
import secrets
import time
from pathlib import Path

from fastapi import APIRouter, Header, HTTPException, Request

TOKEN_PATH = Path.home() / ".picobot" / "api_token"

# Rate limiting: max requests per 60-second window
_RATE_LIMIT = int(os.environ.get("PICOBOT_API_RATE_LIMIT", "60"))
_WINDOW_SECONDS = 60

# {ip: (count, window_start_time)}
_rate_state: dict[str, tuple[int, float]] = {}


# ------------------------------------------------------------------
# Token management
# ------------------------------------------------------------------


def generate_token() -> str:
    """Generate a new token: 'pico_' + 32 hex chars. Write to TOKEN_PATH with mode 0o600."""
    token = "pico_" + secrets.token_hex(32)
    TOKEN_PATH.parent.mkdir(parents=True, exist_ok=True)
    TOKEN_PATH.write_text(token)
    TOKEN_PATH.chmod(0o600)
    return token


def load_or_create_token() -> str:
    """Read token from TOKEN_PATH. If missing, generate and write one. Return the token string."""
    if TOKEN_PATH.exists():
        return TOKEN_PATH.read_text().strip()
    return generate_token()


def rotate_token() -> str:
    """Generate a new token, overwrite the file, return the new token."""
    return generate_token()


# ------------------------------------------------------------------
# Rate limiting
# ------------------------------------------------------------------


def _check_rate_limit(ip: str) -> None:
    """Raise HTTPException(429) if the IP has exceeded the rate limit."""
    now = time.monotonic()
    entry = _rate_state.get(ip)
    if entry is None or now - entry[1] >= _WINDOW_SECONDS:
        _rate_state[ip] = (1, now)
        return
    count, window_start = entry
    if count >= _RATE_LIMIT:
        retry_after = int(_WINDOW_SECONDS - (now - window_start)) + 1
        raise HTTPException(
            status_code=429,
            detail={"error": "Rate limit exceeded", "code": "rate_limited"},
            headers={"Retry-After": str(retry_after)},
        )
    _rate_state[ip] = (count + 1, window_start)


# ------------------------------------------------------------------
# REST authentication dependency
# ------------------------------------------------------------------


async def require_auth(request: Request, authorization: str = Header(None)) -> None:
    """Validate 'Bearer {token}' header.

    Raises HTTPException(401) with ErrorResponse body on failure.
    Also enforces rate limiting per client IP.
    """
    client_ip = request.client.host if request.client else None
    if client_ip is not None:
        _check_rate_limit(client_ip)

    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(
            status_code=401,
            detail={"error": "Invalid or missing token", "code": "unauthorized"},
        )

    token = authorization[len("Bearer "):]
    expected = load_or_create_token()
    if not secrets.compare_digest(token, expected):
        raise HTTPException(
            status_code=401,
            detail={"error": "Invalid or missing token", "code": "unauthorized"},
        )


# ------------------------------------------------------------------
# WebSocket token validation
# ------------------------------------------------------------------


def validate_ws_token(token: str | None) -> bool:
    """Check a query-param token for WebSocket connections. Returns True/False."""
    if not token:
        return False
    expected = load_or_create_token()
    return secrets.compare_digest(token, expected)


# ------------------------------------------------------------------
# Token rotation endpoint
# ------------------------------------------------------------------

auth_router = APIRouter(prefix="/api/v1/auth", tags=["auth"])


@auth_router.post("/rotate")
async def rotate_token_endpoint(request: Request, authorization: str = Header(None)):
    """Rotate the API token. Requires current valid token."""
    await require_auth(request, authorization)
    new_token = rotate_token()
    return {"token": new_token}
