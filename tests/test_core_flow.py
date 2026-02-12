from app.core.config import settings


def auth_headers(client, email: str, password: str = "password123") -> dict[str, str]:
    response = client.post("/api/auth/login", json={"email": email, "password": password})
    assert response.status_code == 200
    token = response.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def test_end_to_end_customer_provider_booking_flow(client):
    provider_payload = {
        "email": "provider@test.dev",
        "full_name": "Provider One",
        "password": "password123",
        "role": "provider",
        "location": "Ikeja, Lagos",
    }
    customer_payload = {
        "email": "customer@test.dev",
        "full_name": "Customer One",
        "password": "password123",
        "role": "customer",
        "location": "Yaba, Lagos",
    }

    provider_register = client.post("/api/auth/register", json=provider_payload)
    assert provider_register.status_code == 201

    customer_register = client.post("/api/auth/register", json=customer_payload)
    assert customer_register.status_code == 201

    provider_headers = auth_headers(client, provider_payload["email"])
    customer_headers = auth_headers(client, customer_payload["email"])

    service_payload = {
        "category": "electrician",
        "title": "Socket Repair",
        "description": "Fixing bad sockets and minor home wiring faults.",
        "location": "Ikeja, Lagos",
    }
    create_service = client.post("/api/services", json=service_payload, headers=provider_headers)
    assert create_service.status_code == 200
    service_id = create_service.json()["id"]

    list_services = client.get("/api/services")
    assert list_services.status_code == 200
    assert len(list_services.json()) == 1

    booking_payload = {
        "service_id": service_id,
        "requested_date": "2026-02-20",
        "note": "Need it done before weekend.",
        "location": "Yaba, Lagos",
    }
    create_booking = client.post("/api/bookings", json=booking_payload, headers=customer_headers)
    assert create_booking.status_code == 200
    booking_id = create_booking.json()["id"]
    assert create_booking.json()["status"] == "pending"

    customer_bookings = client.get("/api/bookings/mine", headers=customer_headers)
    assert customer_bookings.status_code == 200
    assert len(customer_bookings.json()) == 1

    provider_update = client.patch(
        f"/api/bookings/{booking_id}/status",
        json={"status": "accepted"},
        headers=provider_headers,
    )
    assert provider_update.status_code == 200
    assert provider_update.json()["status"] == "accepted"


def test_customer_cannot_create_service(client):
    customer_payload = {
        "email": "c2@test.dev",
        "full_name": "Customer Two",
        "password": "password123",
        "role": "customer",
        "location": "Lagos Island, Lagos",
    }
    register = client.post("/api/auth/register", json=customer_payload)
    assert register.status_code == 201
    headers = auth_headers(client, customer_payload["email"])

    service_payload = {
        "category": "plumber",
        "title": "Pipe Check",
        "description": "Pipe leak diagnostics and fast repairs.",
        "location": "Lagos Island, Lagos",
    }
    response = client.post("/api/services", json=service_payload, headers=headers)
    assert response.status_code == 403


def test_provider_cannot_create_booking(client):
    provider_payload = {
        "email": "provider2@test.dev",
        "full_name": "Provider Two",
        "password": "password123",
        "role": "provider",
        "location": "Ikeja, Lagos",
    }
    register = client.post("/api/auth/register", json=provider_payload)
    assert register.status_code == 201
    headers = auth_headers(client, provider_payload["email"])

    booking_payload = {
        "service_id": 999,
        "requested_date": "2026-02-20",
        "note": "Attempt by provider",
        "location": "Ikeja, Lagos",
    }
    response = client.post("/api/bookings", json=booking_payload, headers=headers)
    assert response.status_code == 403


