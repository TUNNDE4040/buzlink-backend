def auth_headers(client, email: str, password: str = "password123") -> dict[str, str]:
    response = client.post("/api/auth/login", json={"email": email, "password": password})
    assert response.status_code == 200
    token = response.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def test_payment_and_dispute_flow(client):
    provider_payload = {
        "email": "payment-provider@test.dev",
        "full_name": "Payment Provider",
        "password": "password123",
        "role": "provider",
        "location": "Ikeja, Lagos",
    }
    customer_payload = {
        "email": "payment-customer@test.dev",
        "full_name": "Payment Customer",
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
        "title": "Paid Service",
        "description": "Service for payment and dispute test flow.",
        "location": "Ikeja, Lagos",
    }
    service = client.post("/api/services", json=service_payload, headers=provider_headers)
    assert service.status_code == 200

    booking = client.post(
        "/api/bookings",
        json={
            "service_id": service.json()["id"],
            "requested_date": "2026-03-01",
            "note": "Payment flow booking",
            "location": "Yaba, Lagos",
        },
        headers=customer_headers,
    )
    assert booking.status_code == 200

    payment_init = client.post(
        "/api/payments/initialize",
        json={"booking_id": booking.json()["id"], "amount_kobo": 250000, "currency": "NGN"},
        headers=customer_headers,
    )
    assert payment_init.status_code == 200
    payment_id = payment_init.json()["id"]

    payment_paid = client.patch(
        f"/api/payments/{payment_id}/status",
        json={"status": "paid"},
        headers=provider_headers,
    )
    assert payment_paid.status_code == 200
    assert payment_paid.json()["status"] == "paid"

    dispute = client.post(
        "/api/payments/disputes",
        json={"payment_id": payment_id, "reason": "Service quality did not match expectations."},
        headers=customer_headers,
    )
    assert dispute.status_code == 200
    dispute_id = dispute.json()["id"]
    assert dispute.json()["status"] == "open"

    resolved = client.patch(
        f"/api/payments/disputes/{dispute_id}",
        json={"status": "resolved", "resolution_note": "Provider issued partial remediation."},
        headers=provider_headers,
    )
    assert resolved.status_code == 200
    assert resolved.json()["status"] == "resolved"
