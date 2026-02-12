from app.core.config import settings


def auth_headers(client, email: str, password: str = "password123") -> dict[str, str]:
    response = client.post("/api/auth/login", json={"email": email, "password": password})
    assert response.status_code == 200
    token = response.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def test_admin_can_block_user_and_blocked_user_cannot_login(client):
    provider_payload = {
        "email": "admin-provider@test.dev",
        "full_name": "Admin Provider",
        "password": "password123",
        "role": "provider",
        "location": "Ikeja, Lagos",
    }
    customer_payload = {
        "email": "block-target@test.dev",
        "full_name": "Block Target",
        "password": "password123",
        "role": "customer",
        "location": "Yaba, Lagos",
    }
    assert client.post("/api/auth/register", json=provider_payload).status_code == 201
    assert client.post("/api/auth/register", json=customer_payload).status_code == 201

    provider_headers = auth_headers(client, provider_payload["email"])
    users = client.get("/api/admin/users", headers=provider_headers)
    assert users.status_code == 200
    target_id = next(row["id"] for row in users.json() if row["email"] == customer_payload["email"])

    block = client.patch(f"/api/admin/users/{target_id}/block?blocked=true", headers=provider_headers)
    assert block.status_code == 200
    assert block.json()["is_blocked"] is True

    blocked_login = client.post(
        "/api/auth/login",
        json={"email": customer_payload["email"], "password": customer_payload["password"]},
    )
    assert blocked_login.status_code == 403


def test_retry_failed_requires_internal_api_key_when_configured(client):
    old_api_key = settings.INTERNAL_API_KEY
    settings.INTERNAL_API_KEY = "secret-internal-key"
    try:
        provider_payload = {
            "email": "internal-provider@test.dev",
            "full_name": "Internal Provider",
            "password": "password123",
            "role": "provider",
            "location": "Ikeja, Lagos",
        }
        assert client.post("/api/auth/register", json=provider_payload).status_code == 201
        provider_headers = auth_headers(client, provider_payload["email"])

        unauthorized = client.post("/api/notifications/retry-failed?limit=5", headers=provider_headers)
        assert unauthorized.status_code == 401

        authorized = client.post(
            "/api/notifications/retry-failed?limit=5",
            headers={**provider_headers, "X-Internal-API-Key": "secret-internal-key"},
        )
        assert authorized.status_code == 200
    finally:
        settings.INTERNAL_API_KEY = old_api_key
