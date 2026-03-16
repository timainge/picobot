"""Subagent manager for background task execution."""

import asyncio
import json
import re
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable

from loguru import logger

from picobot.agent.context import ContextBuilder
from picobot.agent.knowledge import WorkspaceIndex
from picobot.agent.registry import SubagentRegistry
from picobot.agent.tool_groups import ToolGroupRegistry
from picobot.agent.tools.browser import PLAYWRIGHT_AVAILABLE
from picobot.agent.tools.filesystem import EditFileTool, ListDirTool, ReadFileTool, WriteFileTool
from picobot.agent.tools.pathguard import PathGuard
from picobot.agent.tools.registry import ToolRegistry
from picobot.agent.tools.shell import ExecTool, PersistentShell
from picobot.agent.tools.tool_search import ToolSearchTool
from picobot.agent.tools.web import WebFetchTool, WebSearchTool
from picobot.providers.base import LLMProvider


class SubagentManager:
    """
    Manages background subagent execution.

    Subagents run in the background with isolated context and focused tools.
    Results are tracked in a persistent registry and delivered to the parent
    via an in-memory message queue (intra-loop) and file registry (cross-session).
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

        # In-memory message queue: drained by the parent's ReAct loop each iteration
        self._message_queue: list[str] = []

        # Live state tracking: tool call logs, iteration counts, last activity
        # Keyed by task_id
        self._live_state: dict[str, dict] = {}

        # Timers for overdue nudges and hard timeouts
        self._timers: dict[str, list[asyncio.TimerHandle]] = {}

        # Token usage accumulator across all sub-agent runs
        self._subagent_tokens: int = 0

    async def spawn(
        self,
        task: str,
        label: str | None = None,
        depth: int = 1,
        expected_duration: int | None = None,
        timeout: int | None = None,
        extra_tools: list[str] | None = None,
    ) -> str:
        """Spawn a subagent to execute a task in the background."""
        task_id = str(uuid.uuid4())[:8]
        display_label = label or task[:30] + ("..." if len(task) > 30 else "")

        self.registry.register(task_id, display_label, task, self._session_key, depth=depth)

        # Anchor the sub-agent in TODO.md
        self._add_todo_anchor(task_id, display_label)

        # Initialize live state tracking
        self._live_state[task_id] = {
            "iteration": 0,
            "max_iterations": 15,
            "tool_calls": [],
            "files_written": [],
            "last_activity": time.monotonic(),
            "spawned_mono": time.monotonic(),
        }

        bg_task = asyncio.create_task(
            self._run_subagent(task_id, task, display_label, depth, extra_tools=extra_tools)
        )
        self._running_tasks[task_id] = bg_task
        bg_task.add_done_callback(lambda _: self._running_tasks.pop(task_id, None))

        # Set up timers
        loop = asyncio.get_event_loop()
        timers: list[asyncio.TimerHandle] = []

        if expected_duration is not None:
            handle = loop.call_later(
                expected_duration,
                self._nudge_overdue,
                task_id, display_label, expected_duration,
            )
            timers.append(handle)

        if timeout is not None:
            handle = loop.call_later(
                timeout,
                lambda tid=task_id, lbl=display_label: asyncio.ensure_future(
                    self._hard_timeout(tid, lbl, timeout)
                ),
            )
            timers.append(handle)

        if timers:
            self._timers[task_id] = timers

        logger.info(f"Spawned subagent [{task_id}] at depth {depth}: {display_label}")

        parts = [f"Subagent [{display_label}] started (id: {task_id})."]
        parts.append("Continue with your own work now.")
        if expected_duration:
            parts.append(f"Expected to complete in ~{expected_duration}s.")
        if timeout:
            parts.append(f"Hard timeout at {timeout}s.")
        parts.append("When you need results, call wait_for_subagents (zero token cost). Do not poll with check_subagents — wait is cheaper.")
        return " ".join(parts)

    def drain_message_queue(self) -> list[str]:
        """Drain and return all pending messages. Called by the ReAct loop."""
        if not self._message_queue:
            return []
        messages = list(self._message_queue)
        self._message_queue.clear()
        return messages

    def get_live_state(self, task_id: str) -> dict | None:
        """Get live state for a sub-agent (iteration, tool calls, etc)."""
        return self._live_state.get(task_id)

    def _nudge_overdue(self, task_id: str, label: str, expected_duration: int) -> None:
        """Push an overdue nudge to the message queue."""
        # Only nudge if still running
        if task_id not in self._running_tasks:
            return
        state = self._live_state.get(task_id, {})
        iteration = state.get("iteration", "?")
        max_iter = state.get("max_iterations", "?")
        elapsed = round(time.monotonic() - state.get("spawned_mono", time.monotonic()))
        self._message_queue.append(
            f"[System: Sub-agent \"{label}\" ({task_id}) expected to complete in ~{expected_duration}s "
            f"but is still running ({elapsed}s elapsed, iteration {iteration}/{max_iter}). "
            f"Use check_subagents to inspect progress, wait_for_subagents to block, or cancel if stuck.]"
        )
        logger.info(f"Overdue nudge for subagent [{task_id}] after {expected_duration}s")

    async def _hard_timeout(self, task_id: str, label: str, timeout: int) -> None:
        """Cancel a sub-agent that exceeded its hard timeout."""
        if task_id not in self._running_tasks:
            return
        logger.warning(f"Hard timeout for subagent [{task_id}] after {timeout}s")
        self.cancel(task_id)
        self._message_queue.append(
            f"[System: Sub-agent \"{label}\" ({task_id}) timed out after {timeout}s and was cancelled.]"
        )

    async def wait_all(self, timeout: float = 300) -> None:
        """Wait for all running sub-agents to complete (or timeout)."""
        if not self._running_tasks:
            return
        tasks = list(self._running_tasks.values())
        try:
            await asyncio.wait(tasks, timeout=timeout)
        except Exception:
            logger.debug("Error waiting for sub-agents")

    # Tools that are always registered for sub-agents (core set)
    _CORE_TOOLS = {"read_file", "write_file", "edit_file", "list_dir", "exec"}
    # Optional tools that can be requested via extra_tools param
    _OPTIONAL_TOOLS = {"web_search", "web_fetch", "search", "tool_search", "browser", "spawn"}

    async def _run_subagent(self, task_id: str, task: str, label: str, depth: int, extra_tools: list[str] | None = None) -> None:
        """Execute the subagent task."""
        logger.info(f"Subagent [{task_id}] starting: {label}")
        browser_manager = None
        sub_shell: PersistentShell | None = None
        state = self._live_state.get(task_id, {})
        requested_extras = set(extra_tools) if extra_tools else set()

        try:
            guard = PathGuard(
                workspace=self.workspace,
                restrict_to_workspace=self.restrict_to_workspace,
                allow_paths=self.allow_paths,
                block_paths=self.block_paths,
            )
            tools = ToolRegistry()
            sub_session_tmp = Path.home() / ".picobot" / "sessions" / f"subagent_{task_id}" / "tmp"
            # Core tools — always registered
            tools.register(ReadFileTool(guard=guard, workspace=self.workspace, session_tmp=sub_session_tmp))
            tools.register(WriteFileTool(guard=guard, workspace=self.workspace, session_tmp=sub_session_tmp))
            tools.register(EditFileTool(guard=guard, workspace=self.workspace, session_tmp=sub_session_tmp))
            tools.register(ListDirTool(guard=guard, workspace=self.workspace, session_tmp=sub_session_tmp))
            sub_shell = PersistentShell(cwd=str(self.workspace), timeout=self.exec_config.timeout)
            tools.register(ExecTool(
                working_dir=str(self.workspace),
                timeout=self.exec_config.timeout,
                path_guard=guard,
                shell=sub_shell,
                session_tmp=sub_session_tmp,
            ))

            # Optional tools — only registered if explicitly requested
            if "web_search" in requested_extras:
                tools.register(WebSearchTool(api_key=self.brave_api_key))
            if "web_fetch" in requested_extras:
                tools.register(WebFetchTool(session_tmp=sub_session_tmp))
            if "tool_search" in requested_extras:
                kb = WorkspaceIndex(workspace=self.workspace)
                tg_registry = ToolGroupRegistry(kb, mcp_manager=self.mcp_manager)
                tools.register(ToolSearchTool(
                    tool_group_registry=tg_registry,
                    tool_registry=tools,
                    mcp_manager=self.mcp_manager,
                ))

            if "browser" in requested_extras and PLAYWRIGHT_AVAILABLE:
                from picobot.agent.tools.browser import BrowserManager, BrowserTool
                browser_manager = BrowserManager()
                tools.register(BrowserTool(browser_manager))

            # Sub-agents at depth < max_depth get the spawn tool if requested
            if "spawn" in requested_extras and depth < self.max_depth:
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
            state["max_iterations"] = max_iterations
            iteration = 0
            final_result: str | None = None

            while iteration < max_iterations:
                iteration += 1
                state["iteration"] = iteration
                state["last_activity"] = time.monotonic()

                response = await self.provider.chat(
                    messages=messages,
                    tools=tools.get_definitions(),
                    model=self.model,
                )
                self._subagent_tokens += response.total_tokens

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
                        state["last_activity"] = time.monotonic()

                        # Track tool call in live state
                        args_summary = json.dumps(tool_call.arguments, ensure_ascii=False)[:200]
                        result_summary = (result or "")[:300]
                        state["tool_calls"].append({
                            "tool": tool_call.name,
                            "args": args_summary,
                            "result": result_summary,
                        })

                        # Track files written
                        if tool_call.name == "write_file" and "path" in tool_call.arguments:
                            path = tool_call.arguments["path"]
                            if path not in state["files_written"]:
                                state["files_written"].append(path)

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

            # Push completion to message queue for in-loop delivery
            self._message_queue.append(
                f"[Sub-agent \"{label}\" ({task_id}) completed]\n{final_result[:1000]}"
            )

            if self.on_complete:
                self.on_complete(label, final_result)

        except asyncio.CancelledError:
            # Cancelled by supervisor — registry already updated in cancel()
            logger.info(f"Subagent [{task_id}] was cancelled")
        except Exception as e:
            self.registry.fail(task_id, str(e))
            self._update_todo_anchor(task_id, label, "failed", str(e))
            logger.error(f"Subagent [{task_id}] failed: {e}")

            # Push failure to message queue
            self._message_queue.append(
                f"[Sub-agent \"{label}\" ({task_id}) failed]\nError: {str(e)[:500]}"
            )
        finally:
            if sub_shell is not None:
                try:
                    await sub_shell.close()
                except Exception:
                    pass
            if browser_manager is not None and browser_manager.is_launched:
                await browser_manager.close()
            # Cancel any pending timers
            for handle in self._timers.pop(task_id, []):
                handle.cancel()

    _SUBAGENT_PREAMBLE = """# Sub-agent Mode

