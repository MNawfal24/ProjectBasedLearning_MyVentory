"""Mobile UI Testing (Appium): data dashboard, outlet, produk (TC-MOB-DATA-001..006).

Setiap tampilan dibandingkan dengan respons backend yang sama (token staf). Locator = teks yang ada di kode Flutter.
"""
from __future__ import annotations

import pytest

from pages.screens import DashboardScreen, ProductDetailScreen, ProductsScreen, ShellScreen

pytestmark = pytest.mark.needs_device


@pytest.fixture()
def app(driver, staff, login_as):
    shell = login_as(staff["email"], staff["password"])
    return shell


@pytest.fixture(scope="module")
def first_outlet_products(backend, staff, outlets):
    """Produk outlet pertama (outlet yang otomatis dipilih halaman Products) dari backend."""
    rows, page = [], 1
    while True:
        body = backend.get("/products", token=staff["token"], params={"outlet_id": outlets[0]["id"], "per_page": 100, "page": page}).json()
        rows += body["data"]
        if page >= body["meta"]["last_page"]:
            return {r["name"]: r for r in rows}
        page += 1


@pytest.mark.tc("TC-MOB-DATA-001")
def test_dashboard_numbers_match_backend_summary(driver, backend, staff, app):
    """Penjualan (item/pendapatan), jumlah produk, dan stok menipis di Dashboard sama dengan /dashboard/summary."""
    dashboard = DashboardScreen(driver)
    dashboard.wait_loaded()
    api = backend.get("/dashboard/summary", token=staff["token"]).json()["stats"]
    ui = dashboard.kpis()
    assert ui["items_sold"] == round(api["kpis"]["items_sold"]["value"]), ui
    assert abs(ui["revenue"] - round(api["kpis"]["revenue"]["value"])) <= 1, ui
    assert ui["products"] == api["inventory"]["products"], ui
    assert ui["low_stock"] == api["inventory"]["low_stock_count"], ui


@pytest.mark.tc("TC-MOB-DATA-002")
def test_outlet_list_comes_from_backend_without_duplicates(driver, outlets, app):
    """Chip outlet: 'All Outlets' + seluruh outlet backend, tanpa outlet fiktif atau duplikat."""
    dashboard = DashboardScreen(driver)
    dashboard.wait_loaded()
    labels = dashboard.chip_labels()
    expected = [o["code"] for o in outlets]
    assert "All Outlets" in labels, labels
    codes = [label for label in labels if label != "All Outlets"]
    assert sorted(codes) == sorted(expected), f"UI={codes} backend={expected}"
    assert len(codes) == len(set(codes)), "ada outlet duplikat"


@pytest.mark.tc("TC-MOB-DATA-003")
def test_product_list_matches_backend_for_selected_outlet(driver, outlets, first_outlet_products, app):
    """Halaman Products: nama, saldo stok, dan satuan setiap kartu sesuai backend untuk outlet pertama."""
    app.open_tab("Products")
    products = ProductsScreen(driver)
    products.wait_loaded()
    shown = products.cards(set(first_outlet_products))
    assert len(shown) >= 3, f"hanya {len(shown)} kartu produk dikenali; periksa label kartu pada accessibility tree"
    for card in shown:
        api = first_outlet_products[card["name"]]
        assert card["stock"] == round(api["stock"]), f"{card['name']}: UI {card['stock']} != API {api['stock']}"
        assert card["unit"] == api["unit"], card["name"]


@pytest.mark.tc("TC-MOB-DATA-004")
def test_search_filters_results_and_shows_empty_state(driver, first_outlet_products, app):
    """Pencarian: hasil sesuai kata kunci; kata kunci tanpa hasil menampilkan 'No matching products'."""
    app.open_tab("Products")
    products = ProductsScreen(driver)
    products.wait_loaded()
    target = next(iter(first_outlet_products.values()))
    keyword = target["name"][:5]
    products.search(keyword)
    products.wait_until(lambda: any(c["name"] == target["name"] for c in products.cards(set(first_outlet_products))), message="produk target tidak muncul")
    for card in products.cards(set(first_outlet_products)):
        api = first_outlet_products[card["name"]]
        assert keyword.lower() in card["name"].lower() or keyword.lower() in (api.get("sku") or "").lower(), card["name"]
    products.clear_search()
    products.search("zzzx-tidak-ada-qqqqqq")
    products.wait_for("No matching products")
    products.clear_search()
    products.wait_until(lambda: len(products.cards(set(first_outlet_products))) >= 1, message="daftar tidak kembali setelah pencarian dihapus")


@pytest.mark.tc("TC-MOB-DATA-005")
@pytest.mark.parametrize("label,rule", [
    ("In Stock", lambda p: p["stock"] > p["min_stock"]),
    ("Low Stock", lambda p: 0 < p["stock"] <= p["min_stock"]),
    ("Out of Stock", lambda p: p["stock"] <= 0),
])
def test_status_filter_only_shows_matching_products(driver, first_outlet_products, app, label, rule):
    """Filter status: setiap kartu yang tampil memenuhi aturan filter; 'All' mengembalikan daftar."""
    app.open_tab("Products")
    products = ProductsScreen(driver)
    products.wait_loaded()
    products.tap_filter(label)
    expected = {name for name, p in first_outlet_products.items() if rule(p)}
    if not expected:
        products.wait_for("No matching products")
    else:
        products.wait_until(lambda: products.cards(set(first_outlet_products)), message=f"tidak ada kartu untuk filter {label}")
        for card in products.cards(set(first_outlet_products)):
            assert card["name"] in expected, f"{card['name']} tidak memenuhi filter {label}"
            assert card["status"] == label, f"{card['name']} berlabel {card['status']}"
    products.tap_filter("All")
    products.wait_until(lambda: len(products.cards(set(first_outlet_products))) >= 1, message="reset filter tidak mengembalikan daftar")


@pytest.mark.tc("TC-MOB-DATA-006")
def test_product_detail_matches_api(driver, backend, staff, outlets, first_outlet_products, app):
    """Detail produk: saldo, minimum, harga, dan supplier sama dengan GET /products/{id} untuk outlet terpilih."""
    app.open_tab("Products")
    products = ProductsScreen(driver)
    products.wait_loaded()
    visible = products.cards(set(first_outlet_products))
    assert visible, "tidak ada kartu produk yang dapat dibuka"
    name = visible[0]["name"]
    products.open_product(name)
    detail = ProductDetailScreen(driver)
    detail.wait_loaded()
    api = backend.get(f"/products/{first_outlet_products[name]['id']}", token=staff["token"], params={"outlet_id": outlets[0]["id"]}).json()["data"]
    ui = detail.read(outlets[0]["code"])
    assert ui["stock"] == round(api["stock"]) and ui["min_stock"] == round(api["min_stock"]), ui
    assert ui["sell_price"] == round(api["sell_price"]) and ui["buy_price"] == round(api["buy_price"] or 0), ui
    assert ui["has_supplier_card"]
    assert ui["supplier"] in ((api.get("supplier_name") or "-"), (api.get("supplier_name") or "")), ui
