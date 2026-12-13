"""Integrasi Backend -> ML API -> Model, termasuk perilaku saat ML tidak tersedia."""
from __future__ import annotations

import pytest

from common.safety import blocked


@pytest.fixture(autouse=True)
def _need_services(backend_up):
    """Butuh backend aktif."""


@pytest.mark.tc("TC-INT-ML-001")
@pytest.mark.destructive
def test_backend_forwards_forecast_to_internal_ml_api(backend, admin_token, ml, ml_ready, outlets):
    """Backend memanggil ML API internal: telemetri ML mencatat 1 inference dan hasilnya sama dengan panggilan langsung ke ML."""
    outlet = outlets[0]
    assert ml.post("/metrics/reset").status_code == 200
    response = backend.get("/predictions/sales-forecast", token=admin_token, params={"outlet_id": outlet["id"], "horizon_days": 7})
    assert response.status_code == 200
    forwarded = response.json()["data"]
    metrics = ml.get("/metrics/models").json()["by_model"]
    technical = next(m for m in metrics if m["model_id"] == "sales_forecast")["technical"]
    assert technical["inferences"] == 1, "ML API tidak mencatat panggilan dari backend"
    direct = ml.post("/sales-forecast", json={"outlet": outlet["code"], "horizon_days": 7}).json()
    assert [p["predicted_net_sales"] for p in forwarded["predictions"]] == [p["predicted_net_sales"] for p in direct["predictions"]]
    assert forwarded["outlet"] == outlet["code"] and forwarded["history_end"] == direct["history_end"]


@pytest.mark.tc("TC-INT-ML-002")
@pytest.mark.destructive
@pytest.mark.needs_docker
def test_forecast_fails_in_a_controlled_way_when_ml_is_down(backend, admin_token, staff, outlets, compose, wait_for):
    """ML dimatikan: endpoint forecast 503 terkontrol; produk, stok, dan dashboard tetap berfungsi; pulih setelah ML hidup."""
    compose("stop", "api")
    try:
        response = backend.get("/predictions/sales-forecast", token=staff["token"], params={"outlet_id": outlets[0]["id"]})
        assert response.status_code == 503, f"HTTP {response.status_code}"
        assert "Layanan prediksi" in response.json()["message"]
        for path in ("/products", "/stocks", "/transactions", "/dashboard/summary"):
            assert backend.get(path, token=staff["token"]).status_code == 200, f"{path} ikut gagal saat ML mati"
    finally:
        compose("start", "api")
        recovered = wait_for(lambda: backend.get("/predictions/sales-forecast", token=admin_token, params={"horizon_days": 1}).status_code == 200, 120)
        if not recovered:
            blocked("ML API belum pulih setelah dinyalakan kembali; periksa 'docker compose logs api'.")


@pytest.mark.supp("AUTO-INT-ML-001")
def test_dashboard_embeds_forecast_or_controlled_error(backend, admin_token):
    """Dashboard selalu 200 dan memuat 'sales_forecast' berupa hasil prediksi atau pesan error terkontrol."""
    body = backend.get("/dashboard/summary", token=admin_token).json()
    forecast = body.get("sales_forecast")
    assert forecast is not None
    assert "predictions" in forecast or "error" in forecast
