from app.db.session import SessionLocal
from app.models.audit_log import AuditLog


def write_audit_log(
    *,
    action: str,
    resource_type: str,
    resource_id: str,
    actor_user_id: int | None = None,
    detail: str | None = None,
    request_id: str | None = None,
) -> None:
    db = SessionLocal()
    try:
        row = AuditLog(
            actor_user_id=actor_user_id,
            action=action,
            resource_type=resource_type,
            resource_id=resource_id,
            detail=detail,
            request_id=request_id,
        )
        db.add(row)
        db.commit()
    finally:
        db.close()
