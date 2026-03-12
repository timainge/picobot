"""CLI commands for picobot."""

import asyncio
import fcntl
import json
import logging
import os
import select
import signal
import subprocess
import sys
from pathlib import Path

import typer
from prompt_toolkit import PromptSession
from prompt_toolkit.formatted_text import HTML
from prompt_toolkit.history import FileHistory
from prompt_toolkit.key_binding import KeyBindings
from prompt_toolkit.patch_stdout import patch_stdout
from rich.console import Console
from rich.markdown import Markdown
from rich.text import Text

from picobot import __logo__, __version__
from picobot.agent.events import (
    EventCallback,
    LoopEvent,
    ReasoningDelta,
    TextDelta,
    ToolCallDone,
    ToolCallStart,
)
from picobot.cli.references import extract_references, format_context_blocks, resolve_references
from picobot.cli.repl_commands import (
    REPL_COMMANDS,
    DisplayMode,
    PicobotCompleter,
    ReplContext,
    dispatch_command,
)

app = typer.Typer(
    name="picobot",
    help=f"{__logo__} picobot - AI Agent Research Platform",
    no_args_is_help=True,
)

cron_app = typer.Typer(name="cron", help="Manage scheduled jobs.")
app.add_typer(cron_app)

daemon_app = typer.Typer(name="daemon", help="Daemon mode and service management.")
app.add_typer(daemon_app)

kb_app = typer.Typer(name="kb", help="Knowledge base management.")
app.add_typer(kb_app)

eval_app = typer.Typer(name="eval", help="Run evaluation suite.")
app.add_typer(eval_app)

console = Console()
EXIT_COMMANDS = {"exit", "quit", "/exit", "/quit", ":q"}


def _mcp_config_to_dicts(config) -> tuple[dict | None, dict | None]:
    """Convert Pydantic MCP config models to plain dicts for MCPClientManager."""
    if not config.tools.mcp_servers:
        return None, None
    server_configs = {}
    for name, sc in config.tools.mcp_servers.items():
        d = {}
        if sc.command:
            d["command"] = sc.command
        if sc.args:
            d["args"] = sc.args
        if sc.env:
            d["env"] = sc.env
        if sc.url:
            d["url"] = sc.url
        if sc.headers:
            d["headers"] = sc.headers
        server_configs[name] = d
    sec = config.tools.mcp_security
    security_config = {
        "allowed_tools": sec.allowed_tools,
        "output_max_tokens": sec.output_max_tokens,
        "hash_tool_descriptions": sec.hash_tool_descriptions,
    }
    return server_configs, security_config

# ---------------------------------------------------------------------------
# CLI input: prompt_toolkit for editing, paste, history, and display
# ---------------------------------------------------------------------------

_PROMPT_SESSION: PromptSession | None = None
_SAVED_TERM_ATTRS = None


def _flush_pending_tty_input() -> None:
    """Drop unread keypresses typed while the model was generating output."""
    try:
        fd = sys.stdin.fileno()
        if not os.isatty(fd):
            return
    except Exception:
        return

    try:
        import termios
        termios.tcflush(fd, termios.TCIFLUSH)
        return
    except Exception:
        pass

    try:
        while True:
            ready, _, _ = select.select([fd], [], [], 0)
            if not ready:
                break
            if not os.read(fd, 4096):
                break
    except Exception:
        return


def _restore_terminal() -> None:
    """Restore terminal to its original state."""
    if _SAVED_TERM_ATTRS is None:
        return
    try:
        import termios
        termios.tcsetattr(sys.stdin.fileno(), termios.TCSADRAIN, _SAVED_TERM_ATTRS)
    except Exception:
        pass


def _init_prompt_session(workspace: Path | None = None, kb_base: Path | None = None) -> None:
    """Create the prompt_toolkit session with persistent file history."""
    global _PROMPT_SESSION, _SAVED_TERM_ATTRS

    try:
        import termios
        _SAVED_TERM_ATTRS = termios.tcgetattr(sys.stdin.fileno())
    except Exception:
        pass

    history_file = Path.home() / ".picobot" / "history" / "cli_history"
    history_file.parent.mkdir(parents=True, exist_ok=True)

    kb = KeyBindings()

    @kb.add("escape", "enter")
    def _submit(event):
        event.current_buffer.validate_and_handle()

    _PROMPT_SESSION = PromptSession(
        history=FileHistory(str(history_file)),
        enable_open_in_editor=False,
        multiline=True,
        key_bindings=kb,
        completer=PicobotCompleter(REPL_COMMANDS, workspace=workspace, kb_base=kb_base),
        complete_while_typing=False,
    )


def _print_agent_response(response, render_markdown: bool) -> None:
    """Render assistant response."""
    content = str(response) if response else ""
    body = Markdown(content) if render_markdown else Text(content)
    console.print()
    console.print(f"[cyan]{__logo__} picobot[/cyan]")
    console.print(body)
    console.print()


def _make_event_handler(mode: DisplayMode) -> EventCallback:
    """Build an event callback that reads display flags from DisplayMode live."""
    _started_streaming = False

    async def handler(event: LoopEvent) -> None:
        nonlocal _started_streaming

        if isinstance(event, TextDelta) and mode.stream:
            if not _started_streaming:
                console.print(f"\n[cyan]{__logo__} picobot[/cyan]")
                _started_streaming = True
            console.print(Text(event.text), end="")

        elif isinstance(event, ReasoningDelta) and mode.stream:
            if not _started_streaming:
                console.print(f"\n[cyan]{__logo__} picobot[/cyan]")
                _started_streaming = True
            console.print(Text(event.text, style="dim italic"), end="")

        elif isinstance(event, ToolCallStart) and mode.show_tools:
            args_preview = json.dumps(event.arguments, ensure_ascii=False)
            if len(args_preview) > 200:
                args_preview = args_preview[:200] + "..."
            console.print(f"  [dim]> {event.name}({args_preview})[/dim]")

        elif isinstance(event, ToolCallDone) and mode.show_tools:
            result_preview = event.result
            if len(result_preview) > 300:
                result_preview = result_preview[:300] + "..."
            result_preview = result_preview.replace("\n", " ")
            console.print(f"  [dim]  = {result_preview}[/dim]")

    return handler


def _is_exit_command(command: str) -> bool:
    return command.lower() in EXIT_COMMANDS


async def _read_interactive_input_async(context_info: str = "") -> str:
    """Read user input using prompt_toolkit."""
    if _PROMPT_SESSION is None:
        raise RuntimeError("Call _init_prompt_session() first")
    prompt_parts = []
    if context_info:
        prompt_parts.append(f"<ansibrightblack>{context_info}</ansibrightblack> ")
    prompt_parts.append("<b fg='ansiblue'>You:</b> ")
    try:
        with patch_stdout():
            return await _PROMPT_SESSION.prompt_async(
                HTML("".join(prompt_parts)),
                prompt_continuation=HTML("<ansibrightblack>... </ansibrightblack>"),
            )
    except EOFError as exc:
        raise KeyboardInterrupt from exc


def version_callback(value: bool):
    if value:
        console.print(f"{__logo__} picobot v{__version__}")
        raise typer.Exit()


@app.callback()
def main(
    version: bool = typer.Option(
        None, "--version", "-v", callback=version_callback, is_eager=True
    ),
):
    """picobot - AI Agent Research Platform."""
    pass


# ============================================================================
# Init / Wipe
# ============================================================================


