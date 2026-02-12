from celery import Celery

from app.core.config import settings

broker = settings.CELERY_BROKER_URL or settings.REDIS_URL or "redis://localhost:6379/0"
backend = settings.CELERY_RESULT_BACKEND or broker

celery_app = Celery("buzlink", broker=broker, backend=backend)
celery_app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="UTC",
    enable_utc=True,
)
