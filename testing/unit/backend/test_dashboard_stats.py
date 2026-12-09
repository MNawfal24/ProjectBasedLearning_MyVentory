"""Unit Testing: DashboardStats (periode, KPI, perubahan %, deret harian) pada data terkendali."""
from __future__ import annotations

from datetime import datetime, timedelta

import pytest

pytestmark = pytest.mark.supp("AUTO-UNIT-DASH-000")
LAST = datetime(2025, 9, 30, 10, 0)


def _sale(world, outlet, when, kopi=0, teh=0):
    from app.services.sales_recorder import SalesRecorder

    lines = [{"product_id": p.id, "quantity": q} for p, q in ((world.kopi, kopi), (world.teh, teh)) if q]
    return SalesRecorder().record(outlet, lines, occurred_at=when, source="import")


def _stats(days=7, outlet_id=None):
    from app.services.dashboard_stats import DashboardStats
    return DashboardStats().build(days=days, outlet_id=outlet_id)


@pytest.mark.supp("AUTO-UNIT-DASH-001")
def test_period_ends_on_last_sale_not_today(world):
    """Periode berakhir pada transaksi terakhir dan memuat tepat 'days' hari."""
    _sale(world, world.outlet_a, LAST, kopi=1)
    stats = _stats(days=7)
    assert stats["period"]["to"] == "2025-09-30" and stats["period"]["from"] == "2025-09-24"
    assert stats["period"]["previous_to"] == "2025-09-23" and stats["period"]["previous_from"] == "2025-09-17"
    assert stats["data_range"] == {"from": "2025-09-30", "to": "2025-09-30"}


@pytest.mark.supp("AUTO-UNIT-DASH-002")
def test_kpi_formulas_and_change_percentage(world):
    """KPI: pendapatan, transaksi, item, rata-rata keranjang; perubahan % terhadap periode sebelumnya."""
    _sale(world, world.outlet_a, LAST, kopi=2)                                   # 20.000
    _sale(world, world.outlet_a, LAST - timedelta(days=1), teh=2)                # 30.000
    _sale(world, world.outlet_a, LAST - timedelta(days=8), kopi=2, teh=1)        # periode sebelumnya: 35.000
    kpis = _stats(days=7)["kpis"]
    assert kpis["revenue"] == {"value": 50000.0, "previous": 35000.0, "change_pct": 42.9}
    assert kpis["transactions"]["value"] == 2 and kpis["transactions"]["previous"] == 1
    assert kpis["items_sold"]["value"] == 4 and kpis["average_basket"]["value"] == 25000.0


@pytest.mark.supp("AUTO-UNIT-DASH-003")
def test_change_percentage_is_none_without_previous_data(world):
    """Tanpa data periode sebelumnya, change_pct bernilai None (bukan pembagian dengan nol)."""
    _sale(world, world.outlet_a, LAST, kopi=1)
    assert _stats(days=7)["kpis"]["revenue"]["change_pct"] is None


@pytest.mark.supp("AUTO-UNIT-DASH-004")
def test_daily_series_has_no_gaps_and_moving_average(world):
    """Deret harian kontinu (hari kosong = 0) dan rata-rata bergerak 7 hari."""
    _sale(world, world.outlet_a, LAST - timedelta(days=2), kopi=1)   # 10.000
    _sale(world, world.outlet_a, LAST, kopi=3)                       # 30.000
    daily = _stats(days=7)["daily"]
    assert [d["date"] for d in daily] == ["2025-09-28", "2025-09-29", "2025-09-30"]
    assert [d["revenue"] for d in daily] == [10000.0, 0.0, 30000.0]
    assert [d["moving_average"] for d in daily] == [10000.0, 5000.0, 13333.33]


@pytest.mark.supp("AUTO-UNIT-DASH-005")
def test_outlet_filter_scopes_numbers(world):
    """Filter outlet hanya menghitung transaksi outlet itu dan memakai tanggal terakhir outlet tersebut."""
    _sale(world, world.outlet_a, LAST, kopi=1)
    _sale(world, world.outlet_b, LAST - timedelta(days=3), kopi=5)
    assert _stats(days=7, outlet_id=world.outlet_a.id)["kpis"]["revenue"]["value"] == 10000.0
    scoped_b = _stats(days=7, outlet_id=world.outlet_b.id)
    assert scoped_b["kpis"]["revenue"]["value"] == 50000.0 and scoped_b["period"]["to"] == "2025-09-27"


@pytest.mark.supp("AUTO-UNIT-DASH-006")
def test_invalid_period_falls_back_and_empty_database_is_safe(world):
    """days di luar pilihan menjadi 30; database kosong tidak error dan semua nol."""
    stats = _stats(days=15)
    assert stats["period"]["days"] == 30 and stats["daily"] == []
    assert stats["kpis"]["revenue"]["value"] == 0.0 and stats["last_sale"]["date"] is None
