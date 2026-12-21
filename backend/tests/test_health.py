"""Foundation tests for API health, discovery, and JSON error handling."""


def test_api_index_returns_metadata(client):
    response = client.get("/api/v1/")
    assert response.status_code == 200
    payload = response.get_json()
    assert payload["success"] is True
    assert payload["data"]["app"] == "CampusSync"
    assert payload["data"]["version"] == "v1"


def test_health_endpoint_reports_database_status(client):
    response = client.get("/api/v1/health")
    assert response.status_code == 200
    payload = response.get_json()
    assert payload["success"] is True
    assert payload["data"]["status"] == "healthy"
    assert payload["data"]["database"]["connected"] is True
    assert payload["data"]["database"]["dialect"] == "sqlite"


def test_not_found_returns_structured_json(client):
    response = client.get("/api/v1/does-not-exist")
    assert response.status_code == 404
    payload = response.get_json()
    assert payload["success"] is False
    assert payload["error"]["code"] == "NOT_FOUND"
    assert "message" in payload["error"]


def test_method_not_allowed_returns_structured_json(client):
    response = client.post("/api/v1/health")
    assert response.status_code == 405
    payload = response.get_json()
    assert payload["success"] is False
    assert payload["error"]["code"] == "METHOD_NOT_ALLOWED"
