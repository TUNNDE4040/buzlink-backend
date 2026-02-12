from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.db.session import get_db
from app.models.booking import Booking
from app.models.dispute import Dispute, DisputeStatus
from app.models.payment import Payment, PaymentStatus, PayoutStatus
from app.models.user import User, UserRole
from app.schemas.payment import (
    DisputeCreate,
    DisputeOut,
    DisputeResolve,
    PaymentInitialize,
    PaymentOut,
    PaymentStatusUpdate,
)
from app.services.audit import write_audit_log

router = APIRouter(prefix="/payments", tags=["payments"])


@router.post("/initialize", response_model=PaymentOut)
def initialize_payment(
    payload: PaymentInitialize,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    if current_user.role != UserRole.customer:
        raise HTTPException(status_code=403, detail="Only customers can initialize payments")

    booking = db.get(Booking, payload.booking_id)
    if not booking:
        raise HTTPException(status_code=404, detail="Booking not found")
    if booking.customer_id != current_user.id:
        raise HTTPException(status_code=403, detail="You can only pay for your own booking")

    existing = db.query(Payment).filter(Payment.booking_id == booking.id).first()
    if existing:
        raise HTTPException(status_code=400, detail="Payment already initialized for this booking")

    row = Payment(
        booking_id=booking.id,
        customer_id=current_user.id,
        provider_id=booking.provider_id,
        amount_kobo=payload.amount_kobo,
        currency=payload.currency.upper(),
        status=PaymentStatus.pending,
        payout_status=PayoutStatus.pending,
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    write_audit_log(
        action="payment_initialized",
        resource_type="payment",
        resource_id=str(row.id),
        actor_user_id=current_user.id,
        detail=f"booking_id={booking.id},amount_kobo={row.amount_kobo}",
    )
    return row


@router.patch("/{payment_id}/status", response_model=PaymentOut)
def update_payment_status(
    payment_id: int,
    payload: PaymentStatusUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    payment = db.get(Payment, payment_id)
    if not payment:
        raise HTTPException(status_code=404, detail="Payment not found")
    if current_user.role != UserRole.provider and current_user.id != payment.customer_id:
        raise HTTPException(status_code=403, detail="Not allowed to update this payment")

    payment.status = payload.status
    if payload.status == PaymentStatus.paid:
        payment.payout_status = PayoutStatus.processing
    if payload.status == PaymentStatus.refunded:
        payment.payout_status = PayoutStatus.pending

    db.commit()
    db.refresh(payment)
    write_audit_log(
        action="payment_status_updated",
        resource_type="payment",
        resource_id=str(payment.id),
        actor_user_id=current_user.id,
        detail=f"status={payment.status.value}",
    )
    return payment


@router.get("/mine", response_model=list[PaymentOut])
def list_my_payments(
    status: PaymentStatus | None = Query(default=None),
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=20, ge=1, le=100),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    query = db.query(Payment)
    if current_user.role == UserRole.customer:
        query = query.filter(Payment.customer_id == current_user.id)
    elif current_user.role == UserRole.provider:
        query = query.filter(Payment.provider_id == current_user.id)
    else:
        raise HTTPException(status_code=403, detail="Only customers/providers can list payments")

    if status is not None:
        query = query.filter(Payment.status == status)

    rows = query.order_by(Payment.id.desc()).offset(skip).limit(limit).all()
    return rows


@router.post("/disputes", response_model=DisputeOut)
def open_dispute(
    payload: DisputeCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    payment = db.get(Payment, payload.payment_id)
    if not payment:
        raise HTTPException(status_code=404, detail="Payment not found")

    if current_user.id not in {payment.customer_id, payment.provider_id}:
        raise HTTPException(status_code=403, detail="Not allowed to dispute this payment")

    row = Dispute(
        payment_id=payment.id,
        booking_id=payment.booking_id,
        opened_by_user_id=current_user.id,
        reason=payload.reason,
        status=DisputeStatus.open,
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    write_audit_log(
        action="dispute_opened",
        resource_type="dispute",
        resource_id=str(row.id),
        actor_user_id=current_user.id,
        detail=f"payment_id={payment.id}",
    )
    return row


@router.patch("/disputes/{dispute_id}", response_model=DisputeOut)
def resolve_dispute(
    dispute_id: int,
    payload: DisputeResolve,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    if current_user.role != UserRole.provider:
        raise HTTPException(status_code=403, detail="Only providers can resolve disputes")
    if payload.status == DisputeStatus.open:
        raise HTTPException(status_code=400, detail="Resolution status must be resolved or rejected")

    dispute = db.get(Dispute, dispute_id)
    if not dispute:
        raise HTTPException(status_code=404, detail="Dispute not found")

    dispute.status = payload.status
    dispute.resolution_note = payload.resolution_note
    dispute.resolved_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(dispute)
    write_audit_log(
        action="dispute_resolved",
        resource_type="dispute",
        resource_id=str(dispute.id),
        actor_user_id=current_user.id,
        detail=f"status={dispute.status.value}",
    )
    return dispute
