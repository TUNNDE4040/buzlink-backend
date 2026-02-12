from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.db.session import get_db
from app.models.booking import Booking, BookingStatus
from app.models.service import Service
from app.models.user import User, UserRole

router = APIRouter(prefix="/metrics", tags=["metrics"])


@router.get("/overview")
def get_overview_metrics(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    if current_user.role != UserRole.provider:
        raise HTTPException(status_code=403, detail="Only providers can access metrics")

    total_users = db.query(func.count(User.id)).scalar() or 0
    total_customers = db.query(func.count(User.id)).filter(User.role == UserRole.customer).scalar() or 0
    total_providers = db.query(func.count(User.id)).filter(User.role == UserRole.provider).scalar() or 0
    total_services = db.query(func.count(Service.id)).scalar() or 0
    total_bookings = db.query(func.count(Booking.id)).scalar() or 0
    pending_bookings = (
        db.query(func.count(Booking.id)).filter(Booking.status == BookingStatus.pending).scalar() or 0
    )
    accepted_bookings = (
        db.query(func.count(Booking.id)).filter(Booking.status == BookingStatus.accepted).scalar() or 0
    )
    rejected_bookings = (
        db.query(func.count(Booking.id)).filter(Booking.status == BookingStatus.rejected).scalar() or 0
    )

    acceptance_rate = round((accepted_bookings / total_bookings) * 100, 2) if total_bookings else 0.0
    rejection_rate = round((rejected_bookings / total_bookings) * 100, 2) if total_bookings else 0.0

    return {
        "users": {
            "total": total_users,
            "customers": total_customers,
            "providers": total_providers,
        },
        "services": {
            "total": total_services,
        },
        "bookings": {
            "total": total_bookings,
            "pending": pending_bookings,
            "accepted": accepted_bookings,
            "rejected": rejected_bookings,
            "acceptance_rate_percent": acceptance_rate,
            "rejection_rate_percent": rejection_rate,
        },
    }


@router.get("/trends")
def get_trend_metrics(
    days: int = 7,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    if current_user.role != UserRole.provider:
        raise HTTPException(status_code=403, detail="Only providers can access metrics")
    if days < 1 or days > 90:
        raise HTTPException(status_code=400, detail="days must be between 1 and 90")

    since = datetime.now(timezone.utc) - timedelta(days=days)
    bookings_by_day = (
        db.query(func.date(Booking.created_at), func.count(Booking.id))
        .filter(Booking.created_at >= since)
        .group_by(func.date(Booking.created_at))
        .all()
    )
    accepted_by_day = (
        db.query(func.date(Booking.updated_at), func.count(Booking.id))
        .filter(Booking.updated_at >= since, Booking.status == BookingStatus.accepted)
        .group_by(func.date(Booking.updated_at))
        .all()
    )

    response_times = (
        db.query(Booking.created_at, Booking.updated_at)
        .filter(
            Booking.updated_at.isnot(None),
            Booking.status.in_([BookingStatus.accepted, BookingStatus.rejected]),
            Booking.updated_at >= since,
        )
        .all()
    )
    response_hours = []
    for created_at, updated_at in response_times:
        if created_at and updated_at:
            response_hours.append((updated_at - created_at).total_seconds() / 3600)
    avg_response_hours = round(sum(response_hours) / len(response_hours), 2) if response_hours else None

    return {
        "window_days": days,
        "bookings_by_day": [{"date": str(day), "count": count} for day, count in bookings_by_day],
        "accepted_by_day": [{"date": str(day), "count": count} for day, count in accepted_by_day],
        "avg_provider_response_hours": avg_response_hours,
    }
