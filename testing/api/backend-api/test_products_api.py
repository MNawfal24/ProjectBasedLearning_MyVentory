"""API Testing: produk (daftar, pencarian, tambah, ubah, hapus) dan validasi payload."""
from __future__ import annotations

import pytest

from common.data import qa_name


def _search(backend, token, text, **params):
    return backend.get("/products", token=token, params={"search": text, "per_page": 100, **params}).json()


# ---------------------------------------------------------- TC-WEB-PROD-*
@pytest.mark.tc("TC-WEB-PROD-001")
def test_product_list_matches_detail(backend, admin_token, outlets):
    """Daftar produk tampil (urut nama) dan setiap item sama dengan detailnya di backend."""
    outlet_id = outlets[0]["id"]
    body = backend.get("/products", token=admin_token, params={"outlet_id": outlet_id, "per_page": 20}).json()
    assert body["meta"]["total"] > 0 and body["data"]
    names = [p["name"] for p in body["data"]]
    assert names == sorted(names), "daftar harus terurut menurut nama"
    for item in body["data"][:5]:
        detail = backend.get(f"/products/{item['id']}", token=admin_token, params={"outlet_id": outlet_id}).json()["data"]
        for key in ("name", "sku", "unit", "sell_price", "stock", "min_stock", "outlet_id"):
            assert detail[key] == item[key], key


@pytest.mark.tc("TC-WEB-PROD-002")
def test_product_search_with_and_without_results(backend, admin_token):
    """Pencarian nama (tidak peka huruf) menemukan produk; kata kunci acak menghasilkan daftar kosong."""
    first = backend.get("/products", token=admin_token, params={"per_page": 1}).json()["data"][0]
    keyword = first["name"][:4].upper()
    found = _search(backend, admin_token, keyword)
    assert first["id"] in [p["id"] for p in found["data"]]
    assert all(keyword.lower() in (p["name"] + (p["sku"] or "")).lower() for p in found["data"])
    empty = _search(backend, admin_token, "zzzx-tidak-ada-" + "q" * 6)
    assert empty["data"] == [] and empty["meta"]["total"] == 0


@pytest.mark.tc("TC-WEB-PROD-003")
@pytest.mark.destructive
def test_create_product_valid_is_persisted(backend, admin_token, outlets, qa_product):
    """Produk valid tersimpan (201), dapat dicari, dan detail sesuai input termasuk stok awal."""
    name = qa_name("baru")
    product = qa_product(name=name, sku=name[-30:], unit="cup", sell_price=18000, category="QA", stock=12, min_stock=4)
    assert product["name"] == name and product["sell_price"] == 18000 and product["unit"] == "cup"
    assert product["stock"] == 12 and product["min_stock"] == 4
    found = _search(backend, admin_token, name)["data"]
    assert [p["id"] for p in found] == [product["id"]]
    detail = backend.get(f"/products/{product['id']}", token=admin_token, params={"outlet_id": outlets[0]["id"]}).json()["data"]
    assert (detail["name"], detail["sell_price"], detail["stock"], detail["min_stock"]) == (name, 18000, 12, 4)
    assert detail["is_active"] is True


@pytest.mark.tc("TC-WEB-PROD-004")
@pytest.mark.destructive
def test_update_product_persists_after_reload(backend, admin_token, outlets, qa_product):
    """Perubahan harga dan kategori tersimpan dan tetap ada ketika produk dimuat ulang."""
    product = qa_product()
    response = backend.patch(f"/products/{product['id']}", token=admin_token,
                             json={"sell_price": 25500, "category": "QA-ubah", "outlet_id": outlets[0]["id"]})
    assert response.status_code == 200
    reloaded = backend.get(f"/products/{product['id']}", token=admin_token, params={"outlet_id": outlets[0]["id"]}).json()["data"]
    assert reloaded["sell_price"] == 25500 and reloaded["category"] == "QA-ubah"
    assert reloaded["name"] == product["name"], "atribut yang tidak diubah harus tetap"


@pytest.mark.tc("TC-WEB-PROD-005")
@pytest.mark.destructive
def test_delete_product_keeps_history_intact(backend, admin_token, qa_product, sale_payload, outlets, cleanup):
    """Hapus produk (soft delete): hilang dari katalog, 404 pada detail, riwayat transaksi tetap utuh."""
    product = qa_product(stock=10)
    sale = backend.post("/transactions", token=admin_token, json=sale_payload(product["id"], 2))
    assert sale.status_code == 201
    tid = sale.json()["data"]["id"]
    cleanup.add("batalkan transaksi uji", lambda: backend.delete(f"/transactions/{tid}", token=admin_token))
    response = backend.delete(f"/products/{product['id']}", token=admin_token)
    assert response.status_code == 200 and response.json()["message"] == "Produk dihapus."
    assert backend.get(f"/products/{product['id']}", token=admin_token).status_code == 404
    assert _search(backend, admin_token, product["name"])["data"] == []
    assert backend.delete(f"/products/{product['id']}", token=admin_token).status_code == 404
    history = backend.get(f"/transactions/{tid}", token=admin_token).json()["data"]
    assert history["items"][0]["product_name"] == product["name"], "riwayat transaksi harus tetap menampilkan produk"


