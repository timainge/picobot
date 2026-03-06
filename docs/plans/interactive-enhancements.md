# Interactive Mode Enhancements — Implementation Plans

All four features modify `picobot/cli/commands.py`. They share infrastructure (command dispatch, prompt session config) and should be implemented in order since each builds on the previous.

## Plan 1: Verbose Mode Mid-Session

**Goal**: Toggle `--logs`, `--stream`, `--show-tools` at runtime via slash commands.

**Problem**: Display flags are captured in closures at startup. `_make_event_handler()` bakes `show_tools` and `stream` into a handler closure. Loguru is set once at init.

### Changes

**1. Add `DisplayMode` dataclass** (commands.py, near top)

```python
from dataclasses import dataclass

@dataclass
class DisplayMode:
    show_tools: bool = False
    stream: bool = False
    logs: bool = False
```

**2. Refactor `_make_event_handler()` to read from `DisplayMode`**

Current: closure captures `show_tools: bool, stream: bool` at creation time.
New: takes a `DisplayMode` reference, reads `.show_tools` / `.stream` each event.

```python
def _make_event_handler(mode: DisplayMode) -> EventCallback:
    _started_streaming = False

    async def handler(event: LoopEvent) -> None:
        nonlocal _started_streaming
        if isinstance(event, TextDelta) and mode.stream:
            ...
        elif isinstance(event, ToolCallStart) and mode.show_tools:
            ...
    return handler
```

The handler always exists now (no `None` return). When both flags are off, events are silently ignored — negligible overhead.

**3. Add command dispatch in the interactive loop** (before `_run_turn()`)

```python
TOGGLE_COMMANDS = {
    "/logs":    ("logs",       "Runtime logs"),
    "/stream":  ("stream",     "LLM streaming"),
    "/tools":   ("show_tools", "Tool call display"),
}

if command.startswith("/") and command.split()[0] in TOGGLE_COMMANDS:
    attr, label = TOGGLE_COMMANDS[command.split()[0]]
    current = getattr(display_mode, attr)
    setattr(display_mode, attr, not current)
    state = "on" if not current else "off"
    # For logs, toggle loguru
    if attr == "logs":
        logger.enable("picobot") if not current else logger.disable("picobot")
    console.print(f"  [dim]{label}: {state}[/dim]")
    continue
```

**4. Update `_thinking_ctx()`** to read from `display_mode` instead of closed-over locals.

**5. Regenerate `on_event` reference**: Since handler reads from `DisplayMode` live, no regeneration needed — the single handler adapts automatically.

### Files changed
- `picobot/cli/commands.py` (~40 LOC net)

### Tests
- Unit test: toggle each flag, verify `DisplayMode` state changes
- Unit test: handler respects live mode changes between events

---

## Plan 2: Multiline Input

**Goal**: Allow multi-line messages. Enter adds a newline; Meta+Enter (or Esc then Enter) submits.

**Problem**: `PromptSession(multiline=False)` sends on Enter. Changing to `multiline=True` breaks submission — Enter never sends.

### Changes

**1. Enable multiline with custom key bindings** (in `_init_prompt_session()`)

```python
from prompt_toolkit.key_binding import KeyBindings

kb = KeyBindings()

@kb.add("escape", "enter")  # Meta+Enter submits
def _submit(event):
    event.current_buffer.validate_and_handle()

_PROMPT_SESSION = PromptSession(
    history=FileHistory(str(history_file)),
    enable_open_in_editor=False,
    multiline=True,
    key_bindings=kb,
)
```

With `multiline=True`:
- **Enter** → inserts newline
- **Escape then Enter** (or Alt+Enter in most terminals) → submits
- This is the same UX as prompt_toolkit's default multiline behavior

**2. Update prompt to show submission hint** (in `_read_interactive_input_async()`)

Add a continuation prompt for lines 2+:

