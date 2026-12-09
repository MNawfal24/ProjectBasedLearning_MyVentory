"""API Testing: transaksi penjualan (pencatatan, total/pajak, efek ke stok, validasi, pembatalan)."""
from __future__ import annotations

import pytest

from common.settings import settings
from conftest_helpers import money, stock_of

pytestmark = pytest.mark.destructive


def _create(backend, token, payload, cleanup=None):
    response = backend.post("/transactions", token=token, json=payload)
    if cleanup is not None and response.status_code == 201:
        tid = response.json()["data"]["id"]
        cleanup.add(f"batalkan transaksi {tid}", lambda: backend.delete(f"/transactions/{tid}", token=token))
    return response


def _total(backend, token):
    return backend.get("/transactions", token=token, params={"per_page": 1}).json()["meta"]["total"]


# --------------------------------------------------------- TC-WEB-SALES-*
@pytest.mark.tc("TC-WEB-SALES-001")
def test_valid_sale_is_recorded_with_correct_totals(backend, admin_token, qa_product, sale_payload, cleanup, last_data_date):
    """Penjualan valid: 201, total/pajak (11%) benar, source manual, muncul di daftar transaksi."""
    a = qa_product(sell_price=10000, stock=50)
    b = qa_product(sell_price=15000, stock=50)
    payload = sale_payload(a["id"], 3)
    payload["items"].append({"product_id": b["id"], "quantity": 2})
    response = _create(backend, admin_token, payload, cleanup)
    assert response.status_code == 201
    tx = response.json()["data"]
    assert tx["net_sales"] == 60000 and tx["tax"] == money(60000 * 0.11) == 6600
    assert tx["total_amount"] == 66600 and tx["total_items"] == 5 and tx["source"] == "manual"
    assert tx["business_date"] == last_data_date and tx["hour"] == 12
    assert {i["product_id"]: i["quantity"] for i in tx["items"]} == {a["id"]: 3, b["id"]: 2}
    listing = backend.get("/transactions", token=admin_token,
                          params={"from": last_data_date, "to": last_data_date, "outlet_id": payload["outlet_id"], "per_page": 100}).json()["data"]
    assert tx["id"] in [t["id"] for t in listing]


@pytest.mark.tc("TC-WEB-SALES-002")
def test_sale_reduces_stock_only_at_the_sold_outlet(backend, admin_token, outlets, qa_product, sale_payload, cleanup):
    """Penjualan mengurangi saldo sebesar kuantitas pada outlet terkait; outlet lain tidak berubah."""
    product = qa_product(stock=30)
    oid, other = outlets[0]["id"], outlets[1]["id"]
    backend.post("/stocks/movements", token=admin_token, json={"outlet_id": other, "product_id": product["id"], "type": "adjustment", "quantity": 9})
    before, _ = stock_of(backend, admin_token, product["id"], oid)
    other_before, _ = stock_of(backend, admin_token, product["id"], other)
    response = _create(backend, admin_token, sale_payload(product["id"], 4), cleanup)
    assert response.status_code == 201
    tx_id = response.json()["data"]["id"]
    assert stock_of(backend, admin_token, product["id"], oid)[0] == before - 4
    assert stock_of(backend, admin_token, product["id"], other)[0] == other_before
    moves = backend.get("/stocks/movements", token=admin_token,
                        params={"outlet_id": oid, "product_id": product["id"], "per_page": 100}).json()["data"]
    sale_moves = [m for m in moves if m["reference"] == f"receipt:{tx_id}"]
    assert len(sale_moves) == 1 and sale_moves[0]["type"] == "sale" and sale_moves[0]["quantity"] == -4


@pytest.mark.tc("TC-WEB-SALES-003")
@pytest.mark.parametrize(
    "mutate,field",
    [
        (lambda p: p.pop("outlet_id"), "outlet_id"),
        (lambda p: p.update(outlet_id=99999999), "outlet_id"),
        (lambda p: p.update(payment_method=""), "payment_method"),
        (lambda p: p.pop("items"), "items"),
        (lambda p: p.update(items=[]), "items"),
        (lambda p: p["items"][0].update(quantity=0), "items.0.quantity"),
        (lambda p: p["items"][0].update(quantity=-1), "items.0.quantity"),
        (lambda p: p["items"][0].update(quantity="abc"), "items.0.quantity"),
        (lambda p: p["items"][0].update(quantity=1000), "items.0.quantity"),
        (lambda p: p["items"][0].update(product_id=99999999), "items.0.product_id"),
    ],
    ids=["tanpa-outlet", "outlet-salah", "tanpa-pembayaran", "tanpa-item", "item-kosong", "qty-0", "qty-negatif", "qty-teks", "qty-1000", "produk-salah"],
)
def test_invalid_sale_is_rejected_without_partial_transaction(backend, admin_token, qa_product, sale_payload, outlets, mutate, field):
    """Form tidak valid: 422 per field; tidak ada transaksi parsial dan stok tidak berubah."""
    product = qa_product(stock=10)
    payload = sale_payload(product["id"], 1)
    mutate(payload)
    total_before = _total(backend, admin_token)
    stock_before = stock_of(backend, admin_token, product["id"], outlets[0]["id"])[0]
    response = _create(backend, admin_token, payload)
    assert response.status_code == 422
    assert field in response.json()["errors"], response.json()["errors"]
    assert _total(backend, admin_token) == total_before
    assert stock_of(backend, admin_token, product["id"], outlets[0]["id"])[0] == stock_before


