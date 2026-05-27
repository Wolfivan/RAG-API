"""API Layer — Endpoint de metricas."""
from __future__ import annotations

# terceros
from fastapi import APIRouter

# locales
from app.core.metrics import metrics

router = APIRouter(tags=["Metrics"])


@router.get("/metrics")
async def get_metrics() -> dict:
    """Retorna metricas de uso de la API."""
    return metrics.snapshot()
