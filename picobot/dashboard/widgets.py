"""Textual widgets for the picobot dashboard."""

from textual.containers import VerticalScroll
from textual.widgets import Static

from picobot.dashboard.data import (
    read_cron_jobs,
    read_daemon_status,
    read_kb_tree,
    read_recent_logs,
    read_subagent_registry,
    read_todo,
)


class StatusHeader(Static):
    """Top bar showing daemon status and picobot version."""

    DEFAULT_CSS = """
    StatusHeader {
        dock: top;
        height: 1;
        background: $primary-background;
        color: $text;
        text-style: bold;
        padding: 0 1;
    }
    """

    def on_mount(self) -> None:
        self.refresh_data()
        self.set_interval(5, self.refresh_data)

    def refresh_data(self) -> None:
        status = read_daemon_status()
        if status["running"]:
            daemon_text = f"daemon: [green]running[/green] (pid {status['pid']})"
        else:
            daemon_text = "daemon: [dim]stopped[/dim]"
        self.update(f"  picobot dashboard          {daemon_text}")


class SubagentTable(VerticalScroll):
    """Panel showing sub-agent registry entries."""

    DEFAULT_CSS = """
    SubagentTable {
        height: 1fr;
        border: solid $primary;
        padding: 0 1;
    }
    """

    BORDER_TITLE = "Sub-agents"

    def on_mount(self) -> None:
        self.refresh_data()
        self.set_interval(2, self.refresh_data)

    def refresh_data(self) -> None:
        entries = read_subagent_registry()

        if not entries:
            self.mount(Static("[dim]No sub-agents[/dim]"), before=0)
            self.query(Static).remove()
            self.mount(Static("[dim]No sub-agents[/dim]"))
            return

        lines = []
        for entry in entries:
            status = entry.get("status", "unknown")
            label = entry.get("label", "?")

            if status == "completed":
                icon = "[green]\u2713[/green]"
            elif status == "running":
                icon = "[yellow]\u27f3[/yellow]"
            elif status == "failed":
                icon = "[red]\u2717[/red]"
            else:
                icon = "[dim]?[/dim]"

            delivered = " [dim](delivered)[/dim]" if entry.get("delivered") else ""
            lines.append(f"  {icon} {label} ({status}){delivered}")

        self.query(Static).remove()
        self.mount(Static("\n".join(lines)))


class CronTable(VerticalScroll):
    """Panel showing cron job entries."""

    DEFAULT_CSS = """
    CronTable {
        height: 1fr;
        border: solid $primary;
        padding: 0 1;
    }
    """

    BORDER_TITLE = "Cron Jobs"

    def on_mount(self) -> None:
        self.refresh_data()
        self.set_interval(10, self.refresh_data)

    def refresh_data(self) -> None:
        jobs = read_cron_jobs()

        if not jobs:
            self.query(Static).remove()
            self.mount(Static("[dim]No cron jobs[/dim]"))
            return

        lines = []
        for job in jobs:
            name = job.get("name", "?")
            enabled = job.get("enabled", True)
            schedule = job.get("schedule", {})

            # Format schedule
            kind = schedule.get("kind", "?")
            if kind == "every" and schedule.get("everyMs"):
                ms = schedule["everyMs"]
                if ms >= 3600000:
                    sched_str = f"{ms // 3600000}h"
                elif ms >= 60000:
                    sched_str = f"{ms // 60000}m"
                else:
                    sched_str = f"{ms // 1000}s"
            elif kind == "cron" and schedule.get("expr"):
                sched_str = schedule["expr"]
            elif kind == "at":
                sched_str = "one-shot"
            else:
                sched_str = kind

            # Status indicator
            state = job.get("state", {})
            last_status = state.get("lastStatus")
            if not enabled:
                status_icon = "[dim]off[/dim]"
            elif last_status == "ok":
                status_icon = "[green]\u2713[/green]"
            elif last_status == "error":
                status_icon = "[red]\u2717[/red]"
            else:
                status_icon = "[dim]-[/dim]"

            lines.append(f"  {name:<20} {sched_str:<10} {status_icon}")

        self.query(Static).remove()
        self.mount(Static("\n".join(lines)))


