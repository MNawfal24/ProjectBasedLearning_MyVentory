"""API Testing: proxy forecast backend (/predictions/sales-forecast) yang meneruskan ke ML API."""
from __future__ import annotations

import pytest


def _forecast(backend, token, **params):
    return backend.get("/predictions/sales-forecast", token=token, params=params)


@pytest.fixture()
def ml_available(backend, admin_token):
    response = _forecast(backend, admin_token, horizon_days=1)
    if response.status_code == 503:
        pytest.skip("BLOCKED: ML API tidak tersedia dari sisi backend (HTTP 503).")


@pytest.mark.supp("AUTO-API-PRED-001")
def test_proxy_returns_forecast_for_selected_outlet(backend, admin_token, outlets, ml_available):
    """Proxy: 200 berisi 'data' dengan outlet sesuai pilihan dan horizon default 7."""
    outlet = outlets[0]
    response = _forecast(backend, admin_token, outlet_id=outlet["id"])
    assert response.status_code == 200
    data = response.json()["data"]
    assert data["outlet"] == outlet["code"] and data["horizon_days"] == 7 and len(data["predictions"]) == 7


@pytest.mark.supp("AUTO-API-PRED-002")
def test_proxy_without_outlet_is_aggregate(backend, admin_token, ml_available):
    """Tanpa outlet_id (atau 'all'): forecast agregat, outlet bernilai null."""
    for params in ({}, {"outlet_id": "all"}):
        data = _forecast(backend, admin_token, **params).json()["data"]
        assert data["outlet"] is None


@pytest.mark.supp("AUTO-API-PRED-003")
@pytest.mark.parametrize("params,message", [
    ({"outlet_id": "abc"}, "The selected outlet id is invalid."),
    ({"outlet_id": 99999999}, "The selected outlet id is invalid."),
    ({"horizon_days": 0}, "The horizon days must be between 1 and 14."),
    ({"horizon_days": 15}, "The horizon days must be between 1 and 14."),
])
def test_proxy_validation(backend, admin_token, params, message):
    """Parameter tidak valid ditolak 422 oleh backend sebelum menghubungi ML API."""
    response = _forecast(backend, admin_token, **params)
    assert response.status_code == 422
    assert response.json()["message"] == message


@pytest.mark.supp("AUTO-API-PRED-004")
@pytest.mark.clarification("FND-01")
def test_non_numeric_horizon_is_a_validation_error(backend, admin_token):
    """horizon_days non-angka seharusnya 422 (bukan 500). Kode memakai int() tanpa penanganan."""
    response = _forecast(backend, admin_token, horizon_days="abc")
    assert response.status_code == 422, f"HTTP {response.status_code}"


@pytest.mark.supp("AUTO-API-PRED-005")
def test_proxy_requires_authentication(backend):
    """Tanpa token: 401."""
    assert _forecast(backend, None, horizon_days=1).status_code == 401
