import os
import socket
import sys
from pathlib import Path
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.core.config import Settings

def _check_port(host: str, port: int, timeout: float = 2.0) -> bool:
    try:
        with socket.create_connection((host, port), timeout=timeout):
            return True
    except OSError:
        return False


def _extract_host_port(url: str) -> tuple[str, int] | None:
    parsed = urlparse(url)
    if not parsed.hostname:
        return None
    if parsed.port:
        return parsed.hostname, parsed.port
    if parsed.scheme.startswith("postgres"):
        return parsed.hostname, 5432
    if parsed.scheme.startswith("redis"):
        return parsed.hostname, 6379
    return None


def main() -> int:
    errors = []
    warnings = []
    cfg = Settings()

    app_env = cfg.APP_ENV
    db_url = cfg.DATABASE_URL
    redis_url = cfg.REDIS_URL or ""
    jwt_secret = cfg.JWT_SECRET_KEY
    allowed_origins = cfg.ALLOWED_ORIGINS

    if not db_url:
        errors.append("DATABASE_URL is missing.")
    else:
        hp = _extract_host_port(db_url)
        if hp and not _check_port(*hp):
            errors.append(f"DATABASE_URL target not reachable at {hp[0]}:{hp[1]}.")

    if redis_url:
        hp = _extract_host_port(redis_url)
        if hp and not _check_port(*hp):
            warnings.append(f"REDIS_URL target not reachable at {hp[0]}:{hp[1]} (fallback mode available).")

    if app_env.lower() == "production":
        if len(jwt_secret) < 32:
            errors.append("JWT_SECRET_KEY must be at least 32 chars in production.")
        lowered_origins = allowed_origins.lower()
        if not allowed_origins:
            errors.append("ALLOWED_ORIGINS is required in production.")
        if "*" in allowed_origins or "localhost" in lowered_origins or "127.0.0.1" in lowered_origins:
            errors.append("ALLOWED_ORIGINS must not include wildcard/localhost in production.")

    if errors:
        print("Preflight failed:")
        for err in errors:
            print(f"- {err}")
        if warnings:
            print("Warnings:")
            for warning in warnings:
                print(f"- {warning}")
        return 1

    if warnings:
        print("Preflight warnings:")
        for warning in warnings:
            print(f"- {warning}")
    print("Preflight OK.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