def test_customer_cannot_update_booking_status(client):
    provider_payload = {
        "email": "provider3@test.dev",
        "full_name": "Provider Three",
        "password": "password123",
        "role": "provider",
        "location": "Ikeja, Lagos",
    }
    customer_payload = {
        "email": "customer3@test.dev",
        "full_name": "Customer Three",
        "password": "password123",
        "role": "customer",
        "location": "Yaba, Lagos",
    }
    assert client.post("/api/auth/register", json=provider_payload).status_code == 201
    assert client.post("/api/auth/register", json=customer_payload).status_code == 201

    provider_headers = auth_headers(client, provider_payload["email"])
    customer_headers = auth_headers(client, customer_payload["email"])

    service_payload = {
        "category": "plumber",
        "title": "Pipe Rescue",
        "description": "Fast plumbing support for blocked pipes and leaks.",
        "location": "Ikeja, Lagos",
    }
    create_service = client.post("/api/services", json=service_payload, headers=provider_headers)
    assert create_service.status_code == 200
    service_id = create_service.json()["id"]

    booking_payload = {
        "service_id": service_id,
        "requested_date": "2026-02-20",
        "note": "Kitchen leak",
        "location": "Yaba, Lagos",
    }
    create_booking = client.post("/api/bookings", json=booking_payload, headers=customer_headers)
    assert create_booking.status_code == 200
    booking_id = create_booking.json()["id"]

    response = client.patch(
        f"/api/bookings/{booking_id}/status",
        json={"status": "accepted"},
        headers=customer_headers,
    )
    assert response.status_code == 403


def test_register_rejects_non_lagos_location(client):
    payload = {
        "email": "outside@test.dev",
        "full_name": "Outside Lagos",
        "password": "password123",
        "role": "customer",
        "location": "Abuja, FCT",
    }
    response = client.post("/api/auth/register", json=payload)
    assert response.status_code == 400


def test_provider_cannot_update_non_pending_booking(client):
    provider_payload = {
        "email": "provider4@test.dev",
        "full_name": "Provider Four",
        "password": "password123",
        "role": "provider",
        "location": "Ikeja, Lagos",
    }
    customer_payload = {
        "email": "customer4@test.dev",
        "full_name": "Customer Four",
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
        "title": "House Wiring",
        "description": "House wiring and maintenance.",
        "location": "Ikeja, Lagos",
    }
    service_response = client.post("/api/services", json=service_payload, headers=provider_headers)
    service_id = service_response.json()["id"]

    booking_payload = {
        "service_id": service_id,
        "requested_date": "2026-02-20",
        "note": "Initial booking",
        "location": "Yaba, Lagos",
    }
    booking_response = client.post("/api/bookings", json=booking_payload, headers=customer_headers)
    booking_id = booking_response.json()["id"]

    first_update = client.patch(
        f"/api/bookings/{booking_id}/status",
        json={"status": "accepted"},
        headers=provider_headers,
    )
    assert first_update.status_code == 200

    second_update = client.patch(
        f"/api/bookings/{booking_id}/status",
        json={"status": "rejected"},
        headers=provider_headers,
    )
    assert second_update.status_code == 400


def test_services_support_filter_sort_and_pagination(client):
    provider_payload = {
        "email": "provider-paging@test.dev",
        "full_name": "Provider Paging",
        "password": "password123",
        "role": "provider",
        "location": "Ikeja, Lagos",
    }
    assert client.post("/api/auth/register", json=provider_payload).status_code == 201
    provider_headers = auth_headers(client, provider_payload["email"])

    services = [
        {
            "category": "electrician",
            "title": "Zulu Repairs",
            "description": "Emergency electrical support in Lagos homes.",
            "location": "Ikeja, Lagos",
        },
        {
            "category": "plumber",
            "title": "Alpha Plumbing",
            "description": "Pipe and leakage fixes for homes in Lagos.",
            "location": "Yaba, Lagos",
        },
        {
            "category": "electrician",
            "title": "Bravo Electric",
            "description": "Fast socket and circuit fixes in Lagos.",
            "location": "Surulere, Lagos",
        },
    ]
    for payload in services:
        assert client.post("/api/services", json=payload, headers=provider_headers).status_code == 200

    sorted_result = client.get("/api/services?sort_by=title&sort_order=asc")
    assert sorted_result.status_code == 200
    titles = [item["title"] for item in sorted_result.json()]
    assert titles == ["Alpha Plumbing", "Bravo Electric", "Zulu Repairs"]

    filtered_result = client.get("/api/services?category=electrician&location=surulere")
    assert filtered_result.status_code == 200
    assert len(filtered_result.json()) == 1
    assert filtered_result.json()[0]["title"] == "Bravo Electric"

    paged_result = client.get("/api/services?sort_by=title&sort_order=asc&skip=1&limit=1")
    assert paged_result.status_code == 200
    assert len(paged_result.json()) == 1
    assert paged_result.json()[0]["title"] == "Bravo Electric"