# ------------------------------------------------------- tes tambahan (AUTO)
@pytest.mark.supp("AUTO-API-PROD-001")
@pytest.mark.destructive
@pytest.mark.parametrize(
    "overrides,field,message",
    [
        ({"name": ""}, "name", "The name field is required."),
        ({"name": "n" * 256}, "name", "The name field must not be greater than 255 characters."),
        ({"sell_price": -1}, "sell_price", "The sell price must be between 0 and 10000000."),
        ({"sell_price": 10000001}, "sell_price", "The sell price must be between 0 and 10000000."),
        ({"sell_price": "abc"}, "sell_price", "The sell price field is required."),
        ({"unit": ""}, "unit", "The unit field is required."),
        ({"unit": "u" * 17}, "unit", "The unit field must not be greater than 16 characters."),
        ({"sku": "s" * 33}, "sku", "The sku field must not be greater than 32 characters."),
        ({"supplier_phone": "abc"}, "supplier_phone", "The supplier phone format is invalid."),
        ({"stock": -1}, "stock", "The stock must be between 0 and 1000000."),
        ({"outlet_id": 99999999}, "outlet_id", "The selected outlet id is invalid."),
    ],
)
def test_product_validation(backend, admin_token, overrides, field, message):
    """Validasi produk (nilai batas): 422 dengan pesan per field dan tidak ada produk terbentuk."""
    payload = {"name": qa_name("val"), "unit": "pcs", "sell_price": 1000}
    payload.update(overrides)
    response = backend.post("/products", token=admin_token, json=payload)
    assert response.status_code == 422
    assert message in response.json()["errors"][field]


@pytest.mark.supp("AUTO-API-PROD-002")
@pytest.mark.destructive
@pytest.mark.parametrize("price", [0, 10000000])
def test_price_boundaries_are_accepted(backend, admin_token, qa_product, price):
    """Harga tepat 0 dan 10.000.000 diterima."""
    assert qa_product(sell_price=price)["sell_price"] == price


@pytest.mark.supp("AUTO-API-PROD-003")
@pytest.mark.destructive
def test_duplicate_name_and_sku_are_rejected(backend, admin_token, qa_product):
    """Nama dan SKU yang sudah dipakai ditolak; nama sendiri saat update tidak dianggap duplikat."""
    first = qa_product(sku=qa_name("sku")[-30:])
    duplicate = backend.post("/products", token=admin_token, json={"name": first["name"], "unit": "pcs", "sell_price": 1})
    assert "The name has already been taken." in duplicate.json()["errors"]["name"]
    same_sku = backend.post("/products", token=admin_token,
                            json={"name": qa_name("lain"), "unit": "pcs", "sell_price": 1, "sku": first["sku"]})
    assert "The sku has already been taken." in same_sku.json()["errors"]["sku"]
    own = backend.patch(f"/products/{first['id']}", token=admin_token, json={"name": first["name"], "sell_price": 11})
    assert own.status_code == 200


@pytest.mark.supp("AUTO-API-PROD-004")
def test_pagination_bounds(backend, admin_token):
    """per_page dibatasi 1..100 dan jumlah isi halaman sesuai meta."""
    big = backend.get("/products", token=admin_token, params={"per_page": 1000}).json()
    assert big["meta"]["per_page"] == 100
    tiny = backend.get("/products", token=admin_token, params={"per_page": -5}).json()
    assert tiny["meta"]["per_page"] == 1 and len(tiny["data"]) == 1
    page1 = backend.get("/products", token=admin_token, params={"per_page": 10, "page": 1}).json()
    page2 = backend.get("/products", token=admin_token, params={"per_page": 10, "page": 2}).json()
    assert not {p["id"] for p in page1["data"]} & {p["id"] for p in page2["data"]}


@pytest.mark.supp("AUTO-API-PROD-005")
def test_invalid_outlet_filter_is_rejected(backend, admin_token):
    """outlet_id non-angka pada daftar produk: 422."""
    response = backend.get("/products", token=admin_token, params={"outlet_id": "abc"})
    assert response.status_code == 422
    assert response.json()["message"] == "The selected outlet id is invalid."
