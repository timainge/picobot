"""Blocking wait tool for sub-agent completion."""

import asyncio
from typing import TYPE_CHECKING, Any

from picobot.agent.tools.base import Tool

if TYPE_CHECKING:
    from picobot.agent.subagent import SubagentManager


class WaitForSubagentsTool(Tool):
    """Block until running sub-agents complete. Zero token cost while waiting."""

    def __init__(self, manager: "SubagentManager", session_key: str = "cli:direct"):
        self._manager = manager
        self._session_key = session_key

    @property
    def name(self) -> str:
        return "wait_for_subagents"

    @property
    def description(self) -> str:
        return (
            "Block until background sub-agents finish and return their results. "
            "This costs zero tokens while waiting — use it instead of polling "
            "check_subagents in a loop. Optionally wait for specific sub-agent IDs, "
            "or wait for all running sub-agents by default."
        )

    @property
    def parameters(self) -> dict[str, Any]:
        return {
            "type": "object",
            "properties": {
                "ids": {
                    "type": "array",
                    "items": {"type": "string"},
                    "description": "Optional list of sub-agent IDs to wait for. If omitted, waits for all running sub-agents.",
                },
                "timeout": {
                    "type": "integer",
                    "description": "Maximum seconds to wait (default: 120).",
                },
            },
        }

    async def execute(self, ids: list[str] | None = None, timeout: int = 120, **kwargs: Any) -> str:
        """Block until sub-agents complete, then return their results."""
        running = self._manager._running_tasks

        if not running:
            # Nothing running — return any pending results from registry
            return self._format_results()

        # Select tasks to wait for
        if ids:
            tasks = {tid: t for tid, t in running.items() if tid in ids}
            if not tasks:
                return f"No running sub-agents found with ids: {ids}. " + self._format_results()
        else:
            tasks = dict(running)

        # Block until all selected tasks complete or timeout
        try:
            await asyncio.wait(
                list(tasks.values()),
                timeout=timeout,
            )
        except Exception:
            pass  # Tasks may have been cancelled or errored — results are in registry

        # Check if any are still running after timeout
        still_running = [tid for tid in tasks if tid in self._manager._running_tasks]
        if still_running:
            timeout_msg = f"\nNote: {len(still_running)} sub-agent(s) still running after {timeout}s timeout: {still_running}"
        else:
            timeout_msg = ""

        return self._format_results() + timeout_msg

    def _format_results(self) -> str:
        """Format completed sub-agent results from the registry."""
        entries = self._manager.registry.get_status(self._session_key)
        if not entries:
            return "No sub-agents found."

        parts = []
        for e in entries:
            status = e["status"]
            header = f"[{e['id']}] {e['label']} — {status}"
            if status == "completed" and e.get("result"):
                parts.append(f"{header}\nResult: {e['result']}")
            elif status == "failed" and e.get("result"):
                parts.append(f"{header}\nError: {e['result']}")
            else:
                parts.append(header)

        return "Sub-agent results:\n\n" + "\n\n".join(parts)
