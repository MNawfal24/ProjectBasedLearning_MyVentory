"""API Testing: POST /sales-forecast (kontrak, batas horizon, validasi, konsistensi hasil)."""
from __future__ import annotations

import datetime as dt

import pytest

PATH = "/sales-forecast"


@pytest.fixture(autouse=True)
def _ready(ml_ready):
    """Tes prediksi butuh model sales_forecast ready."""


def _post(ml, **payload):
    return ml.post(PATH, json=payload)


@pytest.mark.tc("TC-API-PRED-001")
def test_forecast_for_outlet_has_full_contract(ml):
    """Forecast SHOP001 horizon 7: 200 dengan seluruh field kontrak."""
    response = _post(ml, outlet="SHOP001", horizon_days=7)
    assert response.status_code == 200
    body = response.json()
    for key in ("model_id", "model_version", "task", "outlet", "horizon_days", "history_end", "predictions", "summary", "recent_history"):
        assert key in body, key
    assert body["model_id"] == "sales_forecast" and body["outlet"] == "SHOP001" and body["horizon_days"] == 7
    assert body["request_id"] == response.headers["X-Request-Id"] and body["currency"] == "IDR"


@pytest.mark.tc("TC-API-PRED-002")
def test_forecast_aggregate_equals_sum_of_outlets(ml):
    """outlet=null: 200, outlet null, total prediksi = jumlah prediksi seluruh outlet."""
    aggregate = _post(ml, outlet=None, horizon_days=7)
    assert aggregate.status_code == 200 and aggregate.json()["outlet"] is None
    per_outlet = sum(_post(ml, outlet=o, horizon_days=7).json()["summary"]["total_predicted_net_sales"]
                     for o in ("SHOP001", "SHOP002", "SHOP003"))
    assert aggregate.json()["summary"]["total_predicted_net_sales"] == pytest.approx(per_outlet, rel=1e-6)


@pytest.mark.tc("TC-API-PRED-003")
def test_lower_horizon_boundary_is_one_day(ml):
    """horizon_days=1: 200 dan tepat 1 prediksi."""
    response = _post(ml, outlet="SHOP001", horizon_days=1)
    assert response.status_code == 200 and len(response.json()["predictions"]) == 1


@pytest.mark.tc("TC-API-PRED-004")
def test_upper_horizon_boundary_is_fourteen_days(ml):
    """horizon_days=14: 200 dan tepat 14 prediksi."""
    response = _post(ml, outlet="SHOP001", horizon_days=14)
    assert response.status_code == 200 and len(response.json()["predictions"]) == 14


@pytest.mark.tc("TC-API-PRED-005")
@pytest.mark.parametrize("horizon", [0, 15, 99])
def test_horizon_out_of_range_is_rejected(ml, horizon):
    """Horizon 0/15/99: 422 validation_error tanpa prediksi."""
    response = _post(ml, outlet="SHOP001", horizon_days=horizon)
    assert response.status_code == 422
    body = response.json()
    assert body["error"]["code"] == "validation_error" and body["error"]["details"]["errors"]
    assert "predictions" not in body


@pytest.mark.tc("TC-API-PRED-006")
def test_unknown_outlet_is_rejected(ml):
    """Outlet SHOP999: 422 invalid_input, tidak ada prediksi."""
    response = _post(ml, outlet="SHOP999", horizon_days=2)
    assert response.status_code == 422
    body = response.json()
    assert body["error"]["code"] == "invalid_input" and "predictions" not in body


@pytest.mark.tc("TC-API-PRED-007")
@pytest.mark.parametrize("payload", [
    {"outlet": "SHOP001", "horizon_days": "tujuh"},
    {"outlet": "SHOP001", "horizon_days": 7.5},
    {"outlet": "SHOP001", "horizon_days": 7, "extra_field": 1},
    {},
    {"horizon_days": 7},
], ids=["horizon-teks", "horizon-pecahan", "field-tambahan", "body-kosong", "tanpa-outlet"])
def test_wrong_types_and_extra_fields_are_rejected(ml, payload):
    """Tipe salah, field tambahan, atau body kosong: 422 validation_error."""
    response = ml.post(PATH, json=payload)
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "validation_error"


@pytest.mark.tc("TC-API-PRED-007", status=False)
def test_non_object_json_body_is_rejected(ml):
    """Body JSON bukan objek (array) juga ditolak 422."""
    response = ml.post(PATH, json=[1, 2, 3])
    assert response.status_code == 422


@pytest.mark.tc("TC-API-PRED-008")
def test_forecast_dates_values_and_summary_are_consistent(ml):
    """Tanggal berurutan dari history_end+1, nilai >= 0, ringkasan sesuai deret, 7 hari aktual terakhir."""
    body = _post(ml, outlet="SHOP001", horizon_days=7).json()
    dates = [dt.date.fromisoformat(p["date"]) for p in body["predictions"]]
    assert dates[0] == dt.date.fromisoformat(body["history_end"]) + dt.timedelta(days=1)
    assert all((b - a).days == 1 for a, b in zip(dates, dates[1:]))
    values = [p["predicted_net_sales"] for p in body["predictions"]]
    assert all(v >= 0 for v in values)
    summary = body["summary"]
    assert summary["total_predicted_net_sales"] == pytest.approx(sum(values), rel=1e-6, abs=0.05)
    assert summary["average_daily_net_sales"] == pytest.approx(sum(values) / 7, rel=1e-6, abs=0.05)
    recent = body["recent_history"]
    assert len(recent) == 7 and summary["last_7_days_actual_net_sales"] == pytest.approx(sum(r["net_sales"] for r in recent), rel=1e-6, abs=0.05)
    last_actual = dt.date.fromisoformat(recent[-1]["date"])
    assert last_actual == dt.date.fromisoformat(body["history_end"])


@pytest.mark.supp("AUTO-API-ML-001")
def test_forecast_is_deterministic_and_fast(ml):
    """Permintaan identik menghasilkan deret identik; respons dalam batas wajar (< 3 detik)."""
    payload = {"outlet": "SHOP002", "horizon_days": 5}
    first = ml.post(PATH, json=payload)
    second = ml.post(PATH, json=payload)
    assert [p["predicted_net_sales"] for p in first.json()["predictions"]] == [p["predicted_net_sales"] for p in second.json()["predictions"]]
    assert first.elapsed.total_seconds() < 3 and second.elapsed.total_seconds() < 3


@pytest.mark.supp("AUTO-API-ML-002")
def test_unknown_route_returns_structured_404(ml):
    """Rute tidak ada: 404 terstruktur (error.code http_error)."""
    response = ml.get("/tidak-ada")
    assert response.status_code == 404 and response.json()["error"]["code"] == "http_error"
