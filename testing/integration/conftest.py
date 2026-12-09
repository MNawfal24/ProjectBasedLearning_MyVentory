from __future__ import annotations

import pytest

from common.safety import blocked
from common.settings import settings


@pytest.fixture(autouse=True)
def _need_backend_for_integration(backend_up):
    """Tes integrasi butuh backend aktif; bila tidak, BLOCKED."""


@pytest.fixture(scope="session")
def _db_connection():
    import re
    from urllib.parse import urlparse

    if not settings.db_test_url:
        blocked("DB_TEST_URL belum diisi di testing/.env.")
    name = urlparse(settings.db_test_url).path.lstrip("/")
    if not re.search(r"(qa|test)", name, re.I):
        blocked(f"Database '{name}' tidak terlihat seperti database uji (nama harus memuat 'qa' atau 'test').")
    try:
        import psycopg2
        conn = psycopg2.connect(settings.db_test_url, connect_timeout=8)
    except Exception as exc:  # noqa: BLE001
        blocked(f"Database uji tidak dapat dihubungi ({type(exc).__name__}).")
    conn.autocommit = True
    yield conn
    conn.close()


@pytest.fixture()
def query(_db_connection):
    def run(sql, params=()):
        with _db_connection.cursor() as cur:
            cur.execute(sql, params)
            return cur.fetchall() if cur.description else []

    return run
