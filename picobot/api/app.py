"""FastAPI application factory for the picobot universal API."""

from __future__ import annotations

from typing import TYPE_CHECKING

from fastapi import Depends, FastAPI

from picobot.api.auth import auth_router, require_auth
from picobot.api.routes import router as api_router
from picobot.api.websocket import websocket_handler

if TYPE_CHECKING:
    from picobot.agent.knowledge import WorkspaceIndex
    from picobot.agent.loop import AgentLoop
    from picobot.api.events import EventBus
    from picobot.config.schema import Config
    from picobot.cron.service import CronService
    from picobot.session.manager import SessionManager


def create_api_app(
    agent_loop: AgentLoop,
    session_manager: SessionManager,
    cron_service: CronService | None,
    kb: WorkspaceIndex,
    event_bus: EventBus,
    config: Config,
    *,
    no_auth: bool = False,
) -> FastAPI:
    """Create the universal API FastAPI application.

    Args:
        agent_loop: The agent loop instance for processing messages.
        session_manager: Session manager for conversation state.
        cron_service: Cron service (may be None if not running).
        kb: Knowledge base instance.
        event_bus: Event bus for real-time observation.
        config: Application config.
        no_auth: If True, skip authentication (development only).
    """
    app = FastAPI(title="picobot", version="1.0.0")

    # Attach services to app.state for route handlers
    app.state.agent_loop = agent_loop
    app.state.session_manager = session_manager
    app.state.cron_service = cron_service
    app.state.kb = kb
    app.state.event_bus = event_bus
    app.state.config = config

    # Mount REST routes (with auth dependency unless disabled)
    if no_auth:
        app.include_router(api_router)
        app.include_router(auth_router)
    else:
        app.include_router(api_router, dependencies=[Depends(require_auth)])
        app.include_router(auth_router, dependencies=[Depends(require_auth)])

    # Mount WebSocket endpoint (auth handled internally via query param)
    app.add_api_websocket_route("/ws", websocket_handler)

    return app
