"""Knowledge base tool for structured agent memory."""

from pathlib import Path
from typing import Any

from picobot.agent.knowledge import KnowledgeBase
from picobot.agent.tools.base import Tool


class KBTool(Tool):
    """Tool for interacting with the structured knowledge base."""

    def __init__(self, workspace: Path, base_path: Path | None = None):
        self._kb = KnowledgeBase(base_path=base_path, workspace=workspace)

    @property
    def name(self) -> str:
        return "kb"

    @property
    def description(self) -> str:
        return (
            "Structured knowledge base for persistent memory. "
            "Actions: search (find entries), read (read an entry by path), "
            "store (save new knowledge — always search first to avoid duplicates), "
            "topics (list available topics), "
            "sync (sync KB with configured git remote)."
        )

    @property
    def parameters(self) -> dict[str, Any]:
        return {
            "type": "object",
            "properties": {
                "action": {
                    "type": "string",
                    "enum": ["read", "store", "search", "topics", "sync"],
                    "description": "Action to perform",
                },
                "path": {
                    "type": "string",
                    "description": "Relative path to read (for read action). Must include the topic prefix, e.g. 'projects/my-entry.md'",
                },
                "topic": {
                    "type": "string",
                    "description": "Topic to store in or scope search to (self, user, projects, domains, journal)",
                },
                "title": {
                    "type": "string",
                    "description": "Entry title (for store action)",
                },
                "content": {
                    "type": "string",
                    "description": "Entry content (for store action)",
                },
                "tags": {
                    "type": "array",
                    "items": {"type": "string"},
                    "description": "Tags for the entry (for store action)",
                },
                "query": {
                    "type": "string",
                    "description": "Search query — plain text keywords (for search action). Do NOT use prefixes like 'tag:' or 'title:'; just pass natural language terms",
                },
            },
            "required": ["action"],
        }

    async def execute(
        self,
        action: str,
        path: str = "",
        topic: str = "",
        title: str = "",
        content: str = "",
        tags: list[str] | None = None,
        query: str = "",
        **kwargs: Any,
    ) -> str:
        _deprecation = "Note: the `kb` tool is deprecated. Use `search` for queries and file tools (write_file, read_file, edit_file) for read/write."

        if action == "read":
            if not path:
                return f"{_deprecation}\nError: path is required for read action"
            result = self._kb.read(path)
            if not result:
                return f"{_deprecation}\n(File exists but is empty: {path})"
            return f"{_deprecation}\n{result}"

        elif action == "store":
            if not topic:
                return f"{_deprecation}\nError: topic is required for store action"
            if not title:
                return f"{_deprecation}\nError: title is required for store action"
            if not content:
                return f"{_deprecation}\nError: content is required for store action"
            return f"{_deprecation}\n{self._kb.store(topic, title, content, tags)}"

        elif action == "search":
            if not query:
                return f"{_deprecation}\nError: query is required for search action"
            return f"{_deprecation}\n{self._kb.search(query, topic=topic or None)}"

        elif action == "topics":
            return f"{_deprecation}\n{self._kb.topics()}"

        elif action == "sync":
            return f"{_deprecation}\n{self._kb.sync()}"

        return f"{_deprecation}\nUnknown action: {action}. Use: read, store, search, topics, sync"
