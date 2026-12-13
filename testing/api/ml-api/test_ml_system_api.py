"""API Testing: ML API health, readiness, registry model, dan dokumentasi OpenAPI."""
from __future__ import annotations

import pytest

OPENAPI_PATHS = [
    "/api/v1/health", "/api/v1/ready", "/api/v1/models", "/api/v1/models/{model_id}", "/api/v1/sales-forecast",
    "/api/v1/models/{model_id}/evaluate", "/api/v1/metrics/", "/api/v1/metrics/models",
]


@pytest.mark.tc("TC-API-SYS-001")
def test_health_ok_with_request_id(ml):
    """GET /health: 200, status ok, request_id sama dengan header X-Request-Id, api_version tersedia."""
    response = ml.get("/health")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert body["request_id"] == response.headers["X-Request-Id"]
    assert body["api_version"]


@pytest.mark.tc("TC-API-SYS-002")
def test_ready_reports_ready_models_when_artifacts_exist(ml):
    """Artefak tersedia: /ready 200, sales_forecast ada di ready_models dengan versi dan metrik kualitas."""
    response = ml.get("/ready")
    body = response.json()
    assert response.status_code == (200 if body["ready_models"] else 503)
    assert "sales_forecast" in body["ready_models"], "sales_forecast tidak ready; periksa API/artifacts"
    item = next(m for m in body["models"] if m["model_id"] == "sales_forecast")
    assert item["status"] == "ready" and item["model_version"] and item["quality_metrics"]


@pytest.mark.tc("TC-API-SYS-002")
def test_ready_is_503_without_artifacts(ml_empty):
    """Artefak tidak tersedia (instans terpisah): /ready 503 not_ready, daftar unavailable berisi alasan."""
    response = ml_empty.get("/ready")
    assert response.status_code == 503
    body = response.json()
    assert body["status"] == "not_ready" and body["ready_models"] == []
    assert "sales_forecast" in body["unavailable_models"]
    assert all(m["status"] == "unavailable" and m["reason"] for m in body["models"])
    assert ml_empty.get("/health").status_code == 200, "aplikasi harus tetap hidup walau artefak tidak ada"


@pytest.mark.tc("TC-API-SYS-003")
def test_models_list_contains_sales_forecast(ml):
    """GET /models: total_models, ready_models, dan entri sales_forecast dengan status/versi/metrik kualitas."""
    response = ml.get("/models")
    assert response.status_code == 200
    body = response.json()
    assert body["total_models"] == len(body["models"]) >= 1
    assert body["ready_models"] == len([m for m in body["models"] if m["status"] == "ready"])
    entry = next(m for m in body["models"] if m["model_id"] == "sales_forecast")
    assert {"model_id", "status", "task", "quality", "trained_at"} <= set(entry)
    if entry["status"] == "ready":
        assert entry["quality"], "model ready harus membawa metrik kualitas"
        detail = ml.get("/models/sales_forecast").json()
        assert detail["model_version"] and detail["features"] and detail["algorithm"] and detail["metrics"]


@pytest.mark.tc("TC-API-SYS-004")
def test_unknown_model_returns_structured_404(ml):
    """Model tidak dikenal: 404 unknown_model dengan daftar model yang dikenal."""
    response = ml.get("/models/model-tidak-ada")
    assert response.status_code == 404
    body = response.json()
    assert body["error"]["code"] == "unknown_model"
    assert "sales_forecast" in body["error"]["details"]["known_models"]
    assert body["request_id"] == response.headers["X-Request-Id"]


@pytest.mark.tc("TC-API-SYS-005")
def test_openapi_documents_endpoints(ml_root):
    """/openapi.json dapat diakses dan memuat health, ready, models, sales-forecast, evaluate, dan metrics."""
    response = ml_root.get("/openapi.json")
    assert response.status_code == 200
    paths = response.json()["paths"]
    missing = [p for p in OPENAPI_PATHS if p not in paths]
    assert not missing, f"endpoint tidak terdokumentasi: {missing}"
