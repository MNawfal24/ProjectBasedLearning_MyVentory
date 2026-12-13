"""Pengaman agar tes yang mengubah data tidak menyentuh lingkungan yang salah."""
from __future__ import annotations

import pytest

from .settings import Settings, settings as default_settings


def blocked(reason: str):
    """Tandai tes sebagai BLOCKED (bukan PASS/FAIL). Dipetakan oleh pelapor."""
    pytest.skip(f"BLOCKED: {reason}")


def destructive_problem(cfg: Settings = default_settings) -> str | None:
    """Kembalikan alasan jika tes destruktif TIDAK boleh jalan, atau None bila aman."""
    if not cfg.allow_destructive:
        return "E2E_ALLOW_DESTRUCTIVE belum bernilai 1 (tes menulis data dinonaktifkan)."
    if cfg.backend_host not in cfg.allowed_hosts:
        return (
            f"Host target '{cfg.backend_host}' tidak ada di E2E_ALLOWED_HOSTS "
            f"({', '.join(cfg.allowed_hosts)}). Tes tulis ditolak."
        )
    return None


def require_destructive(cfg: Settings = default_settings) -> None:
    problem = destructive_problem(cfg)
    if problem:
        blocked(problem)


def require_credentials(cfg: Settings = default_settings, staff: bool = False) -> None:
    if not cfg.has_admin:
        blocked("E2E_ADMIN_EMAIL / E2E_ADMIN_PASSWORD belum diisi di testing/.env.")
    if staff and not cfg.has_staff:
        blocked("E2E_STAFF_EMAIL / E2E_STAFF_PASSWORD belum diisi di testing/.env.")
