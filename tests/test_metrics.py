"""Tests para metricas de la API."""
from __future__ import annotations

# stdlib
import os

os.environ["GEMINI_API_KEY"] = "fake-test-key"

# terceros
import pytest
from fastapi.testclient import TestClient

# locales
from app.core.metrics import Metrics
from app.main import app


# -----------------------------------------------------------
# Tests de Metrics (recolector)
# -----------------------------------------------------------


def test_metrics_initial_state() -> None:
    m = Metrics()
    snap = m.snapshot()
    assert snap["total_requests"] == 0
    assert snap["total_errors"] == 0
    assert snap["requests_by_endpoint"] == {}
    assert snap["errors_by_type"] == {}


def test_metrics_increment_request() -> None:
    m = Metrics()
    m.inc_request("/chat")
    snap = m.snapshot()
    assert snap["total_requests"] == 1
    assert snap["requests_by_endpoint"]["/chat"] == 1


def test_metrics_increment_error() -> None:
    m = Metrics()
    m.inc_error(503)
    snap = m.snapshot()
    assert snap["total_errors"] == 1
    assert snap["errors_by_type"]["503"] == 1


def test_metrics_multiple_endpoints() -> None:
    m = Metrics()
    m.inc_request("/chat")
    m.inc_request("/chat")
    m.inc_request("/history/abc")
    m.inc_error(404)
    m.inc_error(503)
    snap = m.snapshot()
    assert snap["total_requests"] == 3
    assert snap["total_errors"] == 2
    assert snap["requests_by_endpoint"]["/chat"] == 2
    assert snap["requests_by_endpoint"]["/history/abc"] == 1
    assert snap["errors_by_type"]["404"] == 1
    assert snap["errors_by_type"]["503"] == 1


# -----------------------------------------------------------
# Tests de API: GET /metrics
# -----------------------------------------------------------


def test_metrics_endpoint_returns_struct() -> None:
    client = TestClient(app)
    resp = client.get("/metrics")
    assert resp.status_code == 200
    data = resp.json()
    assert "total_requests" in data
    assert "total_errors" in data
    assert "requests_by_endpoint" in data
    assert "errors_by_type" in data
