"""Tool for checking sub-agent status."""

from typing import TYPE_CHECKING, Any

from picobot.agent.tools.base import Tool

if TYPE_CHECKING:
    from picobot.agent.registry import SubagentRegistry


class CheckSubagentsTool(Tool):
    """Tool to list and check status of spawned sub-agents."""

    def __init__(self, registry: "SubagentRegistry", session_key: str = "cli:direct"):
        self._registry = registry
        self._session_key = session_key

    @property
    def name(self) -> str:
        return "check_subagents"

    @property
    def description(self) -> str:
        return (
            "Check status of spawned sub-agents. "
            "Actions: 'list' shows all sub-agents with status, "
            "'check' shows details for a specific sub-agent by ID."
        )

    @property
    def parameters(self) -> dict[str, Any]:
        return {
            "type": "object",
            "properties": {
                "action": {
                    "type": "string",
                    "enum": ["list", "check"],
                    "description": "Action: 'list' all sub-agents or 'check' a specific one",
                },
                "id": {
                    "type": "string",
                    "description": "Sub-agent ID (required for 'check' action)",
                },
            },
            "required": ["action"],
        }

    async def execute(self, action: str, id: str | None = None, **kwargs: Any) -> str:
        """Execute the check_subagents tool."""
        if action == "list":
            return self._list()
        elif action == "check":
            return self._check(id)
        return f"Unknown action: {action}"

    def _list(self) -> str:
        """List all sub-agents for the current session."""
        entries = self._registry.get_status(self._session_key)
        if not entries:
            return "No sub-agents found."

        lines = []
        for e in entries:
            depth_str = f" depth={e.get('depth', 0)}" if e.get("depth", 0) > 0 else ""
            lines.append(
                f"- [{e['id']}] {e['label']} — {e['status']}{depth_str} (spawned: {e['spawned_at']})"
            )
        return "Sub-agents:\n" + "\n".join(lines)

    def _check(self, task_id: str | None) -> str:
        """Check status and result of a specific sub-agent."""
        if not task_id:
            return "Error: 'id' is required for check action"

        entries = self._registry.get_status()
        for e in entries:
            if e["id"] == task_id:
                parts = [
                    f"ID: {e['id']}",
                    f"Label: {e['label']}",
                    f"Status: {e['status']}",
                    f"Depth: {e.get('depth', 0)}",
                    f"Spawned: {e['spawned_at']}",
                ]
                if e["completed_at"]:
                    parts.append(f"Completed: {e['completed_at']}")
                if e["result"]:
                    parts.append(f"Result: {e['result']}")
                return "\n".join(parts)

        return f"Sub-agent '{task_id}' not found"
