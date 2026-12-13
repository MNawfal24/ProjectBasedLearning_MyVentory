"""API Testing: otorisasi berdasarkan role (admin vs staf), diuji langsung di server tanpa lewat UI.

Acuan: tabel hak akses pada Docs/README.md dan Test Case TC-WEB-ROLE-003/004, TC-SEC-001.
Expected result TIDAK disesuaikan dengan kode. Kasus yang ditandai CR-01 adalah operasi yang
menurut dokumen hanya untuk admin tetapi di kode tidak memakai admin_required; bila server
menjawab selain 403, tes FAIL dan dilaporkan sebagai calon defect / keputusan pemilik proyek.
"""
from __future__ import annotations

import pytest

from common.data import qa_email, qa_name, random_password

CR01 = pytest.mark.clarification("CR-01")
pytestmark = pytest.mark.destructive


@pytest.fixture()
def ctx(backend, admin_token, qa_product, outlets, sale_payload, cleanup):
    """Produk QA + stok + satu transaksi manual, semuanya dibersihkan otomatis."""
    product = qa_product(stock=20, min_stock=5)
    outlet_id = outlets[0]["id"]
    stock = backend.get("/stocks", token=admin_token, params={"outlet_id": outlet_id, "search": product["name"]}).json()["data"][0]
    sale = backend.post("/transactions", token=admin_token, json=sale_payload(product["id"], 1))
    assert sale.status_code == 201, sale.text[:200]
    tid = sale.json()["data"]["id"]
    cleanup.add("batalkan transaksi uji", lambda: backend.delete(f"/transactions/{tid}", token=admin_token))
    return {"pid": product["id"], "sid": stock["id"], "tid": tid, "oid": outlet_id, "sale_payload": sale_payload}


def _snapshot(backend, token, ctx):
    response = backend.get(f"/products/{ctx['pid']}", token=token, params={"outlet_id": ctx["oid"]})
    if response.status_code != 200:
        return {"deleted": True}
    data = response.json()["data"]
    keys = ("name", "unit", "sell_price", "supplier_name", "supplier_phone", "is_active", "stock", "min_stock")
    total = backend.get("/transactions", token=token, params={"per_page": 1}).json()["meta"]["total"]
    return {**{k: data[k] for k in keys}, "transactions_total": total}


def _write_requests(ctx):
    pid, sid, tid, oid = ctx["pid"], ctx["sid"], ctx["tid"], ctx["oid"]
    return {
        "products.post": ("POST", "/products", {"name": qa_name("tolak"), "unit": "pcs", "sell_price": 1000}),
        "products.patch": ("PATCH", f"/products/{pid}", {"sell_price": 12345}),
        "products.delete": ("DELETE", f"/products/{pid}", None),
        "products.supplier": ("PATCH", f"/products/{pid}/supplier", {"supplier_name": "PT QA", "supplier_phone": "0812345678"}),
        "stocks.movement": ("POST", "/stocks/movements", {"outlet_id": oid, "product_id": pid, "type": "in", "quantity": 1}),
        "stocks.minimum": ("PATCH", f"/stocks/{sid}", {"min_quantity": 9}),
        "stocks.rebuild": ("POST", "/stocks/rebuild", None),
        "transactions.post": ("POST", "/transactions", ctx["sale_payload"](pid, 1, outlet_id=oid)),
        "transactions.delete": ("DELETE", f"/transactions/{tid}", None),
    }


INVENTORY_CASES = [
    "products.post", "products.patch", "products.delete",
    pytest.param("products.supplier", marks=CR01),
    pytest.param("stocks.movement", marks=CR01),
    pytest.param("stocks.minimum", marks=CR01),
    "stocks.rebuild", "transactions.post", "transactions.delete",
]


def _undo_if_allowed(backend, admin_token, response, name, cleanup):
    """Jika server (keliru) mengizinkan, kembalikan perubahan agar data uji tetap bersih."""
    if response.status_code in (200, 201) and name == "transactions.post":
        cleanup.add("batalkan transaksi staf", lambda: backend.delete(f"/transactions/{response.json()['data']['id']}", token=admin_token))
    if response.status_code in (200, 201) and name == "stocks.movement":
        move = response.json()["movement"]
        cleanup.add("netralkan stok", lambda: backend.post(
            "/stocks/movements", token=admin_token,
            json={"outlet_id": move["outlet_id"], "product_id": move["product_id"], "type": "out", "quantity": move["quantity"]}))
    if response.status_code in (200, 201) and name == "products.post":
        created = response.json()["data"]["id"]
        cleanup.add("hapus produk staf", lambda: backend.delete(f"/products/{created}", token=admin_token))


