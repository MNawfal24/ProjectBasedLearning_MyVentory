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


@pytest.fixture(scope="session")
def integration_last_data_date(backend, admin_token):
    """Tanggal transaksi terakhir pada data seed."""
    stats = backend.get(
        "/dashboard/summary",
        token=admin_token
    ).json()["stats"]

    last = stats["data_range"]["to"]
    assert last, "Belum ada data transaksi (seed belum berjalan)."

    return last


@pytest.fixture()
def sale_payload(outlets, integration_last_data_date):
    """Factory payload transaksi untuk integration testing."""

    def make(product_id, quantity=1, outlet_id=None, **extra):
        payload = {
            "outlet_id": outlet_id or outlets[0]["id"],
            "payment_method": "Cash",
            "occurred_at": f"{integration_last_data_date}T12:00:00",
            "items": [
                {
                    "product_id": product_id,
                    "quantity": quantity
                }
            ],
        }

        payload.update(extra)
        return payload

    return make
