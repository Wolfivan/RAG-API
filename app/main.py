"""Punto de entrada de la API FastAPI."""
from __future__ import annotations

# stdlib
import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

# terceros
from fastapi import FastAPI

# locales
from app.api.chat import router as chat_router
from app.api.history import router as history_router
from app.api.ingestion import router as ingestion_router
from app.api.metrics import router as metrics_router
from app.core.logging_config import setup_logging
from app.core.middleware import RequestMetricsMiddleware
from app.database.connection import engine
from app.database.models import Base

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    """Crea tablas en BD al iniciar y cierra conexiones al detener."""
    try:
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
        logger.info("Tablas de base de datos verificadas/creadas correctamente")
    except Exception as exc:
        logger.warning("No se pudo conectar a la BD para crear tablas: %s", exc)

    yield

    from app.api.chat import _vector_store

    if _vector_store is not None:
        try:
            _vector_store.close()
            logger.info("VectorStore cerrado correctamente")
        except Exception as exc:
            logger.warning("Error cerrando VectorStore: %s", exc)

    try:
        await engine.dispose()
        logger.info("Engine de BD cerrado correctamente")
    except Exception as exc:
        logger.warning("Error cerrando engine de BD: %s", exc)


setup_logging()

app = FastAPI(
    title="RAG API — Soporte Interno",
    description="Motor de IA para soporte interno basado en Retrieval-Augmented Generation.",
    version="0.1.0",
    lifespan=lifespan,
)

app.add_middleware(RequestMetricsMiddleware)

app.include_router(chat_router)
app.include_router(history_router)
app.include_router(ingestion_router)
app.include_router(metrics_router)


@app.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok"}
