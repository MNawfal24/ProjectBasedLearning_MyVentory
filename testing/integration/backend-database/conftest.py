from __future__ import annotations

import pytest


@pytest.fixture(autouse=True)
def _need_backend(backend_up):
    """Butuh backend aktif; bila tidak, BLOCKED. Fixture 'query' (koneksi database uji) ada di integration/conftest.py."""