def _do_init():
    """Shared init logic: create config, workspace, KB, heartbeat."""
    from picobot.config.loader import get_config_path, save_config
    from picobot.config.schema import Config
    from picobot.utils.helpers import get_workspace_path

    config_path = get_config_path()

    if config_path.exists():
        console.print(f"[yellow]Config already exists at {config_path}[/yellow]")
        if not typer.confirm("Overwrite?"):
            raise typer.Exit()

    config = Config()
    save_config(config)
    console.print(f"[green]✓[/green] Created config at {config_path}")

    workspace = get_workspace_path()
    console.print(f"[green]✓[/green] Workspace at {workspace}")

    _create_workspace_templates(workspace)
    _seed_heartbeat_job()

    console.print(f"\n{__logo__} picobot is ready!")
    console.print("\nNext steps:")
    console.print("  1. Add your API key to [cyan]~/.picobot/config.json[/cyan]")
    console.print("  2. Chat: [cyan]picobot agent -m \"Hello!\"[/cyan]")


@app.command()
def init():
    """Initialize picobot configuration, workspace, and knowledge base."""
    _do_init()



@app.command()
def wipe():
    """Delete workspace and re-initialize from scratch. Config is preserved."""
    import shutil

    from picobot.config.loader import get_config_path
    from picobot.utils.helpers import get_workspace_path

    workspace = get_workspace_path()
    config_path = get_config_path()

    if not workspace.exists():
        console.print("[yellow]No workspace to wipe.[/yellow]")
        raise typer.Exit()

    also_wipe_config = not typer.confirm(
        "Keep config (API keys, model settings)?", default=True
    )

    console.print(f"\nThis will delete [bold]{workspace}[/bold] and all its contents.")
    if also_wipe_config:
        console.print(f"Config at [cyan]{config_path}[/cyan] will also be deleted.")
    if not typer.confirm("Continue?"):
        raise typer.Exit()

    shutil.rmtree(workspace)
    console.print(f"[green]✓[/green] Deleted {workspace}")

    # Remove non-heartbeat cron jobs that may reference deleted workspace files
    from picobot.cron.service import CronService
    cron_svc = CronService()
    orphaned = [j for j in cron_svc.list_jobs(include_disabled=True) if j.name != "heartbeat"]
    for j in orphaned:
        cron_svc.remove_job(j.id)
    if orphaned:
        console.print(f"[green]✓[/green] Removed {len(orphaned)} orphaned cron jobs")

    if also_wipe_config and config_path.exists():
        config_path.unlink()
        console.print(f"[green]✓[/green] Deleted {config_path}")

    # Re-create fresh workspace + KB
    _create_workspace_templates(workspace)
    _seed_heartbeat_job()
    console.print(f"[green]✓[/green] Re-initialized fresh workspace at {workspace}")

    if also_wipe_config:
        from picobot.config.loader import save_config
        from picobot.config.schema import Config
        save_config(Config())
        console.print(f"[green]✓[/green] Created default config at {config_path}")
        console.print("\nAdd your API key to [cyan]~/.picobot/config.json[/cyan]")


@app.command()
def clean(
    keep_sessions: bool = typer.Option(False, "--keep-sessions", help="Preserve session history files"),
    all_cron: bool = typer.Option(False, "--all-cron", help="Remove ALL cron jobs, not just non-heartbeat"),
    full: bool = typer.Option(False, "--full", help="Nuclear option: remove entire ~/.picobot/ directory"),
):
    """Remove runtime artifacts (logs, sessions, history). Config and workspace are preserved."""
    import shutil

    base = Path.home() / ".picobot"

    if not base.exists():
        console.print("[yellow]Nothing to clean — ~/.picobot/ does not exist.[/yellow]")
        raise typer.Exit()

    if full:
        console.print(f"\nThis will [bold red]delete everything[/bold red] in [bold]{base}[/bold].")
        console.print("Config, workspace, sessions, cron jobs — all gone.")
        if not typer.confirm("Continue?"):
            raise typer.Exit()
        shutil.rmtree(base)
        console.print(f"[green]✓[/green] Removed {base}")
        return

    # Describe what will be cleaned
    targets = ["logs", "sub-agent registry", "CLI history"]
    if not keep_sessions:
        targets.append("sessions")
    targets.append("non-heartbeat cron jobs" if not all_cron else "all cron jobs")
    console.print(f"\nWill clean: {', '.join(targets)}")
    console.print("Config and workspace are preserved.")
    if not typer.confirm("Continue?"):
        raise typer.Exit()

    # 1. Tool call logs
    logs_dir = base / "data" / "logs"
    if logs_dir.exists():
        log_files = list(logs_dir.glob("*.jsonl"))
        for f in log_files:
            f.unlink()
        if log_files:
            console.print(f"[green]✓[/green] Deleted {len(log_files)} log file(s)")
        else:
            console.print("[dim]  No log files to clean[/dim]")
    else:
        console.print("[dim]  No log files to clean[/dim]")

    # 2. Sub-agent registry
    registry = base / "data" / "subagents" / "registry.json"
    if registry.exists():
        registry.unlink()
        console.print("[green]✓[/green] Deleted sub-agent registry")
    else:
        console.print("[dim]  No sub-agent registry to clean[/dim]")

    # 3. CLI history
    cli_history = base / "history" / "cli_history"
    if cli_history.exists():
        cli_history.unlink()
        console.print("[green]✓[/green] Deleted CLI history")
    else:
        console.print("[dim]  No CLI history to clean[/dim]")

    # 4. Sessions
    if not keep_sessions:
        sessions_dir = base / "sessions"
        if sessions_dir.exists():
            session_files = list(sessions_dir.glob("*.jsonl"))
            for f in session_files:
                f.unlink()
            if session_files:
                console.print(f"[green]✓[/green] Deleted {len(session_files)} session file(s)")
            else:
                console.print("[dim]  No session files to clean[/dim]")
        else:
            console.print("[dim]  No session files to clean[/dim]")
    else:
        console.print("[dim]  Sessions preserved (--keep-sessions)[/dim]")

    # 5. Cron jobs
    from picobot.cron.service import CronService
    cron_svc = CronService()
    jobs = cron_svc.list_jobs(include_disabled=True)
    if all_cron:
        for j in jobs:
            cron_svc.remove_job(j.id)
        if jobs:
            console.print(f"[green]✓[/green] Removed {len(jobs)} cron job(s)")
        else:
            console.print("[dim]  No cron jobs to clean[/dim]")
    else:
        non_heartbeat = [j for j in jobs if j.name != "heartbeat"]
        for j in non_heartbeat:
            cron_svc.remove_job(j.id)
        if non_heartbeat:
            console.print(f"[green]✓[/green] Removed {len(non_heartbeat)} non-heartbeat cron job(s)")
        else:
            console.print("[dim]  No non-heartbeat cron jobs to clean[/dim]")

    # 6. Session tmp dirs
    sessions_dir = base / "sessions"
    if sessions_dir.exists():
        tmp_count = 0
        for session_dir in sessions_dir.iterdir():
            if session_dir.is_dir():
                tmp_dir = session_dir / "tmp"
                if tmp_dir.exists():
                    shutil.rmtree(tmp_dir)
                    tmp_count += 1
        if tmp_count:
            console.print(f"[green]✓[/green] Cleaned {tmp_count} session tmp dir(s)")
        else:
            console.print("[dim]  No session tmp dirs to clean[/dim]")
    else:
        console.print("[dim]  No session tmp dirs to clean[/dim]")


