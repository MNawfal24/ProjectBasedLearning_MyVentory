from datetime import datetime, timezone
from pathlib import Path
import tempfile

import pytest
from passlib.hash import bcrypt

from app import create_app
from app.config import Config
from app.extensions import db
from app.models import Outlet, Product, Stock, User

TEST_DB_PATH = Path(tempfile.gettempdir()) / "myventory_test.db"


class TestConfig(Config):
    RATELIMIT_ENABLED = False
    SQLALCHEMY_DATABASE_URI = f"sqlite:///{TEST_DB_PATH.as_posix()}"


@pytest.fixture(scope="session")
def app():
    application = create_app(TestConfig)
    with application.app_context():
        db.drop_all()
        db.create_all()
        now = datetime.now(timezone.utc).replace(tzinfo=None)
        outlet = Outlet(code="SHOP001", name="SHOP001", created_at=now, updated_at=now)
        second = Outlet(code="SHOP002", name="SHOP002", created_at=now, updated_at=now)
        product = Product(
            sku="P001",
            name="Test Coffee",
            unit="pcs",
            sell_price=10000,
            buy_price=7000,
            is_active=True,
            created_at=now,
            updated_at=now,
        )
        db.session.add_all(
            [
                outlet,
                second,
                product,
                User(
                    name="Admin",
                    email="admin@myventory.com",
                    password=bcrypt.using(rounds=4).hash("admin123"),
                    role=User.ROLE_ADMIN,
                    created_at=now,
                    updated_at=now,
                ),
                User(
                    name="Mobile",
                    email="mobile@myventory.com",
                    password=bcrypt.using(rounds=4).hash("mobile123"),
                    role=User.ROLE_USER,
                    created_at=now,
                    updated_at=now,
                ),
            ]
        )
        db.session.flush()
        db.session.add_all(
            [
                Stock(outlet_id=outlet.id, product_id=product.id, quantity=10, min_quantity=3),
                Stock(outlet_id=second.id, product_id=product.id, quantity=4, min_quantity=2),
            ]
        )
        db.session.commit()
    yield application


@pytest.fixture()
def client(app):
    return app.test_client()


def csrf_token(client, base_url="http://localhost:8080"):
    response = client.get("/api/v1/auth/session", base_url=base_url)
    return response.get_json()["csrf_token"]


def login(client, email="admin@myventory.com", password="admin123", base_url="http://localhost:8080"):
    token = csrf_token(client, base_url)
    return client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": password, "client": "web"},
        headers={"X-CSRFToken": token},
        base_url=base_url,
    )
