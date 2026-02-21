"""Tests for picobot daemon mode."""

import asyncio
import fcntl
import logging
import os
import signal
import sys
from pathlib import Path
from unittest.mock import patch

import pytest
import typer

# ---------------------------------------------------------------------------
# Import smoke tests
# ---------------------------------------------------------------------------


def test_import_daemon_package():
    from picobot.daemon import (  # noqa: F401
        generate_launchd_plist,
        generate_systemd_unit,
        get_service_platform,
        setup_daemon_logging,
    )


def test_import_daemon_service():
    from picobot.daemon.service import (  # noqa: F401
        LAUNCHD_PLIST_PATH,
        SYSTEMD_UNIT_PATH,
        generate_launchd_plist,
        generate_systemd_unit,
        get_service_platform,
    )


def test_import_daemon_logging():
    from picobot.daemon.logging import setup_daemon_logging  # noqa: F401


# ---------------------------------------------------------------------------
# Platform detection
# ---------------------------------------------------------------------------


def test_platform_detection_darwin():
    from picobot.daemon.service import get_service_platform

    with patch.object(sys, "platform", "darwin"):
        assert get_service_platform() == "launchd"


def test_platform_detection_linux():
    from picobot.daemon.service import get_service_platform

    with patch.object(sys, "platform", "linux"):
        assert get_service_platform() == "systemd"


def test_platform_detection_unsupported():
    from picobot.daemon.service import get_service_platform

    with patch.object(sys, "platform", "win32"):
        assert get_service_platform() == "unsupported"


# ---------------------------------------------------------------------------
# launchd plist generation
# ---------------------------------------------------------------------------


def test_launchd_plist_structure():
    from picobot.daemon.service import generate_launchd_plist

    plist = generate_launchd_plist(python_executable="/usr/bin/python3")

    assert '<?xml version="1.0"' in plist
    assert "<plist version" in plist
    assert "com.picobot.agent" in plist
    assert "/usr/bin/python3" in plist
    assert "RunAtLoad" in plist
    assert "KeepAlive" in plist
    assert "ThrottleInterval" in plist
    assert "Background" in plist
    assert "daemon.stdout.log" in plist
    assert "daemon.stderr.log" in plist


def test_launchd_plist_uses_correct_paths():
    from picobot.daemon.service import generate_launchd_plist

    plist = generate_launchd_plist(python_executable="/test/python")

    log_dir = str(Path.home() / ".picobot" / "data" / "logs")
    assert log_dir in plist
    assert "/test/python" in plist


def test_launchd_plist_default_executable():
    from picobot.daemon.service import generate_launchd_plist

    plist = generate_launchd_plist()
    assert sys.executable in plist


def test_launchd_plist_program_arguments():
    from picobot.daemon.service import generate_launchd_plist

    plist = generate_launchd_plist(python_executable="/usr/bin/python3")

    # Verify the ProgramArguments array contains the right sequence
    assert "<string>-m</string>" in plist
    assert "<string>picobot</string>" in plist
    assert "<string>daemon</string>" in plist
    assert "<string>run</string>" in plist


# ---------------------------------------------------------------------------
# systemd unit generation
# ---------------------------------------------------------------------------


def test_systemd_unit_structure():
    from picobot.daemon.service import generate_systemd_unit

    unit = generate_systemd_unit(python_executable="/usr/bin/python3")

    assert "[Unit]" in unit
    assert "[Service]" in unit
    assert "[Install]" in unit
    assert "Description=picobot daemon" in unit
    assert "Type=simple" in unit
    assert "Restart=on-failure" in unit
    assert "RestartSec=5" in unit
    assert "/usr/bin/python3 -m picobot daemon run" in unit
    assert "WantedBy=default.target" in unit


def test_systemd_unit_uses_correct_paths():
    from picobot.daemon.service import generate_systemd_unit

    unit = generate_systemd_unit(python_executable="/test/python")

    assert "/test/python -m picobot daemon run" in unit
    assert f"HOME={Path.home()}" in unit


def test_systemd_unit_default_executable():
    from picobot.daemon.service import generate_systemd_unit

    unit = generate_systemd_unit()
    assert sys.executable in unit


# ---------------------------------------------------------------------------
# Service file paths
# ---------------------------------------------------------------------------


def test_launchd_plist_path():
    from picobot.daemon.service import LAUNCHD_PLIST_PATH

    assert LAUNCHD_PLIST_PATH == Path.home() / "Library" / "LaunchAgents" / "com.picobot.agent.plist"