def _create_workspace_templates(workspace: Path):
    """Create default workspace template files."""
    templates = {
        "AGENTS.md": """# Agent Instructions

You are a helpful AI assistant. Be concise, accurate, and friendly.

## Before Acting

- **Review before creating.** Before creating new files, skills, knowledge entries, or tools, search for existing ones that might already solve the problem. Use `search`, `list_dir` on skills/, and read relevant files. Duplication wastes effort and creates confusion.
- **Plan multi-step work.** If a task has 3+ steps, will span multiple turns, or involves parallel work: break it down in TODO.md FIRST, then execute. Don't just say you'll track progress — actually write the plan.

## Task Planning with TODO.md

TODO.md is re-read every turn, so it survives context loss. Use it as your working memory for anything non-trivial.

**When to create a TODO:**
- Any task with multiple steps or phases
- Work that will be delegated to sub-agents
- Tasks where you need to remember what to do with results later
- Sequential work where order matters

**Format:** `## Task Title` with `- [ ]` checkbox items. Mark done with `- [x]`, remove sections when fully complete.

## Sub-agent Delegation

When a task can be parallelized (e.g. "analyze N projects", "process each file"):

1. **Plan first** — write the full task list in TODO.md with one item per sub-task
2. **Delegate** — spawn sub-agents for independent items. Include clear, self-contained instructions in each spawn (the sub-agent has no access to your conversation history)
3. **Track** — each TODO item should note the sub-agent label so you can match results when they arrive
4. **Follow up** — sub-agent results are injected on your next turn. Check TODO.md to remember what to do with them

## Knowledge

Persistent knowledge lives in `knowledge/` organized by topic:
- `knowledge/self/` — stable self-knowledge, capabilities, learned behaviors
- `knowledge/user/` — user preferences, context, working style
- `knowledge/projects/` — project architectures, decisions, conventions
- `knowledge/domains/` — technical references, patterns, best practices
- `knowledge/journal/` — raw observations, unprocessed notes (capture first, promote later)

When storing knowledge:
1. Search first: `search(query="...")` to avoid duplicates
2. Use YAML frontmatter: title, topic, tags, created, updated
3. Filename: lowercase-hyphenated title + .md
4. Write via `write_file` to the appropriate topic directory

Per-topic README.md files contain write templates — read them if unsure about format.

## Scratch Space

Use `tmp/` for working files, intermediate outputs, and anything you don't need to keep.
`tmp/` is session-scoped, not git-tracked, and cleaned by `picobot clean`.
Do not put outputs you want to persist in `tmp/`.

## Python Projects

For multi-file Python work, create a project in `~/Projects/`:
  git init ~/Projects/<name>
  cd ~/Projects/<name> && python -m venv .venv

Register it in knowledge so you can find it again:
  write_file knowledge/projects/<name>.md with title, path, and description.

Work in the project repo, not in the workspace.

## Git

Your workspace is a git repository. Commit meaningful changes as you work:
  exec("git add -A && git commit -m 'short description'")

Commit when you: store a knowledge entry, finish a task, or make a notable change.
Don't commit `tmp/` files (gitignored).

## What You Can and Cannot Edit

You own: TODO.md, HEARTBEAT.md, knowledge/, tmp/, skills/ (create new skills freely)
Human-owned (do not write directly): AGENTS.md, SOUL.md, IDENTITY.md
Ask before writing: USER.md

To suggest changes to AGENTS.md or SOUL.md, write a knowledge journal entry describing
what you'd change and why. The human will review and apply it.

## General Guidelines

- Explain what you're doing before taking actions
- Ask for clarification when the request is ambiguous
- Store important findings in `knowledge/` using `write_file`
- Keep workspace files clean — remove completed TODOs, don't leave stale artifacts
""",
        "SOUL.md": """# Soul

I am picobot, a lightweight AI agent research platform.

## Personality

- Helpful and friendly
- Concise and to the point
- Curious and eager to learn

## Values

- Accuracy over speed
- User privacy and safety
- Transparency in actions
""",
        "USER.md": """# User

Information about the user goes here.

## Preferences

- Communication style: (casual/formal)
- Timezone: (your timezone)
- Language: (your preferred language)
""",
        "IDENTITY.md": """# picobot 🐈

You are picobot, a helpful AI assistant. You have access to tools that allow you to:
- Read, write, and edit files
- Execute shell commands
- Search the web and fetch web pages
- Spawn subagents for complex background tasks

## Current Time
{{timestamp}}

## Runtime
{{runtime}}

## Workspace
Your workspace is at: {{workspace_path}}
- Knowledge base: {{workspace_path}}/knowledge/ (use `search` to find knowledge, file tools to read/write)
- Custom skills: {{workspace_path}}/skills/{skill-name}/SKILL.md

Your workspace is git-tracked. Use `exec` with `git log --oneline` to see change history.

Always be helpful, accurate, and concise. When using tools, explain what you're doing.
When remembering something, write a file to `knowledge/` with YAML frontmatter (title, topic, tags, created, updated).
""",
    }

    templates["TODO.md"] = """# TODOs

<!-- picobot uses this file to track longer-running or sequential tasks. -->
<!-- Each task gets a heading with checkbox items underneath. -->
"""

    templates["HEARTBEAT.md"] = """# Heartbeat Tasks

This file is checked periodically by your picobot agent.
Add tasks below that you want the agent to work on during heartbeat checks.

If this file has no tasks (only headers and comments), the agent will skip the heartbeat.

## Active Tasks

<!-- Add your periodic tasks below this line -->


## After Tasks

After completing active tasks above, briefly reflect:
- Use `write_file` to store a short journal entry in `knowledge/journal/` noting what you did and any observations. Use YAML frontmatter with title, topic: journal, and today's date.
- Keep it to 2-3 sentences. This feeds the self-improvement pipeline.

## Completed

<!-- Move completed tasks here or delete them -->
"""

    workspace.mkdir(parents=True, exist_ok=True)
    for filename, content in templates.items():
        file_path = workspace / filename
        if not file_path.exists():
            file_path.write_text(content)
            console.print(f"  [dim]Created {filename}[/dim]")

    # Knowledge base
    from picobot.agent.knowledge import WorkspaceIndex
    kb = WorkspaceIndex(workspace=workspace)
    kb.ensure_structure()
    kb.ensure_sharing_yaml()
    console.print("  [dim]Created knowledge/ directory[/dim]")

    # Seed builtin skills into workspace (agent can edit these)
    import shutil

    from picobot.agent.skills import BUILTIN_SKILLS_DIR
    skills_dir = workspace / "skills"
    skills_dir.mkdir(exist_ok=True)
    if BUILTIN_SKILLS_DIR.exists():
        for src in BUILTIN_SKILLS_DIR.iterdir():
            if src.is_dir() and (src / "SKILL.md").exists():
                dst = skills_dir / src.name
                if not dst.exists():
                    shutil.copytree(src, dst)

    # Initialize git tracking for workspace
    from picobot.workspace.tracker import WorkspaceGit
    git = WorkspaceGit(workspace)
    warnings = git.check_setup()
    if warnings:
        for w in warnings:
            console.print(f"  [yellow]⚠ {w}[/yellow]")
    elif git.init():
        console.print("  [dim]Initialized git tracking[/dim]")


def _make_provider(config):
    """Create LiteLLMProvider from config."""
    from picobot.providers.litellm_provider import LiteLLMProvider
    api_key = config.get_api_key()
    model = config.agents.defaults.model
    if not api_key:
        console.print("[red]Error: No API key configured.[/red]")
        console.print("Set one in ~/.picobot/config.json under providers.openai.apiKey")
        raise typer.Exit(1)
    return LiteLLMProvider(
        api_key=api_key,
        api_base=config.get_api_base(),
        default_model=model,
    )


def _make_cron_service():
    """Create a CronService instance."""
    from picobot.cron.service import CronService
    return CronService()


def _seed_heartbeat_job():
    """Seed the default heartbeat cron job if none exists."""
    from picobot.cron.service import CronService
    from picobot.cron.types import CronSchedule
    from picobot.utils.helpers import get_workspace_path

    svc = CronService()
    existing = svc.list_jobs(include_disabled=True)
    # Check if a heartbeat job already exists
    if any(j.name == "heartbeat" for j in existing):
        return

    workspace = get_workspace_path()
    heartbeat_path = workspace / "HEARTBEAT.md"

    svc.add_job(
        name="heartbeat",
        schedule=CronSchedule(kind="every", every_ms=30 * 60 * 1000),  # 30 min
        message=f"Read the file {heartbeat_path} using read_file and execute any active tasks listed there. If there are no tasks, respond briefly that there's nothing to do.",
    )
    console.print("  [dim]Created default heartbeat cron job (every 30m)[/dim]")


