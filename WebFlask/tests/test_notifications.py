from datetime import datetime, timezone
from itertools import count

from app.extensions import db
from app.models import Notification, Outlet, Product, PushDevice, Stock, User
from app.services.stock_ledger import StockLedger

COUNTER = count(1)


def _mobile_token(client):
    return client.post(
        "/api/v1/auth/login",
        json={"email": "mobile@myventory.com", "password": "mobile123", "client": "mobile"},
    ).get_json()["token"]


def _admin_token(client):
    return client.post(
        "/api/v1/auth/login",
        json={"email": "admin@myventory.com", "password": "admin123"},
    ).get_json()["token"]


def _headers(token):
    return {"Authorization": f"Bearer {token}"}


def _make_stock(app, quantity=10, minimum=3):
    number = next(COUNTER)
    with app.app_context():
        now = datetime.now(timezone.utc).replace(tzinfo=None)
        outlet = Outlet(code=f"NT{number}", name=f"Outlet {number}", created_at=now, updated_at=now)
        product = Product(
            sku=f"NP{number}",
            name=f"Product {number}",
            unit="pcs",
            sell_price=1000,
            buy_price=500,
            is_active=True,
            created_at=now,
            updated_at=now,
        )
        db.session.add_all([outlet, product])
        db.session.flush()
        ledger = StockLedger()
        ledger.record(outlet, product, "in", quantity)
        ledger.set_minimum(outlet, product, minimum)
        db.session.commit()
        stock = Stock.query.filter_by(outlet_id=outlet.id, product_id=product.id).one()
        return outlet.id, product.id, stock.id


def _notification_count(app, product_id, type_=None):
    with app.app_context():
        query = Notification.query.filter(Notification.product_id == product_id)
        if type_ is not None:
            query = query.filter(Notification.type == type_)
        return query.count()


def test_mobile_registers_and_removes_a_push_device(app, client):
    token = _mobile_token(client)
    device = f"device-{next(COUNTER)}"

    created = client.post(
        "/api/v1/push-devices",
        json={"token": device, "platform": "android", "device_name": "Test Phone"},
        headers=_headers(token),
    )
    assert created.status_code == 201
    assert created.get_json()["data"]["platform"] == "android"

    updated = client.post(
        "/api/v1/push-devices",
        json={"token": device, "platform": "android"},
        headers=_headers(token),
    )
    assert updated.status_code == 200

    removed = client.delete(
        "/api/v1/push-devices", json={"token": device}, headers=_headers(token)
    )
    assert removed.status_code == 200
    with app.app_context():
        assert PushDevice.query.filter_by(token=device).first() is None


def test_custom_notification_requires_admin(app, client):
    staff = _mobile_token(client)
    response = client.post(
        "/api/v1/notifications",
        json={"title": "Halo", "body": "Pesan", "target_type": "all"},
        headers=_headers(staff),
    )
    assert response.status_code == 403


def test_custom_notification_targets_all_and_one_user(app, client):
    staff = _mobile_token(client)
    admin = _admin_token(client)
    with app.app_context():
        staff_user = User.query.filter_by(email="mobile@myventory.com").one()
        staff_id = staff_user.id

    device = f"device-{next(COUNTER)}"
    client.post(
        "/api/v1/push-devices",
        json={"token": device, "platform": "android"},
        headers=_headers(staff),
    )

    all_response = client.post(
        "/api/v1/notifications",
        json={"title": "Promo", "body": "Diskon hari ini.", "target_type": "all"},
        headers=_headers(admin),
    )
    assert all_response.status_code == 201
    assert all_response.get_json()["delivery"]["targeted"] >= 1

    user_response = client.post(
        "/api/v1/notifications",
        json={
            "title": "Khusus",
            "body": "Pesan untuk satu staf.",
            "target_type": "user",
            "user_id": staff_id,
        },
        headers=_headers(admin),
    )
    assert user_response.status_code == 201
    assert user_response.get_json()["data"]["target_user_id"] == staff_id

    listing = client.get("/api/v1/notifications?type=custom", headers=_headers(staff))
    assert listing.status_code == 200
    titles = [row["title"] for row in listing.get_json()["data"]]
    assert "Promo" in titles
    assert "Khusus" in titles


