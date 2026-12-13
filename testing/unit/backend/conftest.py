"""Fixture tes unit backend: aplikasi WebFlask sungguhan di SQLite memori (tanpa jaringan).

Tidak mengubah WebFlask/tests. Aplikasi diimpor dari folder WebFlask/ pada root proyek.
"""
from __future__ import annotations

import sys
from datetime import datetime
from pathlib import Path

import pytest

from common.safety import blocked

WEBFLASK = Path(__file__).resolve().parents[3] / "WebFlask"


@pytest.fixture(scope="session")
def flask_app():
    if not (WEBFLASK / "app").is_dir():
        blocked(f"Folder WebFlask/app tidak ditemukan di {WEBFLASK}. Salin folder testing/ ke root proyek MyVentory.")
    sys.path.insert(0, str(WEBFLASK))
    try:
        from app import create_app
        from app.config import Config
    except ImportError as exc:
        blocked(f"Dependensi WebFlask belum terpasang ({exc.name}). Jalankan: pip install -r unit/backend/requirements.txt")

    class UnitConfig(Config):
        TESTING = True
        RATELIMIT_ENABLED = False
        FCM_ENABLED = False
        SQLALCHEMY_DATABASE_URI = "sqlite:///:memory:"

    return create_app(UnitConfig)


@pytest.fixture()
def db_ctx(flask_app):
    """Konteks aplikasi dengan database kosong untuk setiap tes."""
    from app.extensions import db

    with flask_app.app_context():
        db.drop_all()
        db.create_all()
        yield db
        db.session.remove()


@pytest.fixture()
def world(db_ctx):
    """Data minimal: dua outlet dan dua produk (harga 10.000 dan 15.000)."""
    from app.models import Outlet, Product

    now = datetime.utcnow()
    outlet_a = Outlet(code="SHOP001", name="Outlet A", created_at=now, updated_at=now)
    outlet_b = Outlet(code="SHOP002", name="Outlet B", created_at=now, updated_at=now)

    def product(sku, name, price):
        return Product(sku=sku, name=name, unit="pcs", sell_price=price, buy_price=price * 0.7, is_active=True,
                       created_at=now, updated_at=now)

    kopi, teh = product("P001", "Kopi Uji", 10000), product("P002", "Teh Uji", 15000)
    db_ctx.session.add_all([outlet_a, outlet_b, kopi, teh])
    db_ctx.session.commit()

    class World:
        pass

    w = World()
    w.db, w.outlet_a, w.outlet_b, w.kopi, w.teh = db_ctx, outlet_a, outlet_b, kopi, teh
    return w
