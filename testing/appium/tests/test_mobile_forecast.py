"""Mobile UI Testing (Appium): Sales Forecast pada Dashboard (TC-MOB-FORECAST-001..003).

Grafik digambar dengan CustomPaint (tidak punya node aksesibilitas per titik), sehingga yang diverifikasi adalah
teks yang dapat dibaca: subtitle 'Pendapatan N hari + 7 hari prediksi (IDR)' dan legenda 'Aktual'/'Prediksi'.
"""
from __future__ import annotations

import re

import pytest

from common.safety import blocked
from pages.screens import DashboardScreen, ProductsScreen

pytestmark = pytest.mark.needs_device
FORECAST_SUBTITLE = r"^Pendapatan \d+ hari \+ 7 hari prediksi \(IDR\)$"


def _digits(text):
    return int(re.sub(r"\D", "", text))


@pytest.fixture()
def forecast_ready(ml_ready):
    """Model sales_forecast harus ready (dicek di ML API)."""


def _wait_forecast(dashboard, timeout=60, forecast_dates=None, latest_actual_date=None):
    try:
        return dashboard.wait_until(
            lambda: dashboard.has_matching(FORECAST_SUBTITLE), timeout,
            "forecast tidak muncul pada grafik"
        )
    except AssertionError as exc:
        pytest.fail(
            f"{exc}; teks Dashboard aktual={dashboard.lines()!r}; "
            f"tanggal forecast API={forecast_dates!r}; "
            f"tanggal aktual terakhir={latest_actual_date!r}. "
            "Source Flutter membuang titik prediksi yang tanggalnya <= tanggal aktual terakhir; "
            "gunakan informasi tanggal ini untuk membedakan masalah data/API dari rendering UI."
        )


def _forecast_date_diagnostics(summary_stats, forecast_data):
    daily = summary_stats.get("daily") or []
    actual_dates = [str(row.get("date", "")) for row in daily if row.get("date")]
    forecast_dates = [str(row.get("date", "")) for row in (forecast_data.get("predictions") or []) if row.get("date")]
    return forecast_dates, (max(actual_dates) if actual_dates else None)


def _assert_forecast_dates_are_future(forecast_dates, latest_actual_date):
    """Tolak hasil forecast yang seluruh tanggalnya sudah tercakup data aktual."""
    if not forecast_dates:
        pytest.fail("API forecast tidak mengembalikan tanggal prediksi.")
    if latest_actual_date and max(forecast_dates) <= latest_actual_date:
        pytest.fail(
            "API forecast mengembalikan horizon kedaluwarsa: "
            f"tanggal terakhir prediksi={max(forecast_dates)}, "
            f"tanggal aktual terakhir={latest_actual_date}. "
            "Dashboard Flutter memang membuang prediksi yang tanggalnya <= tanggal aktual terakhir; "
            "perbarui data/model forecast atau tanggal mulai horizon di backend/ML."
        )


@pytest.mark.tc("TC-MOB-FORECAST-001")
def test_chart_shows_actual_and_forecast_without_mixing_summary(driver, backend, staff, forecast_ready, login_as):
    """Grafik memuat seri aktual dan prediksi (7 hari); KPI pendapatan tetap dari ringkasan, bukan total prediksi."""
    login_as(staff["email"], staff["password"])
    dashboard = DashboardScreen(driver)
    dashboard.wait_loaded()
    # Validasi response backend terlebih dahulu supaya kegagalan UI tidak
    # tertukar dengan kegagalan model/proxy/API.
    response = backend.get("/predictions/sales-forecast", token=staff["token"])
    assert response.status_code == 200, f"endpoint forecast staff HTTP {response.status_code}: {response.text[:500]}"
    api_forecast = response.json()["data"]
    assert len(api_forecast["predictions"]) == 7, api_forecast
    summary = backend.get("/dashboard/summary", token=staff["token"]).json()["stats"]
    forecast_dates, latest_actual_date = _forecast_date_diagnostics(summary, api_forecast)
    _assert_forecast_dates_are_future(forecast_dates, latest_actual_date)
    _wait_forecast(dashboard, forecast_dates=forecast_dates, latest_actual_date=latest_actual_date)
    dashboard.scroll_until("Aktual")
    assert dashboard.legend_visible("Aktual") and dashboard.legend_visible("Prediksi"), dashboard.lines()
    dashboard.swipe("down", 0.9)
    ui = dashboard.kpis()
    assert abs(ui["revenue"] - round(summary["kpis"]["revenue"]["value"])) <= 1, "KPI pendapatan tidak sama dengan ringkasan"
    assert ui["revenue"] != round(api_forecast["summary"]["total_predicted_net_sales"]), "ringkasan tertukar dengan total prediksi"


