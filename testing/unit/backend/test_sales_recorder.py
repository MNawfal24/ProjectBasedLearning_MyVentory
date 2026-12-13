"""Unit Testing: SalesRecorder (total, pajak 11%, efek stok, void) dan pembulatan HALF_UP."""
from __future__ import annotations

from datetime import datetime

import pytest

WHEN = datetime(2025, 9, 30, 13, 45)


def _recorder():
    from app.services.sales_recorder import SalesRecorder
    return SalesRecorder()


@pytest.mark.tc("TC-WEB-SALES-001", status=False)
@pytest.mark.supp("AUTO-UNIT-SALES-001")
def test_totals_and_tax(world):
    """Net = jumlah harga x kuantitas; pajak 11%; total = net + pajak; total_items = jumlah kuantitas."""
    tx = _recorder().record(world.outlet_a, [{"product_id": world.kopi.id, "quantity": 3},
                                              {"product_id": world.teh.id, "quantity": 2}], occurred_at=WHEN)
    assert float(tx.net_sales) == 60000 and float(tx.tax) == 6600 and float(tx.total_amount) == 66600
    assert tx.total_items == 5 and tx.source == "manual"
    assert tx.business_date == WHEN.date() and tx.hour == 13


@pytest.mark.supp("AUTO-UNIT-SALES-002")
@pytest.mark.parametrize("value,expected", [(2.675, 2.68), (0.125, 0.13), (1.005, 1.01), (2.5, 2.5), (0, 0)])
def test_round_is_half_up(value, expected):
    """Pembulatan HALF_UP 2 desimal (bukan pembulatan bankir)."""
    from app.services.sales_recorder import _round
    assert _round(value) == expected


@pytest.mark.supp("AUTO-UNIT-SALES-003")
def test_manual_sale_creates_negative_sale_movements(world):
    """Penjualan manual mengurangi stok lewat pergerakan 'sale' berreferensi receipt:<id>."""
    from app.models import StockMovement
    from app.services.stock_ledger import StockLedger

    ledger = StockLedger()
    ledger.record(world.outlet_a, world.kopi, "in", 20)
    tx = _recorder().record(world.outlet_a, [{"product_id": world.kopi.id, "quantity": 4}], occurred_at=WHEN)
    world.db.session.commit()
    sale = world.db.session.query(StockMovement).filter_by(type="sale").one()
    assert float(sale.quantity) == -4 and sale.reference == f"receipt:{tx.id}"
    assert float(ledger.stock_row(world.outlet_a, world.kopi).quantity) == 16


@pytest.mark.supp("AUTO-UNIT-SALES-004")
def test_imported_sale_does_not_touch_stock(world):
    """Transaksi hasil impor (source != manual) tidak membuat pergerakan stok."""
    from app.models import StockMovement

    _recorder().record(world.outlet_a, [{"product_id": world.kopi.id, "quantity": 4}], occurred_at=WHEN, source="import")
    assert world.db.session.query(StockMovement).count() == 0


@pytest.mark.supp("AUTO-UNIT-SALES-005")
def test_unknown_product_is_rejected_before_persisting(world):
    """Produk tidak ada: mengembalikan 422 dan tidak ada transaksi/pergerakan yang tersimpan."""
    from app.models import StockMovement, Transaction

    result = _recorder().record(world.outlet_a, [{"product_id": 999999, "quantity": 1}], occurred_at=WHEN)
    assert isinstance(result, tuple) and result[1] == 422
    assert world.db.session.query(Transaction).count() == 0 and world.db.session.query(StockMovement).count() == 0


@pytest.mark.supp("AUTO-UNIT-SALES-006")
def test_void_restores_stock_and_deletes_transaction(world):
    """Void: stok kembali, pergerakan void:<id> tercatat, transaksi dihapus."""
    from app.models import StockMovement, Transaction
    from app.services.stock_ledger import StockLedger

    ledger = StockLedger()
    ledger.record(world.outlet_a, world.kopi, "in", 20)
    tx = _recorder().record(world.outlet_a, [{"product_id": world.kopi.id, "quantity": 5}], occurred_at=WHEN)
    tx_id = tx.id
    assert float(ledger.stock_row(world.outlet_a, world.kopi).quantity) == 15
    _recorder().void(tx)
    world.db.session.flush()
    assert float(ledger.stock_row(world.outlet_a, world.kopi).quantity) == 20
    assert world.db.session.query(StockMovement).filter_by(reference=f"void:{tx_id}").count() == 1
    assert world.db.session.get(Transaction, tx_id) is None
