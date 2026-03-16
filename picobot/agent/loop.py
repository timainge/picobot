"""Agent loop: the core processing engine."""

import asyncio
import hashlib
import json
import time
from pathlib import Path
from typing import Any

from loguru import logger

from picobot.agent.budget import TokenBudget, truncate_tool_result
from picobot.agent.context import ContextBuilder
from picobot.agent.events import (
    EventCallback,
    ReasoningDelta,
    TextDelta,
    ToolCallDone,
    ToolCallStart,
)
from picobot.agent.knowledge import WorkspaceIndex
from picobot.agent.plugins import discover_tool_plugins
from picobot.agent.result import AgentResult
from picobot.agent.subagent import SubagentManager
from picobot.agent.tool_groups import ToolGroupRegistry
from picobot.agent.tools.browser import PLAYWRIGHT_AVAILABLE
from picobot.agent.tools.cron import CronTool
from picobot.agent.tools.filesystem import EditFileTool, ListDirTool, ReadFileTool, WriteFileTool
from picobot.agent.tools.mcp_client import MCP_AVAILABLE, MCPClientManager
from picobot.agent.tools.pathguard import PathGuard
from picobot.agent.tools.registry import ToolRegistry
from picobot.agent.tools.search import SearchTool
from picobot.agent.tools.shell import ExecTool, PersistentShell
from picobot.agent.tools.spawn import SpawnTool
from picobot.agent.tools.subagent_status import CheckSubagentsTool
from picobot.agent.tools.subagent_wait import WaitForSubagentsTool
from picobot.agent.tools.tool_search import ToolSearchTool
from picobot.agent.tools.web import WebFetchTool, WebSearchTool
from picobot.providers.base import LLMProvider, LLMResponse, ToolCallRequest
from picobot.session.manager import SessionManager, trim_history
from picobot.workspace.tracker import ToolCallLogger, WorkspaceGit

# Transient error types that merit a retry
_TRANSIENT_ERROR_KEYWORDS = (
    "rate limit",
    "rate_limit",
    "timeout",
    "timed out",
    "connection error",
    "connection reset",
    "connectionerror",
    "service unavailable",
    "503",
    "429",
)


def _is_transient_error(exc: Exception) -> bool:
    """Check if an exception looks transient (rate limit, timeout, connection)."""
    msg = str(exc).lower()
    return any(kw in msg for kw in _TRANSIENT_ERROR_KEYWORDS)


def _args_hash(arguments: dict[str, Any]) -> str:
    """Stable hash of tool call arguments for stuck detection."""
    raw = json.dumps(arguments, sort_keys=True, ensure_ascii=False)
    return hashlib.md5(raw.encode()).hexdigest()


