"""Agent loop: the core processing engine."""

import json
from pathlib import Path
from typing import Any

from loguru import logger

from picobot.agent.context import ContextBuilder
from picobot.agent.subagent import SubagentManager
from picobot.agent.tools.cron import CronTool
from picobot.agent.tools.filesystem import EditFileTool, ListDirTool, ReadFileTool, WriteFileTool
from picobot.agent.tools.knowledge import KBTool
from picobot.agent.tools.pathguard import PathGuard
from picobot.agent.tools.registry import ToolRegistry
from picobot.agent.tools.shell import ExecTool
from picobot.agent.tools.spawn import SpawnTool
from picobot.agent.tools.web import WebFetchTool, WebSearchTool
from picobot.providers.base import LLMProvider
from picobot.session.manager import SessionManager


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
        brave_api_key: str | None = None,
        exec_config: Any = None,
        restrict_to_workspace: bool = False,
        allow_paths: list[str] | None = None,
        block_paths: list[str] | None = None,
        session_manager: SessionManager | None = None,
        cron_service: Any = None,
    ):
        from picobot.config.schema import ExecToolConfig
        self.provider = provider
        self.workspace = workspace
        self.model = model or provider.get_default_model()
        self.max_iterations = max_iterations
        self.brave_api_key = brave_api_key
        self.exec_config = exec_config or ExecToolConfig()
        self.restrict_to_workspace = restrict_to_workspace
        self.allow_paths = allow_paths or []
        self.block_paths = block_paths or []
        self.cron_service = cron_service

        self.path_guard = PathGuard(
            workspace=workspace,
            restrict_to_workspace=restrict_to_workspace,
            allow_paths=self.allow_paths,
            block_paths=self.block_paths,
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

        spawn_tool = SpawnTool(manager=self.subagents)
        self.tools.register(spawn_tool)

        self.tools.register(KBTool(workspace=self.workspace))

        if self.cron_service:
            self.tools.register(CronTool(cron_service=self.cron_service))

    async def process_direct(
        self,
        content: str,
        session_key: str = "cli:direct",
    ) -> str:
        """
        Process a message and return the response.

        This is the primary interface for CLI and programmatic usage.
        """
        preview = content[:80] + "..." if len(content) > 80 else content
        logger.info(f"Processing: {preview}")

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

        while iteration < self.max_iterations:
            iteration += 1

            response = await self.provider.chat(
                messages=messages,
                tools=self.tools.get_definitions(),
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
                messages = self.context.add_assistant_message(
                    messages, response.content, tool_call_dicts,
                    reasoning_content=response.reasoning_content,
                )

                for tool_call in response.tool_calls:
                    args_str = json.dumps(tool_call.arguments, ensure_ascii=False)
                    logger.info(f"Tool call: {tool_call.name}({args_str[:200]})")
                    result = await self.tools.execute(tool_call.name, tool_call.arguments)
                    messages = self.context.add_tool_result(
                        messages, tool_call.id, tool_call.name, result,
                    )
            else:
                final_content = response.content
                break

        if final_content is None:
            final_content = "I've completed processing but have no response to give."

        preview = final_content[:120] + "..." if len(final_content) > 120 else final_content
        logger.info(f"Response: {preview}")

        # Save to session
        session.add_message("user", content)
        session.add_message("assistant", final_content)
        self.sessions.save(session)

        return final_content
