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
def mobile_default_outlet(outlets):
    """Outlet default Mobile: InventoryStore mengurutkan outlet berdasarkan code."""
    if not outlets:
        pytest.fail("Backend tidak mengembalikan outlet untuk pengujian Mobile.")
    return sorted(outlets, key=lambda outlet: str(outlet["code"]))[0]


@pytest.fixture(scope="module")
def first_outlet_products(backend, staff, mobile_default_outlet):
    """Produk outlet default yang benar-benar dipilih ProductsPage (code terkecil)."""
    rows, page = [], 1
    while True:
        body = backend.get("/products", token=staff["token"], params={"outlet_id": mobile_default_outlet["id"], "per_page": 100, "page": page}).json()
        rows += body["data"]
        if page >= body["meta"]["last_page"]:
            return {r["name"]: r for r in rows}
        page += 1


@pytest.mark.tc("TC-MOB-DATA-001")
def test_dashboard_numbers_match_backend_summary(driver, backend, staff, app):
    """Penjualan (item/pendapatan), jumlah produk, dan stok menipis di Dashboard sama dengan /dashboard/summary."""
    dashboard = DashboardScreen(driver)
    dashboard.wait_loaded()
    # Mobile mengirim outlet_id=all untuk cakupan default Semua Outlet. Ambil
    # respons pembanding dengan scope yang sama dan tunggu request UI selesai.
    api = backend.get("/dashboard/summary", token=staff["token"],
                      params={"outlet_id": "all"}).json()["stats"]
    expected = {
        "items_sold": round(api["kpis"]["items_sold"]["value"]),
        "revenue": round(api["kpis"]["revenue"]["value"]),
        "products": int(api["inventory"]["products"]),
        "low_stock": int(api["inventory"]["low_stock_count"]),
    }
    ui = dashboard.wait_for_kpis(expected, timeout=90)
    assert ui["items_sold"] == expected["items_sold"], ui
    assert abs(ui["revenue"] - expected["revenue"]) <= 1, ui
    assert ui["products"] == expected["products"], ui
    assert ui["low_stock"] == expected["low_stock"], ui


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
def test_product_list_matches_backend_for_selected_outlet(driver, outlets, mobile_default_outlet, first_outlet_products, app):
    """Halaman Products: nama, saldo stok, dan satuan setiap kartu sesuai backend untuk outlet pertama."""
    app.open_tab("Products")
    products = ProductsScreen(driver)
    products.wait_loaded()
    products.select_outlet(mobile_default_outlet["code"])
    def visible_cards_match_api():
        current = products.cards(set(first_outlet_products))
        if len(current) < 3:
            return False
        for card in current:
            api = first_outlet_products[card["name"]]
            if card["stock"] != round(api["stock"]) or card["unit"] != api["unit"]:
                return False
        return current

    # Header outlet berubah lebih dulu daripada request load(page)+loadAllProducts
    # selesai. Tunggu isi kartu ikut berubah; jangan membaca frame data lama.
    shown = products.wait_until(
        visible_cards_match_api,
        timeout=45,
        message=(
            "Kartu Products belum sinkron dengan API untuk outlet "
            f"{mobile_default_outlet['code']}. UI={products.cards(set(first_outlet_products))!r}; "
            f"API sample={list(first_outlet_products.items())[:3]!r}"
        ),
    )
    for card in shown:
        api = first_outlet_products[card["name"]]
        assert card["stock"] == round(api["stock"]), f"{card['name']}: UI {card['stock']} != API {api['stock']}"
        assert card["unit"] == api["unit"], card["name"]