@pytest.mark.tc("TC-WEB-ROLE-003")
@pytest.mark.tc("TC-SEC-001")
@pytest.mark.parametrize("name", INVENTORY_CASES)
def test_staff_token_cannot_write_inventory(backend, admin_token, staff, ctx, cleanup, name):
    """Token staf: operasi tulis inventaris ditolak HTTP 403 dan data tidak berubah."""
    method, path, body = _write_requests(ctx)[name]
    before = _snapshot(backend, admin_token, ctx)
    response = backend.request(method, path, token=staff["token"], json=body)
    _undo_if_allowed(backend, admin_token, response, name, cleanup)
    assert response.status_code == 403, f"{method} {path} oleh staf menjawab HTTP {response.status_code}, seharusnya 403"
    assert _snapshot(backend, admin_token, ctx) == before, "data berubah meski ditolak"


@pytest.mark.tc("TC-WEB-ROLE-004")
@pytest.mark.tc("TC-SEC-001")
@pytest.mark.parametrize("name", ["users.list", "users.create", "users.update", "users.delete", "users.password",
                                  "products.create", "transactions.create", "push-devices.list", "notifications.create"])
def test_staff_cannot_use_admin_functions(backend, admin_token, staff, ctx, temp_staff, cleanup, name):
    """Staf memanggil URL admin secara langsung: ditolak 403; daftar akun tidak berubah."""
    victim = temp_staff()
    users_before = [u["email"] for u in backend.get("/users", token=admin_token).json()["data"]]
    new_user = {"name": qa_name("tolak"), "email": qa_email("tolak"), "password": random_password()}
    table = {
        "users.list": ("GET", "/users", None),
        "users.create": ("POST", "/users", new_user),
        "users.update": ("PATCH", f"/users/{victim['id']}", {"name": "diubah-staf", "email": victim["email"]}),
        "users.delete": ("DELETE", f"/users/{victim['id']}", None),
        "users.password": ("PATCH", f"/users/{victim['id']}/password", {"password": random_password()}),
        "products.create": ("POST", "/products", {"name": qa_name("tolak"), "unit": "pcs", "sell_price": 1000}),
        "transactions.create": ("POST", "/transactions", ctx["sale_payload"](ctx["pid"], 1, outlet_id=ctx["oid"])),
        "push-devices.list": ("GET", "/push-devices", None),
        "notifications.create": ("POST", "/notifications", {"title": "QA", "body": "QA"}),
    }
    method, path, body = table[name]
    response = backend.request(method, path, token=staff["token"], json=body)
    if response.status_code in (200, 201):
        data = (response.json() or {}).get("data") or {}
        if name == "users.create" and data.get("id"):
            cleanup.add("hapus user dari staf", lambda: backend.delete(f"/users/{data['id']}", token=admin_token))
        if name == "transactions.create" and data.get("id"):
            cleanup.add("batalkan transaksi staf", lambda: backend.delete(f"/transactions/{data['id']}", token=admin_token))
        if name == "products.create" and data.get("id"):
            cleanup.add("hapus produk staf", lambda: backend.delete(f"/products/{data['id']}", token=admin_token))
    assert response.status_code == 403, f"{method} {path} oleh staf menjawab HTTP {response.status_code}, seharusnya 403"
    users_after = [u["email"] for u in backend.get("/users", token=admin_token).json()["data"]]
    assert sorted(users_after) == sorted(users_before), "daftar akun berubah meski ditolak"


@pytest.mark.tc("TC-SEC-001", status=False)
@pytest.mark.parametrize("name", INVENTORY_CASES)
def test_anonymous_cannot_write_inventory(backend, ctx, name):
    """Tanpa autentikasi: semua operasi tulis ditolak 401 (penolakan autentikasi sesuai kontrak)."""
    method, path, body = _write_requests(ctx)[name]
    response = backend.request(method, path, json=body)
    assert response.status_code == 401


@pytest.mark.supp("AUTO-API-ACL-001")
@pytest.mark.parametrize("path", ["/outlets", "/products", "/stocks", "/stocks/summary", "/stocks/movements",
                                  "/transactions", "/transactions/meta", "/dashboard/summary", "/notifications"])
def test_staff_can_read_inventory_data(backend, staff, path):
    """Staf (token mobile) dapat membaca seluruh data inventaris: 200."""
    assert backend.get(path, token=staff["token"]).status_code == 200
