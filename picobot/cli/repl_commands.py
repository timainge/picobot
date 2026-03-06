"""REPL command registry, built-in commands, and tab completion."""

from dataclasses import dataclass, field
from typing import Any, Callable

from prompt_toolkit.completion import Completer, Completion
from rich.console import Console

# ---------------------------------------------------------------------------
# Display mode (mutable state read live by event handler)
# ---------------------------------------------------------------------------

@dataclass
class DisplayMode:
    show_tools: bool = False
    stream: bool = False
    logs: bool = False


# ---------------------------------------------------------------------------
# Command registry
# ---------------------------------------------------------------------------

@dataclass
class ReplCommand:
    name: str
    description: str
    handler: Callable  # async def handler(args: str, ctx: ReplContext) -> None

@dataclass
class ReplContext:
    """State available to REPL commands."""
    display_mode: DisplayMode
    agent_loop: Any  # AgentLoop (avoid import cycle)
    session_id: str
    console: Console
    extra: dict = field(default_factory=dict)


REPL_COMMANDS: dict[str, ReplCommand] = {}


def repl_command(name: str, description: str):
    """Decorator to register a REPL command."""
    def decorator(fn):
        REPL_COMMANDS[name] = ReplCommand(name, description, fn)
        return fn
    return decorator


async def dispatch_command(text: str, ctx: ReplContext) -> bool:
    """Try to dispatch a /command. Returns True if handled."""
    if not text.startswith("/"):
        return False
    parts = text[1:].split(None, 1)
    cmd_name = parts[0].lower()
    cmd_args = parts[1] if len(parts) > 1 else ""
    if cmd_name in REPL_COMMANDS:
        await REPL_COMMANDS[cmd_name].handler(cmd_args, ctx)
        return True
    ctx.console.print(f"  [dim]Unknown command: /{cmd_name}. Try /help[/dim]")
    return True


# ---------------------------------------------------------------------------
# Built-in commands
# ---------------------------------------------------------------------------

@repl_command("help", "Show available commands")
async def cmd_help(args: str, ctx: ReplContext) -> None:
    for cmd in sorted(REPL_COMMANDS.values(), key=lambda c: c.name):
        ctx.console.print(f"  [bold]/{cmd.name}[/bold]  {cmd.description}")


@repl_command("logs", "Toggle runtime logs")
async def cmd_logs(args: str, ctx: ReplContext) -> None:
    from loguru import logger
    ctx.display_mode.logs = not ctx.display_mode.logs
    if ctx.display_mode.logs:
        logger.enable("picobot")
    else:
        logger.disable("picobot")
    state = "on" if ctx.display_mode.logs else "off"
    ctx.console.print(f"  [dim]Runtime logs: {state}[/dim]")


@repl_command("stream", "Toggle LLM streaming")
async def cmd_stream(args: str, ctx: ReplContext) -> None:
    ctx.display_mode.stream = not ctx.display_mode.stream
    state = "on" if ctx.display_mode.stream else "off"
    ctx.console.print(f"  [dim]LLM streaming: {state}[/dim]")


@repl_command("tools", "Toggle tool call display")
async def cmd_tools(args: str, ctx: ReplContext) -> None:
    ctx.display_mode.show_tools = not ctx.display_mode.show_tools
    state = "on" if ctx.display_mode.show_tools else "off"
    ctx.console.print(f"  [dim]Tool display: {state}[/dim]")


@repl_command("status", "Show session info and context usage")
async def cmd_status(args: str, ctx: ReplContext) -> None:
    loop = ctx.agent_loop
    tokens = loop.last_context_tokens
    budget = loop.budget.budget
    pct = int(tokens * 100 / budget) if budget else 0
    ctx.console.print(f"  Session: {ctx.session_id}")
    ctx.console.print(f"  Context: {tokens:,}/{budget:,} tokens ({pct}%)")
    ctx.console.print(f"  Model: {loop.model}")
    mode = ctx.display_mode
    flags = []
    if mode.stream:
        flags.append("stream")
    if mode.show_tools:
        flags.append("tools")
    if mode.logs:
        flags.append("logs")
    ctx.console.print(f"  Display: {', '.join(flags) if flags else 'default'}")


# ---------------------------------------------------------------------------
# Tab completion
# ---------------------------------------------------------------------------

class PicobotCompleter(Completer):
    """Handles /commands and @references."""

    def __init__(self, commands: dict[str, ReplCommand], workspace=None, kb_base=None):
        self._commands = commands
        self._workspace = workspace
        self._kb_base = kb_base

    def get_completions(self, document, complete_event):
        text = document.text_before_cursor
        word = document.get_word_before_cursor(WORD=True)

        if word.startswith("/") and text.lstrip() == word:
            # Slash command at start of line
            yield from self._complete_commands(word)
        elif word.startswith("@kb/") and self._kb_base:
            yield from self._complete_kb(word)
        elif word.startswith("@./") or word.startswith("@~/"):
            yield from self._complete_file(word)

    def _complete_commands(self, word):
        prefix = word[1:].lower()
        for name in sorted(self._commands):
            if name.startswith(prefix):
                yield Completion(
                    f"/{name}",
                    start_position=-len(word),
                    display_meta=self._commands[name].description,
                )

    def _complete_kb(self, word):
        prefix = word[4:]  # strip "@kb/"
        try:
            for path in sorted(self._kb_base.rglob("*.md")):
                rel = str(path.relative_to(self._kb_base))
                if rel.startswith(prefix):
                    yield Completion(f"@kb/{rel}", start_position=-len(word))
        except Exception:
            pass

    def _complete_file(self, word):
        from pathlib import Path
        prefix = word[1:]  # strip "@"
        if prefix.startswith("./") and self._workspace:
            search_dir = self._workspace
            prefix = prefix[2:]
        elif prefix.startswith("~/"):
            search_dir = Path.home()
            prefix = prefix[2:]
        else:
            return

        base = search_dir / prefix
        parent = base.parent if not base.is_dir() else base
        stem = base.name if not base.is_dir() else ""
        if not parent.is_dir():
            return
        try:
            for entry in sorted(parent.iterdir()):
                if entry.name.startswith("."):
                    continue
                if stem and not entry.name.startswith(stem):
                    continue
                rel = str(entry.relative_to(search_dir))
                suffix = "/" if entry.is_dir() else ""
                display_prefix = "@./" if search_dir == self._workspace else "@~/"
                yield Completion(
                    f"{display_prefix}{rel}{suffix}",
                    start_position=-len(word),
                )
        except Exception:
            pass