@pytest.mark.tc("TC-MOB-DATA-004")
def test_search_filters_results_and_shows_empty_state(driver, mobile_default_outlet, first_outlet_products, app):
    """Pencarian: hasil sesuai kata kunci; kata kunci tanpa hasil menampilkan 'No matching products'."""
    app.open_tab("Products")
    products = ProductsScreen(driver)
    products.wait_loaded()
    products.select_outlet(mobile_default_outlet["code"])
    products.wait_cards_match_api(first_outlet_products, timeout=45, minimum_cards=3)
    target = next(iter(first_outlet_products.values()))
    keyword = target["name"][:5]
    products.search(keyword)
    products.wait_until(
        lambda: any(c["name"] == target["name"] for c in products.cards(set(first_outlet_products))),
        timeout=30,
        message=(
            f"produk target {target['name']!r} tidak muncul setelah pencarian "
            f"{keyword!r}; teks={products.lines()!r}"
        ),
    )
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
def test_status_filter_only_shows_matching_products(driver, mobile_default_outlet, first_outlet_products, app, label, rule):
    """Filter status: setiap kartu yang tampil memenuhi aturan filter; 'All' mengembalikan daftar."""
    app.open_tab("Products")
    products = ProductsScreen(driver)
    products.wait_loaded()
    products.select_outlet(mobile_default_outlet["code"])
    products.wait_cards_match_api(first_outlet_products, timeout=45, minimum_cards=3)
    products.tap_filter(label)
    expected = {name for name, p in first_outlet_products.items() if rule(p)}

    def filter_result_is_current():
        current = products.cards(set(first_outlet_products))
        if not expected:
            return products.has("No matching products")
        if not current:
            return False
        # Menunggu hasil filter yang benar, bukan sekadar kartu lama sebelum
        # listener Provider selesai membangun ulang daftar. Assertion bisnis
        # tetap sama: semua produk harus termasuk expected dan berstatus label.
        return all(card["name"] in expected and card["status"] == label for card in current)

    products.wait_until(
        filter_result_is_current, timeout=35,
        message=(f"hasil filter {label} belum sesuai API. Expected sample="
                 f"{sorted(expected)[:8]!r}; UI={products.cards(set(first_outlet_products))!r}; "
                 f"teks={products.lines()!r}"),
    )
    if expected:
        for card in products.cards(set(first_outlet_products)):
            assert card["name"] in expected, f"{card['name']} tidak memenuhi filter {label}"
            assert card["status"] == label, f"{card['name']} berlabel {card['status']}"

    products.tap_filter("All")
    products.wait_cards_match_api(first_outlet_products, timeout=35, minimum_cards=1)


@pytest.mark.tc("TC-MOB-DATA-006")
def test_product_detail_matches_api(driver, backend, staff, mobile_default_outlet, first_outlet_products, app):
    """Detail produk: saldo, minimum, harga, dan supplier sama dengan GET /products/{id} untuk outlet terpilih."""
    app.open_tab("Products")
    products = ProductsScreen(driver)
    products.wait_loaded()
    products.select_outlet(mobile_default_outlet["code"])
    visible = products.wait_cards_match_api(first_outlet_products, timeout=45, minimum_cards=1)
    assert visible, "tidak ada kartu produk yang dapat dibuka"
    name = visible[0]["name"]
    products.open_product(name)
    detail = ProductDetailScreen(driver)
    detail.wait_loaded()
    api = backend.get(f"/products/{first_outlet_products[name]['id']}", token=staff["token"], params={"outlet_id": mobile_default_outlet["id"]}).json()["data"]
    ui = detail.read(mobile_default_outlet["code"])
    assert ui["stock"] is not None and ui["min_stock"] is not None, (
        f"Accessibility detail tidak mengekspos kedua nilai kuantitas. UI={ui!r}"
    )
    assert ui["stock"] == round(api["stock"]) and ui["min_stock"] == round(api["min_stock"]), (
        f"Stok detail Mobile tidak sama dengan API untuk produk {name!r}, "
        f"id={first_outlet_products[name]['id']}, outlet={mobile_default_outlet['code']} "
        f"(id={mobile_default_outlet['id']}). "
        f"UI stock/min={ui['stock']}/{ui['min_stock']}; "
        f"API stock/min={round(api['stock'])}/{round(api['min_stock'])}; "
        f"teks detail={ui['raw_lines']!r}. "
        "Periksa ProductDetailPage.currentProduct dan InventoryStore.getProductById "
        "karena detail bisa memakai objek cache dari outlet/scope berbeda."
    )
    assert ui["sell_price"] == round(api["sell_price"]) and ui["buy_price"] == round(api["buy_price"] or 0), ui
    assert ui["has_supplier_card"]
    assert ui["supplier"] in ((api.get("supplier_name") or "-"), (api.get("supplier_name") or "")), ui