class ActivityLog(VerticalScroll):
    """Panel showing recent tool call activity."""

    DEFAULT_CSS = """
    ActivityLog {
        height: 2fr;
        border: solid $primary;
        padding: 0 1;
    }
    """

    BORDER_TITLE = "Recent Activity"

    def on_mount(self) -> None:
        self.refresh_data()
        self.set_interval(2, self.refresh_data)

    def refresh_data(self) -> None:
        entries = read_recent_logs(n=30)

        if not entries:
            self.query(Static).remove()
            self.mount(Static("[dim]No recent activity[/dim]"))
            return

        lines = []
        for entry in entries:
            ts = entry.get("timestamp", "")
            # Extract HH:MM from ISO timestamp
            if "T" in ts:
                time_part = ts.split("T")[1][:5]
            else:
                time_part = "??:??"

            tool_name = entry.get("tool_name", "?")
            args = entry.get("arguments", {})

            # Build a compact argument summary
            summary = _format_tool_summary(tool_name, args)
            lines.append(f"  [dim]{time_part}[/dim]  {tool_name:<15} {summary}")

        self.query(Static).remove()
        self.mount(Static("\n".join(lines)))


def _format_tool_summary(tool_name: str, args: dict) -> str:
    """Build a compact one-line summary of tool arguments."""
    if tool_name in ("read_file", "write_file", "edit_file"):
        path = args.get("path", args.get("filePath", ""))
        if "/" in path:
            path = path.rsplit("/", 1)[-1]
        return path
    if tool_name == "exec":
        cmd = args.get("command", "")
        if len(cmd) > 40:
            cmd = cmd[:40] + "..."
        return cmd
    if tool_name == "kb":
        action = args.get("action", "?")
        topic = args.get("topic", "")
        return f"{action} {topic}".strip()
    if tool_name in ("web_search", "search_web"):
        return args.get("query", "")[:40]
    if tool_name == "spawn":
        return args.get("label", args.get("task", ""))[:40]
    # Generic: show first arg value
    for v in args.values():
        s = str(v)
        if len(s) > 40:
            s = s[:40] + "..."
        return s
    return ""


class KBTree(VerticalScroll):
    """Panel showing knowledge base topic tree."""

    DEFAULT_CSS = """
    KBTree {
        height: 1fr;
        border: solid $primary;
        padding: 0 1;
    }
    """

    BORDER_TITLE = "Knowledge Base"

    def on_mount(self) -> None:
        self.refresh_data()
        self.set_interval(10, self.refresh_data)

    def refresh_data(self) -> None:
        tree = read_kb_tree()

        if not tree:
            self.query(Static).remove()
            self.mount(Static("[dim]No knowledge base found[/dim]"))
            return

        lines = []
        for topic, count in tree.items():
            entry_word = "entry" if count == 1 else "entries"
            lines.append(f"  {topic}/ ({count} {entry_word})")

        self.query(Static).remove()
        self.mount(Static("\n".join(lines)))


class TodoPanel(VerticalScroll):
    """Panel showing TODO.md contents."""

    DEFAULT_CSS = """
    TodoPanel {
        height: 1fr;
        border: solid $primary;
        padding: 0 1;
    }
    """

    BORDER_TITLE = "TODO.md"

    def on_mount(self) -> None:
        self.refresh_data()
        self.set_interval(5, self.refresh_data)

    def refresh_data(self) -> None:
        content = read_todo()

        if not content.strip():
            self.query(Static).remove()
            self.mount(Static("[dim]No TODOs[/dim]"))
            return

        # Show only lines that look like task items or headers, skip HTML comments
        lines = []
        for line in content.splitlines():
            stripped = line.strip()
            if stripped.startswith("<!--") or stripped.startswith("-->"):
                continue
            if stripped.startswith("- [") or stripped.startswith("## "):
                lines.append(f"  {stripped}")

        if not lines:
            self.query(Static).remove()
            self.mount(Static("[dim]No active TODOs[/dim]"))
            return

        self.query(Static).remove()
        self.mount(Static("\n".join(lines)))
