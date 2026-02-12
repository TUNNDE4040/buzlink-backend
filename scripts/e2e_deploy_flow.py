import os
import time
from urllib.parse import urljoin

import httpx


def req(client: httpx.Client, method: str, path: str, base_url: str, token: str | None = None, **kwargs):
    headers = kwargs.pop("headers", {})
    if token:
        headers["Authorization"] = f"Bearer {token}"
    response = client.request(method, urljoin(base_url + "/", path.lstrip("/")), headers=headers, **kwargs)
    return response


def require_ok(response: httpx.Response, expected_status: int, name: str):
    if response.status_code != expected_status:
        raise RuntimeError(
            f"{name} failed: expected={expected_status} got={response.status_code} body={response.text[:300]}"
        )


def main() -> int:
    base_url = os.getenv("DEPLOYED_BASE_URL", "").strip().rstrip("/")
    if not base_url:
        print("DEPLOYED_BASE_URL is required")
        return 1

    suffix = str(int(time.time()))
    provider_email = f"e2e-provider-{suffix}@test.dev"
    customer_email = f"e2e-customer-{suffix}@test.dev"
    password = "password123"

    with httpx.Client(timeout=20.0, follow_redirects=True) as client:
        require_ok(req(client, "GET", "/health", base_url), 200, "health")

        require_ok(
            req(
                client,
                "POST",
                "/api/auth/register",
                base_url,
                json={
                    "email": provider_email,
                    "full_name": "E2E Provider",
                    "password": password,
                    "role": "provider",
                    "location": "Ikeja, Lagos",
                },
            ),
            201,
            "register_provider",
        )
        require_ok(
            req(
                client,
                "POST",
                "/api/auth/register",
                base_url,
                json={
                    "email": customer_email,
                    "full_name": "E2E Customer",
                    "password": password,
                    "role": "customer",
                    "location": "Yaba, Lagos",
                },
            ),
            201,
            "register_customer",
        )

        provider_login = req(
            client, "POST", "/api/auth/login", base_url, json={"email": provider_email, "password": password}
        )
        require_ok(provider_login, 200, "provider_login")
        provider_token = provider_login.json()["access_token"]

        customer_login = req(
            client, "POST", "/api/auth/login", base_url, json={"email": customer_email, "password": password}
        )
        require_ok(customer_login, 200, "customer_login")
        customer_token = customer_login.json()["access_token"]

        service_create = req(
            client,
            "POST",
            "/api/services",
            base_url,
            token=provider_token,
            json={
                "category": "electrician",
                "title": "E2E Service",
                "description": "End-to-end validation service entry for deployment checks.",
                "location": "Ikeja, Lagos",
            },
        )
        require_ok(service_create, 200, "create_service")
        service_id = service_create.json()["id"]

        booking_create = req(
            client,
            "POST",
            "/api/bookings",
            base_url,
            token=customer_token,
            json={
                "service_id": service_id,
                "requested_date": "2026-02-28",
                "note": "Deployment flow booking",
                "location": "Yaba, Lagos",
            },
        )
        require_ok(booking_create, 200, "create_booking")
        booking_id = booking_create.json()["id"]

        status_update = req(
            client,
            "PATCH",
            f"/api/bookings/{booking_id}/status",
            base_url,
            token=provider_token,
            json={"status": "accepted"},
        )
        require_ok(status_update, 200, "update_booking_status")

    print("Deployment e2e flow passed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
