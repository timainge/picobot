"""Tool for checking and managing sub-agent status."""

import time
from typing import TYPE_CHECKING, Any

from picobot.agent.tools.base import Tool

if TYPE_CHECKING:
    from picobot.agent.subagent import SubagentManager


class CheckSubagentsTool(Tool):
    """Tool to list, check, and cancel spawned sub-agents."""

    def __init__(self, manager: "SubagentManager | None" = None, session_key: str = "cli:direct", registry: Any | None = None):
        self._manager = manager
        # Accept either manager (production) or bare registry (tests)
        if manager is not None:
            self._registry = manager.registry
        elif registry is not None:
            self._registry = registry
        else:
            raise ValueError("Either manager or registry must be provided")
        self._session_key = session_key

    @property
    def name(self) -> str:
        return "check_subagents"

    @property
    def description(self) -> str:
        return (
            "Manage spawned sub-agents. "
            "Actions: 'list' shows all sub-agents with status, "
            "'check' shows live details for a specific sub-agent (tool calls, iteration, files written), "
            "'cancel' stops a running sub-agent by ID."
        )

    @property
    def parameters(self) -> dict[str, Any]:
        return {
            "type": "object",
            "properties": {
                "action": {
                    "type": "string",
                    "enum": ["list", "check", "cancel"],
                    "description": "Action: 'list' all sub-agents, 'check' a specific one with live details, or 'cancel' a running one",
                },
                "id": {
                    "type": "string",
                    "description": "Sub-agent ID (required for 'check' and 'cancel' actions)",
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
        elif action == "cancel":
            return self._cancel(id)
        return f"Unknown action: {action}"

    def _list(self) -> str:
        """List all sub-agents for the current session."""
        entries = self._registry.get_status(self._session_key)
        if not entries:
            return "No sub-agents found."

        lines = []
        for e in entries:
            tid = e["id"]
            status = e["status"]
            depth_str = f" depth={e.get('depth', 0)}" if e.get("depth", 0) > 0 else ""

            # Add live state info for running sub-agents
            extra = ""
            if status == "running" and self._manager:
                state = self._manager.get_live_state(tid)
                if state:
                    iteration = state.get("iteration", "?")
                    max_iter = state.get("max_iterations", "?")
                    elapsed = round(time.monotonic() - state.get("spawned_mono", time.monotonic()))
                    extra = f" — iteration {iteration}/{max_iter}, {elapsed}s elapsed"

            lines.append(
                f"- [{tid}] {e['label']} — {status}{depth_str}{extra} (spawned: {e['spawned_at']})"
            )
        return "Sub-agents:\n" + "\n".join(lines)

    def _check(self, task_id: str | None) -> str:
        """Check status and result of a specific sub-agent with live details."""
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

                # Add live state for running sub-agents
                if self._manager:
                    state = self._manager.get_live_state(task_id)
                    if state:
                        iteration = state.get("iteration", 0)
                        max_iter = state.get("max_iterations", 15)
                        elapsed = round(time.monotonic() - state.get("spawned_mono", time.monotonic()))
                        last_activity_ago = round(time.monotonic() - state.get("last_activity", time.monotonic()))
                        parts.append(f"Progress: iteration {iteration}/{max_iter}")
                        parts.append(f"Elapsed: {elapsed}s")
                        parts.append(f"Last activity: {last_activity_ago}s ago")

                        tool_calls = state.get("tool_calls", [])
                        if tool_calls:
                            parts.append(f"Tool calls ({len(tool_calls)}):")
                            # Show last 10 tool calls to keep output manageable
                            shown = tool_calls[-10:] if len(tool_calls) > 10 else tool_calls
                            offset = len(tool_calls) - len(shown)
                            for i, tc in enumerate(shown):
                                idx = offset + i + 1
                                parts.append(f"  {idx}. {tc['tool']}({tc['args'][:100]}) → {tc['result'][:150]}")

                        files = state.get("files_written", [])
                        if files:
                            parts.append(f"Files written: {', '.join(files)}")

                if e["result"]:
                    parts.append(f"Result: {e['result']}")
                return "\n".join(parts)

        return f"Sub-agent '{task_id}' not found"

    def _cancel(self, task_id: str | None) -> str:
        """Cancel a running sub-agent."""
        if not task_id:
            return "Error: 'id' is required for cancel action"
        if self._manager is None:
            return "Error: cancel not available (no manager)"
        return self._manager.cancel(task_id)