def test_bookings_support_filter_sort_and_pagination(client):
    provider_payload = {
        "email": "provider-booking-paging@test.dev",
        "full_name": "Provider Booking Paging",
        "password": "password123",
        "role": "provider",
        "location": "Ikeja, Lagos",
    }
    customer_payload = {
        "email": "customer-booking-paging@test.dev",
        "full_name": "Customer Booking Paging",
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
        "title": "Booking Sort Service",
        "description": "Reliable service for booking test cases in Lagos.",
        "location": "Ikeja, Lagos",
    }
    service_response = client.post("/api/services", json=service_payload, headers=provider_headers)
    assert service_response.status_code == 200
    service_id = service_response.json()["id"]

    booking_dates = ["2026-02-23", "2026-02-21", "2026-02-22"]
    booking_ids = []
    for date_value in booking_dates:
        booking_payload = {
            "service_id": service_id,
            "requested_date": date_value,
            "note": "Booking for pagination tests",
            "location": "Yaba, Lagos",
        }
        booking_response = client.post("/api/bookings", json=booking_payload, headers=customer_headers)
        assert booking_response.status_code == 200
        booking_ids.append(booking_response.json()["id"])

    assert (
        client.patch(
            f"/api/bookings/{booking_ids[0]}/status",
            json={"status": "accepted"},
            headers=provider_headers,
        ).status_code
        == 200
    )
    assert (
        client.patch(
            f"/api/bookings/{booking_ids[1]}/status",
            json={"status": "rejected"},
            headers=provider_headers,
        ).status_code
        == 200
    )

    pending_result = client.get("/api/bookings/mine?status=pending", headers=provider_headers)
    assert pending_result.status_code == 200
    assert len(pending_result.json()) == 1
    assert pending_result.json()[0]["status"] == "pending"

    sorted_result = client.get(
        "/api/bookings/mine?sort_by=requested_date&sort_order=asc&limit=2",
        headers=provider_headers,
    )
    assert sorted_result.status_code == 200
    assert len(sorted_result.json()) == 2
    assert [item["requested_date"] for item in sorted_result.json()] == ["2026-02-21", "2026-02-22"]


def test_login_lockout_blocks_after_failed_attempts(client):
    old_max = settings.MAX_LOGIN_ATTEMPTS
    old_minutes = settings.LOGIN_LOCK_MINUTES
    settings.MAX_LOGIN_ATTEMPTS = 2
    settings.LOGIN_LOCK_MINUTES = 5

    try:
        user_payload = {
            "email": "lockout@test.dev",
            "full_name": "Lockout User",
            "password": "password123",
            "role": "customer",
            "location": "Yaba, Lagos",
        }
        assert client.post("/api/auth/register", json=user_payload).status_code == 201

        first_fail = client.post(
            "/api/auth/login",
            json={"email": user_payload["email"], "password": "wrong-password"},
        )
        assert first_fail.status_code == 401

        second_fail = client.post(
            "/api/auth/login",
            json={"email": user_payload["email"], "password": "wrong-password"},
        )
        assert second_fail.status_code == 423

        blocked_correct = client.post(
            "/api/auth/login",
            json={"email": user_payload["email"], "password": user_payload["password"]},
        )
        assert blocked_correct.status_code == 423
    finally:
        settings.MAX_LOGIN_ATTEMPTS = old_max
        settings.LOGIN_LOCK_MINUTES = old_minutes


