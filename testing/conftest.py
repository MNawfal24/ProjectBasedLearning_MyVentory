"""Fixture bersama. Dimuat untuk semua tes pytest di folder testing/."""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import time

import pytest
import requests

from common.client import Api
from common.data import Cleanup, qa_email, qa_name, random_password
from common.safety import blocked, destructive_problem, require_credentials, require_destructive
from common.settings import TESTING_ROOT, settings

pytest_plugins = ["reporting.pytest_reporter"]


# ---------------------------------------------------------------- guards
@pytest.fixture(autouse=True)
def _guards(request):
    if request.node.get_closest_marker("destructive"):
        problem = destructive_problem()
        if problem:
            blocked(problem)
    if request.node.get_closest_marker("needs_docker") and not shutil.which("docker"):
        blocked("Docker CLI tidak ditemukan di PATH komputer penguji.")


# ------------------------------------------------------------- basic clients
@pytest.fixture(scope="session")
def cfg():
    return settings


@pytest.fixture(scope="session")
def backend():
    return Api(settings.backend_url)


@pytest.fixture(scope="session")
def ml():
    return Api(settings.ml_api_url)


@pytest.fixture(scope="session")
def backend_up(backend):
    try:
        response = backend.get("/health", timeout=8)
    except requests.RequestException as exc:
        blocked(f"Backend tidak dapat dijangkau di {settings.backend_url} ({type(exc).__name__}).")
    if response.status_code != 200:
        blocked(f"GET /health backend mengembalikan HTTP {response.status_code}.")
    return True


@pytest.fixture(scope="session")
def ml_up(ml):
    try:
        response = ml.get("/health", timeout=8)
    except requests.RequestException as exc:
        blocked(f"ML API tidak dapat dijangkau di {settings.ml_api_url} ({type(exc).__name__}).")
    if response.status_code != 200:
        blocked(f"GET /health ML API mengembalikan HTTP {response.status_code}.")
    return True


@pytest.fixture(scope="session")
def ml_ready(ml, ml_up):
    response = ml.get("/ready", timeout=10)
    if response.status_code != 200 or "sales_forecast" not in response.json().get("ready_models", []):
        blocked("Model sales_forecast belum ready di ML API (cek /ready dan artefak).")
    return True


# ------------------------------------------------------------------- accounts
@pytest.fixture(scope="session")
def admin_token(backend, backend_up):
    require_credentials()
    return backend.token_for(settings.admin_email, settings.admin_password)


@pytest.fixture(scope="session")
def outlets(backend, admin_token):
    response = backend.get("/outlets", token=admin_token)
    assert response.status_code == 200
    data = response.json()["data"]
    assert data, "Tidak ada outlet. Pastikan seed berjalan (MYVENTORY_SEED=true)."
    return data


@pytest.fixture(scope="session")
def staff(request, backend, admin_token):
    """Akun staf QA: pakai kredensial yang valid, atau buat akun sementara bila belum ada."""
    if settings.has_staff:
        response = backend.login(settings.staff_email, settings.staff_password, client="mobile")
        if response.status_code == 200:
            token = response.json()["token"]
            me_response = backend.get("/auth/me", token=token)
            assert me_response.status_code == 200, (
                f"/auth/me gagal untuk akun staf QA: HTTP {me_response.status_code}"
            )
            me = me_response.json()["data"]
            return {
                "id": me["id"],
                "email": me["email"],
                "password": settings.staff_password,
                "token": token,
            }

        # Pada database QA baru, akun staf dari .env mungkin belum pernah dibuat.
        # Hanya kegagalan kredensial yang boleh memicu pembuatan akun sementara.
        try:
            errors = response.json().get("errors", {})
        except ValueError:
            errors = {}
        invalid_credentials = "Email atau password salah." in errors.get("email", [])
        if not (response.status_code == 422 and invalid_credentials):
            try:
                detail = response.json()
            except ValueError:
                detail = response.text[:300]
            raise AssertionError(
                f"akun staf QA tidak dapat digunakan: HTTP {response.status_code}; detail={detail}"
            )

    require_destructive()
    email, password = qa_email("staf"), random_password()
    created = backend.post(
        "/users",
        token=admin_token,
        json={"name": qa_name("staf"), "email": email, "password": password},
    )
    assert created.status_code == 201, (
        f"gagal membuat staf uji: HTTP {created.status_code} {created.text[:300]}"
    )
    user = created.json()["data"]
    request.addfinalizer(lambda: backend.delete(f"/users/{user['id']}", token=admin_token))
    token = backend.token_for(email, password, client="mobile")
    return {"id": user["id"], "email": email, "password": password, "token": token}


