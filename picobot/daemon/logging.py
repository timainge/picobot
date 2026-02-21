"""Daemon logging configuration with rotation."""

import logging
from logging.handlers import RotatingFileHandler
from pathlib import Path

DEFAULT_LOG_PATH = Path.home() / ".picobot" / "data" / "logs" / "daemon.log"


def setup_daemon_logging(
    log_path: Path | None = None,
    max_bytes: int = 10_000_000,
    backup_count: int = 3,
    level: int = logging.INFO,
) -> logging.Handler:
    """Configure rotating file logging for the daemon process.

    Parameters
    ----------
    log_path:
        Path for the log file. Defaults to ``~/.picobot/data/logs/daemon.log``.
    max_bytes:
        Maximum size per log file before rotation (default 10 MB).
    backup_count:
        Number of rotated backup files to keep.
    level:
        Logging level (default INFO).

    Returns
    -------
    The configured RotatingFileHandler (useful for testing).
    """
    if log_path is None:
        log_path = DEFAULT_LOG_PATH

    log_path.parent.mkdir(parents=True, exist_ok=True)

    handler = RotatingFileHandler(
        log_path, maxBytes=max_bytes, backupCount=backup_count
    )
    handler.setFormatter(
        logging.Formatter("%(asctime)s [%(levelname)s] %(name)s: %(message)s")
    )

    logging.root.addHandler(handler)
    logging.root.setLevel(level)

    return handler
