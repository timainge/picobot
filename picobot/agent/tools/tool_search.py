"""Tool search for discovering and loading additional tools on demand."""

from __future__ import annotations

from typing import Any

from loguru import logger

from picobot.agent.tool_groups import ToolGroupRegistry
from picobot.agent.tools.base import Tool
from picobot.agent.tools.registry import ToolRegistry


class ToolSearchTool(Tool):
    """Search for additional tools and capabilities.

    Use when you need a tool that isn't in your current set.
    Matching tool groups are dynamically loaded into the active tool set.
    """

    def __init__(self, tool_group_registry: ToolGroupRegistry, tool_registry: ToolRegistry):
        self._tg_registry = tool_group_registry
        self._tool_registry = tool_registry
        self._loaded_groups: set[str] = set()  # paths of already-loaded groups

    @property
    def name(self) -> str:
        return "tool_search"

    @property
    def description(self) -> str:
        return (
            "Search for additional tools and capabilities. "
            "Use when you need a tool that isn't in your current set. "
            "Matching tool groups are automatically loaded."
        )

    @property
    def parameters(self) -> dict[str, Any]:
        return {
            "type": "object",
            "properties": {
                "query": {
                    "type": "string",
                    "description": "Search query describing what tools you need",
                },
                "top_k": {
                    "type": "integer",
                    "description": "Max tool groups to return (default 3)",
                },
            },
            "required": ["query"],
        }

    async def execute(self, query: str = "", top_k: int = 3, **kwargs: Any) -> str:
        """Search KB for tool groups and load matching ones."""
        if not query:
            return "Error: query is required"

        kb = self._tg_registry._kb
        fts_results = kb._search_fts(query, topic="tools")

        if not fts_results:
            return "No matching tool groups found."

        found_groups = 0
        loaded_count = 0
        lines = []

        for result in fts_results[:top_k]:
            path = result["path"]
            title = result["title"]
            descriptor = self._tg_registry.get(path)

            if descriptor is None:
                continue

            found_groups += 1
            tool_names = ", ".join(descriptor.tool_names) if descriptor.tool_names else "none listed"
            lines.append(f"- **{title}** (source: {descriptor.source}, tools: {tool_names})")

            if path not in self._loaded_groups:
                schemas = self._tg_registry.get_tool_schemas(descriptor)
                for schema in schemas:
                    func = schema.get("function", {})
                    tool_name = func.get("name", "")
                    if tool_name and not self._tool_registry.has(tool_name):
                        logger.info(f"Loaded tool '{tool_name}' from group '{title}'")

                self._loaded_groups.add(path)
                loaded_count += 1

            if descriptor.skill:
                lines.append(f"  Companion skill: {descriptor.skill} (load with read_file)")

        if not lines:
            return "No matching tool groups found."

        header = f"Found {found_groups} tool group(s)"
        if loaded_count > 0:
            header += f", loaded {loaded_count} new group(s)"
        header += ":"

        return header + "\n" + "\n".join(lines)
