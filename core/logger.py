"""Centralized logging configuration."""

from __future__ import annotations

import logging
from logging.handlers import RotatingFileHandler
from pathlib import Path
from typing import Optional

from config.settings import LOG_FILE

_CONFIGURED = False


def setup_logging(
    log_file: Optional[str] = None,
    level: int = logging.INFO,
) -> logging.Logger:
    """Configure root logger for the application in an idempotent manner."""
    global _CONFIGURED
    root_logger = logging.getLogger("face_attendance")
    if _CONFIGURED:
        return root_logger

    root_logger.setLevel(level)
    formatter = logging.Formatter(
        fmt="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )

    target_log = Path(log_file or LOG_FILE)
    target_log.parent.mkdir(parents=True, exist_ok=True)

    file_handler = RotatingFileHandler(
        target_log,
        maxBytes=2 * 1024 * 1024,
        backupCount=3,
        encoding="utf-8",
    )
    file_handler.setFormatter(formatter)
    root_logger.addHandler(file_handler)

    stream_handler = logging.StreamHandler()
    stream_handler.setFormatter(formatter)
    root_logger.addHandler(stream_handler)

    root_logger.propagate = False
    _CONFIGURED = True
    return root_logger


def get_logger(name: str) -> logging.Logger:
    """Return a namespaced child logger under face_attendance."""
    setup_logging()
    return logging.getLogger(f"face_attendance.{name}")
