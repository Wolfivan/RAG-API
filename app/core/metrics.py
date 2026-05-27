"""Recolector de metricas de uso de la API."""
from __future__ import annotations

# stdlib
import threading


class Metrics:
    """Contadores de uso de la API (thread-safe)."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self.total_requests: int = 0
        self.total_errors: int = 0
        self.requests_by_endpoint: dict[str, int] = {}
        self.errors_by_type: dict[str, int] = {}

    def inc_request(self, endpoint: str) -> None:
        with self._lock:
            self.total_requests += 1
            self.requests_by_endpoint[endpoint] = (
                self.requests_by_endpoint.get(endpoint, 0) + 1
            )

    def inc_error(self, status: int) -> None:
        with self._lock:
            self.total_errors += 1
            key = str(status)
            self.errors_by_type[key] = self.errors_by_type.get(key, 0) + 1

    def snapshot(self) -> dict:
        with self._lock:
            return {
                "total_requests": self.total_requests,
                "total_errors": self.total_errors,
                "requests_by_endpoint": dict(self.requests_by_endpoint),
                "errors_by_type": dict(self.errors_by_type),
            }


metrics = Metrics()