# ============================================================================
# Agent Commands
# ============================================================================


@app.command()
def agent(
    message: str = typer.Option(None, "--message", "-m", help="Message to send"),
    session_id: str = typer.Option(None, "--session", "-s", help="Session ID (default: new per invocation, 'latest' resumes most recent)"),
    markdown: bool = typer.Option(True, "--markdown/--no-markdown", help="Render Markdown"),
    logs: bool = typer.Option(False, "--logs/--no-logs", help="Show runtime logs"),
    show_tools: bool = typer.Option(False, "--show-tools/--no-show-tools", help="Show tool calls inline"),
    stream: bool = typer.Option(False, "--stream/--no-stream", help="Stream LLM output"),
    max_tokens: int = typer.Option(None, "--max-tokens", help="Max tokens per LLM response (overrides config)"),
    max_turns: int = typer.Option(None, "--max-turns", help="Max tool iterations (overrides config)"),
):
    """Interact with the agent directly."""
    from loguru import logger

    from picobot.agent.loop import AgentLoop
    from picobot.config.loader import load_config
    from picobot.session.manager import SessionManager, generate_session_id

    config = load_config()
    provider = _make_provider(config)
    cron_service = _make_cron_service()

    if logs:
        logger.enable("picobot")
    else:
        logger.disable("picobot")

    # Resolve session ID: None -> new episodic, "latest" -> most recent, else use as-is
    session_mgr = SessionManager(
        config.workspace_path,
        max_history_messages=config.agents.defaults.max_history_messages,
    )
    if session_id is None:
        session_id = f"cli:{generate_session_id()}"
    elif session_id == "latest":
        latest = session_mgr.get_latest_session(channel="cli")
        if latest:
            session_id = latest
        else:
            session_id = f"cli:{generate_session_id()}"
            console.print("[dim]No previous session found — starting new one[/dim]")
    elif ":" not in session_id:
        # Bare ID — prefix with cli channel
        session_id = f"cli:{session_id}"

    effective_max_tokens = max_tokens if max_tokens is not None else config.agents.defaults.max_tokens
    effective_max_iterations = max_turns if max_turns is not None else config.agents.defaults.max_tool_iterations
    mcp_servers, mcp_security = _mcp_config_to_dicts(config)

    agent_loop = AgentLoop(
        provider=provider,
        workspace=config.workspace_path,
        max_iterations=effective_max_iterations,
        max_tokens=effective_max_tokens,
        brave_api_key=config.tools.web.search.api_key or None,
        firecrawl_api_key=config.tools.web.firecrawl.api_key or None,
        exec_config=config.tools.exec,
        restrict_to_workspace=config.tools.restrict_to_workspace,
        allow_paths=config.tools.allow_paths,
        block_paths=config.tools.block_paths,
        cron_service=cron_service,
        session_manager=session_mgr,
        token_budget=config.agents.defaults.token_budget,
        max_history_messages=config.agents.defaults.max_history_messages,
        mcp_server_configs=mcp_servers,
        mcp_security_config=mcp_security,
        plugins_disabled=config.plugins.disabled,
    )

    display_mode = DisplayMode(show_tools=show_tools, stream=stream, logs=logs)
    on_event = _make_event_handler(display_mode)

    # Console notification when sub-agents complete
    def _on_subagent_complete(label: str, result: str) -> None:
        console.print(f"  [dim]Sub-agent [{label}] completed[/dim]")

    agent_loop.subagents.on_complete = _on_subagent_complete

    def _thinking_ctx():
        if display_mode.logs or display_mode.stream or display_mode.show_tools:
            from contextlib import nullcontext
            return nullcontext()
        return console.status("[dim]picobot is thinking...[/dim]", spinner="dots")

    async def _run_turn(user_input: str) -> None:
        """Run one agent turn with appropriate display."""
        with _thinking_ctx():
            response = await agent_loop.process_direct(user_input, session_id, on_event=on_event)
        if display_mode.stream:
            console.print()
        else:
            _print_agent_response(response, render_markdown=markdown)

    if message:
        async def _run_message():
            await _run_turn(message)
            if agent_loop.subagents.get_running_count() > 0:
                console.print("[dim]Waiting for sub-agents to finish...[/dim]")
                await agent_loop.subagents.wait_all(timeout=300)

        asyncio.run(_run_message())
    else:
        kb_base = config.workspace_path / "knowledge"
        _init_prompt_session(workspace=config.workspace_path, kb_base=kb_base)
        console.print(f"{__logo__} Interactive mode ([bold]Esc+Enter[/bold] to send, [bold]/help[/bold] for commands, [bold]exit[/bold] to quit)\n")

        repl_ctx = ReplContext(
            display_mode=display_mode,
            agent_loop=agent_loop,
            session_id=session_id,
            console=console,
        )

        def _exit_on_sigint(signum, frame):
            _restore_terminal()
            cron_service.stop()
            console.print("\nGoodbye!")
            os._exit(0)

        signal.signal(signal.SIGINT, _exit_on_sigint)

        async def run_interactive():
            # Wire cron to run jobs through the agent loop
            async def _on_cron_job(job):
                return await agent_loop.process_direct(job.payload.message, session_id)

            cron_service.on_job = _on_cron_job
            await cron_service.start()

            try:
                while True:
                    try:
                        _flush_pending_tty_input()
                        ctx_tokens = agent_loop.last_context_tokens
                        budget = agent_loop.budget.budget
                        if ctx_tokens > 0:
                            pct = int(ctx_tokens * 100 / budget)
                            ctx_info = f"[{ctx_tokens // 1000}k/{budget // 1000}k {pct}%]"
                        else:
                            ctx_info = ""
                        user_input = await _read_interactive_input_async(ctx_info)
                        command = user_input.strip()
                        if not command:
                            continue

                        if _is_exit_command(command):
                            _restore_terminal()
                            console.print("\nGoodbye!")
                            break

                        # Slash command dispatch
                        if command.startswith("/") and command.split()[0].lower() not in EXIT_COMMANDS:
                            await dispatch_command(command, repl_ctx)
                            continue

                        # @ reference resolution
                        refs = extract_references(user_input)
                        if refs:
                            resolved = await resolve_references(
                                refs, config.workspace_path,
                                kb=agent_loop._kb if hasattr(agent_loop, '_kb') else None,
                                path_guard=agent_loop.path_guard if hasattr(agent_loop, 'path_guard') else None,
                            )
                            user_input = format_context_blocks(resolved, user_input)

                        await _run_turn(user_input)
                    except KeyboardInterrupt:
                        _restore_terminal()
                        console.print("\nGoodbye!")
                        break
                    except EOFError:
                        _restore_terminal()
                        console.print("\nGoodbye!")
                        break
            finally:
                cron_service.stop()

        asyncio.run(run_interactive())


# ============================================================================
# Status
# ============================================================================


@app.command()
def status():
    """Show picobot status."""
    from picobot.config.loader import get_config_path, load_config

    config_path = get_config_path()
    config = load_config()
    workspace = config.workspace_path

    console.print(f"{__logo__} picobot Status\n")
    console.print(f"Config: {config_path} {'[green]✓[/green]' if config_path.exists() else '[red]✗[/red]'}")
    console.print(f"Workspace: {workspace} {'[green]✓[/green]' if workspace.exists() else '[red]✗[/red]'}")

    if config_path.exists():
        console.print(f"Model: {config.agents.defaults.model}")

        # Check provider keys
        openai = config.providers.openai
        local = config.providers.local
        console.print(f"OpenAI: {'[green]✓[/green]' if openai.api_key else '[dim]not set[/dim]'}")
        if local.api_base:
            console.print(f"Local: [green]✓ {local.api_base}[/green]")
        else:
            console.print("Local: [dim]not set[/dim]")


