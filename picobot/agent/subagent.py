"""Subagent manager for background task execution."""

import asyncio
import json
import uuid
from pathlib import Path
from typing import Any

from loguru import logger

from picobot.agent.tools.filesystem import ListDirTool, ReadFileTool, WriteFileTool
from picobot.agent.tools.knowledge import KBTool
from picobot.agent.tools.pathguard import PathGuard
from picobot.agent.tools.registry import ToolRegistry
from picobot.agent.tools.shell import ExecTool
from picobot.agent.tools.web import WebFetchTool, WebSearchTool
from picobot.providers.base import LLMProvider


class SubagentManager:
    """
    Manages background subagent execution.

    Subagents run in the background with isolated context and focused tools.
    Results are logged when complete.
    """

    def __init__(
        self,
        provider: LLMProvider,
        workspace: Path,
        model: str | None = None,
        brave_api_key: str | None = None,
        exec_config: Any = None,
        restrict_to_workspace: bool = False,
        allow_paths: list[str] | None = None,
        block_paths: list[str] | None = None,
    ):
        from picobot.config.schema import ExecToolConfig
        self.provider = provider
        self.workspace = workspace
        self.model = model or provider.get_default_model()
        self.brave_api_key = brave_api_key
        self.exec_config = exec_config or ExecToolConfig()
        self.restrict_to_workspace = restrict_to_workspace
        self.allow_paths = allow_paths or []
        self.block_paths = block_paths or []
        self._running_tasks: dict[str, asyncio.Task[None]] = {}

    async def spawn(self, task: str, label: str | None = None) -> str:
        """Spawn a subagent to execute a task in the background."""
        task_id = str(uuid.uuid4())[:8]
        display_label = label or task[:30] + ("..." if len(task) > 30 else "")

        bg_task = asyncio.create_task(
            self._run_subagent(task_id, task, display_label)
        )
        self._running_tasks[task_id] = bg_task
        bg_task.add_done_callback(lambda _: self._running_tasks.pop(task_id, None))

        logger.info(f"Spawned subagent [{task_id}]: {display_label}")
        return f"Subagent [{display_label}] started (id: {task_id}). Results will be logged when complete."

    async def _run_subagent(self, task_id: str, task: str, label: str) -> None:
        """Execute the subagent task."""
        logger.info(f"Subagent [{task_id}] starting: {label}")

        try:
            guard = PathGuard(
                workspace=self.workspace,
                restrict_to_workspace=self.restrict_to_workspace,
                allow_paths=self.allow_paths,
                block_paths=self.block_paths,
            )
            tools = ToolRegistry()
            tools.register(ReadFileTool(guard=guard))
            tools.register(WriteFileTool(guard=guard))
            tools.register(ListDirTool(guard=guard))
            tools.register(ExecTool(
                working_dir=str(self.workspace),
                timeout=self.exec_config.timeout,
                path_guard=guard,
            ))
            tools.register(WebSearchTool(api_key=self.brave_api_key))
            tools.register(WebFetchTool())
            tools.register(KBTool(workspace=self.workspace))

            system_prompt = self._build_subagent_prompt(task)
            messages: list[dict[str, Any]] = [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": task},
            ]

            max_iterations = 15
            iteration = 0
            final_result: str | None = None

            while iteration < max_iterations:
                iteration += 1
                response = await self.provider.chat(
                    messages=messages,
                    tools=tools.get_definitions(),
                    model=self.model,
                )

                if response.has_tool_calls:
                    tool_call_dicts = [
                        {
                            "id": tc.id,
                            "type": "function",
                            "function": {
                                "name": tc.name,
                                "arguments": json.dumps(tc.arguments),
                            },
                        }
                        for tc in response.tool_calls
                    ]
                    messages.append({
                        "role": "assistant",
                        "content": response.content or "",
                        "tool_calls": tool_call_dicts,
                    })

                    for tool_call in response.tool_calls:
                        result = await tools.execute(tool_call.name, tool_call.arguments)
                        messages.append({
                            "role": "tool",
                            "tool_call_id": tool_call.id,
                            "name": tool_call.name,
                            "content": result,
                        })
                else:
                    final_result = response.content
                    break

            if final_result is None:
                final_result = "Task completed but no final response was generated."

            logger.info(f"Subagent [{task_id}] completed: {final_result[:200]}")

        except Exception as e:
            logger.error(f"Subagent [{task_id}] failed: {e}")

    def _build_subagent_prompt(self, task: str) -> str:
        """Build a focused system prompt for the subagent."""
        return f"""# Subagent

You are a subagent spawned to complete a specific task.

## Your Task
{task}

## Rules
1. Stay focused - complete only the assigned task
2. Be concise but informative in your findings
3. Do not initiate conversations or take on side tasks

## Workspace
Your workspace is at: {self.workspace}

When done, provide a clear summary of your findings or actions."""

    def get_running_count(self) -> int:
        """Return the number of currently running subagents."""
        return len(self._running_tasks)