@pytest.fixture()
def cleanup():
    stack = Cleanup()
    yield stack
    stack.run()
    if stack.errors:
        raise AssertionError("Cleanup gagal: " + "; ".join(stack.errors))


@pytest.fixture()
def temp_staff(backend, admin_token, cleanup):
    """Pabrik akun staf sementara (dihapus otomatis, termasuk token-nya)."""
    require_destructive()

    def make():
        email, password = qa_email("staf"), random_password()
        response = backend.post("/users", token=admin_token, json={"name": qa_name("staf"), "email": email, "password": password})
        assert response.status_code == 201, f"HTTP {response.status_code}"
        user = response.json()["data"]
        cleanup.add(f"hapus user {user['id']}", lambda: backend.delete(f"/users/{user['id']}", token=admin_token))
        return {"id": user["id"], "email": email, "password": password}

    return make


@pytest.fixture()
def qa_product(backend, admin_token, outlets, cleanup):
    """Pabrik produk QA berawalan QA-<run>; di-soft-delete saat cleanup."""
    require_destructive()

    def make(**overrides):
        payload = {
            "name": qa_name("produk"), "unit": "pcs", "sell_price": 10000, "buy_price": 7000,
            "category": "QA", "outlet_id": outlets[0]["id"], "stock": 20, "min_stock": 5,
        }
        payload.update(overrides)
        response = backend.post("/products", token=admin_token, json=payload)
        assert response.status_code == 201, f"gagal membuat produk uji: HTTP {response.status_code} {response.text[:200]}"
        product = response.json()["data"]
        cleanup.add(f"hapus produk {product['id']}", lambda: backend.delete(f"/products/{product['id']}", token=admin_token))
        return product

    return make


def auth_header(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}


# ------------------------------------------------------------ Docker Compose (stack QA)
@pytest.fixture(scope="session")
def compose_cmd():
    """Perintah dasar docker compose untuk stack QA (project, env-file, dan file override)."""
    if not shutil.which("docker"):
        blocked("Docker CLI tidak ditemukan di PATH komputer penguji.")
    cmd = ["docker", "compose", "-p", settings.compose_project]
    env_file = TESTING_ROOT / ".env"
    if env_file.exists():
        cmd += ["--env-file", str(env_file)]
    for file in settings.compose_files:
        cmd += ["-f", file]
    return cmd


@pytest.fixture(scope="session")
def compose(compose_cmd):
    def run(*args, check=True, timeout=300, base_only=False):
        cmd = compose_cmd
        run_env = None
        if base_only:  # konfigurasi dasar deterministik, tanpa override QA atau .env proyek
            base_env_file = TESTING_ROOT / "docker-compose.base.env"
            cmd = [
                "docker", "compose", "--env-file", str(base_env_file),
                "-f", settings.compose_files[0],
            ]
            run_env = os.environ.copy()
            for key in ("WEB_PORT", "DB_PORT_FORWARD", "DB_DATABASE", "DB_USERNAME", "DB_PASSWORD"):
                run_env.pop(key, None)
        result = subprocess.run(
            cmd + list(args), cwd=settings.compose_dir, capture_output=True,
            text=True, timeout=timeout, env=run_env,
        )
        if check and result.returncode != 0:
            raise AssertionError(f"docker compose {' '.join(args)} gagal: {result.stderr.strip()[:400]}")
        return result

    return run


@pytest.fixture(scope="session")
def wait_for():
    def wait(predicate, timeout=120, interval=3):
        end = time.time() + timeout
        while time.time() < end:
            try:
                if predicate():
                    return True
            except Exception:  # noqa: BLE001
                pass
            time.sleep(interval)
        return False

    return wait


@pytest.fixture(scope="session")
def base_config(compose):
    """Konfigurasi compose dasar (tanpa override QA) dalam bentuk JSON."""
    result = compose("config", "--format", "json", base_only=True, check=False)
    if result.returncode != 0:
        blocked(f"docker compose config gagal: {result.stderr.strip()[:300]}")
    return json.loads(result.stdout)
