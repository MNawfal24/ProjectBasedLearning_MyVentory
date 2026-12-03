import hashlib
import json
from datetime import datetime
from functools import wraps

from flask import g, jsonify, request
from flask_login import current_user

from .extensions import db
from .models import PersonalAccessToken, User


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def bearer_token() -> str | None:
    header = request.headers.get("Authorization", "")
    if not header.startswith("Bearer "):
        return None
    value = header[7:].strip()
    return value or None


def token_required(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        raw = bearer_token()
        if not raw or "|" not in raw:
            return jsonify({"message": "Unauthenticated."}), 401
        token_id, plain = raw.split("|", 1)
        try:
            token_id_int = int(token_id)
        except ValueError:
            return jsonify({"message": "Unauthenticated."}), 401
        token = db.session.get(PersonalAccessToken, token_id_int)
        if token is None or token.token != hash_token(plain):
            return jsonify({"message": "Unauthenticated."}), 401
        if token.expires_at and token.expires_at < datetime.utcnow():
            return jsonify({"message": "Unauthenticated."}), 401
        user = db.session.get(User, token.tokenable_id)
        if user is None:
            return jsonify({"message": "Unauthenticated."}), 401
        token.last_used_at = datetime.utcnow()
        db.session.commit()
        g.current_user = user
        g.current_token = token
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
            abilities = token_abilities()
            if not any(ability in abilities for ability in required):
                return jsonify({"message": "This action is unauthorized."}), 403
            return fn(*args, **kwargs)

        return wrapper

    return decorator


def admin_required(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        user = getattr(g, "current_user", None) or current_user
        if user is None or not user.is_admin():
            return jsonify({"message": "Halaman ini hanya untuk admin."}), 403
        return fn(*args, **kwargs)

    return wrapper


def web_admin_required(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        if not current_user.is_authenticated or not current_user.is_admin():
            return jsonify({"message": "Unauthenticated."}), 401
        return fn(*args, **kwargs)

    return wrapper