```python
return await _PROMPT_SESSION.prompt_async(
    HTML("".join(prompt_parts)),
    prompt_continuation=HTML("<ansibrightblack>... </ansibrightblack>"),
)
```

**3. Update welcome message** to mention Esc+Enter:

```python
console.print(f"{__logo__} Interactive mode ([bold]Esc+Enter[/bold] to send, [bold]exit[/bold] to quit)\n")
```

### Files changed
- `picobot/cli/commands.py` (~15 LOC net)

### Tests
- Manual: verify Enter adds newline, Esc+Enter sends
- Manual: verify history stores multiline entries correctly
- Manual: verify prompt continuation shows `...` on subsequent lines

---

## Plan 3: Slash Command Completion

**Goal**: Tab-complete slash commands in the prompt. Provide a command framework for /help, /logs, /stream, /tools, /status, /session.

### Changes

**1. Define command registry** (new section in commands.py or new file `picobot/cli/repl_commands.py`)

```python
@dataclass
class ReplCommand:
    name: str           # e.g. "help"
    description: str    # shown in /help and completion
    handler: Callable   # async def handler(args: str, ctx: ReplContext) -> str | None

@dataclass
class ReplContext:
    """State available to REPL commands."""
    display_mode: DisplayMode
    agent_loop: AgentLoop
    session_id: str
    console: Console

REPL_COMMANDS: dict[str, ReplCommand] = {}

def repl_command(name: str, description: str):
    """Decorator to register a REPL command."""
    def decorator(fn):
        REPL_COMMANDS[name] = ReplCommand(name, description, fn)
        return fn
    return decorator
```

**2. Built-in commands**

```python
@repl_command("help", "Show available commands")
async def cmd_help(args, ctx):
    for cmd in sorted(REPL_COMMANDS.values(), key=lambda c: c.name):
        ctx.console.print(f"  [bold]/{cmd.name}[/bold]  {cmd.description}")

@repl_command("logs", "Toggle runtime logs")
async def cmd_logs(args, ctx): ...  # migrated from Plan 1

@repl_command("stream", "Toggle LLM streaming")
async def cmd_stream(args, ctx): ...

@repl_command("tools", "Toggle tool call display")
async def cmd_tools(args, ctx): ...

@repl_command("status", "Show session info and context usage")
async def cmd_status(args, ctx):
    tokens = ctx.agent_loop.last_context_tokens
    budget = ctx.agent_loop.budget.budget
    ctx.console.print(f"  Session: {ctx.session_id}")
    ctx.console.print(f"  Context: {tokens:,}/{budget:,} tokens ({tokens*100//budget}%)")
    ctx.console.print(f"  Model: {ctx.agent_loop.model}")

@repl_command("session", "Switch or show session ID")
async def cmd_session(args, ctx): ...
```

**3. Completer** (using prompt_toolkit)

```python
from prompt_toolkit.completion import Completer, Completion

class SlashCommandCompleter(Completer):
    def get_completions(self, document, complete_event):
        text = document.text_before_cursor.lstrip()
        if not text.startswith("/"):
            return
        prefix = text[1:].lower()
        for name in sorted(REPL_COMMANDS):
            if name.startswith(prefix):
                yield Completion(
                    f"/{name}",
                    start_position=-len(text),
                    display_meta=REPL_COMMANDS[name].description,
                )
```

**4. Wire completer into PromptSession**

```python
_PROMPT_SESSION = PromptSession(
    history=FileHistory(str(history_file)),
    multiline=True,
    key_bindings=kb,
    completer=SlashCommandCompleter(),
    complete_while_typing=False,  # only on Tab
)
```

**5. Command dispatch in the interactive loop**

Replace the toggle dispatch from Plan 1 with a generic dispatcher:

