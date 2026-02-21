"""Subagent registry: tracks spawned sub-agents and their results."""

import json
from datetime import datetime, timezone
from pathlib import Path

from loguru import logger

REGISTRY_DIR = Path.home() / ".picobot" / "data" / "subagents"


class SubagentRegistry:
    """File-based registry for sub-agent state and results."""

    def __init__(self, registry_dir: Path = REGISTRY_DIR):
        self.registry_dir = registry_dir
        self.registry_dir.mkdir(parents=True, exist_ok=True)
        self._path = self.registry_dir / "registry.json"

    def _load(self) -> list[dict]:
        if not self._path.exists():
            return []
        try:
            return json.loads(self._path.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError):
            logger.debug("Failed to read subagent registry, starting fresh")
            return []

    def _save(self, entries: list[dict]) -> None:
        self._path.write_text(json.dumps(entries, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    def register(self, task_id: str, label: str, task: str, parent_session: str, depth: int = 0) -> None:
        """Record a newly spawned sub-agent."""
        entries = self._load()
        entries.append({
            "id": task_id,
            "label": label,
            "task": task,
            "parent_session": parent_session,
            "status": "running",
            "result": None,
            "depth": depth,
            "spawned_at": datetime.now(timezone.utc).isoformat(),
            "completed_at": None,
            "delivered": False,
        })
        self._save(entries)

    def complete(self, task_id: str, result: str) -> None:
        """Mark a sub-agent as completed with its result."""
        entries = self._load()
        for entry in entries:
            if entry["id"] == task_id:
                entry["status"] = "completed"
                entry["result"] = result[:2000]
                entry["completed_at"] = datetime.now(timezone.utc).isoformat()
                break
        self._save(entries)

    def fail(self, task_id: str, error: str) -> None:
        """Mark a sub-agent as failed."""
        entries = self._load()
        for entry in entries:
            if entry["id"] == task_id:
                entry["status"] = "failed"
                entry["result"] = f"Error: {error[:2000]}"
                entry["completed_at"] = datetime.now(timezone.utc).isoformat()
                break
        self._save(entries)

    def get_pending_results(self, session_key: str) -> list[dict]:
        """Get completed but undelivered results for a session."""
        entries = self._load()
        return [
            e for e in entries
            if e["parent_session"] == session_key
            and e["status"] in ("completed", "failed")
            and not e["delivered"]
        ]

    def mark_delivered(self, task_ids: list[str]) -> None:
        """Mark results as delivered to the parent agent."""
        entries = self._load()
        id_set = set(task_ids)
        for entry in entries:
            if entry["id"] in id_set:
                entry["delivered"] = True
        self._save(entries)

    def get_status(self, session_key: str | None = None) -> list[dict]:
        """Get all sub-agent entries, optionally filtered by session."""
        entries = self._load()
        if session_key:
            return [e for e in entries if e["parent_session"] == session_key]
        return entries