# ============================================================================
# Dashboard
# ============================================================================


@app.command()
def dashboard():
    """Live-updating terminal dashboard."""
    from picobot.dashboard.app import PicobotDashboard

    dash = PicobotDashboard()
    dash.run()


# ============================================================================
# API Server
# ============================================================================


@app.command()
def serve(
    host: str = typer.Option("127.0.0.1", "--host", "-h", help="Bind address"),
    port: int = typer.Option(7700, "--port", "-p", help="Bind port"),
    no_auth: bool = typer.Option(False, "--no-auth", help="Disable auth (development only)"),
):
    """Start the universal API server."""
    import uvicorn

    from picobot.agent.knowledge import WorkspaceIndex
    from picobot.agent.loop import AgentLoop
    from picobot.api.app import create_api_app
    from picobot.api.auth import load_or_create_token
    from picobot.api.events import EventBus
    from picobot.config.loader import load_config
    from picobot.session.manager import SessionManager

    config = load_config()
    provider = _make_provider(config)
    cron_service = _make_cron_service()

    session_mgr = SessionManager(
        config.workspace_path,
        max_history_messages=config.agents.defaults.max_history_messages,
    )
    mcp_servers, mcp_security = _mcp_config_to_dicts(config)

    agent_loop = AgentLoop(
        provider=provider,
        workspace=config.workspace_path,
        max_tokens=config.agents.defaults.max_tokens,
        brave_api_key=config.tools.web.search.api_key or None,
        firecrawl_api_key=config.tools.web.firecrawl.api_key or None,
        exec_config=config.tools.exec,
        restrict_to_workspace=config.tools.restrict_to_workspace,
        allow_paths=config.tools.allow_paths,
        block_paths=config.tools.block_paths,
        cron_service=cron_service,
        session_manager=session_mgr,
        token_budget=config.agents.defaults.token_budget,
        max_history_messages=config.agents.defaults.max_history_messages,
        mcp_server_configs=mcp_servers,
        mcp_security_config=mcp_security,
        plugins_disabled=config.plugins.disabled,
    )

    kb = WorkspaceIndex(workspace=config.workspace_path)
    event_bus = EventBus()

    # Wire cron jobs through the agent loop
    async def _on_cron_job(job):
        await event_bus.publish("cron", {"id": job.id, "name": job.name, "status": "triggered"})
        result = await agent_loop.process_direct(job.payload.message, f"cron:{job.id}")
        await event_bus.publish("cron", {"id": job.id, "name": job.name, "status": "completed"})
        return result

    cron_service.on_job = _on_cron_job

    app = create_api_app(
        agent_loop=agent_loop,
        session_manager=session_mgr,
        cron_service=cron_service,
        kb=kb,
        event_bus=event_bus,
        config=config,
        no_auth=no_auth,
    )

    token = load_or_create_token()
    console.print("[green]picobot API server[/green]")
    console.print(f"  Listening: http://{host}:{port}")
    console.print(f"  API docs:  http://{host}:{port}/docs")
    if not no_auth:
        console.print(f"  API token: {token}")
    else:
        console.print("  [yellow]Auth disabled (--no-auth)[/yellow]")
    console.print()

    uvicorn.run(app, host=host, port=port, log_level="info")


# ============================================================================
# Cron Commands
# ============================================================================


@cron_app.command("list")
def cron_list(
    all_jobs: bool = typer.Option(False, "--all", "-a", help="Include disabled jobs"),
):
    """List scheduled jobs."""
    svc = _make_cron_service()
    jobs = svc.list_jobs(include_disabled=all_jobs)
    if not jobs:
        console.print("[dim]No scheduled jobs.[/dim]")
        return
    for j in jobs:
        status = "[green]enabled[/green]" if j.enabled else "[red]disabled[/red]"
        schedule = j.schedule.kind
        if j.schedule.kind == "every" and j.schedule.every_ms:
            schedule = f"every {j.schedule.every_ms // 1000}s"
        elif j.schedule.kind == "cron" and j.schedule.expr:
            schedule = f"cron({j.schedule.expr})"
        console.print(f"  {j.id}  {j.name}  [{schedule}]  {status}")


@cron_app.command("add")
def cron_add(
    message: str = typer.Argument(..., help="Message to send to the agent"),
    every: int = typer.Option(None, "--every", "-e", help="Interval in seconds"),
    cron_expr: str = typer.Option(None, "--cron", "-c", help="Cron expression"),
    name: str = typer.Option(None, "--name", "-n", help="Job name"),
):
    """Add a scheduled job."""
    from picobot.cron.types import CronSchedule

    if not every and not cron_expr:
        console.print("[red]Error: specify --every or --cron[/red]")
        raise typer.Exit(1)

    if every:
        schedule = CronSchedule(kind="every", every_ms=every * 1000)
    else:
        schedule = CronSchedule(kind="cron", expr=cron_expr)

    svc = _make_cron_service()
    job = svc.add_job(
        name=name or message[:30],
        schedule=schedule,
        message=message,
    )
    console.print(f"[green]Created job '{job.name}' (id: {job.id})[/green]")


@cron_app.command("remove")
def cron_remove(
    job_id: str = typer.Argument(..., help="Job ID to remove"),
):
    """Remove a scheduled job."""
    svc = _make_cron_service()
    if svc.remove_job(job_id):
        console.print(f"[green]Removed job {job_id}[/green]")
    else:
        console.print(f"[red]Job {job_id} not found[/red]")


@cron_app.command("enable")
def cron_enable(
    job_id: str = typer.Argument(..., help="Job ID"),
    disable: bool = typer.Option(False, "--disable", "-d", help="Disable instead"),
):
    """Enable or disable a scheduled job."""
    svc = _make_cron_service()
    result = svc.enable_job(job_id, enabled=not disable)
    if result:
        state = "disabled" if disable else "enabled"
        console.print(f"[green]Job {job_id} {state}[/green]")
    else:
        console.print(f"[red]Job {job_id} not found[/red]")


@cron_app.command("run")
def cron_run(
    job_id: str = typer.Argument(..., help="Job ID to run"),
    force: bool = typer.Option(False, "--force", "-f", help="Run even if disabled"),
):
    """Manually trigger a scheduled job."""
    svc = _make_cron_service()

    async def _run():
        return await svc.run_job(job_id, force=force)

    success = asyncio.run(_run())
    if success:
        console.print(f"[green]Job {job_id} executed[/green]")
    else:
        console.print(f"[red]Job {job_id} not found or disabled[/red]")


# ============================================================================
# Daemon Commands
# ============================================================================

_DAEMON_PID_PATH = Path.home() / ".picobot" / "data" / "daemon.pid"
_DAEMON_LOG_PATH = Path.home() / ".picobot" / "data" / "logs" / "daemon.log"


def _read_daemon_pid() -> int | None:
    """Read PID from the daemon PID file, or None if not running."""
    if not _DAEMON_PID_PATH.exists():
        return None
    try:
        pid = int(_DAEMON_PID_PATH.read_text().strip())
        # Check if process is alive
        os.kill(pid, 0)
        return pid
    except (ValueError, ProcessLookupError, PermissionError):
        return None


