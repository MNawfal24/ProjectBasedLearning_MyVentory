"""Unit Testing: helper token dan password (hash, format, kedaluwarsa, role)."""
from __future__ import annotations

import re
from datetime import datetime, timedelta

import pytest


@pytest.mark.supp("AUTO-UNIT-AUTH-001")
def test_hash_token_is_sha256_hex(flask_app):
    """hash_token: SHA-256 heksadesimal 64 karakter, deterministik, dan bukan token asli."""
    from app.auth import hash_token

    digest = hash_token("rahasia")
    assert re.fullmatch(r"[0-9a-f]{64}", digest) and digest == hash_token("rahasia") and digest != "rahasia"
    assert hash_token("rahasia") != hash_token("Rahasia")


def _token_for(world, user_id, plain="abc", **kw):
    from app.auth import hash_token
    from app.models import PersonalAccessToken

    now = datetime.utcnow()
    token = PersonalAccessToken(tokenable_type="App\\Models\\User", tokenable_id=user_id, name="uji",
                                token=hash_token(plain), abilities='["read"]', created_at=now, updated_at=now, **kw)
    world.db.session.add(token)
    world.db.session.commit()
    return token


@pytest.fixture()
def staff_user(world):
    from app.models import User

    now = datetime.utcnow()
    user = User(name="Staf", email="staf@uji.test", password="x", role=User.ROLE_USER, created_at=now, updated_at=now)
    world.db.session.add(user)
    world.db.session.commit()
    return user


@pytest.mark.supp("AUTO-UNIT-AUTH-002")
def test_token_user_resolution(world, staff_user):
    """Token '<id>|<rahasia>' valid memetakan ke pengguna; format/rahasia salah dan kedaluwarsa ditolak."""
    from app.auth import _token_user

    token = _token_for(world, staff_user.id, "rahasia")
    assert _token_user(f"{token.id}|rahasia")[1].id == staff_user.id
    for raw in ("tanpa-pemisah", f"{token.id}|salah", "abc|rahasia", f"9999|rahasia", ""):
        assert _token_user(raw) == (None, None), raw
    expired = _token_for(world, staff_user.id, "lama", expires_at=datetime.utcnow() - timedelta(minutes=1))
    assert _token_user(f"{expired.id}|lama") == (None, None)


@pytest.mark.supp("AUTO-UNIT-AUTH-003")
def test_token_of_deleted_user_is_rejected(world, staff_user):
    """Token milik pengguna yang sudah tidak ada ditolak."""
    from app.auth import _token_user

    token = _token_for(world, staff_user.id, "x")
    world.db.session.delete(staff_user)
    world.db.session.commit()
    assert _token_user(f"{token.id}|x") == (None, None)


@pytest.mark.supp("AUTO-UNIT-AUTH-004")
def test_password_hashing_and_roles(world):
    """Password tersimpan sebagai hash bcrypt dan diverifikasi benar; is_admin mengikuti role."""
    from passlib.hash import bcrypt
    from app.models import User

    now = datetime.utcnow()
    admin = User(name="A", email="a@uji.test", password=bcrypt.using(rounds=4).hash("Rahasia123"), role=User.ROLE_ADMIN,
                 created_at=now, updated_at=now)
    staff = User(name="S", email="s@uji.test", password="x", role=User.ROLE_USER, created_at=now, updated_at=now)
    assert admin.password.startswith("$2") and admin.verify_password("Rahasia123") and not admin.verify_password("salah")
    assert admin.is_admin() is True or admin.is_admin is True
    assert not (staff.is_admin() if callable(staff.is_admin) else staff.is_admin)
