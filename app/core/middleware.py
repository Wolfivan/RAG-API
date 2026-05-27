"""Middleware FastAPI para recolectar metricas de requests."""
from __future__ import annotations

# stdlib
import logging

# terceros
from starlette.datastructures import URL
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import Response

# locales
from app.core.metrics import metrics

logger = logging.getLogger(__name__)


class RequestMetricsMiddleware(BaseHTTPMiddleware):
    """Cuenta requests y errores por endpoint."""

    async def dispatch(self, request: Request, call_next: callable) -> Response:
        route = request.url.path
        # Excluir /metrics del conteo para evitar loop
        if route == "/metrics":
            return await call_next(request)

        metrics.inc_request(route)

        response = await call_next(request)

        if response.status_code >= 400:
            metrics.inc_error(response.status_code)
            logger.warning(
                "Error %d en %s desde %s",
                response.status_code, route, request.client.host if request.client else "unknown",
            )

        return response
