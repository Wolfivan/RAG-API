"""Configuracion centralizada de logging con archivo diario."""
from __future__ import annotations

# stdlib
import logging
import os
from datetime import date

# locales
from app.core.config import settings


def setup_logging() -> None:
    """Configura logging a archivo diario + consola. Idempotente."""
    log_dir = settings.log_dir
    os.makedirs(log_dir, exist_ok=True)

    log_file = os.path.join(log_dir, f"{date.today().isoformat()}.txt")

    formatter = logging.Formatter(
        "%(asctime)s [%(levelname)s] %(name)s: %(message)s"
    )

    root = logging.getLogger()

    for handler in list(root.handlers):
        root.removeHandler(handler)

    file_handler = logging.FileHandler(log_file, encoding="utf-8")
    file_handler.setFormatter(formatter)

    console_handler = logging.StreamHandler()
    console_handler.setFormatter(formatter)

    root.setLevel(getattr(logging, settings.log_level.upper(), logging.INFO))
    root.addHandler(file_handler)
    root.addHandler(console_handler)
