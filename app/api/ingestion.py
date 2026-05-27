"""Endpoints para el servicio de ingesta de documentos."""
from __future__ import annotations

# stdlib
import asyncio
import logging
from typing import Any

# terceros
from fastapi import APIRouter, HTTPException

# locales
from app.core.exceptions import RAGError
from app.services.ingestion_service import IngestionService, IngestionResult

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/ingest", tags=["Ingesta"])

_ingestion_service: IngestionService | None = None
_last_result: IngestionResult | None = None


def get_ingestion_service() -> IngestionService:
    global _ingestion_service
    if _ingestion_service is None:
        _ingestion_service = IngestionService()
    return _ingestion_service


async def _run_ingest_in_background(data_dir: str | None = None) -> None:
    """Ejecuta la ingesta en background y guarda el resultado."""
    global _last_result
    service = get_ingestion_service()
    try:
        _last_result = await service.run_ingest(data_dir)
        logger.info("Ingesta en background completada: %s", _last_result)
    except Exception as exc:
        _last_result = IngestionResult(errors=[str(exc)])
        logger.error("Ingesta en background falló: %s", exc)


@router.post("/trigger", status_code=202)
async def trigger_ingest(
    data_dir: str | None = None,
) -> dict[str, Any]:
    """Dispara la ingesta de documentos como tarea en segundo plano.

    Escanea la carpeta /data, procesa PDFs y DOCXs, genera embeddings
    y los sube a Qdrant. Retorna inmediatamente con estado 202.
    """
    asyncio.create_task(_run_ingest_in_background(data_dir))
    return {
        "status": "accepted",
        "message": "Ingesta iniciada en segundo plano",
    }


@router.get("/status")
async def ingest_status() -> dict[str, Any]:
    """Retorna el resultado de la última ingesta ejecutada."""
    global _last_result
    if _last_result is None:
        return {"status": "no_data", "message": "No se ha ejecutado ninguna ingesta aún"}
    return {
        "status": "completed" if not _last_result.errors else "completed_with_errors",
        "total_files": _last_result.total_files,
        "total_chunks": _last_result.total_chunks,
        "total_inserted": _last_result.total_inserted,
        "errors": _last_result.errors,
        "processed_files": _last_result.processed_files,
    }
