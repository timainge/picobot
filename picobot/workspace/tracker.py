"""Workspace change tracking: tool call logging and git integration."""

import json
import subprocess
import time
from datetime import datetime, timezone
from pathlib import Path

from loguru import logger

from picobot.agent.events import LoopEvent, ToolCallDone, ToolCallStart

MAX_VALUE_LEN = 2000


def _truncate(value: str, limit: int = MAX_VALUE_LEN) -> str:
    if len(value) <= limit:
        return value
    return value[:limit] + "..."


class ToolCallLogger:
    """Appends structured JSONL of every tool call to a per-session log file."""

    def __init__(self, session_key: str, logs_dir: Path):
        self.session_key = session_key
        safe_name = session_key.replace(":", "_").replace("/", "_")
        self.log_path = logs_dir / f"{safe_name}.jsonl"
        self._turn = 0
        self._tool_call_count = 0
        self._pending: dict[str, tuple[dict, float]] = {}  # call_id -> (entry, start_time)
        self._total_prompt_tokens = 0
        self._total_completion_tokens = 0
        self._total_tokens = 0
        self._total_cost_usd = 0.0

    def _write(self, entry: dict) -> None:
        with open(self.log_path, "a", encoding="utf-8") as f:
            f.write(json.dumps(entry, ensure_ascii=False) + "\n")

    def _now(self) -> str:
        return datetime.now(timezone.utc).isoformat()

    def set_turn(self, n: int) -> None:
        self._turn = n

    def write_session_start(self) -> None:
        self._write({
            "type": "session_start",
            "session_key": self.session_key,
            "timestamp": self._now(),
        })

    def record_turn_usage(self, prompt_tokens: int, completion_tokens: int, total_tokens: int, cost_usd: float) -> None:
        """Record token usage for a single LLM turn and write to log."""
        self._total_prompt_tokens += prompt_tokens
        self._total_completion_tokens += completion_tokens
        self._total_tokens += total_tokens
        self._total_cost_usd += cost_usd
        self._write({
            "type": "turn_usage",
            "session_key": self.session_key,
            "turn": self._turn,
            "tokens": {
                "prompt": prompt_tokens,
                "completion": completion_tokens,
                "total": total_tokens,
                "cost_usd": cost_usd,
            },
            "timestamp": self._now(),
        })

    def session_totals(self) -> dict:
        """Return cumulative token counts and cost for the current session."""
        return {
            "prompt_tokens": self._total_prompt_tokens,
            "completion_tokens": self._total_completion_tokens,
            "total_tokens": self._total_tokens,
            "cost_usd": self._total_cost_usd,
        }

    def write_session_end(self, commit_sha: str | None = None) -> None:
        self._write({
            "type": "session_end",
            "session_key": self.session_key,
            "turns": self._turn,
            "tool_calls": self._tool_call_count,
            "tokens": {
                "prompt": self._total_prompt_tokens,
                "completion": self._total_completion_tokens,
                "total": self._total_tokens,
                "cost_usd": self._total_cost_usd,
            },
            "commit_sha": commit_sha,
            "timestamp": self._now(),
        })

    async def handle_event(self, event: LoopEvent) -> None:
        if isinstance(event, ToolCallStart):
            truncated_args = {}
            for k, v in event.arguments.items():
                s = str(v) if not isinstance(v, str) else v
                truncated_args[k] = _truncate(s)
            self._pending[event.id] = (
                {
                    "type": "tool_call",
                    "session_key": self.session_key,
                    "turn": self._turn,
                    "tool_name": event.name,
                    "arguments": truncated_args,
                },
                time.monotonic(),
            )
        elif isinstance(event, ToolCallDone):
            pending = self._pending.pop(event.id, None)
            if pending:
                entry, start_time = pending
                entry["result"] = _truncate(event.result)
                entry["duration_ms"] = round((time.monotonic() - start_time) * 1000)
                entry["timestamp"] = self._now()
                self._write(entry)
                self._tool_call_count += 1

    def get_summary(self) -> str:
        tc = self._tool_call_count
        t = self._turn
        return f"{tc} tool call{'s' if tc != 1 else ''} in {t} turn{'s' if t != 1 else ''}"


class WorkspaceGit:
    """Thin wrapper around git for workspace change tracking."""

    def __init__(self, workspace: Path):
        self.workspace = workspace

    def _run(self, *args: str) -> str:
        try:
            result = subprocess.run(
                ["git", "-C", str(self.workspace), *args],
                capture_output=True,
                text=True,
                timeout=10,
            )
            if result.returncode != 0:
                logger.debug(f"git {' '.join(args)} failed: {result.stderr.strip()}")
                return ""
            return result.stdout.strip()
        except Exception as e:
            logger.debug(f"git {' '.join(args)} error: {e}")
            return ""

    def init(self) -> bool:
        """Initialize git in workspace. Returns False if already initialized."""
        git_dir = self.workspace / ".git"
        if git_dir.exists():
            return False

        self._run("init")

        gitignore = self.workspace / ".gitignore"
        if not gitignore.exists():
            gitignore.write_text("tmp/\n__pycache__/\n*.pyc\n.DS_Store\n")

        self._run("add", "-A")
        self._run("commit", "-m", "initial workspace")
        return True

    def check_setup(self) -> list[str]:
        """Return warnings about git setup issues (empty list = all good)."""
        try:
            subprocess.run(
                ["git", "--version"],
                capture_output=True, timeout=5,
            )
        except FileNotFoundError:
            return ["git is not installed — workspace change tracking is disabled"]
        except Exception:
            return ["git could not be run — workspace change tracking is disabled"]

        warnings = []
        if not self._run("config", "user.name"):
            warnings.append('git user.name not set — run: git config --global user.name "Your Name"')
        if not self._run("config", "user.email"):
            warnings.append('git user.email not set — run: git config --global user.email "you@example.com"')
        return warnings

    def commit(self, message: str) -> str | None:
        """Stage all and commit. Returns short SHA, or None if no changes."""
        status = self._run("status", "--porcelain")
        if not status:
            return None
        self._run("add", "-A")
        self._run("commit", "-m", message)
        return self._run("rev-parse", "--short", "HEAD") or None

    def has_uncommitted_changes(self) -> bool:
        """Return True if there are staged or unstaged changes in the workspace."""
        return bool(self._run("status", "--porcelain"))

    def list_changed_files(self) -> list[str]:
        """Return list of changed file paths (relative to workspace)."""
        output = self._run("status", "--porcelain")
        files = []
        for line in output.splitlines():
            if line.strip():
                files.append(line[3:].strip())
        return files

    def commit_all(self, message: str) -> str | None:
        """Stage all changes and commit. Alias for commit()."""
        return self.commit(message)
