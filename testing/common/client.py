"""Klien HTTP tipis untuk Backend /api/v1 dan ML API. Token tidak pernah dicetak."""
from __future__ import annotations

import requests


class Api:
    def __init__(self, base_url: str, timeout: float = 20.0):
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout
        self.session = requests.Session()
        self.csrf: str | None = None

    def url(self, path: str) -> str:
        return f"{self.base_url}/{path.lstrip('/')}"

    def request(self, method, path, *, token=None, json=None, params=None, headers=None, timeout=None):
        merged = {"Accept": "application/json"}
        if token:
            merged["Authorization"] = f"Bearer {token}"
        if self.csrf and not token and method.upper() in {"POST", "PUT", "PATCH", "DELETE"}:
            merged["X-CSRFToken"] = self.csrf
        merged.update(headers or {})
        return self.session.request(
            method.upper(),
            self.url(path),
            json=json,
            params=params,
            headers=merged,
            timeout=timeout or self.timeout,
            allow_redirects=False,
        )

    def get(self, path, **kw):
        return self.request("GET", path, **kw)

    def post(self, path, **kw):
        return self.request("POST", path, **kw)

    def patch(self, path, **kw):
        return self.request("PATCH", path, **kw)

    def delete(self, path, **kw):
        return self.request("DELETE", path, **kw)

    # --- autentikasi -------------------------------------------------
    def login(self, email, password, client=None, device_name="qa-automation"):
        payload = {"email": email, "password": password}
        if client:
            payload["client"] = client
        if client != "web":
            payload["device_name"] = device_name
        return self.post("/auth/login", json=payload)

    def token_for(self, email, password, client=None) -> str:
        response = self.login(email, password, client=client)
        if response.status_code != 200:
            try:
                detail = response.json()
            except ValueError:
                detail = response.text[:300]
            raise AssertionError(
                f"login gagal untuk klien '{client}': HTTP {response.status_code}; "
                f"detail={detail}"
            )
        return response.json()["token"]

    def web_login(self, email, password) -> requests.Response:
        """Login sesi web (cookie + CSRF), sama seperti dashboard."""
        self.csrf = self.get("/auth/session").json()["csrf_token"]
        response = self.login(email, password, client="web")
        if response.status_code == 200:
            self.csrf = response.json().get("csrf_token", self.csrf)
        return response


def auth(token: str) -> dict:
    return {"token": token}