You are a sub-agent spawned to complete a focused task. Follow these rules:

- Stay focused on your assigned task — do not start unrelated work
- Be efficient: combine operations into single shell commands when possible (e.g. use a bash for-loop instead of multiple exec calls with sleep)
- Minimize LLM round-trips — each tool call costs tokens. Plan your approach, then execute with minimal steps
- File paths are relative to the workspace — use "file.txt" not the full absolute path
- When done, provide a clear, concise summary of what you accomplished"""

    _SUBAGENT_PREAMBLE_LEAF = """# Sub-agent Mode (depth {depth}/{max_depth})

You are a sub-agent spawned to complete a focused task. Follow these rules:

- Stay focused on your assigned task — do not start unrelated work
- Be efficient: combine operations into single shell commands when possible (e.g. use a bash for-loop instead of multiple exec calls with sleep)
- Minimize LLM round-trips — each tool call costs tokens. Plan your approach, then execute with minimal steps
- File paths are relative to the workspace — use "file.txt" not the full absolute path
- Do not spawn further sub-agents (maximum nesting depth reached)
- When done, provide a clear, concise summary of what you accomplished"""

    _SUBAGENT_PREAMBLE_WITH_SPAWN = """# Sub-agent Mode (depth {depth}/{max_depth})

You are a sub-agent spawned to complete a focused task. Follow these rules:

