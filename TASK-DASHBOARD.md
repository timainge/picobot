# TASK: TUI Dashboard (Textual)

## Summary

Add `picobot dashboard` command providing a live-updating terminal UI showing agent status, recent messages, sub-agent table, cron jobs, and KB tree. Built with Textual for zero-JS, SSH-friendly operation.

**Phase:** 6 (Foundation)
**Dependencies:** None (reads existing data files)
**Complexity:** Medium

---

## Scope

### In Scope

- `picobot dashboard` — Textual app reading existing picobot data files
- Panels: agent status header, message log, sub-agent registry, cron jobs, KB topic tree
- File-watching for live updates (watchfiles or polling)
- Read-only — dashboard does not modify any data
- Keyboard navigation between panels
- Color-coded status indicators

### Out of Scope

- Interactive agent chat within dashboard (use `picobot agent` for that)
- Web serving (defer to Phase 7 FastAPI dashboard)
- Token/cost display (needs Phase 6 tracking instrumentation first)
- Remote dashboard access

---

## Implementation Plan

### Step 1: Data Readers

**File:** `picobot/dashboard/data.py` (new)

Functions to read picobot's existing data files:

```python
def read_subagent_registry() -> list[dict]:
    """Read ~/.picobot/data/subagents/registry.json"""

def read_cron_jobs() -> list[dict]:
    """Read ~/.picobot/data/cron/jobs.json"""

def read_recent_logs(n: int = 50) -> list[dict]:
    """Read last N entries from ~/.picobot/data/logs/*.jsonl"""

def read_kb_tree() -> dict:
    """Walk ~/.picobot/workspace/knowledge/ and return topic tree"""

def read_daemon_status() -> dict:
    """Check ~/.picobot/data/daemon.pid for daemon liveness"""

def read_todo() -> str:
    """Read ~/.picobot/workspace/TODO.md"""
```

### Step 2: Textual App Layout

**File:** `picobot/dashboard/app.py` (new)

```
┌─────────────────────────────────────────────┐
│  picobot dashboard          daemon: running  │
├──────────────────────┬──────────────────────┤
│  Sub-agents          │  Cron Jobs           │
│  ───────────         │  ─────────           │
│  [✓] research (done) │  heartbeat  30m  ✓   │
│  [⟳] analysis (run)  │  cleanup    1h   ✓   │
│  [✗] fetch (failed)  │  report     24h  ✗   │
├──────────────────────┴──────────────────────┤
│  Recent Activity                             │
│  ─────────────                               │
│  14:32  tool:web_search  "picobot daemon"    │
│  14:31  tool:write_file  TODO.md             │
│  14:30  tool:kb_store    self/patterns        │
├─────────────────────────────────────────────┤
│  Knowledge Base                              │
│  ──────────────                              │
│  self/ (3 entries)                           │
│  user/ (1 entry)                             │
│  projects/ (2 entries)                       │
│  domains/ (0 entries)                        │
│  journal/ (5 entries)                        │
├─────────────────────────────────────────────┤
│  TODO.md                                     │
│  ───────                                     │
│  - [ ] Review daemon architecture            │
│  - [x] Set up KB topics                      │
└─────────────────────────────────────────────┘
```

### Step 3: Textual Widgets

**File:** `picobot/dashboard/widgets.py` (new)

| Widget | Data Source | Refresh |
|--------|-----------|---------|
| `StatusHeader` | daemon.pid, config.json | 5s poll |
| `SubagentTable` | registry.json | 2s poll |
| `CronTable` | jobs.json | 10s poll |
| `ActivityLog` | data/logs/*.jsonl | 2s poll (tail) |
| `KBTree` | workspace/knowledge/ | 10s poll |
| `TodoPanel` | workspace/TODO.md | 5s poll |

Each widget is a Textual `Static` or `DataTable` subclass with a `refresh_data()` method called by a `set_interval` timer.

### Step 4: CLI Integration

**File:** `picobot/cli/commands.py`

```python
@app.command()
def dashboard():
    """Live-updating terminal dashboard."""
    from picobot.dashboard.app import PicobotDashboard
    dashboard = PicobotDashboard()
    dashboard.run()
```

### Step 5: Keybindings

| Key | Action |
|-----|--------|
| `q` / `Ctrl+C` | Quit |
| `Tab` | Cycle focus between panels |
| `r` | Force refresh all panels |
| `j` / `k` | Scroll within focused panel |
| `?` | Show help overlay |

---

## Files to Create/Modify

| File | Action | Description |
|------|--------|-------------|
| `picobot/dashboard/__init__.py` | Create | Package exports |
| `picobot/dashboard/app.py` | Create | Textual App subclass with layout |
| `picobot/dashboard/widgets.py` | Create | Widget classes for each panel |
| `picobot/dashboard/data.py` | Create | Data reader functions |
| `picobot/cli/commands.py` | Modify | Add `dashboard` command |
| `pyproject.toml` | Modify | Add `textual` dependency |
| `tests/test_dashboard.py` | Create | Data reader tests, widget rendering |

---

## Testing

- Data readers return correct structure from fixture files
- Data readers handle missing files gracefully (empty state)
- Data readers handle malformed JSON (skip bad entries)
- SubagentTable renders registry entries with correct status icons
- CronTable renders jobs with enabled/disabled state
- KBTree counts entries per topic correctly
- ActivityLog parses JSONL entries
- Dashboard app instantiates without errors

---

## Acceptance Criteria

- [ ] `picobot dashboard` launches a terminal UI
- [ ] Sub-agent registry displays with status indicators
- [ ] Cron jobs display with schedule and enabled state
- [ ] Recent activity shows tool calls from log files
- [ ] KB tree shows topic directories with entry counts
- [ ] TODO.md content displayed
- [ ] Daemon status shown in header
- [ ] Panels auto-refresh on interval
- [ ] `q` exits cleanly
- [ ] All existing tests still pass
- [ ] Ruff lint clean
