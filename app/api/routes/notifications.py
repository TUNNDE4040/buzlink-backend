from fastapi import APIRouter, Depends, HTTPException, Query

from app.api.deps import get_current_user
from app.core.config import settings
from app.models.user import User, UserRole
from fastapi import Header
from app.services.notifications import list_failed_notifications, retry_failed_notifications

router = APIRouter(prefix="/notifications", tags=["notifications"])


def _require_provider(current_user: User) -> None:
    if current_user.role != UserRole.provider:
        raise HTTPException(status_code=403, detail="Only providers can access notification retries")


def _require_internal_api_key(internal_api_key: str | None) -> None:
    if settings.INTERNAL_API_KEY:
        if not internal_api_key or internal_api_key != settings.INTERNAL_API_KEY:
            raise HTTPException(status_code=401, detail="Invalid internal API key")


@router.get("/failed")
def get_failed_notifications(
    limit: int = Query(20, ge=1, le=200),
    current_user: User = Depends(get_current_user),
):
    _require_provider(current_user)
    rows = list_failed_notifications(limit=limit)
    return [
        {
            "id": row.id,
            "event_type": row.event_type,
            "recipient_email": row.recipient_email,
            "status": row.status.value,
            "attempt_count": row.attempt_count,
            "error_message": row.error_message,
            "created_at": row.created_at.isoformat() if row.created_at else None,
            "last_attempt_at": row.last_attempt_at.isoformat() if row.last_attempt_at else None,
        }
        for row in rows
    ]


@router.post("/retry-failed")
def retry_failed(
    limit: int = Query(100, ge=1, le=500),
    internal_api_key: str | None = Header(default=None, alias="X-Internal-API-Key"),
    current_user: User = Depends(get_current_user),
):
    _require_provider(current_user)
    _require_internal_api_key(internal_api_key)
    return retry_failed_notifications(limit=limit)
