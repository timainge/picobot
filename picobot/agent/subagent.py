"""Subagent manager for background task execution."""

import asyncio
import json
import uuid
from pathlib import Path
from typing import Any, Callable

from loguru import logger

from picobot.agent.context import ContextBuilder
from picobot.agent.registry import SubagentRegistry
from picobot.agent.tools.browser import PLAYWRIGHT_AVAILABLE
from picobot.agent.tools.filesystem import EditFileTool, ListDirTool, ReadFileTool, WriteFileTool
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
    Results are tracked in a persistent registry and delivered to the parent on next turn.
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
        self.registry = SubagentRegistry()
        self._session_key: str = "cli:direct"
        self.on_complete: Callable[[str, str], None] | None = None  # (label, result) callback

    async def spawn(self, task: str, label: str | None = None) -> str:
        """Spawn a subagent to execute a task in the background."""
        task_id = str(uuid.uuid4())[:8]
        display_label = label or task[:30] + ("..." if len(task) > 30 else "")

        self.registry.register(task_id, display_label, task, self._session_key)

        bg_task = asyncio.create_task(
            self._run_subagent(task_id, task, display_label)
        )
        self._running_tasks[task_id] = bg_task
        bg_task.add_done_callback(lambda _: self._running_tasks.pop(task_id, None))

        logger.info(f"Spawned subagent [{task_id}]: {display_label}")
        return f"Subagent [{display_label}] started (id: {task_id}). Results will be delivered on your next turn."

    async def wait_all(self, timeout: float = 300) -> None:
        """Wait for all running sub-agents to complete (or timeout)."""
        if not self._running_tasks:
            return
        tasks = list(self._running_tasks.values())
        try:
            await asyncio.wait(tasks, timeout=timeout)
        except Exception:
            logger.debug("Error waiting for sub-agents")

    async def _run_subagent(self, task_id: str, task: str, label: str) -> None:
        """Execute the subagent task."""
        logger.info(f"Subagent [{task_id}] starting: {label}")
        browser_manager = None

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
            tools.register(EditFileTool(guard=guard))
            tools.register(ListDirTool(guard=guard))
            tools.register(ExecTool(
                working_dir=str(self.workspace),
                timeout=self.exec_config.timeout,
                path_guard=guard,
            ))
            tools.register(WebSearchTool(api_key=self.brave_api_key))
            tools.register(WebFetchTool())
            tools.register(KBTool(workspace=self.workspace))

            if PLAYWRIGHT_AVAILABLE:
                from picobot.agent.tools.browser import BrowserManager, BrowserTool
                browser_manager = BrowserManager()
                tools.register(BrowserTool(browser_manager))

            system_prompt = self._build_subagent_prompt()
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

            self.registry.complete(task_id, final_result)
            logger.info(f"Subagent [{task_id}] completed: {final_result[:200]}")

            if self.on_complete:
                self.on_complete(label, final_result)

        except Exception as e:
            self.registry.fail(task_id, str(e))
            logger.error(f"Subagent [{task_id}] failed: {e}")
        finally:
            if browser_manager is not None and browser_manager.is_launched:
                await browser_manager.close()

    _SUBAGENT_PREAMBLE = """# Sub-agent Mode

You are a sub-agent spawned by a parent picobot agent to complete a focused task. You have the same tools and capabilities as the parent agent, with these constraints:

- Stay focused on your assigned task — do not start unrelated work
- Do not schedule cron jobs or modify heartbeat tasks
- Do not spawn further sub-agents
- When done, provide a clear, concise summary of what you accomplished and any issues encountered
- Store important findings in the knowledge base (topic: projects or domains as appropriate)"""

    def _build_subagent_prompt(self) -> str:
        """Build a system prompt for the subagent using ContextBuilder parts."""
        ctx = ContextBuilder(self.workspace)

        parts = [self._SUBAGENT_PREAMBLE]

        # Core identity (workspace path, runtime info)
        parts.append(ctx._get_identity())

        # Bootstrap files (AGENTS.md, SOUL.md, USER.md, TOOLS.md)
        bootstrap = ctx._load_bootstrap_files()
        if bootstrap:
            parts.append(bootstrap)

        # Knowledge base context
        kb_context = ctx.knowledge.get_context_summary()
        if kb_context:
            parts.append(f"# Knowledge Base\n\n{kb_context}")

        # Always-loaded skills
        always_skills = ctx.skills.get_always_skills()
        if always_skills:
            always_content = ctx.skills.load_skills_for_context(always_skills)
            if always_content:
                parts.append(f"# Active Skills\n\n{always_content}")

        # Available skills summary
        skills_summary = ctx.skills.build_skills_summary()
        if skills_summary:
            parts.append(f"""# Skills

The following skills extend your capabilities. To use a skill, read its SKILL.md file using the read_file tool.
Skills with available="false" need dependencies installed first.

{skills_summary}""")

        return "\n\n---\n\n".join(parts)

    def get_running_count(self) -> int:
        """Return the number of currently running subagents."""
        return len(self._running_tasks)