```python
if command.startswith("/"):
    cmd_name = command[1:].split()[0].lower()
    cmd_args = command[len(cmd_name)+2:].strip()
    if cmd_name in REPL_COMMANDS:
        await REPL_COMMANDS[cmd_name].handler(cmd_args, repl_ctx)
        continue
    elif command.lower() not in EXIT_COMMANDS:
        console.print(f"  [dim]Unknown command: /{cmd_name}. Try /help[/dim]")
        continue
```

### Files changed
- `picobot/cli/commands.py` — command dispatch, completer wiring (~60 LOC)
- `picobot/cli/repl_commands.py` (new) — command registry + built-ins (~100 LOC)

### Tests
- Unit test: `SlashCommandCompleter` yields correct completions for partial input
- Unit test: command dispatch routes to correct handler
- Unit test: `/help` lists all registered commands

---

## Plan 4: @ Context References

**Goal**: `@path/to/file` and `@kb/topic/entry` in user input resolve to content injected before the message reaches the agent.

### Syntax

| Pattern | Resolves to | Example |
|---------|------------|---------|
| `@./relative/path` | File relative to workspace | `@./data/config.json` |
| `@~/absolute/path` | File by absolute path | `@~/notes.txt` |
| `@/absolute/path` | File by absolute path | `@/etc/hosts` |
| `@kb/topic/entry.md` | KB entry by path | `@kb/projects/picobot.md` |

Bare `@word` without path separators is left alone (avoids false positives on email addresses, `@mentions` etc).

### Changes

**1. Reference parser** (in `picobot/cli/repl_commands.py` or new `picobot/cli/references.py`)

```python
import re

REF_PATTERN = re.compile(r'@((?:kb/|[.~/])[^\s,;)]+)')

def extract_references(text: str) -> list[str]:
    """Extract @references from user input. Returns list of ref strings (without @)."""
    return REF_PATTERN.findall(text)
```

Key design choices:
- Must start with `kb/`, `./`, `~/`, or `/` to be a reference
- Stops at whitespace, comma, semicolon, closing paren
- `@someone` or `user@email.com` are NOT matched (no false positives)

**2. Reference resolver**

```python
async def resolve_references(
    refs: list[str],
    workspace: Path,
    kb: KnowledgeBase,
    path_guard: PathGuard,
    max_bytes_per_ref: int = 100_000,
    max_total_bytes: int = 500_000,
) -> list[tuple[str, str]]:
    """Resolve refs to (ref, content) pairs. Errors become error messages."""
    results = []
    total = 0
    for ref in refs:
        try:
            if ref.startswith("kb/"):
                content = kb.read(ref[3:])  # strip "kb/" prefix
                if not content:
                    content = f"(KB entry not found: {ref})"
            else:
                path = _resolve_path(ref, path_guard, workspace)
                if not path.is_file():
                    content = f"(File not found: {ref})"
                elif path.stat().st_size > max_bytes_per_ref:
                    content = f"(File too large: {ref}, {path.stat().st_size:,} bytes)"
                else:
                    content = path.read_text(encoding="utf-8", errors="replace")
        except PermissionError as e:
            content = f"(Access denied: {e})"
        except Exception as e:
            content = f"(Error reading {ref}: {e})"

        if total + len(content) > max_total_bytes:
            results.append((ref, f"(Skipped: total context limit reached)"))
            break
        results.append((ref, content))
        total += len(content)
    return results
```

**3. Context injection** (before `_run_turn()`)

```python
refs = extract_references(user_input)
if refs:
    resolved = await resolve_references(refs, workspace, kb, path_guard)
    context_blocks = []
    for ref, content in resolved:
        context_blocks.append(f"--- @{ref} ---\n{content}\n--- end @{ref} ---")
    # Prepend context to user message
    user_input = "\n".join(context_blocks) + "\n\n" + user_input
```

The agent sees the full content inline, naturally, as if the user pasted it. The `@ref` stays in the message text as a label.

**4. Tab completion for @ references** (extend `SlashCommandCompleter`)

