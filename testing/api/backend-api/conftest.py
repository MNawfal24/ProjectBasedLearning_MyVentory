from __future__ import annotations

import pytest


@pytest.fixture(autouse=True)
def _need_backend(backend_up):
    """Semua tes di folder ini butuh backend aktif; bila tidak, BLOCKED."""


@pytest.fixture(scope="session")
def last_data_date(backend, admin_token):
    """Tanggal transaksi terakhir pada data seed. Transaksi uji memakai tanggal ini agar
    jendela dashboard (yang berakhir pada transaksi terakhir) tidak bergeser."""
    stats = backend.get("/dashboard/summary", token=admin_token).json()["stats"]
    last = stats["data_range"]["to"]
    assert last, "Belum ada data transaksi (seed belum berjalan)."
    return last


@pytest.fixture()
def sale_payload(outlets, last_data_date):
    def make(product_id, quantity=1, outlet_id=None, **extra):
        payload = {
            "outlet_id": outlet_id or outlets[0]["id"],
            "payment_method": "Cash",
            "occurred_at": f"{last_data_date}T12:00:00",
            "items": [{"product_id": product_id, "quantity": quantity}],
        }
        payload.update(extra)
        return payload

    return make