@pytest.mark.tc("TC-WEB-SALES-004")
def test_sale_persists_after_reload_without_duplicates(backend, admin_token, qa_product, sale_payload, cleanup, last_data_date):
    """Setelah 'reload' (klien baru, login ulang) transaksi tetap sama dan hanya satu."""
    from common.client import Api

    product = qa_product(stock=10)
    created = _create(backend, admin_token, sale_payload(product["id"], 1), cleanup).json()["data"]
    fresh = Api(settings.backend_url)
    token = fresh.token_for(settings.admin_email, settings.admin_password)
    reloaded = fresh.get(f"/transactions/{created['id']}", token=token).json()["data"]
    for key in ("receipt_number", "net_sales", "tax", "total_amount", "total_items", "payment_method", "business_date", "outlet_id"):
        assert reloaded[key] == created[key], key
    listing = fresh.get("/transactions", token=token, params={"from": last_data_date, "to": last_data_date, "per_page": 100}).json()["data"]
    assert [t["id"] for t in listing].count(created["id"]) == 1
    if created["receipt_number"]:  # transaksi manual belum tentu punya nomor struk
        by_receipt = fresh.get("/transactions", token=token, params={"search": created["receipt_number"]}).json()["data"]
        assert [t["id"] for t in by_receipt].count(created["id"]) == 1


# ------------------------------------------------------- tes tambahan (AUTO)
@pytest.mark.supp("AUTO-API-TRX-001")
def test_void_restores_stock_and_removes_transaction(backend, admin_token, outlets, qa_product, sale_payload):
    """Pembatalan transaksi manual: stok kembali, transaksi hilang, referensi void tercatat."""
    product = qa_product(stock=20)
    oid = outlets[0]["id"]
    tx = _create(backend, admin_token, sale_payload(product["id"], 5)).json()["data"]
    assert stock_of(backend, admin_token, product["id"], oid)[0] == 15
    response = backend.delete(f"/transactions/{tx['id']}", token=admin_token)
    assert response.status_code == 200 and response.json()["message"] == "Transaksi dibatalkan dan stok dikembalikan."
    assert stock_of(backend, admin_token, product["id"], oid)[0] == 20
    assert backend.get(f"/transactions/{tx['id']}", token=admin_token).status_code == 404
    refs = [m["reference"] for m in backend.get("/stocks/movements", token=admin_token,
            params={"outlet_id": oid, "product_id": product["id"], "per_page": 100}).json()["data"]]
    assert f"void:{tx['id']}" in refs


@pytest.mark.supp("AUTO-API-TRX-002")
def test_imported_transaction_cannot_be_deleted(backend, admin_token):
    """Transaksi hasil impor (source != manual) tidak dapat dibatalkan: 422 dan data tetap ada."""
    imported = next((t for t in backend.get("/transactions", token=admin_token, params={"per_page": 25}).json()["data"]
                     if t["source"] != "manual"), None)
    if imported is None:
        pytest.skip("BLOCKED: tidak ada transaksi hasil impor (seed belum berjalan).")
    response = backend.delete(f"/transactions/{imported['id']}", token=admin_token)
    assert response.status_code == 422
    assert "Transaksi hasil impor tidak dapat dihapus." in response.json()["errors"]["transaction"]
    assert backend.get(f"/transactions/{imported['id']}", token=admin_token).status_code == 200


@pytest.mark.supp("AUTO-API-TRX-003")
def test_item_limits_and_duplicates(backend, admin_token, qa_product, sale_payload, cleanup):
    """Batas item: 1..20 baris; produk ganda ditolak; kuantitas 1 dan 999 diterima."""
    products = [qa_product(stock=1000) for _ in range(21)]
    payload = sale_payload(products[0]["id"], 999)
    payload["items"] = [{"product_id": p["id"], "quantity": 1} for p in products]
    too_many = _create(backend, admin_token, payload)
    assert too_many.status_code == 422 and "items" in too_many.json()["errors"]
    payload["items"] = [{"product_id": p["id"], "quantity": 1} for p in products[:20]]
    assert _create(backend, admin_token, payload, cleanup).status_code == 201
    dup = sale_payload(products[0]["id"], 1)
    dup["items"].append({"product_id": products[0]["id"], "quantity": 1})
    duplicate = _create(backend, admin_token, dup)
    assert duplicate.status_code == 422 and "items.1.product_id" in duplicate.json()["errors"]
    assert _create(backend, admin_token, sale_payload(products[1]["id"], 999), cleanup).status_code == 201


@pytest.mark.supp("AUTO-API-TRX-004")
def test_listing_filters_and_date_format(backend, admin_token, outlets):
    """Filter outlet/pembayaran/tanggal bekerja; format tanggal salah ditolak 422."""
    meta = backend.get("/transactions/meta", token=admin_token).json()["data"]
    assert meta["payments"] and meta["outlets"] and meta["products"]
    payment = meta["payments"][0]
    rows = backend.get("/transactions", token=admin_token, params={"payment": payment, "outlet_id": outlets[0]["id"], "per_page": 25}).json()["data"]
    assert rows and all(r["payment_method"] == payment and r["outlet_id"] == outlets[0]["id"] for r in rows)
    bad = backend.get("/transactions", token=admin_token, params={"from": "2025/01/01"})
    assert bad.status_code == 422 and "The from does not match the format Y-m-d." in bad.json()["errors"]["from"]
    assert backend.get("/transactions/99999999", token=admin_token).status_code == 404
