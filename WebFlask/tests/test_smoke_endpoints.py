from conftest import login


def test_web_loader_endpoints(client):
    assert login(client).status_code == 200
    for path in (
        "/api/v1/dashboard/summary",
        "/api/v1/transactions",
        "/api/v1/transactions/meta",
        "/api/v1/stocks?per_page=25",
        "/api/v1/stocks/movements?per_page=12",
        "/api/v1/stocks/summary",
        "/api/v1/outlets",
        "/api/v1/products?is_active=1&per_page=100",
        "/api/v1/users",
    ):
        response = client.get(path)
        assert response.status_code == 200, path


def test_web_api_is_gone(client):
    response = client.get("/web-api/dashboard")
    assert response.status_code == 410
    assert "/api/v1" in response.get_json()["message"]
