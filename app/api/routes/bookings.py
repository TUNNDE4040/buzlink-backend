from typing import Literal
from datetime import datetime, timezone

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query
from sqlalchemy import asc, desc
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.db.session import get_db
from app.models.booking import Booking, BookingStatus
from app.models.service import Service
from app.models.user import User, UserRole
from app.schemas.booking import BookingCreate, BookingOut, BookingStatusUpdate
from app.services.notifications import (
    dispatch_booking_created_notification,
    dispatch_booking_status_notification,
)

router = APIRouter(prefix="/bookings", tags=["bookings"])


@router.post("", response_model=BookingOut)
def create_booking(
    payload: BookingCreate,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    if current_user.role != UserRole.customer:
        raise HTTPException(status_code=403, detail="Only customers can create bookings")

    service = db.get(Service, payload.service_id)
    if not service:
        raise HTTPException(status_code=404, detail="Service not found")
    if service.provider_id == current_user.id:
        raise HTTPException(status_code=400, detail="You cannot book your own service")

    booking = Booking(
        service_id=service.id,
        customer_id=current_user.id,
        provider_id=service.provider_id,
        requested_date=payload.requested_date,
        note=payload.note,
        location=payload.location,
        status=BookingStatus.pending,
    )
    db.add(booking)
    db.commit()
    db.refresh(booking)

    provider = db.get(User, booking.provider_id)
    if provider:
        background_tasks.add_task(
            dispatch_booking_created_notification,
            customer_email=current_user.email,
            provider_email=provider.email,
            service_title=service.title,
            requested_date=booking.requested_date,
            location=booking.location,
        )
    return booking


@router.get("/mine", response_model=list[BookingOut])
def list_my_bookings(
    status: BookingStatus | None = None,
    skip: int = Query(0, ge=0),
    limit: int = Query(20, ge=1, le=100),
    sort_by: Literal["created_at", "requested_date", "status"] = "created_at",
    sort_order: Literal["asc", "desc"] = "desc",
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    sort_columns = {
        "created_at": Booking.created_at,
        "requested_date": Booking.requested_date,
        "status": Booking.status,
    }
    sort_column = sort_columns[sort_by]

    if current_user.role == UserRole.customer:
        query = db.query(Booking).filter(Booking.customer_id == current_user.id)
    else:
        query = db.query(Booking).filter(Booking.provider_id == current_user.id)

    if status:
        query = query.filter(Booking.status == status)

    query = query.order_by(asc(sort_column) if sort_order == "asc" else desc(sort_column))
    return query.offset(skip).limit(limit).all()


@router.patch("/{booking_id}/status", response_model=BookingOut)
def update_booking_status(
    booking_id: int,
    payload: BookingStatusUpdate,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    booking = db.get(Booking, booking_id)
    if not booking:
        raise HTTPException(status_code=404, detail="Booking not found")

    if current_user.role != UserRole.provider or booking.provider_id != current_user.id:
        raise HTTPException(status_code=403, detail="Only the assigned provider can update this booking")
    if booking.status != BookingStatus.pending:
        raise HTTPException(status_code=400, detail="Only pending bookings can be updated")

    booking.status = payload.status
    booking.updated_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(booking)

    customer = db.get(User, booking.customer_id)
    service = db.get(Service, booking.service_id)
    if customer and service:
        background_tasks.add_task(
            dispatch_booking_status_notification,
            customer_email=customer.email,
            provider_email=current_user.email,
            service_title=service.title,
            status=booking.status.value,
            requested_date=booking.requested_date,
        )
    return booking
