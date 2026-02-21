"""Agent loop: the core processing engine."""

import json
from pathlib import Path
from typing import Any

from loguru import logger

from picobot.agent.context import ContextBuilder
from picobot.agent.events import (
    EventCallback,
    ReasoningDelta,
    TextDelta,
    ToolCallDone,
    ToolCallStart,
)
from picobot.agent.subagent import SubagentManager
from picobot.agent.tools.browser import PLAYWRIGHT_AVAILABLE
from picobot.agent.tools.cron import CronTool
from picobot.agent.tools.filesystem import EditFileTool, ListDirTool, ReadFileTool, WriteFileTool
from picobot.agent.tools.knowledge import KBTool
from picobot.agent.tools.pathguard import PathGuard
from picobot.agent.tools.registry import ToolRegistry
from picobot.agent.tools.shell import ExecTool
from picobot.agent.tools.spawn import SpawnTool
from picobot.agent.tools.subagent_status import CheckSubagentsTool
from picobot.agent.tools.web import WebFetchTool, WebSearchTool
from picobot.providers.base import LLMProvider, LLMResponse, ToolCallRequest
from picobot.session.manager import SessionManager
from picobot.workspace.tracker import ToolCallLogger, WorkspaceGit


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
        max_iterations: int = 20,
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
    ):
        from picobot.config.schema import ExecToolConfig
        self.provider = provider
        self.workspace = workspace
        self.model = model or provider.get_default_model()
        self.max_iterations = max_iterations
        self.max_tokens = max_tokens
        self.brave_api_key = brave_api_key
        self.exec_config = exec_config or ExecToolConfig()
        self.restrict_to_workspace = restrict_to_workspace
        self.allow_paths = allow_paths or []
        self.block_paths = block_paths or []
        self.firecrawl_api_key = firecrawl_api_key
        self.cron_service = cron_service
        self.max_subagent_depth = max_subagent_depth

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
        self.sessions = session_manager or SessionManager(workspace)
        self.tools = ToolRegistry()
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
        )

        self._register_default_tools()

    def _register_default_tools(self) -> None:
        """Register the default set of tools."""
        self.tools.register(ReadFileTool(guard=self.path_guard))
        self.tools.register(WriteFileTool(guard=self.path_guard))
        self.tools.register(EditFileTool(guard=self.path_guard))
        self.tools.register(ListDirTool(guard=self.path_guard))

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
            registry=self.subagents.registry,
            session_key=self.subagents._session_key,
        ))

        self.tools.register(KBTool(workspace=self.workspace))

        if self.browser_manager is not None:
            from picobot.agent.tools.browser import BrowserTool
            self.tools.register(BrowserTool(self.browser_manager))

        if self.cron_service:
            self.tools.register(CronTool(cron_service=self.cron_service))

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
        )

    async def process_direct(
        self,
        content: str,
        session_key: str = "cli:direct",
        on_event: EventCallback = None,
    ) -> str:
        """
        Process a message and return the response.

        This is the primary interface for CLI and programmatic usage.
        Pass on_event to receive streaming text, reasoning, and tool call events.
        """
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

        # Keep check_subagents tool's session key in sync
        status_tool = self.tools.get("check_subagents")
        if status_tool is not None:
            status_tool._session_key = session_key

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

        # ReAct loop
        iteration = 0
        final_content = None
        last_tool_content = None  # text returned alongside tool calls

        try:
            while iteration < self.max_iterations:
                iteration += 1
                tc_logger.set_turn(iteration)

                # Get LLM response — streaming if callback provided, otherwise blocking
                if on_event:
                    response = await self._stream_turn(messages, _log_event)
                else:
                    response = await self.provider.chat(
                        messages=messages,
                        tools=self.tools.get_definitions(),
                        model=self.model,
                        max_tokens=self.max_tokens,
                    )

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

                        result = await self.tools.execute(tool_call.name, tool_call.arguments)

                        await _log_event(ToolCallDone(
                            id=tool_call.id,
                            name=tool_call.name,
                            result=result,
                        ))

                        messages = self.context.add_tool_result(
                            messages, tool_call.id, tool_call.name, result,
                        )
                else:
                    final_content = response.content
                    break
        finally:
            # Close browser if it was launched during this session
            if self.browser_manager is not None and self.browser_manager.is_launched:
                await self.browser_manager.close()

        # Fallback chain: explicit final → last intermediate text → generic done
        if not final_content:
            if last_tool_content:
                final_content = last_tool_content
            elif iteration >= self.max_iterations:
                final_content = "Reached the tool call limit. Work may be incomplete — check results and ask me to continue if needed."
            else:
                final_content = "Done."

        preview = final_content[:120] + "..." if len(final_content) > 120 else final_content
        logger.info(f"Response: {preview}")

        # Git commit workspace changes
        git = WorkspaceGit(self.workspace)
        sha = git.commit(f"session {session_key}: {tc_logger.get_summary()}")
        tc_logger.write_session_end(commit_sha=sha)

        # Save to session
        session.add_message("user", content)
        session.add_message("assistant", final_content)
        self.sessions.save(session)

        return final_content
