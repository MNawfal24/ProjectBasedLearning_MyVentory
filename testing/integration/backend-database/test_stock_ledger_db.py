"""Integrasi Backend -> Database: ledger stok tersimpan konsisten di PostgreSQL."""
from __future__ import annotations

import pytest

pytestmark = pytest.mark.destructive


def _series(query, product_id, outlet_id):
    stock = query("SELECT quantity, min_quantity FROM stocks WHERE product_id=%s AND outlet_id=%s", (product_id, outlet_id))
    moves = query("SELECT type, quantity, reference FROM stock_movements WHERE product_id=%s AND outlet_id=%s ORDER BY id",
                  (product_id, outlet_id))
    return stock, moves


@pytest.mark.tc("TC-WEB-STOCK-002")
def test_stock_in_is_persisted_as_movement_and_balance(backend, admin_token, outlets, qa_product, query):
    """Stok masuk lewat API: database memuat pergerakan 'in' bertanda positif dan saldo = jumlah pergerakan."""
    product = qa_product(stock=10)
    oid = outlets[0]["id"]
    response = backend.post("/stocks/movements", token=admin_token,
                            json={"outlet_id": oid, "product_id": product["id"], "type": "in", "quantity": 6})
    assert response.status_code == 201
    stock, moves = _series(query, product["id"], oid)
    assert float(stock[0][0]) == sum(float(m[1]) for m in moves) == 16.0
    assert (moves[-1][0], float(moves[-1][1])) == ("in", 6.0)
    assert query("SELECT count(*) FROM stocks WHERE product_id=%s AND outlet_id=%s", (product["id"], oid))[0][0] == 1


@pytest.mark.supp("AUTO-INT-DB-001")
def test_adjustment_and_out_keep_ledger_invariant(backend, admin_token, outlets, qa_product, query):
    """Urutan in/out/adjustment: saldo di tabel stocks selalu sama dengan jumlah stock_movements."""
    product = qa_product(stock=10)
    oid = outlets[0]["id"]
    for type_, qty in (("out", 4), ("in", 9), ("adjustment", 3)):
        assert backend.post("/stocks/movements", token=admin_token,
                            json={"outlet_id": oid, "product_id": product["id"], "type": type_, "quantity": qty}).status_code == 201
        stock, moves = _series(query, product["id"], oid)
        assert float(stock[0][0]) == sum(float(m[1]) for m in moves)
    assert float(stock[0][0]) == 3.0


@pytest.mark.supp("AUTO-INT-DB-002")
def test_rebuild_repairs_drifted_balance(backend, admin_token, outlets, qa_product, query):
    """Saldo yang sengaja dirusak langsung di database dipulihkan oleh POST /stocks/rebuild."""
    product = qa_product(stock=12)
    oid = outlets[0]["id"]
    query("UPDATE stocks SET quantity=999 WHERE product_id=%s AND outlet_id=%s", (product["id"], oid))
    assert backend.post("/stocks/rebuild", token=admin_token).status_code == 200
    stock, moves = _series(query, product["id"], oid)
    assert float(stock[0][0]) == sum(float(m[1]) for m in moves) == 12.0


@pytest.mark.supp("AUTO-INT-DB-003")
def test_soft_deleted_product_row_is_kept(backend, admin_token, qa_product, query):
    """Hapus produk = soft delete: baris tetap ada dengan deleted_at terisi dan riwayat stok tidak hilang."""
    product = qa_product(stock=5)
    assert backend.delete(f"/products/{product['id']}", token=admin_token).status_code == 200
    row = query("SELECT deleted_at FROM products WHERE id=%s", (product["id"],))
    assert row and row[0][0] is not None
    assert query("SELECT count(*) FROM stock_movements WHERE product_id=%s", (product["id"],))[0][0] >= 1
