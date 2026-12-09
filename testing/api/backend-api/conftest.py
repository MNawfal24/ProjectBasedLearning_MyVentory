from __future__ import annotations

import pytest


@pytest.fixture(autouse=True)
def _need_backend(backend_up):
    """Semua tes di folder ini butuh backend aktif; bila tidak, BLOCKED."""