- Stay focused on your assigned task — do not start unrelated work
- Be efficient: combine operations into single shell commands when possible (e.g. use a bash for-loop instead of multiple exec calls with sleep)
- Minimize LLM round-trips — each tool call costs tokens. Plan your approach, then execute with minimal steps
- File paths are relative to the workspace — use "file.txt" not the full absolute path
- You can spawn further sub-agents if needed (you are at depth {depth} of {max_depth})
- When done, provide a clear, concise summary of what you accomplished"""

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

        # Bootstrap files (AGENTS.md)
        bootstrap = ctx._load_bootstrap_files()
        if bootstrap:
            parts.append(bootstrap)

        # Builtin tools summary
        parts.append(ctx._build_builtin_tools_summary())

        # Knowledge base context
        kb_context = ctx.index.get_context_summary()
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

    def get_running_summary(self) -> str:
        """Get a formatted summary of running sub-agents for stop hook."""
        if not self._running_tasks:
            return ""
        entries = self.registry.get_status(self._session_key)
        lines = []
        for e in entries:
            if e["status"] != "running":
                continue
            tid = e["id"]
            state = self._live_state.get(tid, {})
            iteration = state.get("iteration", "?")
            max_iter = state.get("max_iterations", "?")
            elapsed = round(time.monotonic() - state.get("spawned_mono", time.monotonic()))
            lines.append(f"  - {e['label']} ({tid}): iteration {iteration}/{max_iter}, {elapsed}s elapsed")
        if not lines:
            return ""
        return "\n".join(lines)

    def cancel(self, task_id: str) -> str:
        """Cancel a running sub-agent by ID."""
        task = self._running_tasks.get(task_id)
        if task is None:
            # Check if it already completed
            entries = self.registry.get_status()
            for e in entries:
                if e["id"] == task_id:
                    return f"Sub-agent '{task_id}' is not running (status: {e['status']})"
            return f"Sub-agent '{task_id}' not found"

        task.cancel()
        self.registry.fail(task_id, "Cancelled by supervisor")
        # Cancel timers
        for handle in self._timers.pop(task_id, []):
            handle.cancel()
        # Look up label for TODO anchor update
        entries = self.registry.get_status()
        label = task_id
        for e in entries:
            if e["id"] == task_id:
                label = e.get("label", task_id)
                break
        self._update_todo_anchor(task_id, label, "failed", "Cancelled by supervisor")
        logger.info(f"Subagent [{task_id}] cancelled by supervisor")
        return f"Sub-agent '{task_id}' ({label}) cancelled."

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
