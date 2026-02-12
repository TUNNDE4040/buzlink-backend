from pydantic import model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8")

    APP_NAME: str = "Buzlink"
    APP_ENV: str = "development"
    DATABASE_URL: str = "postgresql+psycopg2://postgres:postgres@localhost:5432/buzlink"
    JWT_SECRET_KEY: str = "change-this-in-production"
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60
    MAX_LOGIN_ATTEMPTS: int = 5
    LOGIN_LOCK_MINUTES: int = 15
    AUTH_RATE_LIMIT_WINDOW_SECONDS: int = 60
    AUTH_RATE_LIMIT_MAX_REQUESTS: int = 10
    REDIS_URL: str | None = None
    AUTH_RATE_LIMIT_REDIS_PREFIX: str = "buzlink:auth_rate_limit"
    ASYNC_TASKS_ENABLED: bool = False
    CELERY_BROKER_URL: str | None = None
    CELERY_RESULT_BACKEND: str | None = None
    EMAIL_NOTIFICATIONS_ENABLED: bool = False
    SMTP_HOST: str | None = None
    SMTP_PORT: int = 587
    SMTP_USERNAME: str | None = None
    SMTP_PASSWORD: str | None = None
    SMTP_FROM_EMAIL: str | None = None
    SMTP_USE_TLS: bool = True
    INTERNAL_API_KEY: str | None = None
    ALLOWED_ORIGINS: str = "http://localhost:3000,http://127.0.0.1:5500,http://localhost:5500"

    @property
    def allowed_origins_list(self) -> list[str]:
        return [origin.strip() for origin in self.ALLOWED_ORIGINS.split(",") if origin.strip()]

    @model_validator(mode="after")
    def validate_production_security(self):
        if self.APP_ENV.lower() == "production":
            weak_defaults = {
                "change-this-in-production",
                "replace-with-strong-secret",
                "ci-secret-key",
            }
            if self.JWT_SECRET_KEY in weak_defaults or len(self.JWT_SECRET_KEY) < 32:
                raise ValueError(
                    "In production, JWT_SECRET_KEY must be at least 32 characters and not a default value."
                )
            origins = self.allowed_origins_list
            if not origins:
                raise ValueError("In production, ALLOWED_ORIGINS must not be empty.")
            for origin in origins:
                lowered = origin.lower()
                if "*" in origin or "localhost" in lowered or "127.0.0.1" in lowered:
                    raise ValueError("In production, ALLOWED_ORIGINS must not include wildcard or localhost.")
        return self


settings = Settings()
