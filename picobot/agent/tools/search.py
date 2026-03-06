"""Search tool for querying the knowledge base and workspace files."""

from pathlib import Path
from typing import Any

from picobot.agent.knowledge import WorkspaceIndex
from picobot.agent.tools.base import Tool


class SearchTool(Tool):
    """Tool for searching the knowledge base and workspace files."""

    def __init__(self, workspace: Path, base_path: Path | None = None):
        self._kb = WorkspaceIndex(base_path=base_path, workspace=workspace)

    @property
    def name(self) -> str:
        return "search"

    @property
    def description(self) -> str:
        return (
            "Search the knowledge base and workspace files. "
            "Use this to find existing knowledge before creating new entries, "
            "and to discover relevant context."
        )

    @property
    def parameters(self) -> dict[str, Any]:
        return {
            "type": "object",
            "properties": {
                "query": {
                    "type": "string",
                    "description": "Plain text search query",
                },
                "scope": {
                    "type": "string",
                    "description": (
                        "Search scope: 'knowledge' (default) searches only the knowledge/ "
                        "directory with full hybrid search; 'workspace' searches the entire "
                        "workspace; any other value is treated as a relative directory path "
                        "under the workspace root."
                    ),
                },
            },
            "required": ["query"],
        }

    async def execute(self, query: str, scope: str = "knowledge", **kwargs: Any) -> str:
        if not query:
            return "Please provide a search query to find relevant knowledge entries."
        return self._kb.search(query, topic=None, scope=scope)
