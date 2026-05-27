"""Tests para el lifespan de la aplicación FastAPI."""
from __future__ import annotations

# stdlib
from unittest.mock import AsyncMock, MagicMock, patch

# terceros
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

# locales
from app.main import app, lifespan


def test_app_is_fastapi_instance() -> None:
    """Verifica que app es una instancia válida de FastAPI con lifespan."""
    assert isinstance(app, FastAPI)
    assert app.title == "RAG API — Soporte Interno"


def test_lifespan_is_async_context_manager() -> None:
    """Verifica que lifespan es un async context manager."""
    cm = lifespan(app)
    assert hasattr(cm, "__aenter__")
    assert hasattr(cm, "__aexit__")


def test_health_endpoint_still_works() -> None:
    """Verifica que /health responde OK con lifespan registrado."""
    client = TestClient(app)
    resp = client.get("/health")
    assert resp.status_code == 200
    assert resp.json() == {"status": "ok"}


@pytest.mark.asyncio
async def test_lifespan_startup_handles_db_failure_gracefully() -> None:
    """Verifica que el startup captura excepciones de BD sin propagarlas."""
    mock_engine = MagicMock()
    mock_engine.begin.side_effect = Exception("PostgreSQL no disponible")

    with patch("app.main.engine", mock_engine):
        async with lifespan(app):
            pass


@pytest.mark.asyncio
async def test_lifespan_shutdown_handles_engine_dispose_error() -> None:
    """Verifica que shutdown captura error de engine.dispose() sin propagarlo."""
    mock_engine = MagicMock()
    mock_begin_cm = AsyncMock()
    mock_engine.begin.return_value = mock_begin_cm
    mock_engine.dispose.side_effect = Exception("Error cerrando engine")

    with patch("app.main.engine", mock_engine):
        async with lifespan(app):
            pass


@pytest.mark.asyncio
async def test_lifespan_creates_tables_on_startup() -> None:
    """Verifica que el startup llama a Base.metadata.create_all vía engine.begin()."""
    mock_engine = MagicMock()
    mock_begin_cm = AsyncMock()
    mock_conn = mock_begin_cm.__aenter__.return_value
    mock_conn.run_sync = AsyncMock()
    mock_engine.begin.return_value = mock_begin_cm

    with patch("app.main.engine", mock_engine):
        async with lifespan(app):
            pass

        mock_conn.run_sync.assert_awaited_once()


@pytest.mark.asyncio
async def test_lifespan_shutdown_disposes_engine() -> None:
    """Verifica que shutdown llama a engine.dispose()."""
    mock_engine = MagicMock()
    mock_begin_cm = AsyncMock()
    mock_engine.begin.return_value = mock_begin_cm

    with patch("app.main.engine", mock_engine):
        async with lifespan(app):
            pass

        mock_engine.dispose.assert_called_once()
