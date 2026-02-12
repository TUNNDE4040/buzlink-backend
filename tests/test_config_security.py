import pytest
from pydantic import ValidationError

from app.core.config import Settings


def test_production_rejects_weak_jwt_secret():
    with pytest.raises(ValidationError):
        Settings(
            APP_ENV="production",
            DATABASE_URL="sqlite:///./dummy.db",
            JWT_SECRET_KEY="short-secret",
            ALLOWED_ORIGINS="https://app.buzlink.com",
        )


def test_production_accepts_strong_jwt_secret():
    cfg = Settings(
        APP_ENV="production",
        DATABASE_URL="sqlite:///./dummy.db",
        JWT_SECRET_KEY="this-is-a-very-strong-jwt-secret-12345",
        ALLOWED_ORIGINS="https://app.buzlink.com",
    )
    assert cfg.APP_ENV == "production"
