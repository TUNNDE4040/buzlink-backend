import sqlite3

from app.api.routes import bookings as bookings_route
from app.services import notifications as notifications_service


def auth_headers(client, email: str, password: str = "password123") -> dict[str, str]:
    response = client.post("/api/auth/login", json={"email": email, "password": password})
    assert response.status_code == 200
    token = response.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def test_booking_create_queues_notification(client, monkeypatch):
    captured = {}

    def fake_queue_booking_created_notification(**kwargs):
        captured.update(kwargs)

    monkeypatch.setattr(
        bookings_route,
        "dispatch_booking_created_notification",
        fake_queue_booking_created_notification,
    )

    provider_payload = {
        "email": "notify-provider@test.dev",
        "full_name": "Notify Provider",
        "password": "password123",
        "role": "provider",
        "location": "Ikeja, Lagos",
    }
    customer_payload = {
        "email": "notify-customer@test.dev",
        "full_name": "Notify Customer",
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
        "title": "Notification Service",
        "description": "Service used to test notification queuing behavior.",
        "location": "Ikeja, Lagos",
    }
    service_response = client.post("/api/services", json=service_payload, headers=provider_headers)
    service_id = service_response.json()["id"]

    booking_payload = {
        "service_id": service_id,
        "requested_date": "2026-02-20",
        "note": "Notification test booking",
        "location": "Yaba, Lagos",
    }
    response = client.post("/api/bookings", json=booking_payload, headers=customer_headers)
    assert response.status_code == 200
    assert captured["customer_email"] == customer_payload["email"]
    assert captured["provider_email"] == provider_payload["email"]
    assert captured["service_title"] == service_payload["title"]


def test_booking_status_update_queues_notification(client, monkeypatch):
    captured = {}

    def fake_queue_booking_status_notification(**kwargs):
        captured.update(kwargs)

    monkeypatch.setattr(
        bookings_route,
        "dispatch_booking_status_notification",
        fake_queue_booking_status_notification,
    )

    provider_payload = {
        "email": "notify2-provider@test.dev",
        "full_name": "Notify Provider Two",
        "password": "password123",
        "role": "provider",
        "location": "Ikeja, Lagos",
    }
    customer_payload = {
        "email": "notify2-customer@test.dev",
        "full_name": "Notify Customer Two",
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
        "title": "Status Notification Service",
        "description": "Service used to test status update notifications.",
        "location": "Ikeja, Lagos",
    }
    service_response = client.post("/api/services", json=service_payload, headers=provider_headers)
    service_id = service_response.json()["id"]

    booking_payload = {
        "service_id": service_id,
        "requested_date": "2026-02-21",
        "note": "Status notification test",
        "location": "Yaba, Lagos",
    }
    booking_response = client.post("/api/bookings", json=booking_payload, headers=customer_headers)
    booking_id = booking_response.json()["id"]

    response = client.patch(
        f"/api/bookings/{booking_id}/status",
        json={"status": "accepted"},
        headers=provider_headers,
    )
    assert response.status_code == 200
    assert captured["customer_email"] == customer_payload["email"]
    assert captured["provider_email"] == provider_payload["email"]
    assert captured["status"] == "accepted"
    assert captured["service_title"] == service_payload["title"]


def test_booking_create_persists_notification_logs(client, monkeypatch):
    monkeypatch.setattr(notifications_service, "send_email", lambda **kwargs: True)

    provider_payload = {
        "email": "persist-provider@test.dev",
        "full_name": "Persist Provider",
        "password": "password123",
        "role": "provider",
        "location": "Ikeja, Lagos",
    }
    customer_payload = {
        "email": "persist-customer@test.dev",
        "full_name": "Persist Customer",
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
        "title": "Persistence Service",
        "description": "Service for notification persistence test coverage.",
        "location": "Ikeja, Lagos",
    }
    service_response = client.post("/api/services", json=service_payload, headers=provider_headers)
    service_id = service_response.json()["id"]

    booking_payload = {
        "service_id": service_id,
        "requested_date": "2026-02-22",
        "note": "Persist notification logs",
        "location": "Yaba, Lagos",
    }
    response = client.post("/api/bookings", json=booking_payload, headers=customer_headers)
    assert response.status_code == 200

    conn = sqlite3.connect("test_buzlink.db")
    try:
        cursor = conn.cursor()
        cursor.execute(
            "SELECT event_type, recipient_email, status FROM notifications ORDER BY id ASC"
        )
        rows = cursor.fetchall()
    finally:
        conn.close()

    assert len(rows) == 2
    assert rows[0][0] == "booking_created"
    assert rows[1][0] == "booking_created"
    assert rows[0][2] == "sent"
    assert rows[1][2] == "sent"


def test_failed_notifications_endpoint_requires_provider(client):
    customer_payload = {
        "email": "notify-endpoint-customer@test.dev",
        "full_name": "Notify Endpoint Customer",
        "password": "password123",
        "role": "customer",
        "location": "Yaba, Lagos",
    }
    assert client.post("/api/auth/register", json=customer_payload).status_code == 201
    customer_headers = auth_headers(client, customer_payload["email"])

    response = client.get("/api/notifications/failed", headers=customer_headers)
    assert response.status_code == 403


def test_retry_failed_notifications_endpoint_retries_and_updates_status(client, monkeypatch):
    provider_payload = {
        "email": "notify-retry-provider@test.dev",
        "full_name": "Notify Retry Provider",
        "password": "password123",
        "role": "provider",
        "location": "Ikeja, Lagos",
    }
    customer_payload = {
        "email": "notify-retry-customer@test.dev",
        "full_name": "Notify Retry Customer",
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
        "title": "Retry Notification Service",
        "description": "Service used to test retry endpoint behavior.",
        "location": "Ikeja, Lagos",
    }
    service_response = client.post("/api/services", json=service_payload, headers=provider_headers)
    service_id = service_response.json()["id"]

    booking_payload = {
        "service_id": service_id,
        "requested_date": "2026-02-24",
        "note": "Retry failed notifications",
        "location": "Yaba, Lagos",
    }
    create_booking = client.post("/api/bookings", json=booking_payload, headers=customer_headers)
    assert create_booking.status_code == 200

    failed_before = client.get("/api/notifications/failed?limit=10", headers=provider_headers)
    assert failed_before.status_code == 200
    assert len(failed_before.json()) >= 2

    conn = sqlite3.connect("test_buzlink.db")
    try:
        cursor = conn.cursor()
        cursor.execute(
            "UPDATE notifications SET attempt_count = 0, last_attempt_at = NULL WHERE status = 'failed'"
        )
        conn.commit()
    finally:
        conn.close()

    monkeypatch.setattr(notifications_service, "send_email", lambda **kwargs: True)
    retry_response = client.post("/api/notifications/retry-failed?limit=10", headers=provider_headers)
    assert retry_response.status_code == 200
    payload = retry_response.json()
    assert payload["retried"] >= 2
    assert payload["sent"] >= 2

    conn = sqlite3.connect("test_buzlink.db")
    try:
        cursor = conn.cursor()
        cursor.execute("SELECT status FROM notifications ORDER BY id ASC")
        statuses = [row[0] for row in cursor.fetchall()]
    finally:
        conn.close()

    assert "failed" not in statuses
