"""Fixture Appium: driver, reset aplikasi per tes, bukti kegagalan (screenshot + page source)."""
from __future__ import annotations

import sys
import shutil
import subprocess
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
PROJECT_ROOT = APPIUM_DIR.parents[1]


def _compose_file_path(value: str) -> Path:
    path = Path(value)
    return path.resolve() if path.is_absolute() else (PROJECT_ROOT / path).resolve()


@pytest.fixture(scope="session")
def compose_cmd():
    """Docker Compose dengan working directory yang selalu menunjuk root proyek.

    Override lokal ini sengaja berada di testing/appium agar perbaikan tidak
    perlu mengubah testing/conftest.py atau berkas Mobile.
    """
    if not shutil.which("docker"):
        blocked("Docker CLI tidak ditemukan di PATH komputer penguji.")

    command = ["docker", "compose", "-p", settings.compose_project]
    env_file = TESTING_ROOT / ".env"
    if env_file.exists():
        command += ["--env-file", str(env_file.resolve())]

    for configured_file in settings.compose_files:
        compose_file = _compose_file_path(configured_file)
        if not compose_file.is_file():
            blocked(
                f"File Docker Compose tidak ditemukan: {compose_file}. "
                f"Root proyek yang terdeteksi: {PROJECT_ROOT}"
            )
        command += ["-f", str(compose_file)]
    return command


@pytest.fixture(scope="session")
def compose(compose_cmd):
    """Jalankan Compose dari root proyek, abaikan COMPOSE_DIR relatif yang keliru."""
    def run(*args, check=True, timeout=300, base_only=False):
        command = compose_cmd
        if base_only:
            base_file = _compose_file_path(settings.compose_files[0])
            command = ["docker", "compose", "-f", str(base_file)]
        result = subprocess.run(
            command + list(args),
            cwd=str(PROJECT_ROOT),
            capture_output=True,
            text=True,
            timeout=timeout,
        )
        if check and result.returncode != 0:
            detail = (result.stderr or result.stdout).strip()[:600]
            raise AssertionError(
                f"docker compose {' '.join(args)} gagal dari {PROJECT_ROOT}: {detail}"
            )
        return result

    return run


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
        login.sign_in(email, password, remember=True)  # Remember Me wajib aktif; argumen lama diabaikan.
        shell = ShellScreen(driver)
        try:
            shell.wait_loaded()
        except AssertionError as exc:
            # Jangan mengubah kegagalan menjadi lulus; berikan layar aktual agar
            # penyebab login gagal dapat dibedakan dari masalah locator Appium.
            try:
                visible = LoginScreen(driver).lines()
                source = driver.page_source[:1800].replace("\n", " ")
            except Exception as evidence_error:  # noqa: BLE001
                visible = [f"Gagal membaca layar: {type(evidence_error).__name__}"]
                source = "<page_source tidak tersedia>"
            raise AssertionError(
                "Login tidak mencapai AppShell. "
                f"Teks layar saat ini={visible!r}. "
                "Periksa pesan ini untuk membedakan kredensial/API/APK dari locator. "
                f"Awal accessibility tree: {source}"
            ) from exc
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


@pytest.fixture()
def sale_payload(backend, admin_token, outlets):
    """Factory payload transaksi lokal untuk skenario integrasi Appium."""
    response = backend.get("/dashboard/summary", token=admin_token)
    assert response.status_code == 200, f"GET /dashboard/summary gagal: HTTP {response.status_code}"
    last_date = response.json()["stats"]["data_range"]["to"]
    assert last_date, "Rentang data transaksi kosong; pastikan seed QA tersedia."

    def make(product_id, quantity=1, outlet_id=None, **extra):
        payload = {
            "outlet_id": outlet_id or outlets[0]["id"],
            "payment_method": "Cash",
            "occurred_at": f"{last_date}T12:00:00",
            "items": [{"product_id": product_id, "quantity": quantity}],
        }
        payload.update(extra)
        return payload

    return make
