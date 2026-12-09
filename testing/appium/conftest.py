"""Fixture Appium: driver, reset aplikasi per tes, bukti kegagalan (screenshot + page source)."""
from __future__ import annotations

import sys
from pathlib import Path

import pytest
import requests

APPIUM_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(APPIUM_DIR))  # agar 'pages' dan 'config' dapat diimpor

from common.safety import blocked  # noqa: E402
from common.settings import TESTING_ROOT, settings  # noqa: E402
from config.capabilities import APP_PACKAGE, build_options  # noqa: E402
from pages.screens import DashboardScreen, LandingScreen, LoginScreen, ProductsScreen, ProfileScreen, ShellScreen  # noqa: E402

EVIDENCE = TESTING_ROOT / "reports" / "evidence" / "appium"


@pytest.hookimpl(hookwrapper=True)
def pytest_runtest_makereport(item, call):
    outcome = yield
    report = outcome.get_result()
    setattr(item, f"rep_{report.when}", report)


@pytest.fixture(scope="session")
def driver():
    try:
        requests.get(f"{settings.appium_server_url}/status", timeout=5).raise_for_status()
    except Exception as exc:  # noqa: BLE001
        blocked(f"Server Appium tidak dapat dijangkau di {settings.appium_server_url} ({type(exc).__name__}). Jalankan: appium")
    from appium import webdriver

    try:
        session = webdriver.Remote(settings.appium_server_url, options=build_options())
    except Exception as exc:  # noqa: BLE001
        blocked(f"Sesi Appium gagal dibuat ({type(exc).__name__}: {str(exc)[:160]}). Periksa emulator/perangkat dan ANDROID_UDID.")
    session.implicitly_wait(0)
    yield session
    session.quit()


@pytest.fixture(autouse=True)
def fresh_app(request, driver):
    """Setiap tes mulai dari aplikasi bersih (data aplikasi dihapus, termasuk token)."""
    driver.terminate_app(APP_PACKAGE)
    driver.execute_script("mobile: clearApp", {"appId": APP_PACKAGE})
    driver.activate_app(APP_PACKAGE)
    yield
    rep = getattr(request.node, "rep_call", None)
    if rep is not None and rep.failed:
        EVIDENCE.mkdir(parents=True, exist_ok=True)
        stem = "".join(c if c.isalnum() or c in "-_" else "_" for c in request.node.name)[:90]
        png, xml = EVIDENCE / f"{stem}.png", EVIDENCE / f"{stem}.xml"
        try:
            driver.save_screenshot(str(png))
            xml.write_text(driver.page_source, encoding="utf-8")
            request.node.user_properties.append(("evidence", str(png.relative_to(TESTING_ROOT))))
            request.node.user_properties.append(("evidence", str(xml.relative_to(TESTING_ROOT))))
        except Exception:  # noqa: BLE001 - bukti gagal diambil tidak boleh menutupi kegagalan tes
            pass


@pytest.fixture()
def landing(driver):
    return LandingScreen(driver)


@pytest.fixture()
def shell(driver):
    return ShellScreen(driver)


@pytest.fixture()
def login_as(driver):
    """Login lewat UI. Mengembalikan ShellScreen setelah AppShell tampil."""

    def run(email, password, remember=False):
        LandingScreen(driver).wait_loaded()
        login = LandingScreen(driver).open_login()
        login.sign_in(email, password, remember=remember)
        shell = ShellScreen(driver)
        shell.wait_loaded()
        return shell

    return run


@pytest.fixture()
def screens(driver):
    class Screens:
        landing = LandingScreen(driver)
        login = LoginScreen(driver)
        shell = ShellScreen(driver)
        dashboard = DashboardScreen(driver)
        products = ProductsScreen(driver)
        profile = ProfileScreen(driver)

    return Screens


@pytest.fixture(scope="session", autouse=True)
def _need_backend_for_appium(backend_up):
    """Appium berbicara ke backend nyata; bila backend mati, BLOCKED."""
