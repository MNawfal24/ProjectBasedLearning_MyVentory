"""Unit Testing: StockLedger (saldo = jumlah pergerakan) dan fungsi murni status stok."""
from __future__ import annotations

import pytest

pytestmark = pytest.mark.supp("AUTO-UNIT-STOCK-000")


def _ledger():
    from app.services.stock_ledger import StockLedger
    return StockLedger()


@pytest.mark.supp("AUTO-UNIT-STOCK-001")
@pytest.mark.parametrize("type_,quantity,expected", [
    ("in", 5, 5), ("in", -5, 5), ("out", 5, -5), ("out", -5, -5), ("sale", 3, -3), ("adjustment", 4, 4), ("adjustment", -4, -4),
])
def test_signed_quantity_by_type(flask_app, type_, quantity, expected):
    """Tanda pergerakan: in positif; out/sale negatif; adjustment mengikuti nilai selisih."""
    assert _ledger()._signed(type_, quantity) == expected


@pytest.mark.supp("AUTO-UNIT-STOCK-002")
def test_balance_equals_sum_of_movements(world):
    """Saldo seri outlet-produk selalu sama dengan jumlah pergerakannya."""
    from app.models import StockMovement

    ledger = _ledger()
    for type_, qty in (("in", 20), ("out", 7), ("sale", 3), ("adjustment", -2)):
        ledger.record(world.outlet_a, world.kopi, type_, qty)
    world.db.session.commit()
    stock = ledger.stock_row(world.outlet_a, world.kopi)
    total = sum(float(m.quantity) for m in world.db.session.query(StockMovement).all())
    assert float(stock.quantity) == total == 8.0


@pytest.mark.supp("AUTO-UNIT-STOCK-003")
def test_stock_row_is_created_once_with_zero_defaults(world):
    """stock_row membuat seri baru (0/0) hanya sekali untuk pasangan outlet-produk."""
    from app.models import Stock

    ledger = _ledger()
    first = ledger.stock_row(world.outlet_a, world.kopi)
    second = ledger.stock_row(world.outlet_a, world.kopi)
    assert first.id == second.id and float(first.quantity) == 0 and float(first.min_quantity) == 0
    assert world.db.session.query(Stock).count() == 1


@pytest.mark.supp("AUTO-UNIT-STOCK-004")
def test_movements_are_isolated_per_outlet(world):
    """Pergerakan di satu outlet tidak mengubah saldo outlet lain."""
    ledger = _ledger()
    ledger.record(world.outlet_a, world.kopi, "in", 10)
    ledger.record(world.outlet_b, world.kopi, "in", 4)
    ledger.record(world.outlet_a, world.kopi, "out", 3)
    assert float(ledger.stock_row(world.outlet_a, world.kopi).quantity) == 7
    assert float(ledger.stock_row(world.outlet_b, world.kopi).quantity) == 4


@pytest.mark.supp("AUTO-UNIT-STOCK-005")
def test_refresh_balance_repairs_drifted_quantity(world):
    """refresh_balance (dasar rebuild) mengembalikan saldo yang menyimpang ke jumlah pergerakan."""
    ledger = _ledger()
    ledger.record(world.outlet_a, world.kopi, "in", 12)
    stock = ledger.stock_row(world.outlet_a, world.kopi)
    stock.quantity = 999
    world.db.session.flush()
    assert float(ledger.refresh_balance(world.outlet_a, world.kopi).quantity) == 12


@pytest.mark.supp("AUTO-UNIT-STOCK-006")
def test_set_minimum_does_not_touch_quantity(world):
    """Mengubah batas minimum tidak mengubah saldo."""
    ledger = _ledger()
    ledger.record(world.outlet_a, world.kopi, "in", 9)
    stock = ledger.set_minimum(world.outlet_a, world.kopi, 4)
    assert float(stock.min_quantity) == 4 and float(stock.quantity) == 9


@pytest.mark.supp("AUTO-UNIT-STOCK-007")
@pytest.mark.parametrize("quantity,minimum,expected", [
    (0, 5, "out"), (-1, 5, "out"), (0, 0, "out"), (1, 5, "low"), (5, 5, "low"), (5.01, 5, "safe"), (1, 0, "safe"),
])
def test_bucket_thresholds(quantity, minimum, expected):
    """Ambang status: <=0 habis; <=minimum menipis; selebihnya aman."""
    from app.services.notifications import _bucket
    assert _bucket(quantity, minimum) == expected


@pytest.mark.supp("AUTO-UNIT-STOCK-008")
@pytest.mark.parametrize("value,expected", [(2.0, "2"), (2.5, "2.5"), (3.14159, "3.14"), (10, "10"), (0, "0")])
def test_quantity_formatting(value, expected):
    """Format angka pada teks notifikasi tanpa nol di belakang."""
    from app.services.notifications import _quantity
    assert _quantity(value) == expected


@pytest.mark.supp("AUTO-UNIT-NOTIF-001")
def test_notification_is_created_only_when_status_worsens(world):
    """Notifikasi hanya untuk perburukan status (aman->menipis->habis); pemulihan dan status sama tidak membuat."""
    from app.models import Notification

    ledger = _ledger()
    ledger.record(world.outlet_a, world.kopi, "in", 10)
    ledger.set_minimum(world.outlet_a, world.kopi, 3)
    world.db.session.flush()
    before = world.db.session.query(Notification).count()
    ledger.record(world.outlet_a, world.kopi, "out", 2)       # 8: masih aman
    assert world.db.session.query(Notification).count() == before
    ledger.record(world.outlet_a, world.kopi, "out", 5)       # 3: menipis
    low = world.db.session.query(Notification).order_by(Notification.id.desc()).first()
    assert low.type == Notification.TYPE_LOW_STOCK and low.title == "Stok menipis: Kopi Uji"
    assert "tersisa 3 pcs (batas minimum 3)." in low.body
    ledger.record(world.outlet_a, world.kopi, "out", 1)       # 2: tetap menipis -> tidak ada baru
    assert world.db.session.query(Notification).count() == before + 1
    ledger.record(world.outlet_a, world.kopi, "out", 2)       # 0: habis
    out = world.db.session.query(Notification).order_by(Notification.id.desc()).first()
    assert out.type == Notification.TYPE_OUT_OF_STOCK and out.title == "Stok habis: Kopi Uji"
    ledger.record(world.outlet_a, world.kopi, "in", 10)       # pulih -> tidak ada notifikasi baru
    assert world.db.session.query(Notification).count() == before + 2
