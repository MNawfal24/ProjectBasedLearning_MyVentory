"""API Testing: autentikasi Backend /api/v1 (login web/mobile, token, logout, endpoint privat)."""
from __future__ import annotations

import re

import pytest

from common.client import Api
from common.safety import require_credentials
from common.settings import settings

PRIVATE_GET = ["/auth/me", "/products", "/dashboard/summary", "/stocks", "/transactions", "/users"]


def _web(backend):
    """Sesi web baru (cookie jar sendiri) agar tes tidak saling memengaruhi."""
    return Api(backend.base_url)


# ------------------------------------------------------------ TC-WEB-AUTH-*
@pytest.mark.tc("TC-WEB-AUTH-001")
def test_admin_web_login_creates_session(backend):
    """Login admin: 200, role admin, redirect /dashboard, sesi terbentuk."""
    require_credentials()
    web = _web(backend)
    response = web.web_login(settings.admin_email, settings.admin_password)
    assert response.status_code == 200
    body = response.json()
    assert body["user"]["role"] == "admin"
    assert body["redirect"] == "/dashboard"
    assert web.get("/auth/me").status_code == 200, "sesi cookie tidak terbentuk"
    session = web.get("/auth/session").json()
    assert session["authUser"]["email"] == settings.admin_email


@pytest.mark.tc("TC-WEB-AUTH-002")
def test_wrong_password_is_rejected_without_session(backend):
    """Password salah: 422 dengan pesan, sesi tidak terbentuk, halaman terlindungi tertutup."""
    require_credentials()
    web = _web(backend)
    response = web.web_login(settings.admin_email, "salah-" + "x" * 8)
    assert response.status_code == 422
    assert "Email atau password salah." in response.json()["errors"]["email"]
    assert web.get("/auth/me").status_code == 401
    assert web.get("/dashboard/summary").status_code == 401


@pytest.mark.tc("TC-WEB-AUTH-003")
def test_logout_ends_session(backend):
    """Logout: sesi berakhir, endpoint privat 401, redirect ke /login."""
    require_credentials()
    web = _web(backend)
    assert web.web_login(settings.admin_email, settings.admin_password).status_code == 200
    response = web.post("/auth/logout")
    assert response.status_code == 200
    assert response.json()["redirect"] == "/login"
    assert web.get("/auth/me").status_code == 401
    assert web.get("/dashboard/summary").status_code == 401


@pytest.mark.tc("TC-WEB-AUTH-004")
@pytest.mark.parametrize("path", PRIVATE_GET)
def test_private_endpoints_reject_anonymous(backend, path):
    """Tanpa login: server menolak (401 Unauthenticated) dan tidak membocorkan data."""
    response = _web(backend).get(path)
    assert response.status_code == 401
    assert response.json() == {"message": "Unauthenticated."}


# --------------------------------------------------------------- TC-SEC-003
@pytest.mark.tc("TC-SEC-003")
@pytest.mark.parametrize("path", ["/auth/me", "/products", "/dashboard/summary"])
@pytest.mark.parametrize("credential", ["anonim", "token-salah", "token-format-valid-rahasia-salah"])
def test_no_private_data_without_valid_authentication(backend, path, credential):
    """Sesi anonim atau token tidak valid: 401, body tidak memuat data privat."""
    tokens = {"anonim": None, "token-salah": "bukan-token", "token-format-valid-rahasia-salah": "1|" + "0" * 40}
    response = _web(backend).get(path, token=tokens[credential])
    assert response.status_code == 401
    body = response.json()
    assert body == {"message": "Unauthenticated."}
    assert "data" not in body and "stats" not in body


# ------------------------------------------------------- tes tambahan (AUTO)
@pytest.mark.supp("AUTO-API-AUTH-001")
def test_web_login_without_csrf_is_rejected(backend):
    """Login client=web tanpa X-CSRFToken ditolak (400) dan tidak membuat sesi."""
    require_credentials()
    web = _web(backend)
    response = web.login(settings.admin_email, settings.admin_password, client="web")
    assert response.status_code == 400
    assert web.get("/auth/me").status_code == 401


@pytest.mark.supp("AUTO-API-AUTH-002")
@pytest.mark.parametrize(
    "payload,field,message",
    [
        ({"email": "admin@", "password": "x"}, "email", "The email field must be a valid email address."),
        ({"email": "", "password": "x"}, "email", "The email field must be a valid email address."),
        ({"email": "a@b.co", "password": ""}, "password", "The password field is required."),
        ({"email": "a" * 251 + "@b.co", "password": "x"}, "email", "The email field must not be greater than 255 characters."),
    ],
)
def test_login_input_validation(backend, payload, field, message):
    """Validasi input login: 422 dengan pesan per field."""
    response = backend.post("/auth/login", json=payload)
    assert response.status_code == 422
    assert message in response.json()["errors"][field]


@pytest.mark.supp("AUTO-API-AUTH-003")
def test_admin_is_rejected_for_mobile_client(backend):
    """client=mobile dengan akun admin: 403 dan tidak ada token."""
    require_credentials()
    response = backend.login(settings.admin_email, settings.admin_password, client="mobile")
    assert response.status_code == 403
    assert response.json()["message"] == "Akun admin hanya dapat masuk melalui dashboard web."
    assert "token" not in response.json()


@pytest.mark.supp("AUTO-API-AUTH-004")
def test_staff_is_rejected_for_web_client(backend, staff):
    """client=web dengan akun staf: 422 dan tidak ada sesi."""
    web = _web(backend)
    response = web.web_login(staff["email"], staff["password"])
    assert response.status_code == 422
    assert "hanya untuk aplikasi mobile" in response.json()["errors"]["email"][0]
    assert web.get("/auth/me").status_code == 401


@pytest.mark.supp("AUTO-API-AUTH-005")
def test_mobile_token_format_and_me(backend, staff):
    """Token staf berformat '<id>|<40 hex>', tipe Bearer, dan /auth/me tidak memuat password."""
    response = backend.login(staff["email"], staff["password"], client="mobile")
    assert response.status_code == 200
    body = response.json()
    assert body["token_type"] == "Bearer"
    assert re.fullmatch(r"\d+\|[0-9a-f]{40}", body["token"])
    assert body["user"]["role"] == "user"
    me = backend.get("/auth/me", token=body["token"])
    assert me.status_code == 200
    assert me.json()["data"]["email"] == staff["email"]
    assert "password" not in me.text.lower()


@pytest.mark.supp("AUTO-API-AUTH-006")
def test_token_logout_revokes_token(backend, staff):
    """Logout dengan token: 200 'Logout berhasil.' lalu token yang sama ditolak (401)."""
    token = backend.token_for(staff["email"], staff["password"], client="mobile")
    response = backend.post("/auth/logout", token=token)
    assert response.status_code == 200
    assert response.json()["message"] == "Logout berhasil."
    assert backend.get("/auth/me", token=token).status_code == 401


@pytest.mark.supp("AUTO-API-AUTH-007")
@pytest.mark.parametrize("header", ["Token abc", "Bearer", "Bearer 12|", "Bearer x|y", "Basic dXNlcjpwYXNz"])
def test_malformed_authorization_headers_are_rejected(backend, header):
    """Header Authorization yang salah bentuk tidak pernah dianggap login."""
    response = backend.get("/auth/me", headers={"Authorization": header})
    assert response.status_code == 401


@pytest.mark.supp("AUTO-API-AUTH-008")
def test_health_is_public_and_reports_database(backend):
    """/health publik: 200, status ok, menyebut database dan waktu."""
    response = backend.get("/health")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert body["database"] and body["time"]
