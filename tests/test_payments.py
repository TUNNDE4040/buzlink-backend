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


def test_list_my_payments_with_filters(client):
    provider_payload = {
        "email": "payments-list-provider@test.dev",
        "full_name": "Payments List Provider",
        "password": "password123",
        "role": "provider",
        "location": "Ikeja, Lagos",
    }
    customer_payload = {
        "email": "payments-list-customer@test.dev",
        "full_name": "Payments List Customer",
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
            "title": "Payments List Service",
            "description": "Service for listing payment history.",
            "location": "Ikeja, Lagos",
        },
        headers=provider_headers,
    )
    assert service.status_code == 200
    service_id = service.json()["id"]

    booking_1 = client.post(
        "/api/bookings",
        json={
            "service_id": service_id,
            "requested_date": "2026-03-11",
            "note": "Booking 1",
            "location": "Yaba, Lagos",
        },
        headers=customer_headers,
    )
    assert booking_1.status_code == 200
    booking_2 = client.post(
        "/api/bookings",
        json={
            "service_id": service_id,
            "requested_date": "2026-03-12",
            "note": "Booking 2",
            "location": "Yaba, Lagos",
        },
        headers=customer_headers,
    )
    assert booking_2.status_code == 200

    pay_1 = client.post(
        "/api/payments/initialize",
        json={"booking_id": booking_1.json()["id"], "amount_kobo": 100000, "currency": "NGN"},
        headers=customer_headers,
    )
    assert pay_1.status_code == 200
    pay_2 = client.post(
        "/api/payments/initialize",
        json={"booking_id": booking_2.json()["id"], "amount_kobo": 150000, "currency": "NGN"},
        headers=customer_headers,
    )
    assert pay_2.status_code == 200

    paid = client.patch(
        f"/api/payments/{pay_1.json()['id']}/status",
        json={"status": "paid"},
        headers=provider_headers,
    )
    assert paid.status_code == 200

    customer_list = client.get("/api/payments/mine", headers=customer_headers)
    assert customer_list.status_code == 200
    assert len(customer_list.json()) == 2

    provider_paid_only = client.get("/api/payments/mine?status=paid", headers=provider_headers)
    assert provider_paid_only.status_code == 200
    rows = provider_paid_only.json()
    assert len(rows) == 1
    assert rows[0]["status"] == "paid"

    customer_limited = client.get("/api/payments/mine?limit=1", headers=customer_headers)
    assert customer_limited.status_code == 200
    assert len(customer_limited.json()) == 1
