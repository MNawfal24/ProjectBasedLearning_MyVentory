"""Mobile UI Testing (Appium) untuk integrasi Web -> Backend -> Database -> Mobile (TC-INT-DATA-001..003).

Sisi kontrak data diuji di integration/mobile-backend. Berkas ini memeriksa apa yang benar-benar tampil di aplikasi.
"""
from __future__ import annotations

import pytest

from pages.app import relaunch
from pages.screens import DashboardScreen, ProductsScreen, ShellScreen

pytestmark = [pytest.mark.needs_device, pytest.mark.destructive]


@pytest.mark.tc("TC-INT-DATA-001")
def test_sale_made_by_admin_appears_in_mobile_dashboard(driver, backend, admin_token, staff, outlets, qa_product, sale_payload, cleanup, login_as):
    """Penjualan dari admin (Web/API): setelah refresh, KPI Mobile naik sebesar penjualan dan sama dengan API."""
    product = qa_product(sell_price=10000, stock=50)
    login_as(staff["email"], staff["password"])
    dashboard = DashboardScreen(driver)
    dashboard.wait_loaded()
    before_stats = backend.get("/dashboard/summary", token=staff["token"],
                               params={"outlet_id": "all"}).json()["stats"]
    before_expected = {
        "items_sold": round(before_stats["kpis"]["items_sold"]["value"]),
        "revenue": round(before_stats["kpis"]["revenue"]["value"]),
        "products": int(before_stats["inventory"]["products"]),
        "low_stock": int(before_stats["inventory"]["low_stock_count"]),
    }
    before = dashboard.wait_for_kpis(before_expected, timeout=90)
    response = backend.post("/transactions", token=admin_token, json=sale_payload(product["id"], 3))
    assert response.status_code == 201
    tid = response.json()["data"]["id"]
    cleanup.add("batalkan transaksi", lambda: backend.delete(f"/transactions/{tid}", token=admin_token))
    api = backend.get("/dashboard/summary", token=staff["token"],
                      params={"outlet_id": "all"}).json()["stats"]["kpis"]

    expected_after = {
        "items_sold": round(api["items_sold"]["value"]),
        "revenue": round(api["revenue"]["value"]),
        # Inventory fields are not the subject of this transaction test.
        "products": before["products"],
        "low_stock": before["low_stock"],
    }

    # Satu kali pull-to-refresh, lalu tunggu request asinkron selesai. Jangan
    # mengirim gesture refresh berulang saat request sebelumnya masih berjalan.
    dashboard.pull_to_refresh()
    dashboard.wait_for_kpis(expected_after, timeout=75)
    ui = dashboard.kpis()
    assert ui["items_sold"] == before["items_sold"] + 3, ui
    assert ui["items_sold"] == expected_after["items_sold"], ui
    assert abs(ui["revenue"] - expected_after["revenue"]) <= 1, ui
    assert abs(ui["revenue"] - (before["revenue"] + 30000)) <= 1, ui


@pytest.mark.tc("TC-INT-DATA-002")
def test_stock_change_by_admin_is_visible_in_mobile_products(driver, backend, admin_token, staff, outlets, qa_product, login_as):
    """Stok masuk dari admin: setelah aplikasi dimuat ulang, kartu produk Mobile menampilkan saldo baru."""
    product = qa_product(stock=10)
    mobile_default_outlet = sorted(outlets, key=lambda outlet: str(outlet["code"]))[0]
    login_as(staff["email"], staff["password"], remember=False)
    movement = backend.post(
        "/stocks/movements",
        token=admin_token,
        json={"outlet_id": mobile_default_outlet["id"], "product_id": product["id"], "type": "in", "quantity": 5},
    )
    assert movement.status_code == 201, f"stock movement gagal: HTTP {movement.status_code}: {movement.text[:400]}"

    # Periksa sumber kebenaran lebih dulu. Jika API bukan 15, itu masalah
    # fixture/ledger/backend; jika API 15 tetapi UI gagal, masalah ada di sinkronisasi Mobile.
    api_after = backend.get(
        f"/products/{product['id']}", token=staff["token"],
        params={"outlet_id": mobile_default_outlet["id"]},
    )
    assert api_after.status_code == 200, (
        f"GET product setelah movement gagal: HTTP {api_after.status_code}: {api_after.text[:400]}"
    )
    api_stock_after = round(api_after.json()["data"]["stock"])
    assert api_stock_after == 15, (
        f"Saldo API setelah stock-in 5 seharusnya 15, aktual={api_stock_after}; "
        f"product={product!r}; outlet={mobile_default_outlet!r}"
    )

    relaunch(driver)
    shell = ShellScreen(driver)
    shell.wait_loaded(timeout=40)
    shell.open_tab("Products")
    products = ProductsScreen(driver)
    products.wait_loaded()
    products.select_outlet(mobile_default_outlet["code"])
    products.search(product["name"])
    products.wait_until(
        lambda: any(c["stock"] == api_stock_after for c in products.cards({product["name"]})),
        40,
        (
            "Saldo API sudah 15 tetapi kartu Mobile belum mengikuti setelah aplikasi dibuka ulang. "
            f"Outlet={mobile_default_outlet['code']}; API={api_stock_after}; "
            f"kartu UI={products.cards({product['name']})!r}; teks={products.lines()!r}"
        ),
    )


@pytest.mark.tc("TC-INT-DATA-003")
def test_outlet_selection_does_not_leak_other_outlet_numbers(driver, backend, staff, outlets, login_as):
    """Pilih outlet: angka Dashboard sama dengan API outlet itu dan berbeda antar outlet."""
    login_as(staff["email"], staff["password"])
    dashboard = DashboardScreen(driver)
    dashboard.wait_loaded()
    seen = {}
    for outlet in outlets[:2]:
        dashboard.select_outlet(outlet["code"])
        api = backend.get("/dashboard/summary", token=staff["token"], params={"outlet_id": outlet["id"]}).json()["stats"]
        want_items, want_revenue = round(api["kpis"]["items_sold"]["value"]), round(api["kpis"]["revenue"]["value"])
        dashboard.wait_until(lambda: dashboard.kpis()["items_sold"] == want_items and abs(dashboard.kpis()["revenue"] - want_revenue) <= 1, 40,
                             f"angka {outlet['code']} di UI tidak sama dengan API")
        seen[outlet["code"]] = (want_items, want_revenue)
    assert len(set(seen.values())) == 2, "angka dua outlet seharusnya berbeda"
