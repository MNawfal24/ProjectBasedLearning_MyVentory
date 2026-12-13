"""Mobile UI Testing (Appium): autentikasi aplikasi Android (TC-MOB-AUTH-001..006).

Bukan unit test. Aplikasi dijalankan di emulator/perangkat dan digerakkan lewat UI.
Catatan perilaku (lihat PROJECT-AUDIT.md): sesi hanya tersimpan bila 'Ingat saya' dicentang (CR-04) dan
respons 401 belum mengembalikan pengguna ke login karena ApiClient.onAuthStateChanged tidak terhubung (CR-03).
"""
from __future__ import annotations

import pytest

from common.safety import require_credentials, require_destructive
from common.settings import settings
from pages.app import relaunch
from pages.screens import DashboardScreen, LandingScreen, LoginScreen, ProfileScreen, ShellScreen

pytestmark = pytest.mark.needs_device


@pytest.mark.tc("TC-MOB-AUTH-001")
def test_staff_login_opens_app_shell_with_account_data(driver, staff, login_as):
    """Login staf valid: AppShell tampil dan halaman Profile memuat data akun staf."""
    shell = login_as(staff["email"], staff["password"])
    shell.open_tab("Profile")
    profile = ProfileScreen(driver)
    profile.wait_loaded()
    assert profile.shows_email(staff["email"]), "email akun staf tidak tampil pada Profile"


@pytest.mark.tc("TC-MOB-AUTH-002")
def test_wrong_password_shows_error_and_stays_on_login(driver, staff):
    """Kata sandi salah: pesan kesalahan tampil, pengguna tidak masuk ke AppShell."""
    LandingScreen(driver).wait_loaded()
    login = LandingScreen(driver).open_login()
    login.sign_in(staff["email"], "salah-" + "x" * 8)
    error_text = login.wait_for_login_error(timeout=15)
    assert error_text, "pesan kesalahan login kosong"
    assert LoginScreen(driver).is_displayed()
    assert not ShellScreen(driver).is_displayed()


@pytest.mark.tc("TC-MOB-AUTH-003")
def test_admin_is_rejected_on_mobile_login(driver):
    """Kredensial admin di Mobile: ditolak server dan tidak ada sesi (tetap di login, relaunch ke landing)."""
    require_credentials()
    LandingScreen(driver).wait_loaded()
    login = LandingScreen(driver).open_login()
    login.sign_in(settings.admin_email, settings.admin_password, remember=False)
    error_text = login.wait_for_login_error(timeout=15)
    assert error_text, "server menolak login admin tetapi pesan penolakan tidak tampil"
    assert LoginScreen(driver).is_displayed()
    assert not ShellScreen(driver).is_displayed()
    relaunch(driver)
    LandingScreen(driver).wait_loaded()


@pytest.mark.tc("TC-MOB-AUTH-004")
def test_saved_token_restores_session_after_restart(driver, staff, login_as):
    """Dengan 'Ingat saya': tutup aplikasi lalu buka lagi, pengguna langsung masuk AppShell tanpa login ulang."""
    login_as(staff["email"], staff["password"], remember=True)
    relaunch(driver)
    shell = ShellScreen(driver)
    shell.wait_loaded(timeout=40)
    assert not LandingScreen(driver).is_displayed()


@pytest.mark.tc("TC-MOB-AUTH-004", status=False)
@pytest.mark.clarification("CR-04")
def test_restored_session_shows_account_data(driver, staff, login_as):
    """Setelah sesi dipulihkan, halaman Profile tetap menampilkan email akun (bukan nilai bawaan '-')."""
    login_as(staff["email"], staff["password"], remember=True)
    relaunch(driver)
    shell = ShellScreen(driver)
    shell.wait_loaded(timeout=40)
    shell.open_tab("Profile")
    profile = ProfileScreen(driver)
    profile.wait_loaded()
    assert profile.shows_email(staff["email"]), (
        "data akun hilang setelah sesi dipulihkan; teks Profile aktual="
        f"{profile.lines()!r}"
    )


@pytest.mark.supp("AUTO-MOB-AUTH-001")
@pytest.mark.clarification("CR-04")
def test_remember_is_forced_on_even_when_argument_false(driver, staff, login_as):
    """Remember Me tetap aktif meskipun pemanggil mengirim remember=False."""
    login_as(staff["email"], staff["password"], remember=False)
    relaunch(driver)
    shell = ShellScreen(driver)
    shell.wait_loaded(timeout=40)
    assert not LandingScreen(driver).is_displayed(), (
        "Sesi tidak dipulihkan; periksa apakah checkbox 'Ingat saya' benar-benar tercentang."
    )


@pytest.mark.tc("TC-MOB-AUTH-005")
@pytest.mark.clarification("CR-03")
@pytest.mark.destructive
def test_401_returns_user_to_login(driver, backend, admin_token, temp_staff, login_as):
    """Token dicabut server: request berikutnya 401 dan aplikasi kembali ke halaman login (halaman privat tertutup)."""
    require_destructive()
    account = temp_staff()
    shell = login_as(account["email"], account["password"], remember=False)
    DashboardScreen(driver).wait_loaded()
    assert backend.delete(f"/users/{account['id']}", token=admin_token).status_code == 200  # token ikut dihapus
    DashboardScreen(driver).pull_to_refresh()
    try:
        shell.wait_until(lambda: LandingScreen(driver).is_displayed() or LoginScreen(driver).is_displayed(), 25,
                         "aplikasi tidak kembali ke login setelah respons 401")
    except AssertionError as exc:
        pytest.fail(f"{exc}; AppShell masih tampil: {ShellScreen(driver).is_displayed()}")


@pytest.mark.tc("TC-MOB-AUTH-005", status=False)
@pytest.mark.destructive
def test_401_clears_stored_token(driver, backend, admin_token, temp_staff, login_as):
    """Setelah 401, token lokal dihapus: membuka ulang aplikasi menampilkan landing, bukan halaman privat."""
    require_destructive()
    account = temp_staff()
    login_as(account["email"], account["password"], remember=False)
    DashboardScreen(driver).wait_loaded()
    backend.delete(f"/users/{account['id']}", token=admin_token)
    DashboardScreen(driver).pull_to_refresh()
    DashboardScreen(driver).wait_for("Sesi habis atau tidak valid", exact=False, timeout=25)
    relaunch(driver)
    LandingScreen(driver).wait_loaded()


@pytest.mark.tc("TC-MOB-AUTH-006")
def test_logout_clears_session(driver, staff, login_as):
    """Logout dari Profile: kembali ke landing dan sesi lama tidak dipulihkan setelah aplikasi dibuka ulang."""
    shell = login_as(staff["email"], staff["password"], remember=False)
    shell.open_tab("Profile")
    profile = ProfileScreen(driver)
    profile.wait_loaded()
    profile.log_out()
    LandingScreen(driver).wait_loaded()
    relaunch(driver)
    LandingScreen(driver).wait_loaded()
    assert not ShellScreen(driver).is_displayed()
