"""Data readers for the picobot dashboard.

All functions are read-only and handle missing/malformed files gracefully.
"""

import json
from pathlib import Path

PICOBOT_DIR = Path.home() / ".picobot"
DATA_DIR = PICOBOT_DIR / "data"
WORKSPACE_DIR = PICOBOT_DIR / "workspace"


def read_subagent_registry(registry_path: Path | None = None) -> list[dict]:
    """Read ~/.picobot/data/subagents/registry.json.

    Returns a list of sub-agent entries, each with keys:
    id, label, task, parent_session, status, result, spawned_at, completed_at, delivered.
    """
    path = registry_path or (DATA_DIR / "subagents" / "registry.json")
    if not path.exists():
        return []
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        if isinstance(data, list):
            return data
        return []
    except (json.JSONDecodeError, OSError):
        return []


def read_cron_jobs(jobs_path: Path | None = None) -> list[dict]:
    """Read ~/.picobot/data/cron/jobs.json.

    Returns a list of cron job dicts with keys matching the persisted JSON format:
    id, name, enabled, schedule, payload, state, createdAtMs, updatedAtMs.
    """
    path = jobs_path or (DATA_DIR / "cron" / "jobs.json")
    if not path.exists():
        return []
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        if isinstance(data, dict):
            return data.get("jobs", [])
        return []
    except (json.JSONDecodeError, OSError):
        return []


def read_recent_logs(n: int = 50, logs_dir: Path | None = None) -> list[dict]:
    """Read last N tool_call entries from ~/.picobot/data/logs/*.jsonl.

    Returns entries sorted by timestamp (most recent last), filtering to
    only type=tool_call entries for the activity log display.
    """
    path = logs_dir or (DATA_DIR / "logs")
    if not path.exists():
        return []

    entries = []
    try:
        log_files = sorted(path.glob("*.jsonl"), key=lambda f: f.stat().st_mtime, reverse=True)
    except OSError:
        return []

    for log_file in log_files:
        try:
            lines = log_file.read_text(encoding="utf-8").strip().splitlines()
            for line in reversed(lines):
                if not line.strip():
                    continue
                try:
                    entry = json.loads(line)
                    if entry.get("type") == "tool_call":
                        entries.append(entry)
                        if len(entries) >= n:
                            break
                except json.JSONDecodeError:
                    continue
        except OSError:
            continue
        if len(entries) >= n:
            break

    # Return in chronological order (oldest first)
    entries.reverse()
    return entries


def read_kb_tree(knowledge_dir: Path | None = None) -> dict:
    """Walk ~/.picobot/workspace/knowledge/ and return topic tree.

    Returns a dict mapping topic names to entry counts, e.g.:
    {"self": 3, "user": 1, "projects": 0, "domains": 0, "journal": 5}

    Only counts .md files that are not README.md.
    """
    path = knowledge_dir or (WORKSPACE_DIR / "knowledge")
    if not path.exists():
        return {}

    tree = {}
    try:
        for item in sorted(path.iterdir()):
            if item.is_dir() and not item.name.startswith("."):
                md_files = [
                    f for f in item.iterdir()
                    if f.is_file() and f.suffix == ".md" and f.name != "README.md"
                ]
                tree[item.name] = len(md_files)
    except OSError:
        return {}

    return tree


def read_daemon_status(pid_path: Path | None = None) -> dict:
    """Check ~/.picobot/data/daemon.pid for daemon liveness.

    Returns a dict with keys:
    - running: bool
    - pid: int | None
    """
    path = pid_path or (DATA_DIR / "daemon.pid")
    if not path.exists():
        return {"running": False, "pid": None}

    try:
        pid_str = path.read_text(encoding="utf-8").strip()
        pid = int(pid_str)
    except (ValueError, OSError):
        return {"running": False, "pid": None}

    # Check if process is alive
    import os
    try:
        os.kill(pid, 0)
        return {"running": True, "pid": pid}
    except (ProcessLookupError, PermissionError):
        return {"running": False, "pid": pid}


def read_todo(todo_path: Path | None = None) -> str:
    """Read ~/.picobot/workspace/TODO.md.

    Returns the file contents as a string, or empty string if missing.
    """
    path = todo_path or (WORKSPACE_DIR / "TODO.md")
    if not path.exists():
        return ""
    try:
        return path.read_text(encoding="utf-8")
    except OSError:
        return ""
