def test_request_id_is_returned_on_success(client):
    response = client.get("/health")
    assert response.status_code == 200
    assert "X-Request-ID" in response.headers
    assert response.headers["X-Request-ID"]


def test_request_id_passthrough_when_provided(client):
    request_id = "manual-request-id-123"
    response = client.get("/health", headers={"X-Request-ID": request_id})
    assert response.status_code == 200
    assert response.headers["X-Request-ID"] == request_id


def test_error_response_contains_request_id(client):
    payload = {
        "email": "outside-observability@test.dev",
        "full_name": "Outside Lagos",
        "password": "password123",
        "role": "customer",
        "location": "Abuja, FCT",
    }
    response = client.post("/api/auth/register", json=payload)
    assert response.status_code == 400
    body = response.json()
    assert "request_id" in body
    assert "detail" in body
    assert response.headers["X-Request-ID"] == body["request_id"]


def test_not_found_contains_request_id(client):
    response = client.get("/api/unknown-endpoint")
    assert response.status_code == 404
    body = response.json()
    assert "request_id" in body
    assert response.headers["X-Request-ID"] == body["request_id"]
