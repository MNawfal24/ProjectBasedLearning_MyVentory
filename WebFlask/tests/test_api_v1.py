from unittest.mock import patch

from conftest import csrf_token, login

from app.models import Outlet, Product


def test_session_is_guest_with_csrf(client):
    response = client.get("/api/v1/auth/session")
    payload = response.get_json()
    assert response.status_code == 200
    assert payload["authUser"] is None
    assert payload["csrf_token"]


def test_login_requires_csrf(client):
    response = client.post(
        "/api/v1/auth/login",
        json={"email": "admin@myventory.com", "password": "admin123", "client": "web"},
    )
    assert response.status_code == 400


def test_login_rejects_non_admin(client):
    response = login(client, email="mobile@myventory.com", password="mobile123")
    assert response.status_code == 422
    assert "errors" in response.get_json()


def test_admin_session_and_dashboard(client):
    assert login(client).status_code == 200
    session = client.get("/api/v1/auth/session").get_json()
    assert session["authUser"]["email"] == "admin@myventory.com"
    dashboard = client.get("/api/v1/dashboard/summary")
    assert dashboard.status_code == 200
    payload = dashboard.get_json()
    assert payload["filters"]["days"] == 30
    assert payload["filters"]["outlet_id"] is None
    assert [outlet["code"] for outlet in payload["outlets"]] == ["SHOP001", "SHOP002"]


def test_logout_clears_session(client):
    login(client)
    token = csrf_token(client)
    response = client.post("/api/v1/auth/logout", headers={"X-CSRFToken": token})
    assert response.status_code == 200
    assert client.get("/api/v1/auth/session").get_json()["authUser"] is None


def test_session_mutations_require_csrf(client):
    login(client)
    response = client.post(
        "/api/v1/products",
        json={"name": "No CSRF", "unit": "pcs", "sell_price": 1000},
    )
    assert response.status_code == 400


def test_mobile_products_aggregate_and_selected_outlet(app, client):
    token = client.post(
        "/api/v1/auth/login",
        json={"email": "mobile@myventory.com", "password": "mobile123", "client": "mobile"},
    ).get_json()["token"]
    headers = {"Authorization": f"Bearer {token}"}

    aggregated = client.get("/api/v1/products?outlet_id=all", headers=headers).get_json()["data"][0]
    assert aggregated["outlet_id"] is None
    assert aggregated["stock"] == 14.0
    assert aggregated["min_stock"] == 5.0

    with app.app_context():
        outlet_id = Outlet.query.filter_by(code="SHOP001").one().id
    scoped = client.get(f"/api/v1/products?outlet_id={outlet_id}", headers=headers).get_json()["data"][0]
    assert scoped["outlet_id"] == outlet_id
    assert scoped["stock"] == 10.0


