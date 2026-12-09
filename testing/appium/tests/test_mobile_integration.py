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
    before = dashboard.kpis()
    response = backend.post("/transactions", token=admin_token, json=sale_payload(product["id"], 3))
    assert response.status_code == 201
    tid = response.json()["data"]["id"]
    cleanup.add("batalkan transaksi", lambda: backend.delete(f"/transactions/{tid}", token=admin_token))
    api = backend.get("/dashboard/summary", token=staff["token"]).json()["stats"]["kpis"]

    def refreshed():
        dashboard.pull_to_refresh()
        return dashboard.kpis()["items_sold"] == before["items_sold"] + 3

    dashboard.wait_until(refreshed, 45, "KPI Mobile tidak berubah setelah penjualan dari admin", interval=3)
    ui = dashboard.kpis()
    assert ui["items_sold"] == round(api["items_sold"]["value"])
    assert abs(ui["revenue"] - round(api["revenue"]["value"])) <= 1
    assert abs(ui["revenue"] - (before["revenue"] + 30000)) <= 1


@pytest.mark.tc("TC-INT-DATA-002")
def test_stock_change_by_admin_is_visible_in_mobile_products(driver, backend, admin_token, staff, outlets, qa_product, login_as):
    """Stok masuk dari admin: setelah aplikasi dimuat ulang, kartu produk Mobile menampilkan saldo baru."""
    product = qa_product(stock=10)
    login_as(staff["email"], staff["password"], remember=True)
    assert backend.post("/stocks/movements", token=admin_token,
                        json={"outlet_id": outlets[0]["id"], "product_id": product["id"], "type": "in", "quantity": 5}).status_code == 201
    relaunch(driver)
    shell = ShellScreen(driver)
    shell.wait_loaded(timeout=40)
    shell.open_tab("Products")
    products = ProductsScreen(driver)
    products.wait_loaded()
    products.search(product["name"])
    products.wait_until(lambda: any(c["stock"] == 15 for c in products.cards({product["name"]})), 30,
                        "saldo 15 tidak tampil pada kartu produk setelah perubahan stok oleh admin")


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