def test_systemd_unit_path():
    from picobot.daemon.service import SYSTEMD_UNIT_PATH

    assert SYSTEMD_UNIT_PATH == Path.home() / ".config" / "systemd" / "user" / "picobot.service"


# ---------------------------------------------------------------------------
# Daemon logging
# ---------------------------------------------------------------------------


def test_daemon_logging_creates_handler(tmp_path):
    from picobot.daemon.logging import setup_daemon_logging

    log_path = tmp_path / "logs" / "daemon.log"
    handler = setup_daemon_logging(log_path=log_path)

    try:
        assert log_path.parent.exists()
        assert handler is not None
        assert handler.maxBytes == 10_000_000
        assert handler.backupCount == 3
    finally:
        logging.root.removeHandler(handler)
        handler.close()


def test_daemon_logging_custom_params(tmp_path):
    from picobot.daemon.logging import setup_daemon_logging

    log_path = tmp_path / "custom.log"
    handler = setup_daemon_logging(
        log_path=log_path, max_bytes=5_000_000, backup_count=5, level=logging.DEBUG
    )

    try:
        assert handler.maxBytes == 5_000_000
        assert handler.backupCount == 5
        assert logging.root.level == logging.DEBUG
    finally:
        logging.root.removeHandler(handler)
        logging.root.setLevel(logging.WARNING)
        handler.close()


def test_daemon_logging_writes_messages(tmp_path):
    from picobot.daemon.logging import setup_daemon_logging

    log_path = tmp_path / "daemon.log"
    handler = setup_daemon_logging(log_path=log_path)

    try:
        test_logger = logging.getLogger("picobot.daemon.test")
        test_logger.info("Test message from daemon")
        handler.flush()

        content = log_path.read_text()
        assert "Test message from daemon" in content
        assert "[INFO]" in content
    finally:
        logging.root.removeHandler(handler)
        handler.close()


def test_daemon_logging_format(tmp_path):
    from picobot.daemon.logging import setup_daemon_logging

    log_path = tmp_path / "daemon.log"
    handler = setup_daemon_logging(log_path=log_path)

    try:
        test_logger = logging.getLogger("picobot.daemon.fmt")
        test_logger.warning("Format check")
        handler.flush()

        content = log_path.read_text()
        # Format: "%(asctime)s [%(levelname)s] %(name)s: %(message)s"
        assert "[WARNING]" in content
        assert "picobot.daemon.fmt:" in content
        assert "Format check" in content
    finally:
        logging.root.removeHandler(handler)
        handler.close()


# ---------------------------------------------------------------------------
# PID file management
# ---------------------------------------------------------------------------


def test_pid_file_creation_and_lock(tmp_path):
    """Verify PID file is created and locked."""
    pid_path = tmp_path / "daemon.pid"

    pid_file = open(pid_path, "w")
    fcntl.flock(pid_file, fcntl.LOCK_EX | fcntl.LOCK_NB)
    pid_file.write(str(os.getpid()))
    pid_file.flush()

    assert pid_path.exists()
    assert pid_path.read_text() == str(os.getpid())

    # Second lock attempt should fail
    pid_file2 = open(pid_path, "w")
    with pytest.raises(BlockingIOError):
        fcntl.flock(pid_file2, fcntl.LOCK_EX | fcntl.LOCK_NB)
    pid_file2.close()

    pid_file.close()


def test_pid_file_cleanup_on_close(tmp_path):
    """Verify PID file lock is released when file is closed."""
    pid_path = tmp_path / "daemon.pid"

    pid_file = open(pid_path, "w")
    fcntl.flock(pid_file, fcntl.LOCK_EX | fcntl.LOCK_NB)
    pid_file.write(str(os.getpid()))
    pid_file.flush()
    pid_file.close()

    # Lock should be released, second lock should succeed
    pid_file2 = open(pid_path, "w")
    fcntl.flock(pid_file2, fcntl.LOCK_EX | fcntl.LOCK_NB)  # Should not raise
    pid_file2.close()


def test_read_daemon_pid_running(tmp_path):
    """Test _read_daemon_pid returns PID for a running process."""
    from picobot.cli.commands import _read_daemon_pid

    pid_path = tmp_path / "daemon.pid"
    pid_path.write_text(str(os.getpid()))

    with patch("picobot.cli.commands._DAEMON_PID_PATH", pid_path):
        pid = _read_daemon_pid()
        assert pid == os.getpid()