def test_stock_crossing_creates_low_and_out_notifications_once(app, client):
    token = _mobile_token(client)
    client.post(
        "/api/v1/push-devices",
        json={"token": f"device-{next(COUNTER)}", "platform": "android"},
        headers=_headers(token),
    )
    outlet_id, product_id, stock_id = _make_stock(app, quantity=10, minimum=3)

    client.patch(
        f"/api/v1/stocks/{stock_id}",
        json={"min_quantity": 5},
        headers=_headers(token),
    )
    first = client.post(
        "/api/v1/stocks/movements",
        json={"outlet_id": outlet_id, "product_id": product_id, "type": "out", "quantity": 5},
        headers=_headers(token),
    )
    assert first.status_code == 201
    assert _notification_count(app, product_id, Notification.TYPE_LOW_STOCK) == 1

    second = client.post(
        "/api/v1/stocks/movements",
        json={"outlet_id": outlet_id, "product_id": product_id, "type": "out", "quantity": 1},
        headers=_headers(token),
    )
    assert second.status_code == 201
    assert _notification_count(app, product_id, Notification.TYPE_LOW_STOCK) == 1

    third = client.post(
        "/api/v1/stocks/movements",
        json={"outlet_id": outlet_id, "product_id": product_id, "type": "out", "quantity": 4},
        headers=_headers(token),
    )
    assert third.status_code == 201
    assert _notification_count(app, product_id, Notification.TYPE_OUT_OF_STOCK) == 1


def test_raising_minimum_above_balance_creates_notification(app, client):
    token = _mobile_token(client)
    _outlet_id, product_id, stock_id = _make_stock(app, quantity=8, minimum=5)

    response = client.patch(
        f"/api/v1/stocks/{stock_id}",
        json={"min_quantity": 10},
        headers=_headers(token),
    )
    assert response.status_code == 200
    assert _notification_count(app, product_id, Notification.TYPE_LOW_STOCK) == 1


def test_unread_count_and_mark_all_read(app, client):
    staff = _mobile_token(client)
    admin = _admin_token(client)

    client.post(
        "/api/v1/notifications",
        json={"title": "Pesan baru", "body": "Baca saya.", "target_type": "all"},
        headers=_headers(admin),
    )

    listing = client.get("/api/v1/notifications", headers=_headers(staff)).get_json()
    assert listing["meta"]["unread"] >= 1
    unread_rows = [row for row in listing["data"] if row["is_read"] is False]
    assert unread_rows

    marked = client.post(
        "/api/v1/notifications/read",
        json={"all": True},
        headers=_headers(staff),
    )
    assert marked.status_code == 200
    assert marked.get_json()["unread"] == 0

    after = client.get("/api/v1/notifications", headers=_headers(staff)).get_json()
    assert after["meta"]["unread"] == 0
    assert all(row["is_read"] for row in after["data"])


def test_mark_specific_notification_read(app, client):
    staff = _mobile_token(client)
    admin = _admin_token(client)

    created = client.post(
        "/api/v1/notifications",
        json={"title": "Satu pesan", "body": "Pilih baca.", "target_type": "all"},
        headers=_headers(admin),
    ).get_json()["data"]

    response = client.post(
        "/api/v1/notifications/read",
        json={"ids": [created["id"]]},
        headers=_headers(staff),
    )
    assert response.status_code == 200

    listing = client.get("/api/v1/notifications", headers=_headers(staff)).get_json()
    row = next(item for item in listing["data"] if item["id"] == created["id"])
    assert row["is_read"] is True
