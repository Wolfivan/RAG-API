"""Tests para configuracion de logging."""
from __future__ import annotations

# stdlib
import logging
import os
import tempfile
from datetime import date
from pathlib import Path

# terceros
import pytest

# locales
from app.core.config import settings


def _reset_logging() -> None:
    """Limpia handlers del logger root y cierra archivos."""
    root = logging.getLogger()
    for handler in list(root.handlers):
        handler.close()
        root.removeHandler(handler)


def test_setup_creates_log_directory() -> None:
    """setup_logging debe crear el directorio de logs."""
    from app.core.logging_config import setup_logging

    original_dir = settings.log_dir
    with tempfile.TemporaryDirectory() as tmp:
        settings.log_dir = os.path.join(tmp, "logs")
        assert not os.path.exists(settings.log_dir)
        setup_logging()
        assert os.path.isdir(settings.log_dir)
        _reset_logging()
    settings.log_dir = original_dir


def test_setup_creates_log_file() -> None:
    """setup_logging debe crear un archivo con la fecha actual."""
    from app.core.logging_config import setup_logging

    original_dir = settings.log_dir
    with tempfile.TemporaryDirectory() as tmp:
        settings.log_dir = tmp
        setup_logging()
        expected = os.path.join(tmp, f"{date.today().isoformat()}.txt")
        assert os.path.isfile(expected)
        _reset_logging()
    settings.log_dir = original_dir


def test_log_message_appears_in_file() -> None:
    """Mensaje de log debe aparecer en el archivo."""
    from app.core.logging_config import setup_logging

    original_dir = settings.log_dir
    with tempfile.TemporaryDirectory() as tmp:
        settings.log_dir = tmp
        setup_logging()

        logger = logging.getLogger("test_logger")
        logger.info("Mensaje de prueba 12345")

        _reset_logging()

        log_file = Path(tmp) / f"{date.today().isoformat()}.txt"
        content = log_file.read_text(encoding="utf-8")
        assert "Mensaje de prueba 12345" in content
        assert "test_logger" in content
    settings.log_dir = original_dir


def test_setup_is_idempotent() -> None:
    """Llamar setup_logging dos veces no debe duplicar handlers."""
    from app.core.logging_config import setup_logging

    original_dir = settings.log_dir
    with tempfile.TemporaryDirectory() as tmp:
        settings.log_dir = tmp
        setup_logging()
        setup_logging()

        root = logging.getLogger()
        handler_count = len(root.handlers)
        assert handler_count == 2
        _reset_logging()
    settings.log_dir = original_dir
