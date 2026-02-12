from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.db.session import get_db
from app.models.service import Service
from app.models.user import User, UserRole
from app.services.audit import write_audit_log

router = APIRouter(prefix="/admin", tags=["admin"])


def _require_provider(user: User) -> None:
    if user.role != UserRole.provider:
        raise HTTPException(status_code=403, detail="Only providers can access admin endpoints")


@router.get("/users")
def list_users(
    limit: int = Query(50, ge=1, le=200),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    _require_provider(current_user)
    rows = db.query(User).order_by(User.created_at.desc()).limit(limit).all()
    return [
        {
            "id": row.id,
            "email": row.email,
            "full_name": row.full_name,
            "role": row.role.value,
            "location": row.location,
            "is_blocked": row.is_blocked,
        }
        for row in rows
    ]


@router.patch("/users/{user_id}/block")
def block_or_unblock_user(
    user_id: int,
    blocked: bool,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    _require_provider(current_user)
    user = db.get(User, user_id)
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    if user.id == current_user.id:
        raise HTTPException(status_code=400, detail="You cannot block your own account")

    user.is_blocked = blocked
    db.commit()
    db.refresh(user)
    write_audit_log(
        action="admin_user_block_toggle",
        resource_type="user",
        resource_id=str(user.id),
        actor_user_id=current_user.id,
        detail=f"is_blocked={blocked}",
    )
    return {"id": user.id, "email": user.email, "is_blocked": user.is_blocked}


@router.get("/services")
def list_services_for_moderation(
    limit: int = Query(100, ge=1, le=300),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    _require_provider(current_user)
    rows = db.query(Service).order_by(Service.created_at.desc()).limit(limit).all()
    return [
        {
            "id": row.id,
            "provider_id": row.provider_id,
            "category": row.category,
            "title": row.title,
            "location": row.location,
        }
        for row in rows
    ]
