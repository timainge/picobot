"""WebSocket handler for conversation and observation.

Handles two concerns over a single WebSocket connection:
1. **Conversation** — send messages to the agent, receive streaming events
2. **Observation** — subscribe to internal event bus topics for real-time state
"""

from __future__ import annotations

import asyncio
import uuid

from fastapi import WebSocket, WebSocketDisconnect
from loguru import logger

from picobot.agent.events import (
    LoopEvent,
    ReasoningDelta,
    TextDelta,
    ToolCallDone,
    ToolCallStart,
)
from picobot.api.auth import validate_ws_token

# Track in-progress agent calls per session to prevent concurrent turns
_active_sessions: dict[str, asyncio.Task] = {}


async def websocket_handler(
    websocket: WebSocket,
    token: str | None = None,
    session: str | None = None,
    observe: str | None = None,
) -> None:
    """Main WebSocket endpoint.

    Query params:
        token   — bearer token (required)
        session — session key for conversation (optional; auto-created on first message)
        observe — comma-separated event bus topics (optional)
    """
    # 1. Auth
    if not validate_ws_token(token):
        await websocket.close(code=4001, reason="unauthorized")
        return

    await websocket.accept()

    # 2. Resolve services from app.state
    app = websocket.app
    agent_loop = app.state.agent_loop
    session_manager = app.state.session_manager
    event_bus = app.state.event_bus

    # 3. Session setup
    session_key = session
    if session_key:
        session_manager.get_or_create(session_key)
        await websocket.send_json({"type": "session_started", "session": session_key})

    # 4. Observation subscriptions
    observe_topics = [t.strip() for t in observe.split(",") if t.strip()] if observe else []
    obs_queue = event_bus.subscribe(observe_topics) if observe_topics else None

    # 5. Run read + observe loops concurrently
    read_task = asyncio.create_task(_read_loop(websocket, agent_loop, session_manager, event_bus, session_key, obs_queue))
    observe_task = asyncio.create_task(_observe_loop(websocket, obs_queue)) if obs_queue else None

    try:
        tasks = [read_task]
        if observe_task:
            tasks.append(observe_task)
        done, pending = await asyncio.wait(tasks, return_when=asyncio.FIRST_COMPLETED)
        for t in pending:
            t.cancel()
    except Exception:
        logger.exception("WebSocket handler error")
    finally:
        if obs_queue:
            event_bus.unsubscribe(obs_queue)
        # Clean up any active session task for this connection's session
        if session_key and session_key in _active_sessions:
            task = _active_sessions.pop(session_key, None)
            if task and not task.done():
                task.cancel()


async def _read_loop(
    websocket: WebSocket,
    agent_loop,
    session_manager,
    event_bus,
    session_key: str | None,
    obs_queue: asyncio.Queue | None,
) -> None:
    """Read client messages, dispatch to agent or handle control messages."""
    try:
        while True:
            data = await websocket.receive_json()
            msg_type = data.get("type")

            if msg_type == "ping":
                await websocket.send_json({"type": "pong"})

            elif msg_type == "message":
                content = data.get("content", "")
                # Auto-create session if none exists
                if session_key is None:
                    session_key = f"ws:{uuid.uuid4().hex[:8]}"
                    session_manager.get_or_create(session_key)
                    await websocket.send_json({"type": "session_started", "session": session_key})

                # Check for concurrent processing
                if session_key in _active_sessions and not _active_sessions[session_key].done():
                    await websocket.send_json({"type": "error", "code": "session_busy"})
                    continue

                # Process message
                task = asyncio.create_task(
                    _process_message(websocket, agent_loop, content, session_key)
                )
                _active_sessions[session_key] = task

            elif msg_type == "cancel":
                if session_key and session_key in _active_sessions:
                    task = _active_sessions.get(session_key)
                    if task and not task.done():
                        task.cancel()

            elif msg_type == "subscribe":
                topics = data.get("topics", [])
                if topics and event_bus and obs_queue:
                    for topic in topics:
                        if topic not in event_bus._subscribers:
                            event_bus._subscribers[topic] = set()
                        event_bus._subscribers[topic].add(obs_queue)

            elif msg_type == "unsubscribe":
                topics = data.get("topics", [])
                if event_bus and obs_queue:
                    event_bus.unsubscribe(obs_queue, topics if topics else None)

    except WebSocketDisconnect:
        pass
    except Exception:
        logger.exception("WebSocket read loop error")


async def _observe_loop(websocket: WebSocket, queue: asyncio.Queue | None) -> None:
    """Forward event bus events to the WebSocket client."""
    if not queue:
        return
    try:
        while True:
            envelope = await queue.get()
            await websocket.send_json({
                "type": "observe",
                "topic": envelope["topic"],
                "data": envelope["data"],
                "ts": envelope.get("ts"),
            })
    except WebSocketDisconnect:
        pass
    except asyncio.CancelledError:
        pass
    except Exception:
        logger.exception("WebSocket observe loop error")


async def _process_message(
    websocket: WebSocket,
    agent_loop,
    content: str,
    session_key: str,
) -> None:
    """Run process_direct with streaming events forwarded to the WebSocket."""

    async def stream_callback(event: LoopEvent) -> None:
        try:
            if isinstance(event, TextDelta):
                await websocket.send_json({"type": "text_delta", "text": event.text})
            elif isinstance(event, ReasoningDelta):
                await websocket.send_json({"type": "reasoning_delta", "text": event.text})
            elif isinstance(event, ToolCallStart):
                await websocket.send_json({
                    "type": "tool_start",
                    "id": event.id,
                    "tool": event.name,
                    "args": event.arguments,
                })
            elif isinstance(event, ToolCallDone):
                await websocket.send_json({
                    "type": "tool_done",
                    "id": event.id,
                    "tool": event.name,
                    "result_preview": event.result[:500] if event.result else "",
                })
        except WebSocketDisconnect:
            pass

    try:
        result = await agent_loop.process_direct(
            content,
            session_key=session_key,
            on_event=stream_callback,
        )
        await websocket.send_json({
            "type": "response",
            "content": result,
            "session": session_key,
        })
    except asyncio.CancelledError:
        await websocket.send_json({"type": "cancelled", "session": session_key})
    except Exception:
        logger.exception("Error processing WebSocket message")
        try:
            await websocket.send_json({
                "type": "error",
                "code": "agent_error",
                "message": "Internal error while processing message",
            })
        except WebSocketDisconnect:
            pass
    finally:
        _active_sessions.pop(session_key, None)
