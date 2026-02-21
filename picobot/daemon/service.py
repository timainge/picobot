"""Service file generation for launchd (macOS) and systemd (Linux)."""

import sys
from pathlib import Path

# ---------------------------------------------------------------------------
# Platform detection
# ---------------------------------------------------------------------------


def get_service_platform() -> str:
    """Return the current platform's service manager type.

    Returns
    -------
    ``"launchd"`` on macOS, ``"systemd"`` on Linux, ``"unsupported"`` otherwise.
    """
    if sys.platform == "darwin":
        return "launchd"
    elif sys.platform.startswith("linux"):
        return "systemd"
    return "unsupported"


# ---------------------------------------------------------------------------
# launchd (macOS)
# ---------------------------------------------------------------------------

_LAUNCHD_PLIST_TEMPLATE = """\
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" \
"http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
    <key>Label</key>
    <string>com.picobot.agent</string>

    <key>ProgramArguments</key>
    <array>
        <string>{python_executable}</string>
        <string>-m</string>
        <string>picobot</string>
        <string>daemon</string>
        <string>run</string>
    </array>

    <key>RunAtLoad</key>
    <true/>

    <key>KeepAlive</key>
    <true/>

    <key>ThrottleInterval</key>
    <integer>5</integer>

    <key>ProcessType</key>
    <string>Background</string>

    <key>StandardOutPath</key>
    <string>{log_dir}/daemon.stdout.log</string>

    <key>StandardErrorPath</key>
    <string>{log_dir}/daemon.stderr.log</string>
</dict>
</plist>
"""

LAUNCHD_PLIST_PATH = Path.home() / "Library" / "LaunchAgents" / "com.picobot.agent.plist"


def generate_launchd_plist(python_executable: str | None = None) -> str:
    """Generate a launchd plist for the picobot daemon.

    Parameters
    ----------
    python_executable:
        Path to the Python interpreter. Defaults to ``sys.executable``.

    Returns
    -------
    The plist XML as a string.
    """
    if python_executable is None:
        python_executable = sys.executable

    log_dir = str(Path.home() / ".picobot" / "data" / "logs")

    return _LAUNCHD_PLIST_TEMPLATE.format(
        python_executable=python_executable,
        log_dir=log_dir,
    )


# ---------------------------------------------------------------------------
# systemd (Linux)
# ---------------------------------------------------------------------------

_SYSTEMD_UNIT_TEMPLATE = """\
[Unit]
Description=picobot daemon - AI agent background services
After=network.target

[Service]
Type=simple
ExecStart={python_executable} -m picobot daemon run
Restart=on-failure
RestartSec=5
Environment=HOME={home}

[Install]
WantedBy=default.target
"""

SYSTEMD_UNIT_PATH = Path.home() / ".config" / "systemd" / "user" / "picobot.service"


def generate_systemd_unit(python_executable: str | None = None) -> str:
    """Generate a systemd user unit file for the picobot daemon.

    Parameters
    ----------
    python_executable:
        Path to the Python interpreter. Defaults to ``sys.executable``.

    Returns
    -------
    The unit file contents as a string.
    """
    if python_executable is None:
        python_executable = sys.executable

    return _SYSTEMD_UNIT_TEMPLATE.format(
        python_executable=python_executable,
        home=str(Path.home()),
    )
