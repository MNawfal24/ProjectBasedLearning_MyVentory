"""Operasi tingkat aplikasi (bukan layar)."""
from __future__ import annotations

from config.capabilities import APP_PACKAGE


def relaunch(driver):
    """Tutup aplikasi sepenuhnya lalu buka lagi tanpa menghapus data (menguji pemulihan sesi)."""
    driver.terminate_app(APP_PACKAGE)
    driver.activate_app(APP_PACKAGE)
