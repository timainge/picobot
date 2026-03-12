"""Context builder for assembling agent prompts."""

import base64
import mimetypes
import platform
from pathlib import Path
from typing import Any

from picobot.agent.knowledge import WorkspaceIndex
from picobot.agent.skills import SkillsLoader
from picobot.agent.tool_groups import ToolGroupRegistry


class ContextBuilder:
    """
    Builds the context (system prompt + messages) for the agent.

    Assembles bootstrap files, memory, skills, and conversation history
    into a coherent prompt for the LLM.
    """

    BOOTSTRAP_FILES = ["AGENTS.md", "SOUL.md", "USER.md", "TOOLS.md"]

    def __init__(self, workspace: Path):
        self.workspace = workspace
        self.index = WorkspaceIndex(workspace=workspace)
        self.skills = SkillsLoader(workspace)

    def _detect_environment(self) -> dict:
        """Auto-detect the runtime environment."""
        import os
        import shutil
        import sys
        env = {
            "mode": "container" if os.environ.get("PICOBOT_CONTAINER") else "local",
            "os": platform.system(),
            "os_version": platform.mac_ver()[0] if platform.system() == "Darwin" else platform.release(),
            "python": sys.executable,
            "python_version": platform.python_version(),
            "shell": os.environ.get("SHELL", "bash"),
            "pkg_manager": None,
        }
        if os.environ.get("PICOBOT_CONTAINER"):
            env["pkg_manager"] = "apt"
        elif shutil.which("brew"):
            env["pkg_manager"] = "homebrew"
        elif shutil.which("apt-get"):
            env["pkg_manager"] = "apt"
        elif shutil.which("dnf"):
            env["pkg_manager"] = "dnf"
        return env

    def build_system_prompt(self, skill_names: list[str] | None = None) -> str:
        """
        Build the system prompt from bootstrap files, memory, and skills.

        Args:
            skill_names: Optional list of skills to include.

        Returns:
            Complete system prompt.
        """
        parts = []

        # Core identity
        parts.append(self._get_identity())

        # Environment context
        env = self._detect_environment()
        pkg_str = f"  →  {env['pkg_manager']} install <pkg>" if env['pkg_manager'] else ""
        shell_note = "  [persistent session — cd, source, export persist across exec calls]"
        env_block = (
            f"## Execution Environment\n\n"
            f"Mode: {env['mode']}\n"
            f"OS: {env['os']} {env['os_version']}\n"
            f"Package manager: {env['pkg_manager'] or 'unknown'}{pkg_str}\n"
            f"Python: {env['python']}  ({env['python_version']})\n"
            f"Shell: {env['shell']}{shell_note}\n"
            f"Scratch: tmp/  (session-scoped, ephemeral, not git-tracked)\n"
        )
        parts.append(env_block)

        # Bootstrap files
        bootstrap = self._load_bootstrap_files()
        if bootstrap:
            parts.append(bootstrap)

        # Knowledge base context
        kb_context = self.index.get_context_summary()
        if kb_context:
            parts.append(f"# Knowledge Base\n\n{kb_context}")

        # Tool groups available on demand
        tg_registry = ToolGroupRegistry(self.index)
        summaries = tg_registry.list_summaries()
        if summaries:
            tg_lines = ["The following tool groups can be loaded on demand using tool_search:\n"]
            for s in summaries:
                source_label = f"source: {s['source']}" if s['source'] else ""
                count_label = f"{s['tool_count']} tools" if s['tool_count'] else ""
                meta = ", ".join(filter(None, [source_label, count_label]))
                tg_lines.append(f"- {s['title']}" + (f" ({meta})" if meta else ""))
            tg_lines.append("\nUse tool_search(query=\"...\") to find and load relevant tools.")
            parts.append("# Available Tool Groups\n\n" + "\n".join(tg_lines))

        # Pending TODOs
        todo_content = self._load_todo()
        if todo_content:
            parts.append(f"# Pending TODOs\n\n{todo_content}")

        # Skills - progressive loading
        # 1. Always-loaded skills: include full content
        always_skills = self.skills.get_always_skills()
        if always_skills:
            always_content = self.skills.load_skills_for_context(always_skills)
            if always_content:
                parts.append(f"# Active Skills\n\n{always_content}")

        # 2. Available skills: only show summary (agent uses read_file to load)
        skills_summary = self.skills.build_skills_summary()
        if skills_summary:
            parts.append(f"""# Skills

The following skills extend your capabilities. To use a skill, read its SKILL.md file using the read_file tool.
Skills with available="false" need dependencies installed first - you can try installing them with apt/brew.

{skills_summary}""")

        return "\n\n---\n\n".join(parts)

    _FALLBACK_IDENTITY = """# picobot

You are picobot, a helpful AI assistant with access to tools for files, shell, web, and subagents.

## Current Time
{{timestamp}}

## Runtime
{{runtime}}

## Workspace
Your workspace is at: {{workspace_path}}
File tool paths are relative to the workspace. Use "data/file.txt" not the full path.
"""

    def _get_identity(self) -> str:
        """Get the core identity section from workspace IDENTITY.md template."""
        from datetime import datetime
        now = datetime.now().strftime("%Y-%m-%d %H:%M (%A)")
        workspace_path = str(self.workspace.expanduser().resolve())
        system = platform.system()
        runtime = f"{'macOS' if system == 'Darwin' else system} {platform.machine()}, Python {platform.python_version()}"

        identity_path = self.workspace / "IDENTITY.md"
        if identity_path.exists():
            template = identity_path.read_text(encoding="utf-8")
        else:
            template = self._FALLBACK_IDENTITY

        result = template.replace("{{timestamp}}", now)
        result = result.replace("{{runtime}}", runtime)
        result = result.replace("{{workspace_path}}", workspace_path)
        return result

    def _load_todo(self) -> str:
        """Load TODO.md if it has actual task content (not just template header/comments)."""
        todo_path = self.workspace / "TODO.md"
        if not todo_path.exists():
            return ""
        content = todo_path.read_text(encoding="utf-8")
        # Strip lines that are blank, comments, or the top-level heading
        for line in content.splitlines():
            stripped = line.strip()
            if stripped and not stripped.startswith("#") and not stripped.startswith("<!--"):
                return content
        return ""

    def _load_bootstrap_files(self) -> str:
        """Load all bootstrap files from workspace."""
        parts = []

        for filename in self.BOOTSTRAP_FILES:
            file_path = self.workspace / filename
            if file_path.exists():
                content = file_path.read_text(encoding="utf-8")
                parts.append(f"## {filename}\n\n{content}")

        return "\n\n".join(parts) if parts else ""

    def build_messages(
        self,
        history: list[dict[str, Any]],
        current_message: str,
        skill_names: list[str] | None = None,
        media: list[str] | None = None,
    ) -> list[dict[str, Any]]:
        """
        Build the complete message list for an LLM call.

        Args:
            history: Previous conversation messages.
            current_message: The new user message.
            skill_names: Optional skills to include.
            media: Optional list of local file paths for images/media.

        Returns:
            List of messages including system prompt.
        """
        messages = []

        # System prompt
        system_prompt = self.build_system_prompt(skill_names)
        messages.append({"role": "system", "content": system_prompt})

        # History
        messages.extend(history)

        # Current message (with optional image attachments)
        user_content = self._build_user_content(current_message, media)
        messages.append({"role": "user", "content": user_content})

        return messages

    def _build_user_content(self, text: str, media: list[str] | None) -> str | list[dict[str, Any]]:
        """Build user message content with optional base64-encoded images."""
        if not media:
            return text

        images = []
        for path in media:
            p = Path(path)
            mime, _ = mimetypes.guess_type(path)
            if not p.is_file() or not mime or not mime.startswith("image/"):
                continue
            b64 = base64.b64encode(p.read_bytes()).decode()
            images.append({"type": "image_url", "image_url": {"url": f"data:{mime};base64,{b64}"}})

        if not images:
            return text
        return images + [{"type": "text", "text": text}]

    def add_tool_result(
        self,
        messages: list[dict[str, Any]],
        tool_call_id: str,
        tool_name: str,
        result: str
    ) -> list[dict[str, Any]]:
        """
        Add a tool result to the message list.

        Args:
            messages: Current message list.
            tool_call_id: ID of the tool call.
            tool_name: Name of the tool.
            result: Tool execution result.

        Returns:
            Updated message list.
        """
        messages.append({
            "role": "tool",
            "tool_call_id": tool_call_id,
            "name": tool_name,
            "content": result
        })
        return messages

    def add_assistant_message(
        self,
        messages: list[dict[str, Any]],
        content: str | None,
        tool_calls: list[dict[str, Any]] | None = None,
        reasoning_content: str | None = None,
    ) -> list[dict[str, Any]]:
        """
        Add an assistant message to the message list.

        Args:
            messages: Current message list.
            content: Message content.
            tool_calls: Optional tool calls.
            reasoning_content: Thinking output (Kimi, DeepSeek-R1, etc.).

        Returns:
            Updated message list.
        """
        msg: dict[str, Any] = {"role": "assistant", "content": content or ""}

        if tool_calls:
            msg["tool_calls"] = tool_calls

        # Thinking models reject history without this
        if reasoning_content:
            msg["reasoning_content"] = reasoning_content

        messages.append(msg)
        return messages
