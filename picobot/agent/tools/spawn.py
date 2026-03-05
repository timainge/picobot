"""Spawn tool for creating background subagents."""

from typing import TYPE_CHECKING, Any

from picobot.agent.tools.base import Tool

if TYPE_CHECKING:
    from picobot.agent.subagent import SubagentManager


class SpawnTool(Tool):
    """Tool to spawn a subagent for background task execution."""

    def __init__(self, manager: "SubagentManager", current_depth: int = 0, max_depth: int = 2):
        self._manager = manager
        self._current_depth = current_depth
        self._max_depth = max_depth

    @property
    def name(self) -> str:
        return "spawn"

    @property
    def description(self) -> str:
        return (
            "Spawn a sub-agent to handle a task in the background. "
            "The sub-agent has no context from your conversation — the task string "
            "is ALL it receives. Write specific instructions: exact file paths to "
            "read/write, expected output format, and success criteria. "
            "After spawning, continue with your own work. Results will appear "
            "in your conversation when the sub-agent finishes. Use wait_for_subagents "
            "to block if you need results before proceeding, or check_subagents to "
            "inspect progress."
        )

    @property
    def parameters(self) -> dict[str, Any]:
        return {
            "type": "object",
            "properties": {
                "task": {
                    "type": "string",
                    "description": "The task for the subagent to complete. Be specific: include file paths, output format, and success criteria.",
                },
                "label": {
                    "type": "string",
                    "description": "Short label for display in status checks and notifications.",
                },
                "expected_duration": {
                    "type": "integer",
                    "description": "Estimated seconds to complete. You'll be nudged if the sub-agent is still running after this.",
                },
                "timeout": {
                    "type": "integer",
                    "description": "Hard timeout in seconds. The sub-agent will be cancelled if it exceeds this.",
                },
                "tools": {
                    "type": "array",
                    "items": {"type": "string"},
                    "description": "Extra tools beyond the core set (read_file, write_file, edit_file, list_dir, exec). Options: web_search, web_fetch, kb, tool_search. Omit for core-only.",
                },
            },
            "required": ["task"],
        }

    async def execute(self, task: str, label: str | None = None, expected_duration: int | None = None, timeout: int | None = None, tools: list[str] | None = None, **kwargs: Any) -> str:
        """Spawn a subagent to execute the given task."""
        if self._current_depth >= self._max_depth:
            return f"Error: Maximum sub-agent depth ({self._max_depth}) reached. Cannot spawn further sub-agents."
        return await self._manager.spawn(
            task=task,
            label=label,
            depth=self._current_depth + 1,
            expected_duration=expected_duration,
            timeout=timeout,
            extra_tools=tools,
        )
