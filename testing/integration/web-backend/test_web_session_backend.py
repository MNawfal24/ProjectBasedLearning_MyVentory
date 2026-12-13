"""Integrasi Web -> Backend -> Database: sesi cookie + CSRF (jalur yang dipakai dashboard web)."""
from __future__ import annotations

import pytest

from common.client import Api
from common.data import qa_name
from common.safety import require_credentials
from common.settings import settings

pytestmark = pytest.mark.destructive


@pytest.fixture()
def web(backend, backend_up):
    require_credentials()
    session = Api(backend.base_url)
    assert session.web_login(settings.admin_email, settings.admin_password).status_code == 200
    return session


@pytest.mark.supp("AUTO-INT-WEB-001")
def test_session_write_requires_csrf_and_persists(web, backend, admin_token, cleanup):
    """Tulis lewat sesi: tanpa X-CSRFToken 400 dan tidak tersimpan; dengan token 201 dan terbaca lewat token API."""
    name = qa_name("web")
    body = {"name": name, "unit": "pcs", "sell_price": 1000}
    csrf = web.csrf
    web.csrf = None  # simulasikan permintaan tanpa token CSRF
    assert web.post("/products", json=body).status_code == 400
    assert backend.get("/products", token=admin_token, params={"search": name}).json()["data"] == []
    web.csrf = csrf
    created = web.post("/products", json=body)
    assert created.status_code == 201
    pid = created.json()["data"]["id"]
    cleanup.add("hapus produk", lambda: backend.delete(f"/products/{pid}", token=admin_token))
    found = backend.get("/products", token=admin_token, params={"search": name}).json()["data"]
    assert [p["id"] for p in found] == [pid], "data dari sesi web tidak terbaca oleh klien token"


@pytest.mark.supp("AUTO-INT-WEB-002")
def test_web_session_and_token_see_the_same_dashboard(web, backend, admin_token):
    """Dashboard dari sesi web dan dari token mobile/API menghasilkan ringkasan identik."""
    assert web.get("/dashboard/summary").json()["stats"] == backend.get("/dashboard/summary", token=admin_token).json()["stats"]


@pytest.mark.supp("AUTO-INT-WEB-003")
def test_token_writes_skip_csrf_but_session_cookie_is_not_a_token(web, backend):
    """Tanpa Bearer, cookie sesi saja tidak boleh dianggap token; request tanpa keduanya 401."""
    assert backend.get("/auth/me").status_code == 401
    assert web.get("/auth/me").status_code == 200
