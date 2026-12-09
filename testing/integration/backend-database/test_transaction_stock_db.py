"""Integrasi Backend -> Database: transaksi penjualan, efek ke stok, dan rollback."""
from __future__ import annotations

import pytest

pytestmark = pytest.mark.destructive


def _counts(query):
    return (query("SELECT count(*) FROM transactions")[0][0],
            query("SELECT count(*) FROM transaction_items")[0][0],
            query("SELECT count(*) FROM stock_movements")[0][0])


@pytest.mark.tc("TC-WEB-SALES-002")
def test_sale_is_persisted_across_tables_and_reduces_stock(backend, admin_token, outlets, qa_product, sale_payload, query, cleanup):
    """Satu penjualan menulis transaksi, item, dan pergerakan 'sale' yang konsisten dengan saldo."""
    product = qa_product(stock=30)
    response = backend.post("/transactions", token=admin_token, json=sale_payload(product["id"], 4))
    assert response.status_code == 201
    tid = response.json()["data"]["id"]
    cleanup.add("batalkan transaksi", lambda: backend.delete(f"/transactions/{tid}", token=admin_token))
    tx = query("SELECT net_sales, tax, total_amount, total_items, source FROM transactions WHERE id=%s", (tid,))[0]
    assert (float(tx[0]), float(tx[1]), float(tx[2]), tx[3], tx[4]) == (40000.0, 4400.0, 44400.0, 4, "manual")
    items = query("SELECT product_id, quantity, line_revenue FROM transaction_items WHERE transaction_id=%s", (tid,))
    assert [(i[0], i[1], float(i[2])) for i in items] == [(product["id"], 4, 40000.0)]
    moves = query("SELECT type, quantity FROM stock_movements WHERE reference=%s", (f"receipt:{tid}",))
    assert [(m[0], float(m[1])) for m in moves] == [("sale", -4.0)]
    stock = query("SELECT quantity FROM stocks WHERE product_id=%s AND outlet_id=%s", (product["id"], outlets[0]["id"]))[0][0]
    assert float(stock) == 26.0


@pytest.mark.supp("AUTO-INT-DB-004")
def test_failed_sale_rolls_back_everything(backend, admin_token, qa_product, sale_payload, query):
    """Item kedua tidak valid: tidak ada baris baru di transactions, transaction_items, maupun stock_movements."""
    product = qa_product(stock=10)
    payload = sale_payload(product["id"], 2)
    payload["items"].append({"product_id": 99999999, "quantity": 1})
    before = _counts(query)
    assert backend.post("/transactions", token=admin_token, json=payload).status_code == 422
    assert _counts(query) == before


@pytest.mark.supp("AUTO-INT-DB-005")
def test_void_removes_transaction_and_nets_movements_to_zero(backend, admin_token, qa_product, sale_payload, query):
    """Pembatalan: baris transaksi dan item hilang; pergerakan sale + void bernilai total nol."""
    product = qa_product(stock=20)
    tid = backend.post("/transactions", token=admin_token, json=sale_payload(product["id"], 5)).json()["data"]["id"]
    assert backend.delete(f"/transactions/{tid}", token=admin_token).status_code == 200
    assert query("SELECT count(*) FROM transactions WHERE id=%s", (tid,))[0][0] == 0
    assert query("SELECT count(*) FROM transaction_items WHERE transaction_id=%s", (tid,))[0][0] == 0
    net = query("SELECT COALESCE(SUM(quantity),0) FROM stock_movements WHERE reference IN (%s,%s)", (f"receipt:{tid}", f"void:{tid}"))[0][0]
    assert float(net) == 0.0


@pytest.mark.supp("AUTO-INT-DB-006")
def test_credentials_are_stored_hashed(backend, staff, query):
    """users.password berupa hash bcrypt; personal_access_tokens.token berupa SHA-256, bukan token asli."""
    import hashlib

    row = query("SELECT password FROM users WHERE id=%s", (staff["id"],))[0][0]
    assert row.startswith("$2") and staff["password"] not in row
    token = backend.token_for(staff["email"], staff["password"], client="mobile")
    token_id, secret = token.split("|", 1)
    stored = query("SELECT token FROM personal_access_tokens WHERE id=%s", (int(token_id),))[0][0]
    assert stored == hashlib.sha256(secret.encode()).hexdigest() and stored != secret
