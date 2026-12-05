import hashlib
import json
from functools import wraps

from flask import g, jsonify, request
from flask_login import current_user

from .extensions import db
from .models import PersonalAccessToken, User
from .utils import utcnow


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def bearer_token() -> str | None:
    header = request.headers.get("Authorization", "")
    if not header.startswith("Bearer "):
        return None
    value = header[7:].strip()
    return value or None


def _token_user(raw: str):
    if "|" not in raw:
        return None, None
    token_id, plain = raw.split("|", 1)
    try:
        token = db.session.get(PersonalAccessToken, int(token_id))
    except ValueError:
        return None, None
    if token is None or token.token != hash_token(plain):
        return None, None
    if token.expires_at and token.expires_at < utcnow():
        return None, None
    user = db.session.get(User, token.tokenable_id)
    if user is None:
        return None, None
    return token, user


def authenticate():
    raw = bearer_token()
    if raw:
        token, user = _token_user(raw)
        if token is None:
            return None
        token.last_used_at = utcnow()
        db.session.commit()
        g.current_user = user
        g.current_token = token
        g.auth_via = "token"
        return user
    if current_user.is_authenticated:
        g.current_user = current_user
        g.auth_via = "session"
        return current_user
    return None


def auth_required(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        if authenticate() is None:
            return jsonify({"message": "Unauthenticated."}), 401
        return fn(*args, **kwargs)

    return wrapper


def token_abilities() -> list[str]:
    token = getattr(g, "current_token", None)
    if token is None or not token.abilities:
        return []
    try:
        return json.loads(token.abilities)
    except (TypeError, ValueError):
        return []


def abilities_required(*required: str):
    def decorator(fn):
        @wraps(fn)
        def wrapper(*args, **kwargs):
            if getattr(g, "auth_via", None) == "session":
                user = getattr(g, "current_user", None)
                if user is None or not user.is_admin():
                    return jsonify({"message": "Halaman ini hanya untuk admin."}), 403
                return fn(*args, **kwargs)
            abilities = token_abilities()
            if not any(ability in abilities for ability in required):
                return jsonify({"message": "This action is unauthorized."}), 403
            return fn(*args, **kwargs)

        return wrapper

    return decorator


def admin_required(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        user = getattr(g, "current_user", None)
        if user is None or not user.is_admin():
            return jsonify({"message": "Halaman ini hanya untuk admin."}), 403
        return fn(*args, **kwargs)

    return wrapper
