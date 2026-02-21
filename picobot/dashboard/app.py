"""Picobot TUI dashboard application."""

from textual.app import App, ComposeResult
from textual.binding import Binding
from textual.containers import Horizontal, Vertical

from picobot.dashboard.widgets import (
    ActivityLog,
    CronTable,
    KBTree,
    StatusHeader,
    SubagentTable,
    TodoPanel,
)


class PicobotDashboard(App):
    """Live-updating terminal dashboard for picobot."""

    TITLE = "picobot dashboard"

    CSS = """
    Screen {
        layout: vertical;
    }

    #top-row {
        height: 1fr;
    }

    #bottom-area {
        height: 2fr;
    }
    """

    BINDINGS = [
        Binding("q", "quit", "Quit", show=True),
        Binding("r", "refresh_all", "Refresh", show=True),
        Binding("question_mark", "help", "Help", show=True),
    ]

    def compose(self) -> ComposeResult:
        yield StatusHeader()
        with Horizontal(id="top-row"):
            yield SubagentTable()
            yield CronTable()
        with Vertical(id="bottom-area"):
            yield ActivityLog()
            with Horizontal():
                yield KBTree()
                yield TodoPanel()

    def action_refresh_all(self) -> None:
        """Force refresh all panels."""
        for widget_class in (StatusHeader, SubagentTable, CronTable, ActivityLog, KBTree, TodoPanel):
            for widget in self.query(widget_class):
                widget.refresh_data()

    def action_help(self) -> None:
        """Show help overlay."""
        self.notify(
            "q: quit | Tab: cycle panels | r: refresh | j/k: scroll",
            title="Keybindings",
            timeout=5,
        )
