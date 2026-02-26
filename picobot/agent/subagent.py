"""Subagent manager for background task execution."""

import asyncio
import json
import re
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable

from loguru import logger

from picobot.agent.context import ContextBuilder
from picobot.agent.knowledge import KnowledgeBase
from picobot.agent.registry import SubagentRegistry
from picobot.agent.tool_groups import ToolGroupRegistry
from picobot.agent.tools.browser import PLAYWRIGHT_AVAILABLE
from picobot.agent.tools.filesystem import EditFileTool, ListDirTool, ReadFileTool, WriteFileTool
from picobot.agent.tools.knowledge import KBTool
from picobot.agent.tools.pathguard import PathGuard
from picobot.agent.tools.registry import ToolRegistry
from picobot.agent.tools.shell import ExecTool
from picobot.agent.tools.tool_search import ToolSearchTool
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
        max_depth: int = 2,
        mcp_manager: object | None = None,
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
        self.max_depth = max_depth
        self.mcp_manager = mcp_manager  # Shared MCPClientManager from parent
        self._running_tasks: dict[str, asyncio.Task[None]] = {}
        self.registry = SubagentRegistry()
        self._session_key: str = "cli:direct"
        self.on_complete: Callable[[str, str], None] | None = None  # (label, result) callback

    async def spawn(self, task: str, label: str | None = None, depth: int = 1) -> str:
        """Spawn a subagent to execute a task in the background."""
        task_id = str(uuid.uuid4())[:8]
        display_label = label or task[:30] + ("..." if len(task) > 30 else "")

        self.registry.register(task_id, display_label, task, self._session_key, depth=depth)

        # Anchor the sub-agent in TODO.md
        self._add_todo_anchor(task_id, display_label)

        bg_task = asyncio.create_task(
            self._run_subagent(task_id, task, display_label, depth)
        )
        self._running_tasks[task_id] = bg_task
        bg_task.add_done_callback(lambda _: self._running_tasks.pop(task_id, None))

        logger.info(f"Spawned subagent [{task_id}] at depth {depth}: {display_label}")
        return f"Subagent [{display_label}] started (id: {task_id}, depth: {depth}). Results will be delivered on your next turn."

    async def wait_all(self, timeout: float = 300) -> None:
        """Wait for all running sub-agents to complete (or timeout)."""
        if not self._running_tasks:
            return
        tasks = list(self._running_tasks.values())
        try:
            await asyncio.wait(tasks, timeout=timeout)
        except Exception:
            logger.debug("Error waiting for sub-agents")

    async def _run_subagent(self, task_id: str, task: str, label: str, depth: int) -> None:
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

            # Tool search — sub-agents get their own registry (loaded tools stay local)
            # but share the parent's MCP connections
            kb = KnowledgeBase(workspace=self.workspace)
            tg_registry = ToolGroupRegistry(kb, mcp_manager=self.mcp_manager)
            tools.register(ToolSearchTool(
                tool_group_registry=tg_registry,
                tool_registry=tools,  # sub-agent's own registry, not parent's
                mcp_manager=self.mcp_manager,
            ))

            if PLAYWRIGHT_AVAILABLE:
                from picobot.agent.tools.browser import BrowserManager, BrowserTool
                browser_manager = BrowserManager()
                tools.register(BrowserTool(browser_manager))

            # Sub-agents at depth < max_depth get the spawn tool (can nest further)
            if depth < self.max_depth:
                from picobot.agent.tools.spawn import SpawnTool
                tools.register(SpawnTool(
                    manager=self,
                    current_depth=depth,
                    max_depth=self.max_depth,
                ))

            system_prompt = self._build_subagent_prompt(depth)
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
            self._update_todo_anchor(task_id, label, "completed", final_result)
            logger.info(f"Subagent [{task_id}] completed: {final_result[:200]}")

            if self.on_complete:
                self.on_complete(label, final_result)

        except Exception as e:
            self.registry.fail(task_id, str(e))
            self._update_todo_anchor(task_id, label, "failed", str(e))
            logger.error(f"Subagent [{task_id}] failed: {e}")
        finally:
            if browser_manager is not None and browser_manager.is_launched:
                await browser_manager.close()

    _SUBAGENT_PREAMBLE = """# Sub-agent Mode

You are a sub-agent spawned by a parent picobot agent to complete a focused task. You have the same tools and capabilities as the parent agent, with these constraints:

- Stay focused on your assigned task — do not start unrelated work
- Do not schedule cron jobs or modify heartbeat tasks
- When done, provide a clear, concise summary of what you accomplished and any issues encountered
- Store important findings in the knowledge base (topic: projects or domains as appropriate)"""

    _SUBAGENT_PREAMBLE_LEAF = """# Sub-agent Mode (depth {depth}/{max_depth})

You are a sub-agent spawned by a parent picobot agent to complete a focused task. You have the same tools and capabilities as the parent agent, with these constraints:

- Stay focused on your assigned task — do not start unrelated work
- Do not schedule cron jobs or modify heartbeat tasks
- Do not spawn further sub-agents (maximum nesting depth reached)
- When done, provide a clear, concise summary of what you accomplished and any issues encountered
- Store important findings in the knowledge base (topic: projects or domains as appropriate)"""

    _SUBAGENT_PREAMBLE_WITH_SPAWN = """# Sub-agent Mode (depth {depth}/{max_depth})

You are a sub-agent spawned by a parent picobot agent to complete a focused task. You have the same tools and capabilities as the parent agent, with these constraints:

- Stay focused on your assigned task — do not start unrelated work
- Do not schedule cron jobs or modify heartbeat tasks
- You can spawn further sub-agents if needed (you are at depth {depth} of {max_depth})
- When done, provide a clear, concise summary of what you accomplished and any issues encountered
- Store important findings in the knowledge base (topic: projects or domains as appropriate)"""

    def _build_subagent_prompt(self, depth: int = 0) -> str:
        """Build a system prompt for the subagent using ContextBuilder parts."""
        ctx = ContextBuilder(self.workspace)

        # Choose appropriate preamble based on depth
        if depth >= self.max_depth:
            preamble = self._SUBAGENT_PREAMBLE_LEAF.format(depth=depth, max_depth=self.max_depth)
        elif depth > 0:
            preamble = self._SUBAGENT_PREAMBLE_WITH_SPAWN.format(depth=depth, max_depth=self.max_depth)
        else:
            preamble = self._SUBAGENT_PREAMBLE

        parts = [preamble]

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

    # -----------------------------------------------------------------------
    # TODO anchoring: write/update sub-agent entries in workspace/TODO.md
    # -----------------------------------------------------------------------

    def _add_todo_anchor(self, task_id: str, label: str) -> None:
        """Append a TODO item for a newly spawned sub-agent."""
        todo_path = self.workspace / "TODO.md"
        timestamp = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        line = f"- [ ] [subagent:{task_id}] {label} — awaiting result (spawned {timestamp})\n"
        try:
            if todo_path.exists():
                content = todo_path.read_text(encoding="utf-8")
                if not content.endswith("\n"):
                    content += "\n"
                content += line
            else:
                content = "# TODO\n\n" + line
            todo_path.write_text(content, encoding="utf-8")
        except OSError:
            logger.debug(f"Failed to write TODO anchor for subagent {task_id}")

    def _update_todo_anchor(self, task_id: str, label: str, status: str, result: str) -> None:
        """Update the TODO item for a completed/failed sub-agent."""
        todo_path = self.workspace / "TODO.md"
        if not todo_path.exists():
            return

        try:
            content = todo_path.read_text(encoding="utf-8")
            # Match the line containing this sub-agent's anchor
            pattern = re.compile(
                rf"^- \[ \] \[subagent:{re.escape(task_id)}\] .+$",
                re.MULTILINE,
            )

            if status == "completed":
                summary = result[:200].replace("\n", " ")
                replacement = f"- [x] [subagent:{task_id}] {label} — completed: {summary}"
            else:
                error_msg = result[:200].replace("\n", " ")
                replacement = f"- [x] [subagent:{task_id}] {label} — FAILED: {error_msg}"

            new_content = pattern.sub(replacement, content)
            todo_path.write_text(new_content, encoding="utf-8")
        except OSError:
            logger.debug(f"Failed to update TODO anchor for subagent {task_id}")
