"""API Testing: saldo stok, pergerakan stok (ledger), batas minimum, dan status stok."""
from __future__ import annotations

import pytest


def _stock_row(backend, token, outlet_id, product_name):
    rows = backend.get("/stocks", token=token, params={"outlet_id": outlet_id, "search": product_name}).json()["data"]
    assert len(rows) == 1, f"seri stok tidak ditemukan untuk {product_name}"
    return rows[0]


def _move(backend, token, outlet_id, product_id, type_, quantity, **extra):
    return backend.post("/stocks/movements", token=token,
                        json={"outlet_id": outlet_id, "product_id": product_id, "type": type_, "quantity": quantity, **extra})


# ---------------------------------------------------------- TC-WEB-STOCK-*
@pytest.mark.tc("TC-WEB-STOCK-001")
def test_stock_balance_is_bound_to_outlet_and_product(backend, admin_token, outlets):
    """Saldo stok terikat pada outlet-produk: filter outlet tidak tercampur dan sama dengan data produk."""
    assert len(outlets) >= 2, "butuh minimal dua outlet pada data seed"
    per_outlet = {}
    for outlet in outlets[:3]:
        rows = backend.get("/stocks", token=admin_token, params={"outlet_id": outlet["id"], "per_page": 30}).json()["data"]
        assert rows, f"tidak ada stok untuk {outlet['code']}"
        assert {r["outlet_id"] for r in rows} == {outlet["id"]}, "baris stok outlet lain tercampur"
        assert {r["outlet"]["code"] for r in rows} == {outlet["code"]}
        per_outlet[outlet["id"]] = rows
        sample = rows[0]
        product = backend.get(f"/products/{sample['product_id']}", token=admin_token, params={"outlet_id": outlet["id"]}).json()["data"]
        assert product["stock"] == sample["quantity"] and product["min_stock"] == sample["min_quantity"]
    # satu produk yang sama harus punya satu seri stok per outlet, masing-masing terikat pada outletnya
    first_outlet = outlets[0]["id"]
    name = per_outlet[first_outlet][0]["product"]["name"]
    all_rows = backend.get("/stocks", token=admin_token, params={"search": name, "per_page": 100}).json()["data"]
    mine = [r for r in all_rows if r["product"]["name"] == name]
    assert len({r["outlet_id"] for r in mine}) == len(mine), "ada lebih dari satu seri untuk pasangan outlet-produk yang sama"
    for row in mine:
        filtered = backend.get("/stocks", token=admin_token, params={"outlet_id": row["outlet_id"], "search": name}).json()["data"]
        assert row["id"] in [r["id"] for r in filtered] and row["quantity"] == [r for r in filtered if r["id"] == row["id"]][0]["quantity"]


@pytest.mark.tc("TC-WEB-STOCK-002")
@pytest.mark.destructive
def test_stock_in_increases_closing_balance(backend, admin_token, outlets, qa_product):
    """Stok masuk positif: 201, saldo bertambah persis jumlahnya, pergerakan bertanda positif tercatat."""
    product = qa_product(stock=20)
    oid = outlets[0]["id"]
    before = _stock_row(backend, admin_token, oid, product["name"])["quantity"]
    response = _move(backend, admin_token, oid, product["id"], "in", 7, note="uji stok masuk")
    assert response.status_code == 201
    body = response.json()
    assert body["message"] == "Pergerakan stok tercatat."
    assert body["movement"]["type"] == "in" and body["movement"]["quantity"] == 7
    assert body["stock"]["quantity"] == before + 7
    assert _stock_row(backend, admin_token, oid, product["name"])["quantity"] == before + 7
    other = outlets[1]["id"]
    assert backend.get("/stocks", token=admin_token, params={"outlet_id": other, "search": product["name"]}).json()["data"] == [], \
        "stok outlet lain tidak boleh terbentuk"


@pytest.mark.tc("TC-WEB-STOCK-004")
@pytest.mark.destructive
@pytest.mark.parametrize(
    "stock,minimum,expected",
    [(3, 5, "low"), (5, 5, "low"), (6, 5, "safe"), (0, 5, "out")],
    ids=["di-bawah-minimum", "sama-dengan-minimum", "di-atas-minimum", "habis"],
)
def test_low_stock_status_follows_minimum(backend, admin_token, outlets, qa_product, stock, minimum, expected):
    """Status menipis mengikuti saldo <= minimum (saldo 0 = habis, bukan menipis)."""
    product = qa_product(stock=stock, min_stock=minimum)
    oid = outlets[0]["id"]
    row = _stock_row(backend, admin_token, oid, product["name"])
    assert row["quantity"] == stock and row["min_quantity"] == minimum
    low = {r["product_id"] for r in backend.get("/stocks", token=admin_token,
           params={"outlet_id": oid, "status": "low", "search": product["name"]}).json()["data"]}
    out = {r["product_id"] for r in backend.get("/stocks", token=admin_token,
           params={"outlet_id": oid, "status": "out", "search": product["name"]}).json()["data"]}
    assert (product["id"] in low) is (expected == "low")
    assert (product["id"] in out) is (expected == "out")


