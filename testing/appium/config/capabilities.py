"""Capabilities Appium untuk aplikasi Flutter MyVentory (Android, UiAutomator2).

Package aplikasi: com.myventory.myventory (Mobile/android/app/build.gradle.kts, applicationId).
APK debug dibuat dengan:
  flutter build apk --debug --dart-define=API_BASE_URL=http://10.0.2.2:8080/api/v1   (emulator -> host)
Gunakan URL backend stack QA (port WEB_PORT, mis. http://10.0.2.2:18080/api/v1) agar tes tidak menyentuh data asli.
"""
from __future__ import annotations

import os
from pathlib import Path

from common.safety import blocked
from common.settings import settings

APP_PACKAGE = "com.myventory.myventory"
APPIUM_DIR = Path(__file__).resolve().parents[1]


def apk_path() -> Path:
    raw = os.getenv("APK_PATH", "../Mobile/build/app/outputs/flutter-apk/app-debug.apk")
    path = Path(raw)
    return path if path.is_absolute() else (APPIUM_DIR / path).resolve()


def build_options():
    from appium.options.android import UiAutomator2Options

    apk = apk_path()
    if not apk.exists():
        blocked(f"APK tidak ditemukan di {apk}. Bangun dengan 'flutter build apk --debug --dart-define=API_BASE_URL=...'.")
    options = UiAutomator2Options()
    options.platform_name = "Android"
    options.automation_name = "UiAutomator2"
    options.app = str(apk)
    options.app_package = APP_PACKAGE
    options.no_reset = True              # reset dikelola per tes lewat 'mobile: clearApp'
    options.auto_grant_permissions = True  # izin notifikasi Android 13+ tidak memblokir tes
    options.new_command_timeout = 300
    options.set_capability("appium:uiautomator2ServerLaunchTimeout", 90000)
    if settings.android_udid:
        options.udid = settings.android_udid
    return options