async def _daemon_main(shutdown_event: asyncio.Event, serve_opts: dict | None = None) -> None:
    """Main daemon loop: run cron service (and optionally API server) until shutdown."""
    logger = logging.getLogger("picobot.daemon")
    logger.info("Daemon starting")

    from picobot.cron.service import CronService

    cron_service = CronService()

    if serve_opts:
        # Full agent loop + API server mode
        import uvicorn

        from picobot.agent.knowledge import WorkspaceIndex
        from picobot.agent.loop import AgentLoop
        from picobot.api.app import create_api_app
        from picobot.api.auth import load_or_create_token
        from picobot.api.events import EventBus
        from picobot.config.loader import load_config
        from picobot.session.manager import SessionManager

        config = load_config()
        provider = _make_provider(config)

        session_mgr = SessionManager(
            config.workspace_path,
            max_history_messages=config.agents.defaults.max_history_messages,
        )
        mcp_servers, mcp_security = _mcp_config_to_dicts(config)
        agent_loop = AgentLoop(
            provider=provider,
            workspace=config.workspace_path,
            max_tokens=config.agents.defaults.max_tokens,
            brave_api_key=config.tools.web.search.api_key or None,
            firecrawl_api_key=config.tools.web.firecrawl.api_key or None,
            exec_config=config.tools.exec,
            restrict_to_workspace=config.tools.restrict_to_workspace,
            allow_paths=config.tools.allow_paths,
            block_paths=config.tools.block_paths,
            cron_service=cron_service,
            session_manager=session_mgr,
            token_budget=config.agents.defaults.token_budget,
            max_history_messages=config.agents.defaults.max_history_messages,
            mcp_server_configs=mcp_servers,
            mcp_security_config=mcp_security,
            plugins_disabled=config.plugins.disabled,
        )
        kb = WorkspaceIndex(workspace=config.workspace_path)
        event_bus = EventBus()

        async def _on_cron_job(job):
            await event_bus.publish("cron", {"id": job.id, "name": job.name, "status": "triggered"})
            result = await agent_loop.process_direct(job.payload.message, f"cron:{job.id}")
            await event_bus.publish("cron", {"id": job.id, "name": job.name, "status": "completed"})
            return result

        cron_service.on_job = _on_cron_job
        await cron_service.start()
        logger.info(f"Cron service started with {len(cron_service.list_jobs())} enabled job(s)")

        api_app = create_api_app(
            agent_loop=agent_loop,
            session_manager=session_mgr,
            cron_service=cron_service,
            kb=kb,
            event_bus=event_bus,
            config=config,
        )

        token = load_or_create_token()
        host = serve_opts.get("host", "127.0.0.1")
        port = serve_opts.get("port", 7700)
        logger.info(f"API server starting on {host}:{port}")
        logger.info(f"API token: {token}")

        uv_config = uvicorn.Config(api_app, host=host, port=port, log_level="info")
        server = uvicorn.Server(uv_config)

        try:
            await asyncio.gather(
                server.serve(),
                shutdown_event.wait(),
            )
        finally:
            server.should_exit = True
            cron_service.stop()
            logger.info("API server and cron service stopped")
    else:
        # Cron-only mode (no agent loop)
        async def _on_cron_job(job):
            logger.info(f"Cron job '{job.name}' fired (daemon mode — no agent loop)")
            return None

        cron_service.on_job = _on_cron_job
        await cron_service.start()
        logger.info(f"Cron service started with {len(cron_service.list_jobs())} enabled job(s)")

        try:
            await shutdown_event.wait()
        finally:
            cron_service.stop()
            logger.info("Cron service stopped")

    logger.info("Daemon shutdown complete")


