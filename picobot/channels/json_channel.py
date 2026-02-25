"""JSON-over-stdio (NDJSON) channel for picobot.

Protocol: newline-delimited JSON on stdin/stdout.

Input messages (stdin -> picobot):
  {"type": "message", "content": "...", "session": "optional-id",
   "attachments": [{"type": "text", "name": "file.csv", "content": "..."}]}
  {"type": "ping"}
  {"type": "shutdown"}

Output messages (picobot -> stdout):
  {"type": "ready"}
  {"type": "response", "content": "...", "session": "..."}
  {"type": "progress", "event": "tool_call_start"|"tool_call_done"|"text_delta", ...}
  {"type": "error", "message": "...", "code": "..."}
  {"type": "pong"}

Usage (will be wired via CLI):
  picobot agent --json  ->  JsonChannel(agent_loop, stream=True).run()
"""

import asyncio
import json
import sys
from typing import Any

from loguru import logger

from picobot.agent.events import (
    LoopEvent,
    ReasoningDelta,
    TextDelta,
    ToolCallDone,
    ToolCallStart,
)
from picobot.agent.loop import AgentLoop


def _event_to_progress(event: LoopEvent) -> dict[str, Any]:
    """Convert a LoopEvent to a progress output dict."""
    if isinstance(event, ToolCallStart):
        return {
            "type": "progress",
            "event": "tool_call_start",
            "tool": event.name,
            "args": event.arguments,
        }
    if isinstance(event, ToolCallDone):
        preview = event.result[:200] if event.result else ""
        return {
            "type": "progress",
            "event": "tool_call_done",
            "tool": event.name,
            "result_preview": preview,
        }
    if isinstance(event, TextDelta):
        return {
            "type": "progress",
            "event": "text_delta",
            "text": event.text,
        }
    if isinstance(event, ReasoningDelta):
        return {
            "type": "progress",
            "event": "reasoning_delta",
            "text": event.text,
        }
    return {"type": "progress", "event": "unknown"}


def _format_attachments(attachments: list[dict[str, Any]]) -> str:
    """Format text attachments as context blocks to prepend to a message."""
    parts = []
    for att in attachments:
        if att.get("type") == "text":
            name = att.get("name", "attachment")
            content = att.get("content", "")
            parts.append(f"[Attachment: {name}]\n{content}\n[/Attachment]")
    return "\n\n".join(parts)


class JsonChannel:
    """NDJSON channel: reads JSON lines from stdin, processes via AgentLoop,
    writes JSON lines to stdout.

    Args:
        agent_loop: The AgentLoop instance to process messages through.
        stream: If True, emit progress events (text_delta, tool_call_start, etc.)
                during message processing.
    """

    def __init__(self, agent_loop: AgentLoop, stream: bool = False):
        self.loop = agent_loop
        self.stream = stream

    async def run(self) -> None:
        """Main loop: read NDJSON from stdin, process, write NDJSON to stdout."""
        self._emit({"type": "ready"})

        async for line in self._read_stdin():
            line = line.strip()
            if not line:
                continue

            try:
                msg = json.loads(line)
            except json.JSONDecodeError as exc:
                self._emit({
                    "type": "error",
                    "message": f"Invalid JSON: {exc}",
                    "code": "parse_error",
                })
                continue

            msg_type = msg.get("type")
            if msg_type == "message":
                await self._handle_message(msg)
            elif msg_type == "ping":
                self._emit({"type": "pong"})
            elif msg_type == "shutdown":
                break
            else:
                self._emit({
                    "type": "error",
                    "message": f"Unknown message type: {msg_type}",
                    "code": "unknown_type",
                })

    def _emit(self, obj: dict[str, Any]) -> None:
        """Write a JSON line to stdout and flush immediately."""
        sys.stdout.write(json.dumps(obj, ensure_ascii=False) + "\n")
        sys.stdout.flush()

    async def _read_stdin(self):
        """Async generator that yields lines from stdin without blocking."""
        loop = asyncio.get_event_loop()
        reader = asyncio.StreamReader()
        protocol = asyncio.StreamReaderProtocol(reader)
        await loop.connect_read_pipe(lambda: protocol, sys.stdin)

        while True:
            line_bytes = await reader.readline()
            if not line_bytes:
                break
            yield line_bytes.decode("utf-8", errors="replace")

    async def _handle_message(self, msg: dict[str, Any]) -> None:
        """Process a message through the agent loop and emit the response."""
        content = msg.get("content", "")
        session = msg.get("session")
        session_key = f"json:{session}" if session else "json:default"

        # Prepend text attachments as context blocks
        attachments = msg.get("attachments")
        if attachments:
            prefix = _format_attachments(attachments)
            if prefix:
                content = f"{prefix}\n\n{content}"

        # Set up event callback for streaming progress
        on_event = None
        if self.stream:
            async def on_event(event: LoopEvent) -> None:
                self._emit(_event_to_progress(event))

        try:
            result = await self.loop.process_direct(
                content,
                session_key=session_key,
                on_event=on_event,
            )
            self._emit({
                "type": "response",
                "content": str(result),
                "session": session,
            })
        except Exception:
            logger.exception("Error processing message")
            self._emit({
                "type": "error",
                "message": "Internal error while processing message",
                "code": "agent_error",
            })
