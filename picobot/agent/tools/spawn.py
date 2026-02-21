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
            "Spawn a subagent to handle a task in the background. "
            "Use this for complex or time-consuming tasks that can run independently. "
            "The subagent will complete the task and log results when done."
        )

    @property
    def parameters(self) -> dict[str, Any]:
        return {
            "type": "object",
            "properties": {
                "task": {
                    "type": "string",
                    "description": "The task for the subagent to complete",
                },
                "label": {
                    "type": "string",
                    "description": "Optional short label for the task (for display)",
                },
            },
            "required": ["task"],
        }

    async def execute(self, task: str, label: str | None = None, **kwargs: Any) -> str:
        """Spawn a subagent to execute the given task."""
        if self._current_depth >= self._max_depth:
            return f"Error: Maximum sub-agent depth ({self._max_depth}) reached. Cannot spawn further sub-agents."
        return await self._manager.spawn(task=task, label=label, depth=self._current_depth + 1)