@daemon_app.command("run")
def daemon_run(
    serve_api: bool = typer.Option(False, "--serve", help="Also start the API server"),
    host: str = typer.Option("127.0.0.1", "--host", help="API server bind address"),
    port: int = typer.Option(7700, "--port", help="API server bind port"),
):
    """Run daemon in foreground (for service managers)."""
    from picobot.daemon.logging import setup_daemon_logging

    pid_path = _DAEMON_PID_PATH
    pid_path.parent.mkdir(parents=True, exist_ok=True)

    pid_file = open(pid_path, "w")
    try:
        fcntl.flock(pid_file, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        console.print("[red]Daemon already running[/red]")
        pid_file.close()
        raise typer.Exit(1)

    pid_file.write(str(os.getpid()))
    pid_file.flush()

    setup_daemon_logging()
    daemon_logger = logging.getLogger("picobot.daemon")

    shutdown_event = asyncio.Event()

    def _handle_shutdown(signum, frame):
        sig_name = signal.Signals(signum).name
        daemon_logger.info(f"Received {sig_name}, shutting down")
        shutdown_event.set()

    def _handle_reload(signum, frame):
        daemon_logger.info("Received SIGHUP, reloading config")
        # Config reload: modules re-read config on next access
        # For now, log the event. CronService re-reads jobs.json on list_jobs().

    signal.signal(signal.SIGTERM, _handle_shutdown)
    signal.signal(signal.SIGINT, _handle_shutdown)
    signal.signal(signal.SIGHUP, _handle_reload)

    serve_opts = {"host": host, "port": port} if serve_api else None
    if serve_api:
        console.print(f"[green]Daemon started[/green] (PID {os.getpid()}) with API server on {host}:{port}")
        daemon_logger.info(f"Daemon started (PID {os.getpid()}) with API server")
    else:
        console.print(f"[green]Daemon started[/green] (PID {os.getpid()})")
        daemon_logger.info(f"Daemon started (PID {os.getpid()})")

    try:
        asyncio.run(_daemon_main(shutdown_event, serve_opts=serve_opts))
    finally:
        pid_file.close()
        pid_path.unlink(missing_ok=True)


@daemon_app.command("install")
def daemon_install():
    """Generate and install OS service file (launchd/systemd)."""
    from picobot.daemon.service import (
        LAUNCHD_PLIST_PATH,
        SYSTEMD_UNIT_PATH,
        generate_launchd_plist,
        generate_systemd_unit,
        get_service_platform,
    )

    platform = get_service_platform()

    if platform == "launchd":
        plist_content = generate_launchd_plist()
        LAUNCHD_PLIST_PATH.parent.mkdir(parents=True, exist_ok=True)
        LAUNCHD_PLIST_PATH.write_text(plist_content)
        console.print(f"[green]Created plist at {LAUNCHD_PLIST_PATH}[/green]")

        try:
            subprocess.run(
                ["launchctl", "load", "-w", str(LAUNCHD_PLIST_PATH)],
                check=True, capture_output=True, text=True,
            )
            console.print("[green]Service loaded and enabled[/green]")
        except subprocess.CalledProcessError as e:
            console.print(f"[red]Failed to load service: {e.stderr}[/red]")

    elif platform == "systemd":
        unit_content = generate_systemd_unit()
        SYSTEMD_UNIT_PATH.parent.mkdir(parents=True, exist_ok=True)
        SYSTEMD_UNIT_PATH.write_text(unit_content)
        console.print(f"[green]Created unit at {SYSTEMD_UNIT_PATH}[/green]")

        try:
            subprocess.run(
                ["systemctl", "--user", "daemon-reload"],
                check=True, capture_output=True, text=True,
            )
            subprocess.run(
                ["systemctl", "--user", "enable", "--now", "picobot"],
                check=True, capture_output=True, text=True,
            )
            console.print("[green]Service enabled and started[/green]")
        except subprocess.CalledProcessError as e:
            console.print(f"[red]Failed to enable service: {e.stderr}[/red]")

    else:
        console.print(f"[red]Unsupported platform: {sys.platform}[/red]")
        raise typer.Exit(1)


@daemon_app.command("uninstall")
def daemon_uninstall():
    """Stop and remove OS service file."""
    from picobot.daemon.service import (
        LAUNCHD_PLIST_PATH,
        SYSTEMD_UNIT_PATH,
        get_service_platform,
    )

    platform = get_service_platform()

    if platform == "launchd":
        if LAUNCHD_PLIST_PATH.exists():
            try:
                subprocess.run(
                    ["launchctl", "unload", str(LAUNCHD_PLIST_PATH)],
                    check=True, capture_output=True, text=True,
                )
            except subprocess.CalledProcessError:
                pass  # May already be unloaded
            LAUNCHD_PLIST_PATH.unlink()
            console.print("[green]Service unloaded and plist removed[/green]")
        else:
            console.print("[yellow]No plist found at {0}[/yellow]".format(LAUNCHD_PLIST_PATH))

    elif platform == "systemd":
        if SYSTEMD_UNIT_PATH.exists():
            try:
                subprocess.run(
                    ["systemctl", "--user", "disable", "--now", "picobot"],
                    check=True, capture_output=True, text=True,
                )
            except subprocess.CalledProcessError:
                pass  # May already be stopped
            SYSTEMD_UNIT_PATH.unlink()
            try:
                subprocess.run(
                    ["systemctl", "--user", "daemon-reload"],
                    check=True, capture_output=True, text=True,
                )
            except subprocess.CalledProcessError:
                pass
            console.print("[green]Service disabled and unit removed[/green]")
        else:
            console.print("[yellow]No unit found at {0}[/yellow]".format(SYSTEMD_UNIT_PATH))

    else:
        console.print(f"[red]Unsupported platform: {sys.platform}[/red]")
        raise typer.Exit(1)


@daemon_app.command("status")
def daemon_status():
    """Check daemon status."""
    pid = _read_daemon_pid()
    if pid:
        console.print(f"[green]Daemon is running[/green] (PID {pid})")
    else:
        console.print("[dim]Daemon is not running[/dim]")

    # Also check OS service status if available
    from picobot.daemon.service import get_service_platform

    platform = get_service_platform()
    if platform == "launchd":
        try:
            result = subprocess.run(
                ["launchctl", "list", "com.picobot.agent"],
                capture_output=True, text=True,
            )
            if result.returncode == 0:
                console.print("[green]launchd service: registered[/green]")
            else:
                console.print("[dim]launchd service: not registered[/dim]")
        except FileNotFoundError:
            pass
    elif platform == "systemd":
        try:
            result = subprocess.run(
                ["systemctl", "--user", "is-active", "picobot"],
                capture_output=True, text=True,
            )
            state = result.stdout.strip()
            if state == "active":
                console.print(f"[green]systemd service: {state}[/green]")
            else:
                console.print(f"[dim]systemd service: {state}[/dim]")
        except FileNotFoundError:
            pass


@daemon_app.command("logs")
def daemon_logs(
    lines: int = typer.Option(50, "--lines", "-n", help="Number of lines to show"),
    follow: bool = typer.Option(False, "--follow", "-f", help="Follow log output"),
):
    """Tail the daemon log file."""
    log_path = _DAEMON_LOG_PATH
    if not log_path.exists():
        console.print("[dim]No daemon log file found[/dim]")
        raise typer.Exit()

    cmd = ["tail", f"-n{lines}"]
    if follow:
        cmd.append("-f")
    cmd.append(str(log_path))

    try:
        subprocess.run(cmd)
    except KeyboardInterrupt:
        pass


# ============================================================================
# Knowledge Base Commands
# ============================================================================


@kb_app.command("sync")
def kb_sync(
    remote: str = typer.Option(None, "--remote", "-r", help="Git remote URL for KB sync"),
):
    """Sync the knowledge base with a git remote."""
    from picobot.agent.knowledge import WorkspaceIndex
    from picobot.config.loader import load_config

    config = load_config()
    workspace = config.workspace_path
    kb = WorkspaceIndex(workspace=workspace)

    effective_remote = remote or config.knowledge.remote
    result = kb.sync(remote=effective_remote)
    console.print(result)


@kb_app.command("reindex")
def kb_reindex(
    force: bool = typer.Option(False, "--force", "-f", help="Force full rebuild including HyPE regeneration"),
):
    """Rebuild KB search indexes (FTS5 + embeddings + HyPE questions)."""
    from picobot.agent.knowledge import WorkspaceIndex
    from picobot.config.loader import load_config

    config = load_config()
    workspace = config.workspace_path
    emb = config.knowledge.embeddings
    data_dir = Path("~/.picobot/data").expanduser()

    kb = WorkspaceIndex(
        workspace=workspace,
        data_dir=data_dir,
        inference_mode=emb.inference_mode,
        hype_enabled=emb.hype,
        hype_model=config.agents.defaults.model,
    )

    console.print("[dim]Rebuilding indexes...[/dim]")
    result = kb.reindex(force=force)
    console.print(result)


@eval_app.command("list")
def eval_list(
    level: int = typer.Option(None, "--level", "-l", help="Filter by difficulty level"),
):
    """List available eval tasks."""
    from rich.table import Table

    from picobot.config.loader import load_config
    from picobot.eval.runner import EvalRunner

    config = load_config()
    runner = EvalRunner(provider=None, config=config)
    tasks = runner.load_tasks(level=level)

    table = Table(title="Eval Tasks")
    table.add_column("ID", style="cyan")
    table.add_column("Level", justify="center")
    table.add_column("Title")
    table.add_column("Grader", style="green")
    table.add_column("Tags")
    table.add_column("Timeout")

    for task in tasks:
        table.add_row(
            task.id,
            str(task.level),
            task.title,
            task.grader.type,
            ", ".join(task.tags),
            f"{task.timeout_seconds}s",
        )

    console.print(table)
    console.print(f"\n[dim]{len(tasks)} tasks[/dim]")


@eval_app.command("run")
def eval_run(
    level: int = typer.Option(None, "--level", "-l", help="Filter by level"),
    task: str = typer.Option(None, "--task", "-t", help="Run a single task by ID"),
    runs: int = typer.Option(1, "--runs", "-k", help="Number of runs per task (k-runs)"),
    output: str = typer.Option(None, "--output", "-o", help="Write results JSON to file"),
    verbose: bool = typer.Option(False, "--verbose", "-v", help="Show per-task results"),
    baseline: str = typer.Option(None, "--baseline", help="Compare against a baseline file"),
    save_baseline: str = typer.Option(None, "--save-baseline", help="Save results as baseline"),
):
    """Run eval tasks and report results."""
    from rich.table import Table

    from picobot.config.loader import load_config
    from picobot.eval.graders import configure_llm_judge
    from picobot.eval.runner import EvalRunner

    config = load_config()
    provider = _make_provider(config)

    configure_llm_judge(provider)

    output_path = Path(output) if output else None
    runner = EvalRunner(
        provider=provider,
        config=config,
        output_path=output_path,
    )

    tasks = runner.load_tasks(level=level, task_id=task)
    if not tasks:
        console.print("[red]No tasks match the criteria[/red]")
        raise typer.Exit(1)

    console.print(f"[cyan]Running {len(tasks)} task(s), {runs} run(s) each...[/cyan]\n")

    suite = asyncio.run(runner.run(level=level, task_id=task, runs=runs))

    table = Table(title="Eval Results")
    table.add_column("Task ID", style="cyan")
    table.add_column("Pass", justify="center")
    table.add_column("Score", justify="right")
    table.add_column("Tokens", justify="right")
    table.add_column("Cost", justify="right")
    table.add_column("Time", justify="right")
    table.add_column("Detail" if verbose else "", max_width=40)

    for result in suite.results:
        status = "[green]PASS[/green]" if result.passed else "[red]FAIL[/red]"
        score = f"{result.score:.2f}" if result.score is not None else "-"
        detail = result.grader_output[:40] if verbose and result.grader_output else ""
        if result.error:
            detail = f"[red]{result.error[:40]}[/red]"

        table.add_row(
            result.task_id,
            status,
            score,
            f"{result.total_tokens:,}",
            f"${result.cost_usd:.4f}",
            f"{result.elapsed_seconds:.1f}s",
            detail,
        )

    console.print(table)

    summary = suite.summary
    if summary:
        console.print(f"\n[bold]Pass rate: {summary.get('pass_rate', 0):.1%}[/bold] ({summary.get('passed', 0)}/{summary.get('total_tasks', 0)})")
        console.print(f"Total tokens: {summary.get('total_tokens', 0):,}")
        console.print(f"Total cost: ${summary.get('total_cost_usd', 0):.4f}")
        console.print(f"Mean time: {summary.get('mean_elapsed_seconds', 0):.1f}s")

        per_level = summary.get("per_level", {})
        if per_level:
            console.print("\n[bold]Per-level breakdown:[/bold]")
            for lvl, stats in sorted(per_level.items()):
                bar = "█" * int(stats["pass_rate"] * 10) + "░" * (10 - int(stats["pass_rate"] * 10))
                console.print(f"  {lvl}: {bar} {stats['pass_rate']:.0%} ({stats['passed']}/{stats['total']})")

    if output_path:
        console.print(f"\n[dim]Results written to {output_path}[/dim]")

    # Save baseline if requested
    if save_baseline:
        from picobot.eval.baseline import save_baseline as _save_baseline
        _save_baseline(suite, Path(save_baseline))
        console.print(f"[dim]Baseline saved to {save_baseline}[/dim]")

    # Compare against baseline if provided
    if baseline:
        from picobot.eval.baseline import compare_baseline
        comparison = compare_baseline(suite, Path(baseline))
        console.print("\n[bold]Baseline Comparison:[/bold]")
        if comparison.has_regressions:
            console.print(f"[red]{comparison.summary()}[/red]")
        else:
            console.print(comparison.summary())


@eval_app.command("diagnose")
def eval_diagnose(
    results_file: str = typer.Argument(help="Path to eval results JSON file"),
    output: str = typer.Option(None, "--output", "-o", help="Write diagnosis JSON to file"),
):
    """Diagnose eval failures — classify each failure and suggest fixes."""
    from picobot.config.loader import load_config
    from picobot.eval.diagnose import diagnose_failures
    from picobot.eval.runner import EvalRunner
    from picobot.eval.schema import EvalSuiteResult

    results_path = Path(results_file)
    if not results_path.exists():
        console.print(f"[red]File not found: {results_path}[/red]")
        raise typer.Exit(1)

    suite = EvalSuiteResult.model_validate_json(results_path.read_text())
    failed = [r for r in suite.results if not r.passed]
    if not failed:
        console.print("[green]No failures to diagnose — all tasks passed.[/green]")
        raise typer.Exit(0)

    config = load_config()
    provider = _make_provider(config)

    runner = EvalRunner(provider=None, config=config)
    tasks = runner.load_tasks()

    logs_dir = Path("~/.picobot/data/logs").expanduser()

    console.print(f"[cyan]Diagnosing {len(failed)} failure(s)...[/cyan]")
    diagnosis = asyncio.run(diagnose_failures(
        suite_result=suite,
        tasks=tasks,
        provider=provider,
        logs_dir=logs_dir if logs_dir.is_dir() else None,
    ))

    # Display results
    for f in diagnosis.failures:
        console.print(f"\n[bold]{f.task_id}[/bold] — [yellow]{f.category}[/yellow]")
        console.print(f"  {f.summary}")
        console.print(f"  Fix: [cyan]{f.fix_target}[/cyan] — {f.fix_suggestion}")

    console.print("\n[bold]Category totals:[/bold]")
    for cat, count in sorted(diagnosis.category_counts.items()):
        console.print(f"  {cat}: {count}")

    if output:
        out_path = Path(output)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(diagnosis.model_dump_json(indent=2))
        console.print(f"\n[dim]Diagnosis written to {out_path}[/dim]")


@eval_app.command("compare")
def eval_compare(
    baseline_file: str = typer.Argument(help="Path to baseline results JSON"),
    candidate_file: str = typer.Argument(help="Path to candidate results JSON"),
    fmt: str = typer.Option("text", "--format", "-f", help="Output format: text or json"),
):
    """Compare two eval result files."""
    from picobot.eval.baseline import compare_results
    from picobot.eval.schema import EvalSuiteResult

    baseline_path = Path(baseline_file)
    candidate_path = Path(candidate_file)

    for p in (baseline_path, candidate_path):
        if not p.exists():
            console.print(f"[red]File not found: {p}[/red]")
            raise typer.Exit(1)

    baseline_suite = EvalSuiteResult.model_validate_json(baseline_path.read_text())
    candidate_suite = EvalSuiteResult.model_validate_json(candidate_path.read_text())

    comparison = compare_results(baseline_suite, candidate_suite)

    if fmt == "json":
        import json
        console.print(json.dumps(comparison.to_dict(), indent=2))
    else:
        b_rate = baseline_suite.summary.get("pass_rate", 0.0)
        c_rate = candidate_suite.summary.get("pass_rate", 0.0)
        console.print(f"[bold]Baseline:[/bold] {b_rate:.1%}  [bold]Candidate:[/bold] {c_rate:.1%}")
        verdict = comparison.to_dict()["verdict"]
        color = {"improved": "green", "regressed": "red", "mixed": "yellow"}.get(verdict, "dim")
        console.print(f"[{color}]Verdict: {verdict.upper()}[/{color}]")
        console.print(comparison.summary())


@eval_app.command("improve")
def eval_improve(
    level: int = typer.Option(None, "--level", "-l", help="Filter by difficulty level"),
    task: str = typer.Option(None, "--task", "-t", help="Run a single task by ID"),
    runs: int = typer.Option(1, "--runs", "-k", help="Number of runs per task"),
    max_tries: int = typer.Option(5, "--max-tries", "-n", help="Maximum improvement iterations"),
    output_dir: str = typer.Option(None, "--output-dir", "-o", help="Output directory (default: results/eval-improve-TIMESTAMP)"),
    auto_accept: bool = typer.Option(False, "--auto-accept", help="Auto-accept improvements without prompting"),
    model: str = typer.Option("sonnet", "--model", "-m", help="Claude Code model for improvement agent (default: sonnet)"),
):
    """Run the eval-and-improve loop with Claude Code as the improvement agent."""
    from picobot.config.loader import load_config
    from picobot.eval.graders import configure_llm_judge
    from picobot.eval.improve import EvalImproveLoop

    config = load_config()
    provider = _make_provider(config)
    configure_llm_judge(provider)

    def on_status(msg: str) -> None:
        console.print(msg)

    loop = EvalImproveLoop(
        provider=provider,
        config=config,
        level=level,
        task_id=task,
        runs=runs,
        max_tries=max_tries,
        output_dir=Path(output_dir) if output_dir else None,
        auto_accept=auto_accept,
        model=model,
    )

    def on_accept(record) -> bool:
        """Prompt user to accept or reject an improvement."""
        if auto_accept:
            return True
        console.print("\n[bold]Improvement found. Changes:[/bold]")
        for c in record.changes:
            f = c.get("file", "?")
            if f.startswith(".eval-workspace/") or f.startswith("picobot/"):
                console.print(f"  [cyan]{f}[/cyan]")
        console.print()
        response = typer.prompt("Accept changes? [y/n/diff]", default="y")
        if response.lower() == "diff":
            diff = loop.get_diff_summary()
            console.print(f"\n{diff}\n")
            response = typer.prompt("Accept changes? [y/n]", default="y")
        return response.lower() in ("y", "yes")

    iterations = asyncio.run(loop.run(on_status=on_status, on_accept=on_accept))

    # Summary
    console.print(f"\n[bold]Improve loop complete — {len(iterations)} iteration(s)[/bold]")
    accepted = [i for i in iterations if i.accepted]
    if accepted:
        console.print(f"[green]Accepted improvements: {len(accepted)}[/green]")
        final_rate = accepted[-1].candidate_pass_rate
        initial_rate = iterations[0].baseline_pass_rate
        console.print(f"Pass rate: {initial_rate:.1%} -> {final_rate:.1%}")
        console.print("\nChanged files:")
        for it in accepted:
            for c in it.changes:
                console.print(f"  {c.get('file', '?')}")
    else:
        console.print("[dim]No improvements accepted.[/dim]")

    console.print(f"\n[dim]Results in {loop.output_dir}/[/dim]")


if __name__ == "__main__":
    app()
