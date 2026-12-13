"""Konfigurasi dari environment variable. Tidak ada kredensial di source code."""
from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urlparse

try:  # python-dotenv opsional agar modul tetap bisa diimpor tanpa dependency
    from dotenv import load_dotenv
except ImportError:  # pragma: no cover
    load_dotenv = None

TESTING_ROOT = Path(__file__).resolve().parents[1]
if load_dotenv:
    load_dotenv(TESTING_ROOT / ".env", override=False)


def _bool(name: str, default: bool = False) -> bool:
    value = os.getenv(name)
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


@dataclass(frozen=True)
class Settings:
    backend_url: str
    web_url: str
    ml_api_url: str
    admin_email: str
    admin_password: str
    staff_email: str
    staff_password: str
    db_test_url: str
    appium_server_url: str
    android_udid: str
    allow_destructive: bool
    allowed_hosts: tuple[str, ...]
    compose_project: str
    compose_dir: str
    compose_files: tuple[str, ...]
    environment: str

    @property
    def backend_host(self) -> str:
        return urlparse(self.backend_url).hostname or ""

    @property
    def has_admin(self) -> bool:
        return bool(self.admin_email and self.admin_password)

    @property
    def has_staff(self) -> bool:
        return bool(self.staff_email and self.staff_password)

    def secrets(self) -> list[str]:
        """Nilai sensitif yang harus disamarkan pada log dan laporan."""
        values = [self.admin_password, self.staff_password]
        for key, value in os.environ.items():
            if value and len(value) >= 4 and key.upper().endswith(("PASSWORD", "SECRET", "TOKEN")):
                values.append(value)
        return sorted({v for v in values if v and len(v) >= 4}, key=len, reverse=True)


def load_settings() -> Settings:
    hosts = os.getenv("E2E_ALLOWED_HOSTS", "localhost,127.0.0.1")
    files = os.getenv("COMPOSE_FILES", "docker-compose.yml,testing/docker-compose.qa.yml")
    return Settings(
        backend_url=os.getenv("BACKEND_URL", "http://localhost:18080/api/v1").rstrip("/"),
        web_url=os.getenv("WEB_URL", "http://localhost:18080").rstrip("/"),
        ml_api_url=os.getenv("ML_API_URL", "http://localhost:18000/api/v1").rstrip("/"),
        admin_email=os.getenv("E2E_ADMIN_EMAIL", ""),
        admin_password=os.getenv("E2E_ADMIN_PASSWORD", ""),
        staff_email=os.getenv("E2E_STAFF_EMAIL", ""),
        staff_password=os.getenv("E2E_STAFF_PASSWORD", ""),
        db_test_url=os.getenv("DB_TEST_URL", ""),
        appium_server_url=os.getenv("APPIUM_SERVER_URL", "http://127.0.0.1:4723"),
        android_udid=os.getenv("ANDROID_UDID", ""),
        allow_destructive=_bool("E2E_ALLOW_DESTRUCTIVE", False),
        allowed_hosts=tuple(h.strip() for h in hosts.split(",") if h.strip()),
        compose_project=os.getenv("COMPOSE_PROJECT", "myventory_qa"),
        compose_dir=os.getenv("COMPOSE_DIR", str(TESTING_ROOT.parent)),
        compose_files=tuple(f.strip() for f in files.split(",") if f.strip()),
        environment=os.getenv("QA_ENV_NAME", "qa-local"),
    )


settings = load_settings()
