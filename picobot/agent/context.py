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

    BOOTSTRAP_FILES = ["AGENTS.md"]

    # Builtin tools present in every session. Kept here so the agent sees them in the
    # system prompt without needing a file that can go stale or be corrupted.
    _BUILTIN_TOOLS = [
        ("read_file",          "Read a file"),
        ("write_file",         "Write/create a file (creates parent dirs)"),
        ("edit_file",          "Edit a file by replacing exact text"),
        ("list_dir",           "List directory contents"),
        ("exec",               "Execute a shell command"),
        ("search",             "Search the knowledge base and workspace files"),
        ("web_search",         "Search the web"),
        ("web_fetch",          "Fetch and extract content from a URL"),
        ("spawn",              "Spawn a background sub-agent"),
        ("wait_for_subagents", "Block until sub-agents finish (zero token cost)"),
        ("check_subagents",    "Inspect or cancel running sub-agents"),
        ("tool_search",        "Discover and load additional tool groups (MCP, plugins)"),
        ("cron",               "Schedule reminders and recurring tasks"),
    ]

    def __init__(self, workspace: Path):
        self.workspace = workspace
        self.index = WorkspaceIndex(workspace=workspace)
        self.skills = SkillsLoader(workspace)
        self._workspace_tree_cache: str | None = None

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

        # Workspace tree
        tree = self._build_workspace_tree()
        if tree:
            parts.append(f"## Workspace\n\n{tree}")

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

        # Builtin tools summary
        parts.append(self._build_builtin_tools_summary())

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

    def invalidate_workspace_tree(self) -> None:
        """Invalidate the cached workspace tree so it is regenerated on next access."""
        self._workspace_tree_cache = None

    def _build_workspace_tree(self) -> str:
        """Build a directory tree of the workspace for the system prompt."""
        if self._workspace_tree_cache is not None:
            return self._workspace_tree_cache

        ws = self.workspace
        if not ws.is_dir():
            return ""

        lines = [f"{ws.name}/"]

        try:
            children = sorted(ws.iterdir(), key=lambda p: (p.is_dir(), p.name))
            files = [c for c in children if c.is_file() and not c.name.startswith(".")]
            dirs = [c for c in children if c.is_dir() and not c.name.startswith(".") and c.name not in ("__pycache__", ".git")]

            all_items = files + dirs
            for i, item in enumerate(all_items):
                prefix = "└── " if i == len(all_items) - 1 else "├── "

                if item.is_file():
                    lines.append(f"{prefix}{item.name}")
                elif item.name == "tmp":
                    lines.append(f"{prefix}tmp/ [session scratch, ephemeral]")
                elif item.name == "skills":
                    skill_count = sum(1 for d in item.iterdir() if d.is_dir() and (d / "SKILL.md").exists())
                    lines.append(f"{prefix}skills/ ({skill_count} skills)")
                elif item.name == "knowledge":
                    lines.append(f"{prefix}knowledge/")
                    kb_children = sorted(item.iterdir(), key=lambda p: (p.is_dir(), p.name))
                    kb_files = [c for c in kb_children if c.is_file() and not c.name.startswith(".")]
                    kb_dirs = [c for c in kb_children if c.is_dir() and not c.name.startswith(".") and c.name != "__pycache__"]
                    kb_all = kb_files + kb_dirs
                    for j, kb_item in enumerate(kb_all):
                        sub_prefix = "    " + ("└── " if j == len(kb_all) - 1 else "├── ")
                        if kb_item.is_file():
                            lines.append(f"{sub_prefix}{kb_item.name}")
                        else:
                            count = sum(1 for f in kb_item.iterdir() if f.is_file() and not f.name.startswith(".") and f.name != "README.md") if kb_item.is_dir() else 0
                            lines.append(f"{sub_prefix}{kb_item.name}/ ({count} {'file' if count == 1 else 'files'})")
                else:
                    try:
                        sub_items = [c for c in item.iterdir() if not c.name.startswith(".") and c.name != "__pycache__"] if item.is_dir() else []
                    except Exception:
                        sub_items = []
                    if len(sub_items) > 8:
                        lines.append(f"{prefix}{item.name}/ ({len(sub_items)} files)")
                    elif sub_items:
                        lines.append(f"{prefix}{item.name}/")
                        for k, sub in enumerate(sorted(sub_items, key=lambda p: (p.is_dir(), p.name))):
                            sub_pfx = "    " + ("└── " if k == len(sub_items) - 1 else "├── ")
                            lines.append(f"{sub_pfx}{sub.name}{'/' if sub.is_dir() else ''}")
                    else:
                        lines.append(f"{prefix}{item.name}/")
        except Exception:
            return ""

        result = "\n".join(lines)
        self._workspace_tree_cache = result
        return result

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
        """Get the core identity section from the fallback template."""
        from datetime import datetime
        now = datetime.now().strftime("%Y-%m-%d %H:%M (%A)")
        workspace_path = str(self.workspace.expanduser().resolve())
        system = platform.system()
        runtime = f"{'macOS' if system == 'Darwin' else system} {platform.machine()}, Python {platform.python_version()}"

        result = self._FALLBACK_IDENTITY.replace("{{timestamp}}", now)
        result = result.replace("{{runtime}}", runtime)
        result = result.replace("{{workspace_path}}", workspace_path)
        return result

    def _build_builtin_tools_summary(self) -> str:
        """Build a compact inline listing of always-available builtin tools."""
        lines = [f"- **{name}**: {desc}" for name, desc in self._BUILTIN_TOOLS]
        return "## Built-in Tools\n\n" + "\n".join(lines)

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