```python
class PicobotCompleter(Completer):
    """Handles both /commands and @references."""

    def __init__(self, commands: dict, workspace: Path, kb_base: Path):
        self._commands = commands
        self._workspace = workspace
        self._kb_base = kb_base

    def get_completions(self, document, complete_event):
        text = document.text_before_cursor
        # Find the last @ or / token being typed
        word = document.get_word_before_cursor(WORD=True)

        if word.startswith("/") and text.lstrip().startswith("/"):
            # Slash command completion (same as Plan 3)
            yield from self._complete_commands(word)
        elif word.startswith("@kb/"):
            yield from self._complete_kb(word)
        elif word.startswith("@"):
            yield from self._complete_file(word)

    def _complete_kb(self, word):
        """Complete KB paths from knowledge/ directory."""
        prefix = word[4:]  # strip "@kb/"
        for path in self._kb_base.rglob("*.md"):
            rel = str(path.relative_to(self._kb_base))
            if rel.startswith(prefix):
                yield Completion(f"@kb/{rel}", start_position=-len(word))

    def _complete_file(self, word):
        """Complete file paths relative to workspace."""
        prefix = word[1:]  # strip "@"
        if prefix.startswith("./"):
            search_dir = self._workspace
            prefix = prefix[2:]
        elif prefix.startswith("~/"):
            search_dir = Path.home()
            prefix = prefix[2:]
        else:
            return  # only complete known path styles

        base = search_dir / prefix
        parent = base.parent if not base.is_dir() else base
        stem = base.name if not base.is_dir() else ""
        if not parent.is_dir():
            return
        for entry in sorted(parent.iterdir()):
            if entry.name.startswith("."):
                continue
            name = entry.name
            if stem and not name.startswith(stem):
                continue
            rel = str(entry.relative_to(search_dir))
            suffix = "/" if entry.is_dir() else ""
            display_prefix = "@./" if search_dir == self._workspace else "@~/"
            yield Completion(
                f"{display_prefix}{rel}{suffix}",
                start_position=-len(word),
            )
```

### Files changed
- `picobot/cli/references.py` (new) — `extract_references()`, `resolve_references()` (~60 LOC)
- `picobot/cli/repl_commands.py` — extend completer to handle `@` (~80 LOC)
- `picobot/cli/commands.py` — wire reference resolution before `_run_turn()` (~15 LOC)

### Tests
- Unit test: `extract_references()` — positive matches, no false positives on emails/@mentions
- Unit test: `resolve_references()` — file read, KB read, missing file, too-large file, permission denied
- Unit test: total byte limit enforcement
- Unit test: `PicobotCompleter` yields correct @ completions

### Edge cases
- **Email/mention false positives**: Regex requires `kb/`, `./`, `~/`, or `/` prefix — `user@email.com` won't match
- **Large files**: 100KB per-ref limit, 500KB total limit, with clear error messages
- **Binary files**: `errors="replace"` in `read_text()` handles gracefully
- **Circular refs**: Not possible — refs are only extracted from user input, not from resolved content
- **PathGuard**: Reuse existing guard from agent_loop — respects `restrict_to_workspace`, `allow_paths`, `block_paths`

---

## Implementation Order

```
Plan 1 (verbose toggle)  ─┐
                           ├─→  Plan 3 (slash commands) ─→ Plan 4 (@ references)
Plan 2 (multiline input) ─┘
```

Plans 1 and 2 are independent and can be done in parallel. Plan 3 subsumes Plan 1's command dispatch. Plan 4 extends Plan 3's completer.

## Estimated LOC

| Plan | New | Modified | Total |
|------|-----|----------|-------|
| 1. Verbose toggle | 0 | ~40 | ~40 |
| 2. Multiline input | 0 | ~15 | ~15 |
| 3. Slash commands | ~100 (repl_commands.py) | ~60 | ~160 |
| 4. @ references | ~60 (references.py) | ~95 | ~155 |
| **Total** | **~160** | **~210** | **~370** |
