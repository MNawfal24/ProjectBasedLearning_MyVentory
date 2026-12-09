"""API Testing: ringkasan dashboard (/dashboard/summary) untuk web dan mobile."""
from __future__ import annotations

import datetime as dt

import pytest


def _summary(backend, token, **params):
    response = backend.get("/dashboard/summary", token=token, params=params)
    assert response.status_code == 200, response.text[:200]
    return response.json()


def _d(value: str) -> dt.date:
    return dt.date.fromisoformat(value)


@pytest.mark.tc("TC-WEB-DASH-001")
def test_dashboard_summary_loads_and_is_internally_consistent(backend, admin_token):
    """Ringkasan awal: seluruh komponen ada dan angka KPI sama dengan jumlah data harian dari database."""
    body = _summary(backend, admin_token)
    stats = body["stats"]
    assert body["filters"]["days"] == 30 and body["filters"]["outlet_id"] is None
    assert {o["code"] for o in body["outlets"]} >= {"SHOP001", "SHOP002", "SHOP003"}
    for key in ("period", "data_range", "kpis", "daily", "hours", "payments", "top_products", "low_stock", "inventory", "last_sale"):
        assert key in stats, key
    assert set(stats["kpis"]) == {"revenue", "transactions", "average_basket", "items_sold"}
    daily = stats["daily"]
    assert daily, "tidak ada data harian pada periode default"
    assert sum(d["transactions"] for d in daily) == stats["kpis"]["transactions"]["value"]
    assert abs(sum(d["revenue"] for d in daily) - stats["kpis"]["revenue"]["value"]) < 1.0
    kp = stats["kpis"]
    assert kp["average_basket"]["value"] == pytest.approx(kp["revenue"]["value"] / kp["transactions"]["value"], abs=0.01)
    assert len(stats["hours"]) == 24 and len(stats["top_products"]) <= 8 and len(stats["low_stock"]) <= 8
    assert len(body["recent"]) <= 6


@pytest.mark.tc("TC-WEB-DASH-002")
def test_outlet_filter_scopes_every_section(backend, admin_token, outlets):
    """Filter outlet: ringkasan berbeda per outlet dan transaksi terbaru hanya dari outlet itu."""
    results = {}
    for outlet in outlets[:3]:
        body = _summary(backend, admin_token, outlet_id=outlet["id"])
        assert body["filters"]["outlet_id"] == outlet["id"]
        assert all(r["outlet"] == outlet["code"] for r in body["recent"]), "transaksi outlet lain tercampur"
        results[outlet["code"]] = body["stats"]["kpis"]["revenue"]["value"]
    assert len(set(results.values())) > 1, "pendapatan identik di semua outlet, filter tampak tidak bekerja"


@pytest.mark.tc("TC-WEB-DASH-003")
@pytest.mark.parametrize("days", [7, 30, 90, 365])
def test_period_filter_respects_range(backend, admin_token, days):
    """Periode: rentang tepat 'days' hari berakhir pada transaksi terakhir; data harian tidak keluar rentang."""
    stats = _summary(backend, admin_token, days=days)["stats"]
    start, end = _d(stats["period"]["from"]), _d(stats["period"]["to"])
    assert stats["period"]["days"] == days and (end - start).days == days - 1
    assert end == _d(stats["data_range"]["to"])
    assert all(start <= _d(d["date"]) <= end for d in stats["daily"])
    previous_end = _d(stats["period"]["previous_to"])
    assert previous_end == start - dt.timedelta(days=1)


@pytest.mark.tc("TC-WEB-DASH-003", status=False)
def test_longer_period_never_has_less_revenue(backend, admin_token):
    """Periode 90 hari memuat pendapatan >= periode 7 hari pada data yang sama."""
    short = _summary(backend, admin_token, days=7)["stats"]["kpis"]["revenue"]["value"]
    long_ = _summary(backend, admin_token, days=90)["stats"]["kpis"]["revenue"]["value"]
    assert long_ >= short


@pytest.mark.supp("AUTO-API-DASH-001")
def test_invalid_days_falls_back_to_default(backend, admin_token):
    """days di luar pilihan (15, 'abc') kembali ke 30."""
    assert _summary(backend, admin_token, days=15)["filters"]["days"] == 30
    assert _summary(backend, admin_token, days="abc")["filters"]["days"] == 30


@pytest.mark.supp("AUTO-API-DASH-002")
def test_invalid_outlet_is_rejected(backend, admin_token):
    """outlet_id non-angka: 422 dengan pesan baku."""
    response = backend.get("/dashboard/summary", token=admin_token, params={"outlet_id": "abc"})
    assert response.status_code == 422
    assert response.json()["message"] == "The selected outlet id is invalid."


@pytest.mark.supp("AUTO-API-DASH-003")
def test_staff_gets_same_numbers_as_admin(backend, admin_token, staff, outlets):
    """Web (admin) dan mobile (staf) membaca angka yang sama untuk outlet yang sama."""
    oid = outlets[0]["id"]
    admin_stats = _summary(backend, admin_token, outlet_id=oid)["stats"]
    staff_stats = _summary(backend, staff["token"], outlet_id=oid)["stats"]
    assert admin_stats["kpis"] == staff_stats["kpis"]
    assert admin_stats["inventory"] == staff_stats["inventory"]