def test_mobile_writes_with_bearer_skip_csrf(app, client):
    token = client.post(
        "/api/v1/auth/login",
        json={"email": "mobile@myventory.com", "password": "mobile123", "client": "mobile"},
    ).get_json()["token"]
    with app.app_context():
        outlet_id = Outlet.query.filter_by(code="SHOP001").one().id
        product_id = Product.query.filter_by(sku="P001").one().id
    response = client.post(
        "/api/v1/stocks/movements",
        json={"outlet_id": outlet_id, "product_id": product_id, "type": "in", "quantity": 3},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert response.status_code == 201


def test_api_login_issues_admin_token(client):
    response = client.post("/api/v1/auth/login", json={"email": "admin@myventory.com", "password": "admin123"})
    assert response.status_code == 200
    token = response.get_json()["token"]
    products = client.get("/api/v1/products", headers={"Authorization": f"Bearer {token}"})
    assert products.status_code == 200
    assert products.get_json()["meta"]["total"] == 1


def test_mobile_sales_forecast_supports_global_and_selected_outlet(app, client):
    token = client.post(
        "/api/v1/auth/login",
        json={"email": "mobile@myventory.com", "password": "mobile123", "client": "mobile"},
    ).get_json()["token"]
    headers = {"Authorization": f"Bearer {token}"}
    with app.app_context():
        outlet_id = Outlet.query.filter_by(code="SHOP001").one().id

    expected_outlet = None

    class MlResponse:
        status_code = 200

        def json(self):
            return {"outlet": expected_outlet, "predictions": [], "summary": {}}

    with patch("app.api_v1.MlClient.post", return_value=MlResponse()) as post:
        assert client.get("/api/v1/predictions/sales-forecast?horizon_days=7", headers=headers).status_code == 200
        assert post.call_args.args[-2:] == ("/sales-forecast", {"outlet": None, "horizon_days": 7})

        expected_outlet = "SHOP001"
        assert (
            client.get(f"/api/v1/predictions/sales-forecast?outlet_id={outlet_id}&horizon_days=7", headers=headers).status_code
            == 200
        )
        assert post.call_args.args[-2:] == ("/sales-forecast", {"outlet": "SHOP001", "horizon_days": 7})


def test_non_admin_session_cannot_read_dashboard(app, client):
    from app.models import User

    with app.app_context():
        user_id = User.query.filter_by(email="mobile@myventory.com").one().id
    with client.session_transaction() as session:
        session["_user_id"] = str(user_id)
        session["_fresh"] = True
    assert client.get("/api/v1/dashboard/summary").status_code == 403


def test_admin_can_update_and_delete_user(client):
    assert login(client).status_code == 200
    token = csrf_token(client)
    created = client.post(
        "/api/v1/users",
        json={"name": "Temp", "email": "temp@myventory.com", "password": "temp1234"},
        headers={"X-CSRFToken": token},
    )
    assert created.status_code == 201
    temp = next(user for user in client.get("/api/v1/users").get_json()["data"] if user["email"] == "temp@myventory.com")

    updated = client.patch(
        f"/api/v1/users/{temp['id']}",
        json={"name": "Temp Baru", "email": "temp2@myventory.com"},
        headers={"X-CSRFToken": token},
    )
    assert updated.status_code == 200
    assert any(
        user["email"] == "temp2@myventory.com" and user["name"] == "Temp Baru"
        for user in client.get("/api/v1/users").get_json()["data"]
    )

    deleted = client.delete(f"/api/v1/users/{temp['id']}", headers={"X-CSRFToken": token})
    assert deleted.status_code == 200
    assert all(user["id"] != temp["id"] for user in client.get("/api/v1/users").get_json()["data"])


def test_admin_cannot_delete_self(client):
    assert login(client).status_code == 200
    token = csrf_token(client)
    admin = next(user for user in client.get("/api/v1/users").get_json()["data"] if user["email"] == "admin@myventory.com")
    response = client.delete(f"/api/v1/users/{admin['id']}", headers={"X-CSRFToken": token})
    assert response.status_code == 422

def test_movement_date_filters_reject_invalid_values(client):
    token = client.post(
        "/api/v1/auth/login",
        json={"email": "mobile@myventory.com", "password": "mobile123", "client": "mobile"},
    ).get_json()["token"]
    headers = {"Authorization": f"Bearer {token}"}

    for field in ("from", "to"):
        response = client.get(f"/api/v1/stocks/movements?{field}=not-a-date", headers=headers)
        assert response.status_code == 422
        assert field in response.get_json()["errors"]

    assert client.get("/api/v1/stocks/movements?from=2020-01-01&to=2020-12-31", headers=headers).status_code == 200


def test_movement_rejects_invalid_occurred_at(app, client):
    token = client.post(
        "/api/v1/auth/login",
        json={"email": "mobile@myventory.com", "password": "mobile123", "client": "mobile"},
    ).get_json()["token"]
    with app.app_context():
        outlet_id = Outlet.query.filter_by(code="SHOP001").one().id
        product_id = Product.query.filter_by(sku="P001").one().id
    response = client.post(
        "/api/v1/stocks/movements",
        json={
            "outlet_id": outlet_id,
            "product_id": product_id,
            "type": "in",
            "quantity": 1,
            "occurred_at": "not-a-date",
        },
        headers={"Authorization": f"Bearer {token}"},
    )
    assert response.status_code == 422
    assert "occurred_at" in response.get_json()["errors"]