@pytest.mark.tc("TC-WEB-STOCK-005")
@pytest.mark.destructive
@pytest.mark.parametrize("value", [-1, "abc", "", None, 1000001], ids=["negatif", "teks", "kosong", "null", "terlalu-besar"])
def test_invalid_stock_quantity_is_rejected(backend, admin_token, outlets, qa_product, value):
    """Jumlah tidak valid: 422 dan saldo/ledger tidak berubah."""
    product = qa_product(stock=20)
    oid = outlets[0]["id"]
    before = _stock_row(backend, admin_token, oid, product["name"])["quantity"]
    movements_before = backend.get("/stocks/movements", token=admin_token, params={"outlet_id": oid, "product_id": product["id"]}).json()["meta"]["total"]
    response = _move(backend, admin_token, oid, product["id"], "in", value)
    assert response.status_code == 422
    assert "quantity" in response.json()["errors"]
    assert _stock_row(backend, admin_token, oid, product["name"])["quantity"] == before
    movements_after = backend.get("/stocks/movements", token=admin_token, params={"outlet_id": oid, "product_id": product["id"]}).json()["meta"]["total"]
    assert movements_after == movements_before


# ------------------------------------------------------- tes tambahan (AUTO)
@pytest.mark.supp("AUTO-API-STOCK-001")
@pytest.mark.destructive
def test_stock_out_and_adjustment(backend, admin_token, outlets, qa_product):
    """Keluar mengurangi saldo (tercatat negatif); opname menetapkan saldo target dengan referensi stock-opname."""
    product = qa_product(stock=20)
    oid = outlets[0]["id"]
    out = _move(backend, admin_token, oid, product["id"], "out", 6)
    assert out.status_code == 201 and out.json()["movement"]["quantity"] == -6
    assert out.json()["stock"]["quantity"] == 14
    adjust = _move(backend, admin_token, oid, product["id"], "adjustment", 30)
    body = adjust.json()
    assert adjust.status_code == 201 and body["stock"]["quantity"] == 30
    assert body["movement"]["quantity"] == 16 and body["movement"]["reference"] == "stock-opname"
    same = _move(backend, admin_token, oid, product["id"], "adjustment", 30)
    assert same.status_code == 422 and "Jumlah tersebut sama dengan saldo saat ini." in same.json()["errors"]["quantity"]
    zero = _move(backend, admin_token, oid, product["id"], "in", 0)
    assert zero.status_code == 422 and "Jumlah harus lebih dari nol." in zero.json()["errors"]["quantity"]


@pytest.mark.supp("AUTO-API-STOCK-002")
@pytest.mark.destructive
@pytest.mark.parametrize(
    "overrides,field",
    [({"type": "sale"}, "type"), ({"outlet_id": 99999999}, "outlet_id"), ({"product_id": 99999999}, "product_id"),
     ({"occurred_at": "bukan-tanggal"}, "occurred_at"), ({"note": "n" * 256}, "note")],
)
def test_movement_input_validation(backend, admin_token, outlets, qa_product, overrides, field):
    """Tipe, outlet, produk, tanggal, dan catatan tidak valid ditolak 422."""
    product = qa_product(stock=5)
    payload = {"outlet_id": outlets[0]["id"], "product_id": product["id"], "type": "in", "quantity": 1}
    payload.update(overrides)
    response = backend.post("/stocks/movements", token=admin_token, json=payload)
    assert response.status_code == 422
    assert field in response.json()["errors"]


@pytest.mark.supp("AUTO-API-STOCK-003")
@pytest.mark.destructive
def test_update_minimum_stock(backend, admin_token, outlets, qa_product):
    """Ubah batas minimum: 200 dan tersimpan; nilai tidak valid 422; id tidak ada 404."""
    product = qa_product(stock=10, min_stock=5)
    row = _stock_row(backend, admin_token, outlets[0]["id"], product["name"])
    ok = backend.patch(f"/stocks/{row['id']}", token=admin_token, json={"min_quantity": 8})
    assert ok.status_code == 200 and ok.json()["data"]["min_quantity"] == 8
    for bad in (-1, 1000001, "abc", None):
        response = backend.patch(f"/stocks/{row['id']}", token=admin_token, json={"min_quantity": bad})
        assert response.status_code == 422 and "min_quantity" in response.json()["errors"]
    assert backend.patch("/stocks/99999999", token=admin_token, json={"min_quantity": 1}).status_code == 404


@pytest.mark.supp("AUTO-API-STOCK-004")
@pytest.mark.destructive
def test_rebuild_keeps_balance_equal_to_movements(backend, admin_token, outlets, qa_product):
    """Rebuild: 200 dan saldo seri uji tetap sama dengan jumlah pergerakannya."""
    product = qa_product(stock=15)
    oid = outlets[0]["id"]
    _move(backend, admin_token, oid, product["id"], "out", 4)
    response = backend.post("/stocks/rebuild", token=admin_token)
    assert response.status_code == 200 and response.json()["message"] == "Saldo stok dihitung ulang."
    moves = backend.get("/stocks/movements", token=admin_token,
                        params={"outlet_id": oid, "product_id": product["id"], "per_page": 100}).json()["data"]
    assert _stock_row(backend, admin_token, oid, product["name"])["quantity"] == sum(m["quantity"] for m in moves) == 11


@pytest.mark.supp("AUTO-API-STOCK-005")
def test_stock_listing_filters_and_summary(backend, admin_token, outlets):
    """Ringkasan stok: jumlah seri = safe + low + out; filter status hanya mengembalikan status itu."""
    summary = backend.get("/stocks/summary", token=admin_token, params={"outlet_id": outlets[0]["id"]}).json()["data"]["summary"]
    assert summary["series"] == summary["safe"] + summary["low"] + summary["out"]
    for status in ("low", "out"):
        rows = backend.get("/stocks", token=admin_token, params={"outlet_id": outlets[0]["id"], "status": status, "per_page": 50}).json()["data"]
        for row in rows:
            assert row["quantity"] <= row["min_quantity"] if status == "low" else row["quantity"] <= 0
