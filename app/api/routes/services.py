from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import asc, desc, func
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.db.session import get_db
from app.models.service import Service
from app.models.user import User, UserRole
from app.schemas.service import ServiceCreate, ServiceOut

router = APIRouter(prefix="/services", tags=["services"])


@router.post("", response_model=ServiceOut)
def create_service(
    payload: ServiceCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    if current_user.role != UserRole.provider:
        raise HTTPException(status_code=403, detail="Only providers can create services")

    service = Service(
        provider_id=current_user.id,
        category=payload.category,
        title=payload.title,
        description=payload.description,
        location=payload.location,
    )
    db.add(service)
    db.commit()
    db.refresh(service)
    return service


@router.get("", response_model=list[ServiceOut])
def list_services(
    category: str | None = None,
    location: str | None = None,
    skip: int = Query(0, ge=0),
    limit: int = Query(20, ge=1, le=100),
    sort_by: Literal["created_at", "title", "category"] = "created_at",
    sort_order: Literal["asc", "desc"] = "desc",
    db: Session = Depends(get_db),
):
    query = db.query(Service)
    if category:
        query = query.filter(Service.category == category)
    if location:
        query = query.filter(func.lower(Service.location).contains(location.lower()))

    sort_columns = {
        "created_at": Service.created_at,
        "title": Service.title,
        "category": Service.category,
    }
    sort_column = sort_columns[sort_by]
    query = query.order_by(asc(sort_column) if sort_order == "asc" else desc(sort_column))
    return query.offset(skip).limit(limit).all()
