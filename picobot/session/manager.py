"""Session management for conversation history."""

import json
import uuid
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any

from loguru import logger

from picobot.utils.helpers import ensure_dir, safe_filename


@dataclass
class Session:
    """
    A conversation session.

    Stores messages in JSONL format for easy reading and persistence.
    """

    key: str  # channel:chat_id or episodic session ID
    messages: list[dict[str, Any]] = field(default_factory=list)
    created_at: datetime = field(default_factory=datetime.now)
    updated_at: datetime = field(default_factory=datetime.now)
    metadata: dict[str, Any] = field(default_factory=dict)

    def add_message(self, role: str, content: str, **kwargs: Any) -> None:
        """Add a message to the session."""
        msg = {
            "role": role,
            "content": content,
            "timestamp": datetime.now().isoformat(),
            **kwargs
        }
        self.messages.append(msg)
        self.updated_at = datetime.now()
        self.metadata["message_count"] = len(self.messages)

    def get_history(self, max_messages: int = 50) -> list[dict[str, Any]]:
        """
        Get message history for LLM context.

        Args:
            max_messages: Maximum messages to return.

        Returns:
            List of messages in LLM format.
        """
        # Get recent messages
        recent = self.messages[-max_messages:] if len(self.messages) > max_messages else self.messages

        # Convert to LLM format (just role and content)
        return [{"role": m["role"], "content": m["content"]} for m in recent]

    def clear(self) -> None:
        """Clear all messages in the session."""
        self.messages = []
        self.updated_at = datetime.now()


def generate_session_id() -> str:
    """Generate a new episodic session ID: UUID4 prefix + timestamp."""
    short_uuid = uuid.uuid4().hex[:8]
    ts = datetime.now().strftime("%Y%m%d-%H%M%S")
    return f"{short_uuid}-{ts}"


def trim_history(messages: list[dict[str, Any]], max_messages: int = 50) -> list[dict[str, Any]]:
    """
    Trim conversation messages with a sliding window.

    Always keeps the system message (index 0) + first user/assistant exchange
    + last N exchanges that fit within max_messages.

    Args:
        messages: Full message list (system + conversation).
        max_messages: Maximum total messages to keep.

    Returns:
        Trimmed message list.
    """
    if len(messages) <= max_messages:
        return messages

    # System message is always first
    system_msgs = []
    conversation = []
    for msg in messages:
        if msg.get("role") == "system" and not conversation:
            system_msgs.append(msg)
        else:
            conversation.append(msg)

    if not conversation:
        return messages

    # Keep first exchange (up to 2 messages: first user + first assistant)
    first_exchange = conversation[:2]

    # Budget for tail: max_messages minus system msgs minus first exchange
    tail_budget = max_messages - len(system_msgs) - len(first_exchange)
    if tail_budget <= 0:
        return system_msgs + first_exchange

    # Keep the most recent messages within budget
    remaining = conversation[2:]
    tail = remaining[-tail_budget:] if len(remaining) > tail_budget else remaining

    trimmed = system_msgs + first_exchange + tail
    if len(trimmed) < len(messages):
        logger.debug(f"Trimmed history: {len(messages)} -> {len(trimmed)} messages")
    return trimmed


class SessionManager:
    """
    Manages conversation sessions.

    Sessions are stored as JSONL files in the sessions directory.
    Supports episodic sessions — multiple session files per channel.
    """

    def __init__(self, workspace: Path, max_history_messages: int = 50):
        self.workspace = workspace
        self.sessions_dir = ensure_dir(Path.home() / ".picobot" / "sessions")
        self.max_history_messages = max_history_messages
        self._cache: dict[str, Session] = {}

    def _get_session_path(self, key: str) -> Path:
        """Get the file path for a session."""
        safe_key = safe_filename(key.replace(":", "_"))
        return self.sessions_dir / f"{safe_key}.jsonl"

    def get_or_create(self, key: str) -> Session:
        """
        Get an existing session or create a new one.

        Args:
            key: Session key (usually channel:chat_id or episodic ID).

        Returns:
            The session.
        """
        # Check cache
        if key in self._cache:
            return self._cache[key]

        # Try to load from disk
        session = self._load(key)
        if session is None:
            session = Session(
                key=key,
                metadata={
                    "start_time": datetime.now().isoformat(),
                    "message_count": 0,
                },
            )

        self._cache[key] = session
        return session

    def _load(self, key: str) -> Session | None:
        """Load a session from disk."""
        path = self._get_session_path(key)

        if not path.exists():
            return None

        try:
            messages = []
            metadata = {}
            created_at = None

            with open(path) as f:
                for line in f:
                    line = line.strip()
                    if not line:
                        continue

                    data = json.loads(line)

                    if data.get("_type") == "metadata":
                        metadata = data.get("metadata", {})
                        created_at = datetime.fromisoformat(data["created_at"]) if data.get("created_at") else None
                    else:
                        messages.append(data)

            return Session(
                key=key,
                messages=messages,
                created_at=created_at or datetime.now(),
                metadata=metadata
            )
        except Exception as e:
            logger.warning(f"Failed to load session {key}: {e}")
            return None

    def save(self, session: Session) -> None:
        """Save a session to disk, trimming history if needed."""
        # Trim history before saving
        if len(session.messages) > self.max_history_messages:
            session.messages = session.messages[-self.max_history_messages:]
            logger.debug(f"Trimmed session {session.key} to {self.max_history_messages} messages")

        path = self._get_session_path(session.key)

        with open(path, "w") as f:
            # Write metadata header
            metadata_line = {
                "_type": "metadata",
                "created_at": session.created_at.isoformat(),
                "updated_at": session.updated_at.isoformat(),
                "metadata": session.metadata
            }
            f.write(json.dumps(metadata_line) + "\n")

            # Write messages
            for msg in session.messages:
                f.write(json.dumps(msg) + "\n")

        self._cache[session.key] = session

    def delete(self, key: str) -> bool:
        """
        Delete a session.

        Args:
            key: Session key.

        Returns:
            True if deleted, False if not found.
        """
        # Remove from cache
        self._cache.pop(key, None)

        # Remove file
        path = self._get_session_path(key)
        if path.exists():
            path.unlink()
            return True
        return False

    def list_sessions(self, channel: str | None = None) -> list[dict[str, Any]]:
        """
        List all sessions, optionally filtering by channel prefix.

        Args:
            channel: Optional channel prefix to filter by (e.g. "cli").

        Returns:
            List of session info dicts sorted by updated_at descending.
        """
        sessions = []

        for path in self.sessions_dir.glob("*.jsonl"):
            try:
                # Read just the metadata line
                with open(path) as f:
                    first_line = f.readline().strip()
                    if first_line:
                        data = json.loads(first_line)
                        if data.get("_type") == "metadata":
                            key = path.stem.replace("_", ":")
                            if channel and not key.startswith(f"{channel}:"):
                                continue
                            sessions.append({
                                "key": key,
                                "created_at": data.get("created_at"),
                                "updated_at": data.get("updated_at"),
                                "metadata": data.get("metadata", {}),
                                "path": str(path)
                            })
            except Exception:
                continue

        return sorted(sessions, key=lambda x: x.get("updated_at", ""), reverse=True)

    def get_latest_session(self, channel: str = "cli") -> str | None:
        """
        Get the key of the most recently updated session for a channel.

        Args:
            channel: Channel prefix to filter by.

        Returns:
            Session key or None if no sessions exist.
        """
        sessions = self.list_sessions(channel=channel)
        if sessions:
            return sessions[0]["key"]
        return None
