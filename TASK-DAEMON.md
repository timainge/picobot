# TASK: Daemon Mode & Service Management

## Summary

Add `picobot daemon` command for background operation (cron, heartbeat, sub-agents) and OS-level service management via `picobot daemon install/uninstall`.

**Phase:** 6 (Foundation)
**Dependencies:** None
**Complexity:** Small-Medium

---

## Scope

### In Scope

- `picobot daemon` — foreground process running cron service, heartbeat, and sub-agent execution
- `picobot daemon install` — generate and install launchd plist (macOS) or systemd unit (Linux)
- `picobot daemon uninstall` — remove service file and stop service
- `picobot daemon status` — check PID file + process liveness
- `picobot daemon logs` — tail daemon log file
- PID file management with `fcntl.flock` for single-instance enforcement
- Signal handling: SIGTERM/SIGINT → graceful shutdown, SIGHUP → config reload
- Graceful shutdown: save cron state, flush logs, mark sub-agents interrupted
- Log rotation (RotatingFileHandler, 10 MB, 3 backups)

### Out of Scope

- Python-level daemonization (double-fork, python-daemon)
- Windows support
- Web-based daemon management
- Docker containerization

---

## Implementation Plan

### Step 1: Daemon Command (foreground)

**File:** `picobot/cli/commands.py`

Add `daemon` typer group with `run` as default subcommand:

1. Check PID file (`~/.picobot/data/daemon.pid`) — exit if already running
2. Write PID file with `fcntl.flock(LOCK_EX | LOCK_NB)`
3. Set up signal handlers:
   - SIGTERM, SIGINT → set shutdown event
   - SIGHUP → reload config from disk
4. Configure logging to `~/.picobot/data/logs/daemon.log` (RotatingFileHandler)
5. Initialize `CronService` from config, start async timer
6. Run `asyncio.Event.wait()` until shutdown
7. On shutdown: stop cron, flush logs, remove PID file

```python
@daemon_app.command()
def run():
    """Run daemon in foreground (for service managers)."""
    pid_path = Path.home() / ".picobot/data/daemon.pid"
    pid_path.parent.mkdir(parents=True, exist_ok=True)

    pid_file = open(pid_path, "w")
    try:
        fcntl.flock(pid_file, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        print("Daemon already running")
        raise typer.Exit(1)

    pid_file.write(str(os.getpid()))
    pid_file.flush()

    try:
        asyncio.run(_daemon_main())
    finally:
        pid_file.close()
        pid_path.unlink(missing_ok=True)
```

### Step 2: Service File Generation

**File:** `picobot/daemon/service.py` (new)

Platform detection + template rendering:

**macOS (launchd):**
- Plist at `~/Library/LaunchAgents/com.picobot.agent.plist`
- `RunAtLoad: true`, `KeepAlive: true`, `ThrottleInterval: 5`
- `ProcessType: Background`
- `StandardOutPath`/`StandardErrorPath` → `~/.picobot/data/logs/daemon.{stdout,stderr}.log`
- `ProgramArguments`: `[sys.executable, -m, picobot, daemon, run]`

**Linux (systemd):**
- Unit at `~/.config/systemd/user/picobot.service`
- `Type=simple`, `Restart=on-failure`, `RestartSec=5`
- `ExecStart={sys.executable} -m picobot daemon run`
- After writing: `systemctl --user daemon-reload`

Use string templates (not Jinja) — plist is XML, systemd is INI. Keep it simple.

### Step 3: Install/Uninstall Commands

**File:** `picobot/cli/commands.py`

```
picobot daemon install   →  generate service file, load/enable
picobot daemon uninstall →  stop service, remove service file
picobot daemon status    →  PID file check + os.kill(pid, 0) + service status
picobot daemon logs      →  tail -f ~/.picobot/data/logs/daemon.log
```

macOS install: `launchctl load -w <plist_path>`
macOS uninstall: `launchctl unload <plist_path>`, delete plist
Linux install: `systemctl --user enable --now picobot`
Linux uninstall: `systemctl --user disable --now picobot`, delete unit

### Step 4: Logging Configuration

**File:** `picobot/daemon/logging.py` (new)

```python
def setup_daemon_logging():
    log_path = Path.home() / ".picobot/data/logs/daemon.log"
    log_path.parent.mkdir(parents=True, exist_ok=True)
    handler = RotatingFileHandler(log_path, maxBytes=10_000_000, backupCount=3)
    handler.setFormatter(logging.Formatter(
        "%(asctime)s [%(levelname)s] %(name)s: %(message)s"
    ))
    logging.root.addHandler(handler)
    logging.root.setLevel(logging.INFO)
```

---

## Files to Create/Modify

| File | Action | Description |
|------|--------|-------------|
| `picobot/daemon/__init__.py` | Create | Package exports |
| `picobot/daemon/service.py` | Create | Service file generation (launchd/systemd templates) |
| `picobot/daemon/logging.py` | Create | Daemon logging configuration |
| `picobot/cli/commands.py` | Modify | Add `daemon` command group |
| `tests/test_daemon.py` | Create | Tests for PID file, service generation, signal handling |

---

## Testing

- PID file creation and locking (verify second instance exits)
- PID file cleanup on graceful shutdown
- launchd plist generation (verify XML structure, correct paths)
- systemd unit generation (verify INI structure, correct paths)
- Signal handler registration
- Status check with live/dead PID
- Platform detection (mock `sys.platform`)

---

## Acceptance Criteria

- [ ] `picobot daemon` runs cron service in foreground, exits cleanly on SIGTERM
- [ ] PID file prevents duplicate instances
- [ ] `picobot daemon install` generates correct service file for current platform
- [ ] `picobot daemon uninstall` removes service file and stops service
- [ ] `picobot daemon status` reports running/stopped accurately
- [ ] `picobot daemon logs` tails the daemon log file
- [ ] All existing tests still pass
- [ ] Ruff lint clean
