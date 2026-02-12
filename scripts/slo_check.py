import os
import statistics
import sys
import time
from urllib.parse import urljoin

import httpx


def _env_float(name: str, default: float) -> float:
    raw = os.getenv(name, "").strip()
    if not raw:
        return default
    return float(raw)


def _env_int(name: str, default: int) -> int:
    raw = os.getenv(name, "").strip()
    if not raw:
        return default
    return int(raw)


def _percentile(values: list[float], percentile: float) -> float:
    if not values:
        return 0.0
    sorted_values = sorted(values)
    index = int((len(sorted_values) - 1) * percentile)
    return sorted_values[index]


def main() -> int:
    base_url = os.getenv("DEPLOYED_BASE_URL", "").strip().rstrip("/")
    if not base_url:
        print("DEPLOYED_BASE_URL is required")
        return 1

    total_requests = _env_int("SLO_TOTAL_REQUESTS", 30)
    connect_timeout = _env_float("SLO_CONNECT_TIMEOUT_SECONDS", 5.0)
    read_timeout = _env_float("SLO_READ_TIMEOUT_SECONDS", 10.0)
    max_error_rate = _env_float("SLO_MAX_ERROR_RATE", 0.05)
    max_p95_ms = _env_float("SLO_MAX_P95_MS", 1200.0)
    max_p50_ms = _env_float("SLO_MAX_P50_MS", 600.0)

    paths = ["/health", "/openapi.json", "/api/services?limit=1"]
    statuses_ok = 0
    latencies_ms: list[float] = []
    failures: list[str] = []

    timeout = httpx.Timeout(read_timeout, connect=connect_timeout)
    with httpx.Client(timeout=timeout, follow_redirects=True) as client:
        for i in range(total_requests):
            path = paths[i % len(paths)]
            url = urljoin(base_url + "/", path.lstrip("/"))
            started = time.perf_counter()
            try:
                response = client.get(url)
                latency = (time.perf_counter() - started) * 1000.0
                latencies_ms.append(latency)
                if 200 <= response.status_code < 400:
                    statuses_ok += 1
                else:
                    failures.append(f"{path} -> {response.status_code}")
            except Exception as exc:  # noqa: BLE001
                latency = (time.perf_counter() - started) * 1000.0
                latencies_ms.append(latency)
                failures.append(f"{path} -> exception: {exc}")

    total = len(latencies_ms)
    errors = total - statuses_ok
    error_rate = (errors / total) if total else 1.0
    p50 = statistics.median(latencies_ms) if latencies_ms else 0.0
    p95 = _percentile(latencies_ms, 0.95)

    print("SLO check summary:")
    print(f"- total_requests: {total}")
    print(f"- success_count: {statuses_ok}")
    print(f"- error_count: {errors}")
    print(f"- error_rate: {error_rate:.4f}")
    print(f"- p50_ms: {p50:.2f}")
    print(f"- p95_ms: {p95:.2f}")
    if failures:
        print("- sample_failures:")
        for line in failures[:10]:
            print(f"  - {line}")

    if error_rate > max_error_rate:
        print(f"SLO breach: error_rate {error_rate:.4f} > {max_error_rate:.4f}")
        return 1
    if p50 > max_p50_ms:
        print(f"SLO breach: p50 {p50:.2f}ms > {max_p50_ms:.2f}ms")
        return 1
    if p95 > max_p95_ms:
        print(f"SLO breach: p95 {p95:.2f}ms > {max_p95_ms:.2f}ms")
        return 1

    print("SLO check passed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