@pytest.mark.tc("TC-MOB-FORECAST-002")
def test_forecast_follows_selected_outlet(driver, backend, staff, outlets, forecast_ready, login_as):
    """Pilih SHOP001 lalu SHOP002: ringkasan dan prakiraan dimuat ulang untuk outlet terpilih (dibandingkan dengan API per outlet).

    Batasan: parameter outlet pada request forecast hanya dibuktikan tidak langsung (hasil per outlet berbeda dan
    prakiraan tetap tampil). Pembuktian langsung butuh proxy HTTP atau log akses backend.
    """
    login_as(staff["email"], staff["password"])
    dashboard = DashboardScreen(driver)
    dashboard.wait_loaded()
    seen = {}
    for outlet in outlets[:2]:
        dashboard.select_outlet(outlet["code"])
        api = backend.get("/dashboard/summary", token=staff["token"], params={"outlet_id": outlet["id"]}).json()["stats"]
        expected = round(api["kpis"]["revenue"]["value"])
        dashboard.wait_until(lambda: abs((dashboard.kpis()["revenue"] or -10) - expected) <= 1, 40,
                             f"pendapatan {outlet['code']} di UI tidak sama dengan API ({expected})")
        forecast_response = backend.get("/predictions/sales-forecast", token=staff["token"],
                                        params={"outlet_id": outlet["id"]})
        assert forecast_response.status_code == 200, (
            f"forecast outlet {outlet['code']} HTTP {forecast_response.status_code}: "
            f"{forecast_response.text[:500]}"
        )
        forecast = forecast_response.json()["data"]
        assert forecast["outlet"] == outlet["code"]
        assert len(forecast["predictions"]) == 7, forecast
        summary = backend.get("/dashboard/summary", token=staff["token"],
                              params={"outlet_id": outlet["id"]}).json()["stats"]
        forecast_dates, latest_actual_date = _forecast_date_diagnostics(summary, forecast)
        _assert_forecast_dates_are_future(forecast_dates, latest_actual_date)
        _wait_forecast(dashboard, forecast_dates=forecast_dates,
                       latest_actual_date=latest_actual_date)
        seen[outlet["code"]] = expected
    assert len(set(seen.values())) == 2, "pendapatan dua outlet seharusnya berbeda"


@pytest.fixture()
def ml_stopped(compose, wait_for, backend, admin_token):
    """Matikan service ML (stack QA) selama tes; selalu dinyalakan kembali saat selesai."""
    compose("stop", "api")
    yield
    compose("start", "api")
    recovered = wait_for(lambda: backend.get("/predictions/sales-forecast", token=admin_token, params={"horizon_days": 1}).status_code == 200, 150)
    if not recovered:
        blocked("ML API belum pulih setelah dinyalakan; periksa 'docker compose logs api'.")


@pytest.mark.tc("TC-MOB-FORECAST-003")
@pytest.mark.destructive
@pytest.mark.needs_docker
def test_other_features_keep_working_when_ml_is_down(driver, staff, ml_stopped, login_as):
    """ML mati: dashboard (ringkasan) dan produk tetap berfungsi; grafik tanpa seri prediksi."""
    shell = login_as(staff["email"], staff["password"])
    dashboard = DashboardScreen(driver)
    dashboard.wait_loaded()
    assert dashboard.kpis()["products"] is not None
    assert not dashboard.has_matching(FORECAST_SUBTITLE), "prakiraan seharusnya tidak tersedia saat ML mati"
    assert not dashboard.legend_visible("Prediksi")
    shell.open_tab("Products")
    products = ProductsScreen(driver)
    products.wait_until(lambda: products.has_matching(r"^Stock: "), 45, "daftar produk tidak tampil saat ML mati")


@pytest.mark.tc("TC-MOB-FORECAST-003")
@pytest.mark.clarification("CR-02")
@pytest.mark.destructive
@pytest.mark.needs_docker
def test_ui_shows_forecast_error_and_retry_control(driver, staff, ml_stopped, login_as):
    """ML mati: UI menampilkan pesan error forecast dan kontrol Retry (sesuai Test Case)."""
    login_as(staff["email"], staff["password"])
    dashboard = DashboardScreen(driver)
    dashboard.wait_loaded()
    lines = dashboard.lines()
    error = next((ln for ln in lines if re.search(r"(?i)(prediksi|forecast).*(gagal|tidak tersedia|error)", ln)), None)
    retry = next((ln for ln in lines if re.fullmatch(r"(?i)retry|coba lagi|ulangi|muat ulang", ln)), None)
    assert error, "tidak ada pesan error khusus untuk prakiraan"
    assert retry, "tidak ada tombol Retry"


@pytest.mark.tc("TC-MOB-FORECAST-003")
@pytest.mark.destructive
@pytest.mark.needs_docker
def test_forecast_loads_after_service_recovers(driver, backend, admin_token, staff, compose, wait_for, login_as):
    """Layanan dipulihkan lalu dashboard disegarkan (pull-to-refresh): prakiraan dapat dimuat."""
    compose("stop", "api")
    try:
        login_as(staff["email"], staff["password"])
        dashboard = DashboardScreen(driver)
        dashboard.wait_loaded()
        assert not dashboard.has_matching(FORECAST_SUBTITLE)
    finally:
        compose("start", "api")
    if not wait_for(lambda: backend.get("/predictions/sales-forecast", token=admin_token, params={"horizon_days": 1}).status_code == 200, 150):
        blocked("ML API belum pulih setelah dinyalakan; periksa 'docker compose logs api'.")
    forecast_response = backend.get("/predictions/sales-forecast", token=staff["token"])
    assert forecast_response.status_code == 200, (
        f"Backend proxy forecast tetap gagal setelah ML pulih: "
        f"HTTP {forecast_response.status_code}: {forecast_response.text[:500]}"
    )
    forecast_data = forecast_response.json()["data"]
    assert len(forecast_data["predictions"]) == 7
    summary = backend.get("/dashboard/summary", token=staff["token"]).json()["stats"]
    forecast_dates, latest_actual_date = _forecast_date_diagnostics(summary, forecast_data)
    _assert_forecast_dates_are_future(forecast_dates, latest_actual_date)
    dashboard.pull_to_refresh()
    _wait_forecast(dashboard, timeout=75, forecast_dates=forecast_dates,
                   latest_actual_date=latest_actual_date)
