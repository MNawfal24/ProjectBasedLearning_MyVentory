"""Integrasi Web -> Backend -> Database -> Mobile: perubahan dari Web (admin) terlihat konsisten oleh Mobile (staf).

Sisi UI Mobile diuji oleh Appium (appium/tests/test_mobile_integration.py); berkas ini menguji kontrak data
yang dibaca aplikasi Mobile (token staf) terhadap data yang ditulis admin.
"""
from __future__ import annotations

import pytest

pytestmark = [pytest.mark.destructive]


def _summary(backend, token, outlet_id):
    return backend.get("/dashboard/summary", token=token, params={"outlet_id": outlet_id}).json()["stats"]["kpis"]


@pytest.mark.tc("TC-INT-DATA-001")
def test_web_sale_is_reflected_in_mobile_summary(backend, admin_token, staff, outlets, qa_product, sale_payload, cleanup):
    """Transaksi admin: ringkasan staf berubah persis sebesar transaksi dan sama dengan ringkasan admin."""
    product = qa_product(sell_price=10000, stock=50)
    oid = outlets[0]["id"]
    before = _summary(backend, staff["token"], oid)
    response = backend.post("/transactions", token=admin_token, json=sale_payload(product["id"], 3))
    assert response.status_code == 201
    tid = response.json()["data"]["id"]
    cleanup.add("batalkan transaksi", lambda: backend.delete(f"/transactions/{tid}", token=admin_token))
    after = _summary(backend, staff["token"], oid)
    assert after["items_sold"]["value"] == before["items_sold"]["value"] + 3
    assert after["transactions"]["value"] == before["transactions"]["value"] + 1
    assert after["revenue"]["value"] == pytest.approx(before["revenue"]["value"] + 30000, abs=0.01)
    assert after == _summary(backend, admin_token, oid), "angka Mobile (staf) berbeda dari Web (admin)"


@pytest.mark.tc("TC-INT-DATA-002")
def test_web_stock_change_is_visible_in_mobile_product_detail(backend, admin_token, staff, outlets, qa_product):
    """Perubahan stok oleh admin: detail produk (staf) menampilkan saldo yang sama dengan admin dan daftar stok."""
    product = qa_product(stock=10)
    oid = outlets[0]["id"]
    assert backend.post("/stocks/movements", token=admin_token,
                        json={"outlet_id": oid, "product_id": product["id"], "type": "in", "quantity": 5}).status_code == 201
    mobile = backend.get(f"/products/{product['id']}", token=staff["token"], params={"outlet_id": oid}).json()["data"]
    web = backend.get(f"/products/{product['id']}", token=admin_token, params={"outlet_id": oid}).json()["data"]
    listing = backend.get("/stocks", token=staff["token"], params={"outlet_id": oid, "search": product["name"]}).json()["data"][0]
    assert mobile["stock"] == web["stock"] == listing["quantity"] == 15


@pytest.mark.tc("TC-INT-DATA-003")
def test_outlet_filter_does_not_leak_between_outlets(backend, admin_token, staff, outlets):
    """Data per outlet identik antara Web dan Mobile dan tidak bercampur dengan outlet lain."""
    assert len(outlets) >= 2
    seen_ids = {}
    for outlet in outlets[:2]:
        for token_name, token in (("admin", admin_token), ("staf", staff["token"])):
            rows = backend.get("/stocks", token=token, params={"outlet_id": outlet["id"], "per_page": 50}).json()["data"]
            assert {r["outlet_id"] for r in rows} == {outlet["id"]}, f"{token_name}: data outlet lain bocor ke {outlet['code']}"
            seen_ids.setdefault(outlet["id"], {})[token_name] = {(r["id"], r["quantity"]) for r in rows}
        assert seen_ids[outlet["id"]]["admin"] == seen_ids[outlet["id"]]["staf"], "Web dan Mobile menampilkan data berbeda"
        summary = backend.get("/dashboard/summary", token=staff["token"], params={"outlet_id": outlet["id"]}).json()
        assert all(r["outlet"] == outlet["code"] for r in summary["recent"])