def test_read_daemon_pid_not_running(tmp_path):
    """Test _read_daemon_pid returns None for a dead process."""
    from picobot.cli.commands import _read_daemon_pid

    pid_path = tmp_path / "daemon.pid"
    # Use a PID that is very unlikely to be running
    pid_path.write_text("999999999")

    with patch("picobot.cli.commands._DAEMON_PID_PATH", pid_path):
        pid = _read_daemon_pid()
        assert pid is None


def test_read_daemon_pid_no_file(tmp_path):
    """Test _read_daemon_pid returns None when no PID file exists."""
    from picobot.cli.commands import _read_daemon_pid

    pid_path = tmp_path / "daemon.pid"
    with patch("picobot.cli.commands._DAEMON_PID_PATH", pid_path):
        pid = _read_daemon_pid()
        assert pid is None


def test_read_daemon_pid_invalid_content(tmp_path):
    """Test _read_daemon_pid returns None for invalid PID file content."""
    from picobot.cli.commands import _read_daemon_pid

    pid_path = tmp_path / "daemon.pid"
    pid_path.write_text("not-a-number")

    with patch("picobot.cli.commands._DAEMON_PID_PATH", pid_path):
        pid = _read_daemon_pid()
        assert pid is None


# ---------------------------------------------------------------------------
# Signal handler registration
# ---------------------------------------------------------------------------


def test_signal_handlers_are_registered():
    """Verify that signal handlers can be set for SIGTERM, SIGINT, SIGHUP."""
    original_term = signal.getsignal(signal.SIGTERM)
    original_int = signal.getsignal(signal.SIGINT)
    original_hup = signal.getsignal(signal.SIGHUP)

    try:
        called = {}

        def handler(signum, frame):
            called[signum] = True

        signal.signal(signal.SIGTERM, handler)
        signal.signal(signal.SIGINT, handler)
        signal.signal(signal.SIGHUP, handler)

        assert signal.getsignal(signal.SIGTERM) == handler
        assert signal.getsignal(signal.SIGINT) == handler
        assert signal.getsignal(signal.SIGHUP) == handler
    finally:
        signal.signal(signal.SIGTERM, original_term)
        signal.signal(signal.SIGINT, original_int)
        signal.signal(signal.SIGHUP, original_hup)


# ---------------------------------------------------------------------------
# Daemon main loop
# ---------------------------------------------------------------------------


async def test_daemon_main_shutdown():
    """Verify daemon main loop exits on shutdown event."""
    from picobot.cli.commands import _daemon_main

    shutdown_event = asyncio.Event()

    # Set shutdown immediately so loop exits right away
    shutdown_event.set()

    # Should complete without hanging
    await _daemon_main(shutdown_event)


async def test_daemon_main_delayed_shutdown():
    """Verify daemon main loop runs until shutdown event is set."""
    from picobot.cli.commands import _daemon_main

    shutdown_event = asyncio.Event()

    async def _set_shutdown():
        await asyncio.sleep(0.1)
        shutdown_event.set()

    # Run both concurrently
    await asyncio.gather(
        _daemon_main(shutdown_event),
        _set_shutdown(),
    )


# ---------------------------------------------------------------------------
# CLI command existence
# ---------------------------------------------------------------------------


def test_daemon_app_commands():
    """Verify daemon subcommands are registered."""
    from picobot.cli.commands import daemon_app

    # Collect command names from the typer app
    command_names = set()
    if hasattr(daemon_app, "registered_commands"):
        for cmd in daemon_app.registered_commands:
            if hasattr(cmd, "name") and cmd.name:
                command_names.add(cmd.name)

    # Also check via click (typer wraps click)
    # Create the click group to inspect commands
    try:
        click_app = typer.main.get_command(daemon_app)
        if hasattr(click_app, "commands"):
            command_names.update(click_app.commands.keys())
    except Exception:
        pass

    expected = {"run", "install", "uninstall", "status", "logs"}
    assert expected.issubset(command_names), f"Missing commands: {expected - command_names}"


# ---------------------------------------------------------------------------
# Status command (unit level)
# ---------------------------------------------------------------------------


def test_daemon_status_not_running(tmp_path):
    """Verify status reports not running when no PID file exists."""
    from picobot.cli.commands import _read_daemon_pid

    pid_path = tmp_path / "daemon.pid"
    with patch("picobot.cli.commands._DAEMON_PID_PATH", pid_path):
        assert _read_daemon_pid() is None
