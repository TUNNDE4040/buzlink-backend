import argparse
import asyncio
from collections import Counter
from typing import Any

import httpx


async def _login_attempt(client: httpx.AsyncClient, base_url: str, email: str, password: str) -> int:
    response = await client.post(
        f"{base_url}/api/auth/login",
        json={"email": email, "password": password},
    )
    return response.status_code


async def _token_attempt(client: httpx.AsyncClient, base_url: str, email: str, password: str) -> int:
    response = await client.post(
        f"{base_url}/api/auth/token",
        data={"username": email, "password": password},
    )
    return response.status_code


async def _run_burst(
    fn,
    client: httpx.AsyncClient,
    base_url: str,
    email: str,
    password: str,
    total_requests: int,
    concurrency: int,
) -> Counter:
    semaphore = asyncio.Semaphore(concurrency)
    statuses: Counter[int] = Counter()

    async def worker() -> None:
        async with semaphore:
            status = await fn(client, base_url, email, password)
            statuses[status] += 1

    await asyncio.gather(*(worker() for _ in range(total_requests)))
    return statuses


async def run(args: argparse.Namespace) -> int:
    timeout = httpx.Timeout(10.0, connect=5.0)
    async with httpx.AsyncClient(timeout=timeout) as client:
        login_stats = await _run_burst(
            _login_attempt,
            client,
            args.base_url.rstrip("/"),
            args.email,
            args.password,
            args.requests,
            args.concurrency,
        )
        token_stats = await _run_burst(
            _token_attempt,
            client,
            args.base_url.rstrip("/"),
            args.email,
            args.password,
            args.requests,
            args.concurrency,
        )

    print("Auth load check summary:")
    print(f"/api/auth/login status counts: {dict(login_stats)}")
    print(f"/api/auth/token status counts: {dict(token_stats)}")

    login_has_429 = login_stats.get(429, 0) > 0
    token_has_429 = token_stats.get(429, 0) > 0
    if not login_has_429 or not token_has_429:
        print("Expected at least one 429 on both endpoints under load, but condition was not met.")
        return 1

    return 0


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Load-check auth rate limiting behavior.")
    parser.add_argument("--base-url", default="http://127.0.0.1:8000", help="API base URL.")
    parser.add_argument("--email", default="nobody@invalid.dev", help="Email/username to use.")
    parser.add_argument("--password", default="wrong-password", help="Password to use.")
    parser.add_argument("--requests", type=int, default=40, help="Requests per endpoint.")
    parser.add_argument("--concurrency", type=int, default=20, help="Concurrent requests.")
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    return asyncio.run(run(args))


if __name__ == "__main__":
    raise SystemExit(main())
