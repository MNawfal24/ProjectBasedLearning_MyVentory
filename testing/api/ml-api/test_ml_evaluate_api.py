"""API Testing: POST /models/{id}/evaluate."""
from __future__ import annotations

import pytest


@pytest.mark.tc("TC-API-EVAL-001")
def test_evaluation_with_valid_actuals(ml, ml_ready, daily_actuals):
    """Data aktual valid: 200, rows_evaluated sesuai, MAE/RMSE/WAPE dan baseline tersedia, tidak ada yang dilewati."""
    response = ml.post("/models/sales_forecast/evaluate", json={"actuals": daily_actuals})
    assert response.status_code == 200, response.text[:300]
    body = response.json()
    assert body["model_id"] == "sales_forecast"
    assert body["rows_evaluated"] == len(daily_actuals) and body["rows_skipped"] == 0
    for key in ("mae", "rmse", "wape"):
        assert body["metrics"][key] >= 0 and body["baseline_metrics"][key] >= 0
    assert len(body["sample"]) == min(10, len(daily_actuals)) and body["note"]


@pytest.mark.tc("TC-API-EVAL-002")
def test_evaluation_unknown_model(ml):
    """Model tidak dikenal: 404 unknown_model."""
    response = ml.post("/models/unknown/evaluate", json={"actuals": [{"date": "2025-09-01", "outlet": "SHOP001", "net_sales": 1}]})
    assert response.status_code == 404
    assert response.json()["error"]["code"] == "unknown_model"


@pytest.mark.tc("TC-API-EVAL-003")
@pytest.mark.parametrize("actuals", [
    [{"date": "2020-01-01", "outlet": "SHOP001", "net_sales": 1000}],
    [{"date": "2025-09-01", "outlet": "SHOP999", "net_sales": 1000}],
], ids=["tanggal-sebelum-rentang-fitur", "outlet-tidak-dikenal"])
def test_evaluation_without_usable_rows_returns_no_fake_metrics(ml, ml_ready, actuals):
    """Tidak ada baris layak: 422 invalid_input dan tidak ada objek metrics."""
    response = ml.post("/models/sales_forecast/evaluate", json={"actuals": actuals})
    assert response.status_code == 422
    body = response.json()
    assert body["error"]["code"] == "invalid_input" and "metrics" not in body


@pytest.mark.supp("AUTO-API-ML-003")
@pytest.mark.parametrize("payload", [
    {"actuals": []},
    {"actuals": [{"date": "2025-09-01", "outlet": "SHOP001", "net_sales": -1}]},
    {"actuals": [{"date": "2025-09-01", "outlet": "SHOP001", "qty": 3}]},
    {"actuals": [{"date": "2025-09-01", "outlet": "SHOP001", "net_sales": 1}], "extra": 1},
], ids=["kosong", "net-sales-negatif", "kontrak-salah", "field-tambahan"])
def test_evaluation_input_contract(ml, ml_ready, payload):
    """Kontrak input evaluasi: kosong, negatif, field salah, dan field tambahan ditolak 422."""
    response = ml.post("/models/sales_forecast/evaluate", json=payload)
    assert response.status_code == 422
    assert response.json()["error"]["code"] in ("validation_error", "invalid_input")


@pytest.mark.supp("AUTO-API-ML-004")
def test_evaluation_limit_5000_rows(ml, ml_ready):
    """Lebih dari 5000 baris actuals ditolak 422."""
    rows = [{"date": "2025-09-01", "outlet": "SHOP001", "net_sales": 1}] * 5001
    assert ml.post("/models/sales_forecast/evaluate", json={"actuals": rows}).status_code == 422
