"""Logging setup.

Console output stays as plain messages (what users expect from a CLI), while an
optional log file gets timestamps and levels for debugging sessions.
"""

from __future__ import annotations

import logging
from pathlib import Path

LOGGER_NAME = "airtouch"
LEVELS = ("debug", "info", "warning", "error")

_FILE_FORMAT = "%(asctime)s %(levelname)-7s %(name)s: %(message)s"


def get_logger(name: str | None = None) -> logging.Logger:
    """Return the package logger, or a child such as ``airtouch.camera``."""
    return logging.getLogger(f"{LOGGER_NAME}.{name}" if name else LOGGER_NAME)


def setup_logging(level: str = "info", log_file: str | Path | None = None) -> logging.Logger:
    """Configure the ``airtouch`` logger. Safe to call more than once."""
    if level.lower() not in LEVELS:
        raise ValueError(f"log level must be one of {LEVELS}")
    logger = get_logger()
    logger.setLevel(level.upper())
    logger.propagate = False
    for handler in list(logger.handlers):
        logger.removeHandler(handler)
        handler.close()

    console = logging.StreamHandler()
    console.setFormatter(logging.Formatter("%(message)s"))
    logger.addHandler(console)

    if log_file:
        path = Path(log_file)
        path.parent.mkdir(parents=True, exist_ok=True)
        file_handler = logging.FileHandler(path, encoding="utf-8")
        file_handler.setFormatter(logging.Formatter(_FILE_FORMAT))
        logger.addHandler(file_handler)
    return logger
