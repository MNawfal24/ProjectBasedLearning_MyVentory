from conftest import csrf_token, login


def test_session_is_guest_with_csrf(client):
    response = client.get("/web-api/session")
    assert response.status_code == 200
    payload = response.get_json()
    assert payload["authUser"] is None
    assert payload["csrf_token"]


def test_login_requires_csrf(client):
    response = client.post("/web-api/login", json={"email": "admin@myventory.com", "password": "admin123"})
    assert response.status_code == 400


def test_login_rejects_non_admin(client):
    response = login(client, email="mobile@myventory.com", password="mobile123")
    assert response.status_code == 422
    assert "errors" in response.get_json()


def test_admin_session_and_dashboard(client):
    assert login(client).status_code == 200
    session = client.get("/web-api/session").get_json()
    assert session["authUser"]["email"] == "admin@myventory.com"
    dashboard = client.get("/web-api/dashboard")
    assert dashboard.status_code == 200
    payload = dashboard.get_json()
    assert payload["filters"]["days"] == 30
    assert [outlet["code"] for outlet in payload["outlets"]] == ["SHOP001"]


def test_logout_clears_session(client):
    login(client)
    token = csrf_token(client)
    response = client.post("/web-api/logout", headers={"X-CSRFToken": token})
    assert response.status_code == 200
    assert client.get("/web-api/session").get_json()["authUser"] is None


def test_api_login_issues_token(client):
    response = client.post("/api/v1/auth/login", json={"email": "admin@myventory.com", "password": "admin123"})
    assert response.status_code == 200
    token = response.get_json()["token"]
    products = client.get("/api/v1/products", headers={"Authorization": f"Bearer {token}"})
    assert products.status_code == 200
    assert products.get_json()["meta"]["total"] == 1

def test_non_admin_session_cannot_read_dashboard(app, client):
    with app.app_context():
        from app.models import User
        user_id = User.query.filter_by(email="mobile@myventory.com").one().id
    with client.session_transaction() as session:
        session["_user_id"] = str(user_id)
        session["_fresh"] = True
    assert client.get("/web-api/dashboard").status_code == 401
