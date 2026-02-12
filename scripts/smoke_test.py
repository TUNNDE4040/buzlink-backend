import os
import sys
from urllib.parse import urljoin

import httpx


def _check(response: httpx.Response, expected_status: int, name: str) -> None:
    if response.status_code != expected_status:
        raise RuntimeError(
            f"{name} failed: expected {expected_status}, got {response.status_code}, body={response.text[:200]}"
        )


def main() -> int:
    base_url = os.getenv("DEPLOYED_BASE_URL", "").strip().rstrip("/")
    if not base_url:
        print("DEPLOYED_BASE_URL is required, e.g. https://your-app.onrender.com")
        return 1

    timeout = httpx.Timeout(15.0, connect=10.0)
    request_id = "smoke-test-request-id"

    with httpx.Client(timeout=timeout, follow_redirects=True) as client:
        health = client.get(urljoin(base_url + "/", "health"), headers={"X-Request-ID": request_id})
        _check(health, 200, "health")
        if health.json().get("status") != "ok":
            raise RuntimeError(f"health payload invalid: {health.text[:200]}")
        returned_id = health.headers.get("X-Request-ID")
        if returned_id != request_id:
            raise RuntimeError(f"request id mismatch: expected '{request_id}', got '{returned_id}'")

        openapi = client.get(urljoin(base_url + "/", "openapi.json"))
        _check(openapi, 200, "openapi")
        if "openapi" not in openapi.json():
            raise RuntimeError("openapi payload missing 'openapi' key")

        services = client.get(urljoin(base_url + "/", "api/services?limit=1"))
        _check(services, 200, "services_list")
        if not isinstance(services.json(), list):
            raise RuntimeError("services endpoint did not return a list")

    print("Smoke test passed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
