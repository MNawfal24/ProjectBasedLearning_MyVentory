"""API Testing: manajemen akun (hanya admin) dan registrasi publik."""
from __future__ import annotations

import pytest

from common.data import qa_email, qa_name, random_password
from common.safety import require_destructive


def _create(backend, token, **overrides):
    payload = {"name": qa_name("staf"), "email": qa_email("staf"), "password": random_password()}
    payload.update(overrides)
    return payload, backend.post("/users", token=token, json=payload)


@pytest.mark.tc("TC-WEB-ROLE-001")
@pytest.mark.destructive
def test_admin_creates_staff_account_usable_for_mobile(backend, admin_token, cleanup):
    """Akun staf tersimpan (role user), muncul di daftar, dan bisa login Mobile."""
    payload, response = _create(backend, admin_token)
    assert response.status_code == 201
    user = response.json()["data"]
    cleanup.add("hapus staf", lambda: backend.delete(f"/users/{user['id']}", token=admin_token))
    assert user["role"] == "user"
    listing = backend.get("/users", token=admin_token).json()["data"]
    assert payload["email"] in [u["email"] for u in listing]
    login = backend.login(payload["email"], payload["password"], client="mobile")
    assert login.status_code == 200 and login.json()["user"]["role"] == "user"


@pytest.mark.tc("TC-WEB-ROLE-002")
@pytest.mark.destructive
@pytest.mark.parametrize("path", ["/auth/register", "/register", "/users/register"])
def test_public_registration_is_not_available(backend, admin_token, path):
    """Tidak ada registrasi publik: POST tanpa login tidak membuat akun."""
    require_destructive()
    email = qa_email("publik")
    body = {"name": qa_name("publik"), "email": email, "password": random_password(), "password_confirmation": "x"}
    response = backend.post(path, json=body)
    assert response.status_code in (401, 403, 404, 405), f"endpoint registrasi publik menjawab HTTP {response.status_code}"
    users = backend.get("/users", token=admin_token).json()["data"]
    assert email not in [u["email"] for u in users]


@pytest.mark.tc("TC-WEB-ROLE-002", status=False)
@pytest.mark.destructive
def test_user_creation_requires_authentication_and_admin(backend, staff):
    """Hanya admin yang dapat membuat akun: anonim 401, staf 403."""
    body = {"name": "x", "email": qa_email("tolak"), "password": random_password()}
    assert backend.post("/users", json=body).status_code == 401
    assert backend.post("/users", token=staff["token"], json=body).status_code == 403


@pytest.mark.supp("AUTO-API-USERS-001")
@pytest.mark.destructive
@pytest.mark.parametrize(
    "overrides,field,message",
    [
        ({"name": ""}, "name", "The name field is required."),
        ({"name": "n" * 256}, "name", "The name field must not be greater than 255 characters."),
        ({"email": "bukan-email"}, "email", "The email field must be a valid email address."),
        ({"password": "1234567"}, "password", "The password field must be at least 8 characters."),
    ],
)
def test_user_validation(backend, admin_token, overrides, field, message):
    """Validasi akun: nama, email, panjang password (7 ditolak)."""
    _, response = _create(backend, admin_token, **overrides)
    assert response.status_code == 422
    assert message in response.json()["errors"][field]


@pytest.mark.supp("AUTO-API-USERS-002")
@pytest.mark.destructive
def test_duplicate_email_and_password_boundary(backend, admin_token, cleanup):
    """Email ganda ditolak; password tepat 8 karakter diterima."""
    payload, response = _create(backend, admin_token, password="Abcd1234")
    assert response.status_code == 201
    cleanup.add("hapus staf", lambda: backend.delete(f"/users/{response.json()['data']['id']}", token=admin_token))
    _, duplicate = _create(backend, admin_token, email=payload["email"])
    assert duplicate.status_code == 422
    assert "The email has already been taken." in duplicate.json()["errors"]["email"]


@pytest.mark.supp("AUTO-API-USERS-003")
@pytest.mark.destructive
def test_password_reset_changes_login(backend, admin_token, temp_staff):
    """Reset password: password lama gagal, baru berhasil; <8 karakter ditolak; id tidak ada 404."""
    staff = temp_staff()
    assert backend.patch(f"/users/{staff['id']}/password", token=admin_token, json={"password": "pendek"}).status_code == 422
    new_password = random_password()
    assert backend.patch(f"/users/{staff['id']}/password", token=admin_token, json={"password": new_password}).status_code == 200
    assert backend.login(staff["email"], staff["password"], client="mobile").status_code == 422
    assert backend.login(staff["email"], new_password, client="mobile").status_code == 200
    assert backend.patch("/users/99999999/password", token=admin_token, json={"password": new_password}).status_code == 404


@pytest.mark.supp("AUTO-API-USERS-004")
@pytest.mark.destructive
def test_delete_user_revokes_tokens_and_self_delete_is_blocked(backend, admin_token, temp_staff):
    """Hapus akun mencabut tokennya; admin tidak dapat menghapus akunnya sendiri."""
    staff = temp_staff()
    token = backend.token_for(staff["email"], staff["password"], client="mobile")
    assert backend.delete(f"/users/{staff['id']}", token=admin_token).status_code == 200
    assert backend.get("/auth/me", token=token).status_code == 401
    me = backend.get("/auth/me", token=admin_token).json()["data"]
    refused = backend.delete(f"/users/{me['id']}", token=admin_token)
    assert refused.status_code == 422
    assert "Tidak dapat menghapus akun sendiri." in refused.json()["errors"]["user"]
