def auth_headers(client, email: str, password: str = "password123") -> dict[str, str]:
    response = client.post("/api/auth/login", json={"email": email, "password": password})
    assert response.status_code == 200
    token = response.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def test_metrics_requires_provider_role(client):
    customer_payload = {
        "email": "metrics-customer@test.dev",
        "full_name": "Metrics Customer",
        "password": "password123",
        "role": "customer",
        "location": "Yaba, Lagos",
    }
    assert client.post("/api/auth/register", json=customer_payload).status_code == 201
    customer_headers = auth_headers(client, customer_payload["email"])

    response = client.get("/api/metrics/overview", headers=customer_headers)
    assert response.status_code == 403


def test_metrics_overview_returns_expected_counts(client):
    provider_payload = {
        "email": "metrics-provider@test.dev",
        "full_name": "Metrics Provider",
        "password": "password123",
        "role": "provider",
        "location": "Ikeja, Lagos",
    }
    customer_payload = {
        "email": "metrics-customer2@test.dev",
        "full_name": "Metrics Customer 2",
        "password": "password123",
        "role": "customer",
        "location": "Yaba, Lagos",
    }
    assert client.post("/api/auth/register", json=provider_payload).status_code == 201
    assert client.post("/api/auth/register", json=customer_payload).status_code == 201

    provider_headers = auth_headers(client, provider_payload["email"])
    customer_headers = auth_headers(client, customer_payload["email"])

    service_payload = {
        "category": "electrician",
        "title": "Metrics Test Service",
        "description": "Service used to validate metrics endpoint outputs.",
        "location": "Ikeja, Lagos",
    }
    create_service = client.post("/api/services", json=service_payload, headers=provider_headers)
    assert create_service.status_code == 200
    service_id = create_service.json()["id"]

    first_booking = client.post(
        "/api/bookings",
        json={
            "service_id": service_id,
            "requested_date": "2026-02-25",
            "note": "First booking",
            "location": "Yaba, Lagos",
        },
        headers=customer_headers,
    )
    assert first_booking.status_code == 200
    first_booking_id = first_booking.json()["id"]

    second_booking = client.post(
        "/api/bookings",
        json={
            "service_id": service_id,
            "requested_date": "2026-02-26",
            "note": "Second booking",
            "location": "Yaba, Lagos",
        },
        headers=customer_headers,
    )
    assert second_booking.status_code == 200
    second_booking_id = second_booking.json()["id"]

    assert (
        client.patch(
            f"/api/bookings/{first_booking_id}/status",
            json={"status": "accepted"},
            headers=provider_headers,
        ).status_code
        == 200
    )
    assert (
        client.patch(
            f"/api/bookings/{second_booking_id}/status",
            json={"status": "rejected"},
            headers=provider_headers,
        ).status_code
        == 200
    )

    metrics_response = client.get("/api/metrics/overview", headers=provider_headers)
    assert metrics_response.status_code == 200
    payload = metrics_response.json()

    assert payload["users"]["total"] == 2
    assert payload["users"]["customers"] == 1
    assert payload["users"]["providers"] == 1
    assert payload["services"]["total"] == 1
    assert payload["bookings"]["total"] == 2
    assert payload["bookings"]["pending"] == 0
    assert payload["bookings"]["accepted"] == 1
    assert payload["bookings"]["rejected"] == 1
    assert payload["bookings"]["acceptance_rate_percent"] == 50.0
    assert payload["bookings"]["rejection_rate_percent"] == 50.0


def test_metrics_trends_returns_shape(client):
    provider_payload = {
        "email": "metrics-trends-provider@test.dev",
        "full_name": "Metrics Trends Provider",
        "password": "password123",
        "role": "provider",
        "location": "Ikeja, Lagos",
    }
    customer_payload = {
        "email": "metrics-trends-customer@test.dev",
        "full_name": "Metrics Trends Customer",
        "password": "password123",
        "role": "customer",
        "location": "Yaba, Lagos",
    }
    assert client.post("/api/auth/register", json=provider_payload).status_code == 201
    assert client.post("/api/auth/register", json=customer_payload).status_code == 201
    provider_headers = auth_headers(client, provider_payload["email"])
    customer_headers = auth_headers(client, customer_payload["email"])

    service = client.post(
        "/api/services",
        json={
            "category": "electrician",
            "title": "Metrics Trend Service",
            "description": "Service for trends endpoint coverage.",
            "location": "Ikeja, Lagos",
        },
        headers=provider_headers,
    )
    assert service.status_code == 200

    booking = client.post(
        "/api/bookings",
        json={
            "service_id": service.json()["id"],
            "requested_date": "2026-03-02",
            "note": "Trend booking",
            "location": "Yaba, Lagos",
        },
        headers=customer_headers,
    )
    assert booking.status_code == 200

    update = client.patch(
        f"/api/bookings/{booking.json()['id']}/status",
        json={"status": "accepted"},
        headers=provider_headers,
    )
    assert update.status_code == 200

    trends = client.get("/api/metrics/trends?days=7", headers=provider_headers)
    assert trends.status_code == 200
    payload = trends.json()
    assert payload["window_days"] == 7
    assert isinstance(payload["bookings_by_day"], list)
    assert isinstance(payload["accepted_by_day"], list)
