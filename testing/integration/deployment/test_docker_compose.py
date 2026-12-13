"""Integrasi deployment: konfigurasi Docker Compose, seeding, persistensi, dan eksposur layanan.

TC-DOCKER-* dan TC-SEC-002 memerlukan Docker CLI di komputer penguji dan stack QA
(testing/docker-compose.qa.yml). Tes yang me-restart stack bersifat destruktif dan dijaga.
"""
from __future__ import annotations

import json

import pytest

from common.settings import settings

pytestmark = pytest.mark.needs_docker


def _ps(compose):
    out = compose("ps", "--format", "json", "--all").stdout.strip()
    rows = [json.loads(line) for line in out.splitlines() if line.strip().startswith("{")] if out and not out.startswith("[") else json.loads(out or "[]")
    return {row["Service"]: row for row in rows}


def _inspect(compose, service):
    container = compose("ps", "-q", service).stdout.strip().splitlines()[0]
    import subprocess
    data = subprocess.run(["docker", "inspect", container], capture_output=True, text=True, check=True).stdout
    return json.loads(data)[0]


@pytest.mark.tc("TC-DOCKER-001")
def test_services_start_with_db_healthy_before_web(compose, base_config):
    """db, web, api berjalan; web menunggu db sehat (depends_on service_healthy) dan db mulai lebih dulu."""
    condition = base_config["services"]["web"]["depends_on"]["db"]["condition"]
    assert condition == "service_healthy"
    state = _ps(compose)
    assert {"db", "web", "api"} <= set(state), f"service tidak lengkap: {sorted(state)}"
    assert all(state[s]["State"] == "running" for s in ("db", "web", "api"))
    db, web = _inspect(compose, "db"), _inspect(compose, "web")
    assert db["State"]["Health"]["Status"] == "healthy"
    assert db["State"]["StartedAt"] <= web["State"]["StartedAt"], "web dimulai sebelum db"


@pytest.mark.tc("TC-DOCKER-002")
def test_port_exposure_matches_design(compose, base_config):
    """Compose dasar: web dipublikasikan ke 8080, DB ke 5432, API tanpa port publik; dari host ML API dasar tidak terbuka."""
    services = base_config["services"]
    web_ports = {(int(p["published"]), p["target"]) for p in services["web"]["ports"]}
    db_ports = {(int(p["published"]), p["target"]) for p in services["db"]["ports"]}
    assert (8080, 8000) in web_ports and (5432, 5432) in db_ports
    assert not services["api"].get("ports"), "service api tidak boleh punya port publik pada compose dasar"
    # Jangan memeriksa socket host di sini: stack QA memang sengaja memublikasikan
    # ML API pada QA_API_PORT agar suite API dapat mengaksesnya. Kontrak compose dasar
    # sudah diverifikasi langsung dari hasil `docker compose config` di atas.


@pytest.mark.tc("TC-SEC-002")
def test_ml_api_reachable_only_inside_compose_network(compose, base_config):
    """API tanpa port publik di compose dasar; dari container web, api:8000 dapat dijangkau lewat nama layanan."""
    assert not base_config["services"]["api"].get("ports")
    script = "import urllib.request,sys; r=urllib.request.urlopen('http://api:8000/api/v1/health', timeout=8); sys.exit(0 if r.status==200 else 1)"
    result = compose("exec", "-T", "web", "python", "-c", script, check=False)
    assert result.returncode == 0, f"web tidak dapat menjangkau api:8000 ({result.stderr.strip()[:200]})"


@pytest.mark.tc("TC-DOCKER-003")
@pytest.mark.destructive
def test_seed_runs_once_and_restart_does_not_duplicate(compose, query, backend, wait_for):
    """Restart container web tanpa hapus volume: jumlah transaksi/produk/outlet tidak berubah."""
    tables = ("transactions", "products", "outlets", "stocks")
    before = {t: query(f"SELECT count(*) FROM {t}")[0][0] for t in tables}
    assert before["transactions"] > 0, "seed belum berjalan"
    compose("restart", "web")
    assert wait_for(lambda: backend.get("/health").status_code == 200, 120), "web tidak pulih setelah restart"
    assert {t: query(f"SELECT count(*) FROM {t}")[0][0] for t in tables} == before


@pytest.mark.tc("TC-DOCKER-004")
@pytest.mark.destructive
def test_data_survives_down_and_up_without_volume_removal(compose, backend, admin_token, qa_product, wait_for):
    """docker compose down lalu up (tanpa -v): produk uji yang disimpan tetap ada."""
    product = qa_product(stock=3)
    compose("down", timeout=180)
    compose("up", "-d", timeout=300)
    assert wait_for(lambda: backend.get("/health").status_code == 200, 180), "backend tidak pulih setelah up"
    token = backend.token_for(settings.admin_email, settings.admin_password)
    assert backend.get(f"/products/{product['id']}", token=token).status_code == 200, "data hilang setelah down/up biasa"
