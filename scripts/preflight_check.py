import argparse
import os
import socket
import sys
from pathlib import Path
from urllib.parse import urlparse
from dotenv import dotenv_values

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


def _load_env_file(env_file: str) -> list[str]:
    loaded_keys = []
    env_path = Path(env_file)
    if not env_path.exists():
        raise FileNotFoundError(f"Env file not found: {env_file}")
    for key, value in dotenv_values(env_path).items():
        if value is None:
            continue
        os.environ[key] = value
        loaded_keys.append(key)
    return loaded_keys


def _looks_placeholder(value: str) -> bool:
    lowered = value.strip().lower()
    if not lowered:
        return True
    placeholders = (
        "change-this",
        "replace-with",
        "your-",
        "<",
        "example",
        "placeholder",
    )
    return any(token in lowered for token in placeholders)


def main() -> int:
    parser = argparse.ArgumentParser(description="Validate local/production runtime configuration.")
    parser.add_argument(
        "--env-file",
        help="Optional env file to load before validation, e.g. .env.production",
    )
    parser.add_argument(
        "--strict-warnings",
        action="store_true",
        help="Fail with exit code 1 when warnings are present.",
    )
    parser.add_argument(
        "--skip-connectivity",
        action="store_true",
        help="Skip host/port reachability checks (useful for static CI config validation).",
    )
    args = parser.parse_args()

    errors = []
    warnings = []
    loaded_env_file = None

    if args.env_file:
        try:
            _load_env_file(args.env_file)
            loaded_env_file = args.env_file
        except FileNotFoundError as exc:
            print(f"Preflight failed:\n- {exc}")
            return 1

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
        if hp and not args.skip_connectivity and not _check_port(*hp):
            errors.append(f"DATABASE_URL target not reachable at {hp[0]}:{hp[1]}.")

    if redis_url:
        hp = _extract_host_port(redis_url)
        if hp and not args.skip_connectivity and not _check_port(*hp):
            warnings.append(f"REDIS_URL target not reachable at {hp[0]}:{hp[1]} (fallback mode available).")

    if app_env.lower() == "production":
        if len(jwt_secret) < 32:
            errors.append("JWT_SECRET_KEY must be at least 32 chars in production.")
        if _looks_placeholder(jwt_secret):
            errors.append("JWT_SECRET_KEY looks like a placeholder value in production.")
        lowered_origins = allowed_origins.lower()
        if not allowed_origins:
            errors.append("ALLOWED_ORIGINS is required in production.")
        if "*" in allowed_origins or "localhost" in lowered_origins or "127.0.0.1" in lowered_origins:
            errors.append("ALLOWED_ORIGINS must not include wildcard/localhost in production.")
        for origin in cfg.allowed_origins_list:
            if not origin.startswith("https://"):
                errors.append(f"ALLOWED_ORIGINS must use https in production: {origin}")

        db_url_lower = db_url.lower()
        if "@localhost" in db_url_lower or "@127.0.0.1" in db_url_lower:
            errors.append("DATABASE_URL must not target localhost in production.")

        if not redis_url:
            warnings.append("REDIS_URL is not set in production (shared rate-limit fallback disabled).")

        if cfg.ASYNC_TASKS_ENABLED:
            if not cfg.CELERY_BROKER_URL:
                errors.append("CELERY_BROKER_URL is required when ASYNC_TASKS_ENABLED=true.")
            if not cfg.CELERY_RESULT_BACKEND:
                errors.append("CELERY_RESULT_BACKEND is required when ASYNC_TASKS_ENABLED=true.")
            for name, url in (
                ("CELERY_BROKER_URL", cfg.CELERY_BROKER_URL or ""),
                ("CELERY_RESULT_BACKEND", cfg.CELERY_RESULT_BACKEND or ""),
            ):
                if url:
                    hp = _extract_host_port(url)
                    if hp and not args.skip_connectivity and not _check_port(*hp):
                        warnings.append(f"{name} target not reachable at {hp[0]}:{hp[1]}.")

        if cfg.EMAIL_NOTIFICATIONS_ENABLED:
            if not cfg.SMTP_HOST:
                errors.append("SMTP_HOST is required when EMAIL_NOTIFICATIONS_ENABLED=true.")
            if not cfg.SMTP_USERNAME:
                errors.append("SMTP_USERNAME is required when EMAIL_NOTIFICATIONS_ENABLED=true.")
            if not cfg.SMTP_PASSWORD:
                errors.append("SMTP_PASSWORD is required when EMAIL_NOTIFICATIONS_ENABLED=true.")
            if not cfg.SMTP_FROM_EMAIL:
                errors.append("SMTP_FROM_EMAIL is required when EMAIL_NOTIFICATIONS_ENABLED=true.")
            if cfg.SMTP_PORT <= 0:
                errors.append("SMTP_PORT must be a positive integer.")

        if not cfg.INTERNAL_API_KEY:
            warnings.append("INTERNAL_API_KEY is not set in production (retry endpoint uses auth-only mode).")
        elif _looks_placeholder(cfg.INTERNAL_API_KEY):
            errors.append("INTERNAL_API_KEY looks like a placeholder value in production.")

    if loaded_env_file:
        print(f"Loaded env file: {loaded_env_file}")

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
        if args.strict_warnings:
            return 1
    print("Preflight OK.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