def test_token_endpoint_obeys_lockout(client):
    old_max = settings.MAX_LOGIN_ATTEMPTS
    old_minutes = settings.LOGIN_LOCK_MINUTES
    settings.MAX_LOGIN_ATTEMPTS = 1
    settings.LOGIN_LOCK_MINUTES = 5

    try:
        user_payload = {
            "email": "token-lockout@test.dev",
            "full_name": "Token Lockout User",
            "password": "password123",
            "role": "customer",
            "location": "Yaba, Lagos",
        }
        assert client.post("/api/auth/register", json=user_payload).status_code == 201

        fail = client.post(
            "/api/auth/token",
            data={"username": user_payload["email"], "password": "wrong-password"},
            headers={"Content-Type": "application/x-www-form-urlencoded"},
        )
        assert fail.status_code == 423

        blocked = client.post(
            "/api/auth/token",
            data={"username": user_payload["email"], "password": user_payload["password"]},
            headers={"Content-Type": "application/x-www-form-urlencoded"},
        )
        assert blocked.status_code == 423
    finally:
        settings.MAX_LOGIN_ATTEMPTS = old_max
        settings.LOGIN_LOCK_MINUTES = old_minutes


def test_login_rate_limit_blocks_after_threshold(client):
    old_window = settings.AUTH_RATE_LIMIT_WINDOW_SECONDS
    old_max_requests = settings.AUTH_RATE_LIMIT_MAX_REQUESTS
    settings.AUTH_RATE_LIMIT_WINDOW_SECONDS = 60
    settings.AUTH_RATE_LIMIT_MAX_REQUESTS = 2

    try:
        payload = {
            "email": "ratelimit-login@test.dev",
            "full_name": "Rate Limited Login",
            "password": "password123",
            "role": "customer",
            "location": "Yaba, Lagos",
        }
        assert client.post("/api/auth/register", json=payload).status_code == 201

        assert (
            client.post(
                "/api/auth/login",
                json={"email": payload["email"], "password": payload["password"]},
            ).status_code
            == 200
        )
        assert (
            client.post(
                "/api/auth/login",
                json={"email": payload["email"], "password": payload["password"]},
            ).status_code
            == 200
        )
        limited = client.post(
            "/api/auth/login",
            json={"email": payload["email"], "password": payload["password"]},
        )
        assert limited.status_code == 429
    finally:
        settings.AUTH_RATE_LIMIT_WINDOW_SECONDS = old_window
        settings.AUTH_RATE_LIMIT_MAX_REQUESTS = old_max_requests


def test_token_rate_limit_blocks_after_threshold(client):
    old_window = settings.AUTH_RATE_LIMIT_WINDOW_SECONDS
    old_max_requests = settings.AUTH_RATE_LIMIT_MAX_REQUESTS
    settings.AUTH_RATE_LIMIT_WINDOW_SECONDS = 60
    settings.AUTH_RATE_LIMIT_MAX_REQUESTS = 2

    try:
        payload = {
            "email": "ratelimit-token@test.dev",
            "full_name": "Rate Limited Token",
            "password": "password123",
            "role": "customer",
            "location": "Yaba, Lagos",
        }
        assert client.post("/api/auth/register", json=payload).status_code == 201

        headers = {"Content-Type": "application/x-www-form-urlencoded"}
        assert (
            client.post(
                "/api/auth/token",
                data={"username": payload["email"], "password": payload["password"]},
                headers=headers,
            ).status_code
            == 200
        )
        assert (
            client.post(
                "/api/auth/token",
                data={"username": payload["email"], "password": payload["password"]},
                headers=headers,
            ).status_code
            == 200
        )
        limited = client.post(
            "/api/auth/token",
            data={"username": payload["email"], "password": payload["password"]},
            headers=headers,
        )
        assert limited.status_code == 429
    finally:
        settings.AUTH_RATE_LIMIT_WINDOW_SECONDS = old_window
        settings.AUTH_RATE_LIMIT_MAX_REQUESTS = old_max_requests
