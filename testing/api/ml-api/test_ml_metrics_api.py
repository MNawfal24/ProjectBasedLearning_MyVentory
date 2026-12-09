"""API Testing: metrik teknis ML API dan request tracing.

Metrik disimpan in-memory pada instans ML. Tes ini mereset penghitung, jadi hanya aman
dijalankan pada stack QA dan secara berurutan (tanpa trafik lain ke ML API saat berjalan).
"""
from __future__ import annotations

import pytest

pytestmark = pytest.mark.destructive


@pytest.fixture(autouse=True)
def _ready(ml_ready):
    """Butuh model sales_forecast ready."""


@pytest.mark.tc("TC-API-MET-001")
def test_metrics_count_requests_and_separate_inference_from_failure(ml):
    """Setelah reset: health, forecast sukses, forecast outlet salah. Kegagalan tidak dihitung sebagai inference sukses."""
    assert ml.post("/metrics/reset").status_code == 200
    assert ml.get("/health").status_code == 200
    assert ml.post("/sales-forecast", json={"outlet": "SHOP001", "horizon_days": 2}).status_code == 200
    assert ml.post("/sales-forecast", json={"outlet": "SHOP999", "horizon_days": 2}).status_code == 422
    overview = ml.get("/metrics/").json()
    summary = overview["summary"]
    assert summary["requests"] >= 4 and summary["failure"] >= 1 and summary["inferences"] == 1
    assert summary["latency_ms"]["avg"] > 0 and summary["latency_ms"]["p50"] <= summary["latency_ms"]["p95"]
    models = {row["model_id"]: row for row in ml.get("/metrics/models").json()["by_model"]}
    technical = models["sales_forecast"]["technical"]
    assert technical["inferences"] == 1 and technical["failure"] == 1 and technical["status_codes"]["422"] == 1
    assert "latency_ms" not in models["sales_forecast"]["quality"], "metrik kualitas harus terpisah dari teknis"
    endpoints = {row["endpoint"] for row in overview["by_endpoint"]}
    assert "/api/v1/health" in endpoints and "/api/v1/sales-forecast" in endpoints


@pytest.mark.tc("TC-API-MET-002")
def test_request_id_is_propagated_and_reset_clears_counters(ml):
    """X-Request-Id khusus muncul sama di header dan body; reset membersihkan penghitung."""
    response = ml.get("/health", headers={"X-Request-Id": "trace-123"})
    assert response.headers["X-Request-Id"] == "trace-123" and response.json()["request_id"] == "trace-123"
    ml.post("/sales-forecast", json={"outlet": "SHOP001", "horizon_days": 1})
    assert ml.get("/metrics/").json()["summary"]["inferences"] >= 1
    assert ml.post("/metrics/reset").status_code == 200
    after = ml.get("/metrics/").json()["summary"]
    assert after["inferences"] == 0 and after["requests"] == 1, "hanya request ringkasan itu sendiri yang tersisa"