class AgentLoop:
    """
    The agent loop is the core processing engine.

    It:
    1. Receives a message
    2. Builds context with history, memory, skills
    3. Calls the LLM
    4. Executes tool calls
    5. Returns the response
    """

    def __init__(
        self,
        provider: LLMProvider,
        workspace: Path,
        model: str | None = None,
        max_iterations: int = 200,
        soft_limit: int = 20,
        max_tokens: int = 8192,
        brave_api_key: str | None = None,
        exec_config: Any = None,
        restrict_to_workspace: bool = False,
        allow_paths: list[str] | None = None,
        block_paths: list[str] | None = None,
        firecrawl_api_key: str | None = None,
        session_manager: SessionManager | None = None,
        cron_service: Any = None,
        browser_config: Any = None,
        max_subagent_depth: int = 2,
        token_budget: int = 128000,
        max_history_messages: int = 50,
        mcp_server_configs: dict | None = None,
        mcp_security_config: dict | None = None,
        plugins_disabled: list[str] | None = None,
    ):
        from picobot.config.schema import ExecToolConfig
        self.provider = provider
        self.workspace = workspace
        self.model = model or provider.get_default_model()
        self.max_iterations = max_iterations
        self.soft_limit = soft_limit
        self.max_tokens = max_tokens
        self.brave_api_key = brave_api_key
        self.exec_config = exec_config or ExecToolConfig()
        self.restrict_to_workspace = restrict_to_workspace
        self.allow_paths = allow_paths or []
        self.block_paths = block_paths or []
        self.firecrawl_api_key = firecrawl_api_key
        self.cron_service = cron_service
        self.max_subagent_depth = max_subagent_depth
        self.plugins_disabled = plugins_disabled or []

        self.budget = TokenBudget(budget=token_budget)
        self.max_history_messages = max_history_messages
        self.last_context_tokens: int = 0  # estimated tokens used in last turn

        self.path_guard = PathGuard(
            workspace=workspace,
            restrict_to_workspace=restrict_to_workspace,
            allow_paths=self.allow_paths,
            block_paths=self.block_paths,
        )

        self.browser_manager = None
        if PLAYWRIGHT_AVAILABLE:
            from picobot.config.schema import BrowserConfig
            browser_cfg = browser_config or BrowserConfig()
            from picobot.agent.tools.browser import BrowserManager
            self.browser_manager = BrowserManager(
                headless=browser_cfg.headless,
                timeout=browser_cfg.timeout,
                viewport_width=browser_cfg.viewportWidth,
                viewport_height=browser_cfg.viewportHeight,
            )

        self.context = ContextBuilder(workspace)
        self.sessions = session_manager or SessionManager(
            workspace, max_history_messages=max_history_messages,
        )
        self.tools = ToolRegistry()
        self._index = WorkspaceIndex(workspace=workspace)
        self.tool_group_registry = ToolGroupRegistry(self._index)

        # MCP client manager (lazy connect on first use)
        self.mcp_manager: MCPClientManager | None = None
        if mcp_server_configs and MCP_AVAILABLE:
            security = {}
            if mcp_security_config:
                security = {
                    "allowed_tools": mcp_security_config.get("allowed_tools", {}),
                    "output_max_tokens": mcp_security_config.get("output_max_tokens", 25000),
                    "hash_tool_descriptions": mcp_security_config.get("hash_tool_descriptions", True),
                }
            self.mcp_manager = MCPClientManager(mcp_server_configs, security)
        elif mcp_server_configs and not MCP_AVAILABLE:
            logger.warning("MCP servers configured but fastmcp not installed. Install with: pip install picobot[mcp]")

        self.subagents = SubagentManager(
            provider=provider,
            workspace=workspace,
            model=self.model,
            brave_api_key=brave_api_key,
            exec_config=self.exec_config,
            restrict_to_workspace=restrict_to_workspace,
            allow_paths=self.allow_paths,
            block_paths=self.block_paths,
            max_depth=max_subagent_depth,
            mcp_manager=self.mcp_manager,
        )

        self._register_default_tools()

    def _register_default_tools(self) -> None:
        """Register the default set of tools."""
        self.tools.register(ReadFileTool(guard=self.path_guard, workspace=self.workspace))
        self.tools.register(WriteFileTool(guard=self.path_guard, workspace=self.workspace))
        self.tools.register(EditFileTool(guard=self.path_guard, workspace=self.workspace))
        self.tools.register(ListDirTool(guard=self.path_guard, workspace=self.workspace))

        self.tools.register(ExecTool(
            working_dir=str(self.workspace),
            timeout=self.exec_config.timeout,
            path_guard=self.path_guard,
        ))

        self.tools.register(WebSearchTool(api_key=self.brave_api_key))
        self.tools.register(WebFetchTool())

        if self.firecrawl_api_key:
            from picobot.agent.tools.firecrawl import FirecrawlScrapeTool, FirecrawlSearchTool
            self.tools.register(FirecrawlScrapeTool(api_key=self.firecrawl_api_key))
            self.tools.register(FirecrawlSearchTool(api_key=self.firecrawl_api_key))

        spawn_tool = SpawnTool(
            manager=self.subagents,
            current_depth=0,
            max_depth=self.max_subagent_depth,
        )
        self.tools.register(spawn_tool)

        self.tools.register(CheckSubagentsTool(
            manager=self.subagents,
            session_key=self.subagents._session_key,
        ))
        self.tools.register(WaitForSubagentsTool(
            manager=self.subagents,
            session_key=self.subagents._session_key,
        ))

        self.tools.register(SearchTool(workspace=self.workspace))

        if self.browser_manager is not None:
            from picobot.agent.tools.browser import BrowserTool
            self.tools.register(BrowserTool(self.browser_manager))

        if self.cron_service:
            self.tools.register(CronTool(cron_service=self.cron_service))

        self.tools.register(ToolSearchTool(
            tool_group_registry=self.tool_group_registry,
            tool_registry=self.tools,
            mcp_manager=self.mcp_manager,
        ))

        # Entry-point plugins (pip packages declaring picobot.tools)
        for tool_cls in discover_tool_plugins(disabled=self.plugins_disabled):
            try:
                tool = tool_cls()
                self.tools.register(tool)
                logger.info(f"Registered plugin tool: {tool.name}")
            except Exception as e:
                logger.warning(f"Failed to init plugin tool {tool_cls}: {e}")

    async def _call_llm(
        self,
        messages: list[dict[str, Any]],
        on_event: EventCallback,
    ) -> LLMResponse:
        """
        Call the LLM with retry logic for transient errors.

        Retries once with 2s backoff for rate limit, timeout, and connection
        errors.  Raises on non-transient errors immediately.
        """
        last_exc: Exception | None = None
        for attempt in range(2):  # at most 1 retry
            try:
                if on_event:
                    return await self._stream_turn(messages, on_event)
                else:
                    return await self.provider.chat(
                        messages=messages,
                        tools=self.tools.get_definitions(),
                        model=self.model,
                        max_tokens=self.max_tokens,
                    )
            except Exception as exc:
                last_exc = exc
                if attempt == 0 and _is_transient_error(exc):
                    logger.warning(f"Transient LLM error (retrying in 2s): {exc}")
                    await asyncio.sleep(2)
                    continue
                raise
        # Shouldn't reach here, but just in case
        raise last_exc  # type: ignore[misc]

    async def _stream_turn(
        self,
        messages: list[dict[str, Any]],
        on_event: EventCallback,
    ) -> LLMResponse:
        """
        Stream one LLM turn, emitting events and returning the accumulated LLMResponse.

        Falls back to non-streaming chat() if the provider doesn't support streaming.
        """
        content_parts: list[str] = []
        reasoning_parts: list[str] = []
        tool_calls_by_index: dict[int, dict[str, str]] = {}
        finish_reason = "stop"
        usage_data = None

        try:
            stream = self.provider.chat_stream(
                messages=messages,
                tools=self.tools.get_definitions(),
                model=self.model,
                max_tokens=self.max_tokens,
            )
            async for chunk in stream:
                if not chunk.choices:
                    continue
                choice = chunk.choices[0]
                delta = choice.delta

                # Text content
                if getattr(delta, "content", None):
                    content_parts.append(delta.content)
                    await on_event(TextDelta(text=delta.content))

                # Reasoning content (DeepSeek-R1, Kimi, etc.)
                rc = getattr(delta, "reasoning_content", None)
                if rc:
                    reasoning_parts.append(rc)
                    await on_event(ReasoningDelta(text=rc))

                # Tool call deltas (OpenAI streaming format: indexed)
                if getattr(delta, "tool_calls", None):
                    for tc_delta in delta.tool_calls:
                        idx = tc_delta.index
                        if idx not in tool_calls_by_index:
                            tool_calls_by_index[idx] = {
                                "id": "",
                                "name": "",
                                "arguments": "",
                            }
                        entry = tool_calls_by_index[idx]
                        if tc_delta.id:
                            entry["id"] = tc_delta.id
                        if getattr(tc_delta, "function", None):
                            if tc_delta.function.name:
                                entry["name"] = tc_delta.function.name
                            if tc_delta.function.arguments:
                                entry["arguments"] += tc_delta.function.arguments

                if choice.finish_reason:
                    finish_reason = choice.finish_reason

                # Capture usage from final chunk (when stream_options includes usage)
                if hasattr(chunk, "usage") and chunk.usage is not None:
                    usage_data = chunk.usage

        except NotImplementedError:
            # Provider doesn't support streaming — fall back to non-streaming
            response = await self.provider.chat(
                messages=messages,
                tools=self.tools.get_definitions(),
                model=self.model,
                max_tokens=self.max_tokens,
            )
            if response.reasoning_content:
                await on_event(ReasoningDelta(text=response.reasoning_content))
            if response.content:
                await on_event(TextDelta(text=response.content))
            return response

        # Assemble tool call requests from accumulated deltas
        tool_call_requests = []
        for idx in sorted(tool_calls_by_index):
            entry = tool_calls_by_index[idx]
            args_str = entry["arguments"]
            try:
                args = json.loads(args_str) if args_str else {}
            except json.JSONDecodeError:
                args = {"raw": args_str}
            tool_call_requests.append(ToolCallRequest(
                id=entry["id"],
                name=entry["name"],
                arguments=args,
            ))

        return LLMResponse(
            content="".join(content_parts) or None,
            tool_calls=tool_call_requests,
            finish_reason=finish_reason,
            reasoning_content="".join(reasoning_parts) or None,
            prompt_tokens=getattr(usage_data, "prompt_tokens", 0) if usage_data else 0,
            completion_tokens=getattr(usage_data, "completion_tokens", 0) if usage_data else 0,
            total_tokens=getattr(usage_data, "total_tokens", 0) if usage_data else 0,
            cost_usd=0.0,  # streaming doesn't get cost from LiteLLM directly
        )

    @staticmethod
    def _has_recent_progress(tool_call_log: list[dict], lookback: int = 3) -> bool:
        """Return True if any of the last `lookback` tool calls succeeded (no error)."""
        recent = tool_call_log[-lookback:] if tool_call_log else []
        for entry in recent:
            result = entry.get("result", "")
            if not result.startswith("Error executing "):
                return True
        return False

    async def _check_objective_done(self, messages: list[dict], original_request: str) -> bool:
        """Lightweight LLM call to check if the objective is complete."""
        check_messages = [
            {"role": "system", "content": "You are a task completion checker. Reply YES or NO only."},
            {"role": "user", "content": (
                f"Original request: {original_request}\n\n"
                f"The agent has been working and now stopped producing tool calls. "
                f"Based on the conversation, is the objective complete?\n"
                f"Reply YES or NO only."
            )},
        ]
        # Include a summary of recent assistant messages for context
        for msg in messages[-6:]:
            if msg.get("role") in ("assistant", "tool"):
                check_messages.append({"role": "user", "content": f"[{msg['role']}]: {str(msg.get('content', ''))[:500]}"})
        try:
            response = await self.provider.chat(
                messages=check_messages,
                tools=[],
                model=self.model,
                max_tokens=20,
            )
            answer = (response.content or "").strip().upper()
            return answer.startswith("YES")
        except Exception as exc:
            logger.warning(f"Objective check failed: {exc}")
            return True  # assume done on error to avoid infinite loops

    async def process_direct(
        self,
        content: str,
        session_key: str = "cli:direct",
        on_event: EventCallback = None,
    ) -> AgentResult:
        """
        Process a message and return the response.

        This is the primary interface for CLI and programmatic usage.
        Pass on_event to receive streaming text, reasoning, and tool call events.
        """
        start_time = time.monotonic()
        preview = content[:80] + "..." if len(content) > 80 else content
        logger.info(f"Processing: {preview}")

        # Set up tool call logger
        logs_dir = Path.home() / ".picobot" / "data" / "logs"
        logs_dir.mkdir(parents=True, exist_ok=True)
        tc_logger = ToolCallLogger(session_key, logs_dir)
        tc_logger.write_session_start()

        async def _log_event(event):
            await tc_logger.handle_event(event)
            if on_event:
                await on_event(event)

        # Pass session key to subagent manager so registry tracks parent
        self.subagents._session_key = session_key

        # Keep sub-agent tools' session key in sync
        status_tool = self.tools.get("check_subagents")
        if status_tool is not None:
            status_tool._session_key = session_key
        wait_tool = self.tools.get("wait_for_subagents")
        if wait_tool is not None:
            wait_tool._session_key = session_key

        # Inject pending sub-agent results as a prefix to the user message
        pending = self.subagents.registry.get_pending_results(session_key)
        if pending:
            parts = []
            for p in pending:
                status_label = "completed" if p["status"] == "completed" else "failed"
                parts.append(f"[Sub-agent \"{p['label']}\" {status_label}]\n{p['result']}")
            self.subagents.registry.mark_delivered([p["id"] for p in pending])
            injection = "\n\n".join(parts)
            content = f"{injection}\n\n---\n\n{content}"

        # Get or create session
        session = self.sessions.get_or_create(session_key)

        # Build initial messages
        messages = self.context.build_messages(
            history=session.get_history(),
            current_message=content,
        )

        # Trim history if session is long
        messages = trim_history(messages, max_messages=self.max_history_messages)

        # ReAct loop
        iteration = 0
        final_content = None
        last_tool_content = None  # text returned alongside tool calls
        consecutive_errors = 0
        max_consecutive_errors = 3
        # Stuck detection: track last tool call signature
        last_tool_sig: str | None = None
        # Tool call log for eval grading
        tool_call_log: list[dict] = []
        # Progress gate tracking
        no_progress_turns = 0
        objective_check_fired = False

        # Connect MCP servers and register proxy tools
        if self.mcp_manager is not None:
            try:
                await self.mcp_manager.connect_all()
                for proxy_tool in self.mcp_manager.get_tools():
                    if not self.tools.has(proxy_tool.name):
                        self.tools.register(proxy_tool)
                # Sync MCP tool group descriptors to KB for tool_search
                from picobot.agent.mcp_bridge import sync_mcp_descriptors
                connected = {
                    sname: self.mcp_manager.get_tool_definitions(sname)
                    for sname in self.mcp_manager._connected
                }
                if connected:
                    sync_mcp_descriptors(connected, self._index.base / "tools")
            except Exception as e:
                logger.error(f"MCP initialization failed: {e}")

        stop_hook_fired = False  # Track whether we've nudged about running sub-agents

        # Create persistent shell and wire into ExecTool
        _shell: PersistentShell | None = None
        _shell = PersistentShell(cwd=str(self.workspace), timeout=self.exec_config.timeout)

        # Wire session-scoped tmp dir and persistent shell into tools
        _session_id = session_key.replace(":", "_").replace("/", "_")
        _session_tmp = Path.home() / ".picobot" / "sessions" / _session_id / "tmp"
        for _tool_name in ("read_file", "write_file", "edit_file", "list_dir"):
            _t = self.tools.get(_tool_name)
            if _t is not None:
                _t._session_tmp = _session_tmp
        exec_tool = self.tools.get("exec")
        if exec_tool is not None:
            exec_tool._shell = _shell
            exec_tool._session_tmp = _session_tmp
        web_fetch_tool = self.tools.get("web_fetch")
        if web_fetch_tool is not None:
            web_fetch_tool._session_tmp = _session_tmp

        try:
            while iteration < self.max_iterations:
                iteration += 1
                tc_logger.set_turn(iteration)

                # Drain sub-agent message queue (completions, failures, overdue nudges)
                queued = self.subagents.drain_message_queue()
                for msg in queued:
                    messages.append({
                        "role": "user",
                        "content": msg,
                    })

                # Token budget check: compress if nearing limit
                if self.budget.should_compress(messages):
                    messages = self.budget.compress_history(messages)
                self.last_context_tokens = self.budget.estimate_tokens(messages)

                # Get LLM response with retry logic
                try:
                    response = await self._call_llm(messages, _log_event if on_event else None)
                    consecutive_errors = 0  # reset on success
                    tc_logger.record_turn_usage(
                        response.prompt_tokens, response.completion_tokens,
                        response.total_tokens, response.cost_usd,
                    )
                except Exception as exc:
                    consecutive_errors += 1
                    logger.error(f"LLM call failed (consecutive={consecutive_errors}): {exc}")
                    if consecutive_errors >= max_consecutive_errors:
                        final_content = f"Stopped after {max_consecutive_errors} consecutive LLM errors. Last error: {exc}"
                        break
                    messages.append({
                        "role": "user",
                        "content": f"[System: LLM call failed with error: {exc}. Please continue.]",
                    })
                    continue

                if response.has_tool_calls:
                    # Track text the LLM returned alongside tool calls
                    if response.content:
                        last_tool_content = response.content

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
                    messages = self.context.add_assistant_message(
                        messages, response.content, tool_call_dicts,
                        reasoning_content=response.reasoning_content,
                    )

                    for tool_call in response.tool_calls:
                        args_str = json.dumps(tool_call.arguments, ensure_ascii=False)
                        logger.info(f"Tool call: {tool_call.name}({args_str[:200]})")

                        await _log_event(ToolCallStart(
                            id=tool_call.id,
                            name=tool_call.name,
                            arguments=tool_call.arguments,
                        ))

                        # Stuck detection: same tool + same args hash twice in a row
                        current_sig = f"{tool_call.name}:{_args_hash(tool_call.arguments)}"
                        stuck = current_sig == last_tool_sig
                        if stuck:
                            logger.warning(f"Stuck detected: {tool_call.name} called with same args twice")
                        last_tool_sig = current_sig

                        # Tool execution with error recovery
                        try:
                            result = await self.tools.execute(tool_call.name, tool_call.arguments)
                        except Exception as exc:
                            logger.error(f"Tool execution error ({tool_call.name}): {exc}")
                            result = f"Error executing {tool_call.name}: {exc}"

                        # Truncate oversized tool results
                        result = truncate_tool_result(result)

                        # Invalidate search indexes after file modifications so
                        # the next search() call sees up-to-date workspace content.
                        if tool_call.name in {"write_file", "edit_file"}:
                            self._index.invalidate()
                            self.context.invalidate_workspace_tree()

                        # Append stuck hint to tool result (not as a separate
                        # system message, which would break the tool_calls contract)
                        if stuck:
                            result += "\n\n[System: You appear stuck — same tool called with identical arguments. Try a different approach.]"

                        await _log_event(ToolCallDone(
                            id=tool_call.id,
                            name=tool_call.name,
                            result=result,
                        ))

                        tool_call_log.append({
                            "tool": tool_call.name,
                            "args": tool_call.arguments,
                            "result": result[:500],
                        })

                        messages = self.context.add_tool_result(
                            messages, tool_call.id, tool_call.name, result,
                        )

                    # Stuck detection past soft_limit
                    if iteration >= self.soft_limit:
                        if self._has_recent_progress(tool_call_log):
                            no_progress_turns = 0
                        else:
                            no_progress_turns += 1
                            if no_progress_turns >= 5:
                                logger.warning(f"No progress for {no_progress_turns} turns past soft_limit — forcing stop")
                                final_content = response.content or "Stopped: no progress after multiple attempts."
                                break
                            elif no_progress_turns >= 3:
                                messages.append({"role": "user", "content": "[System: No progress in recent turns. Wrap up or try a different approach.]"})
                else:
                    # Stop hook: prevent premature exit when sub-agents are running
                    if not stop_hook_fired and self.subagents.get_running_count() > 0:
                        stop_hook_fired = True
                        running_summary = self.subagents.get_running_summary()
                        nudge = (
                            f"[System: You have {self.subagents.get_running_count()} running sub-agent(s):\n"
                            f"{running_summary}\n"
                            f"Call wait_for_subagents now — it blocks at zero token cost until results arrive. "
                            f"Then read results and finish your task.]"
                        )
                        # Keep the LLM's response text as context, inject nudge, continue loop
                        if response.content:
                            messages.append({"role": "assistant", "content": response.content})
                        messages.append({"role": "user", "content": nudge})
                        logger.info(f"Stop hook fired: {self.subagents.get_running_count()} sub-agents still running")
                        continue

                    # Progress gate: past soft_limit, check if objective is truly done
                    if iteration >= self.soft_limit and not objective_check_fired:
                        objective_check_fired = True
                        done = await self._check_objective_done(messages, content)
                        if not done:
                            logger.info(f"Objective check at iteration {iteration}: NOT done, nudging to continue")
                            if response.content:
                                messages.append({"role": "assistant", "content": response.content})
                            messages.append({"role": "user", "content": "[System: The objective does not appear complete. Continue working on the original request.]"})
                            continue

                    final_content = response.content
                    break
        finally:
            # Close persistent shell
            if _shell is not None:
                try:
                    await _shell.close()
                except Exception:
                    pass
            # Close browser if it was launched during this session
            if self.browser_manager is not None and self.browser_manager.is_launched:
                await self.browser_manager.close()
            # Disconnect MCP servers
            if self.mcp_manager is not None and self.mcp_manager._connected:
                try:
                    await self.mcp_manager.disconnect_all()
                except Exception as e:
                    logger.debug(f"MCP disconnect error: {e}")

        # Fallback chain: explicit final -> last intermediate text -> generic done
        if not final_content:
            if last_tool_content:
                final_content = last_tool_content
            elif iteration >= self.max_iterations:
                final_content = "Reached the tool call limit. Work may be incomplete — check results and ask me to continue if needed."
            else:
                final_content = "Done."

        preview = final_content[:120] + "..." if len(final_content) > 120 else final_content
        logger.info(f"Response: {preview}")

        # Git commit workspace changes (session stop hook)
        git = WorkspaceGit(self.workspace)
        if git.has_uncommitted_changes():
            changed = git.list_changed_files()
            files_summary = ", ".join(changed[:5]) + ("..." if len(changed) > 5 else "")
            commit_msg = f"session {session_key}: {tc_logger.get_summary()} [{files_summary}]"
            sha = git.commit_all(commit_msg)
        else:
            sha = None
        tc_logger.write_session_end(commit_sha=sha)

        # Save to session
        session.add_message("user", content)
        session.add_message("assistant", final_content)
        self.sessions.save(session)

        totals = tc_logger.session_totals()
        subagent_tokens = self.subagents._subagent_tokens
        return AgentResult(
            response=final_content,
            prompt_tokens=totals["prompt_tokens"],
            completion_tokens=totals["completion_tokens"],
            total_tokens=totals["total_tokens"] + subagent_tokens,
            cost_usd=totals["cost_usd"],
            tool_calls=tc_logger._tool_call_count,
            iterations=iteration,
            elapsed_seconds=round(time.monotonic() - start_time, 2),
            tool_call_log=tool_call_log,
            subagent_tokens=subagent_tokens,
        )
