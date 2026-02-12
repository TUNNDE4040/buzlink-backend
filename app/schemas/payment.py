from pydantic import BaseModel, ConfigDict, Field

from app.models.dispute import DisputeStatus
from app.models.payment import PaymentStatus, PayoutStatus


class PaymentInitialize(BaseModel):
    booking_id: int
    amount_kobo: int = Field(ge=100)
    currency: str = Field(default="NGN", min_length=3, max_length=10)


class PaymentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    booking_id: int
    customer_id: int
    provider_id: int
    amount_kobo: int
    currency: str
    status: PaymentStatus
    payout_status: PayoutStatus


class PaymentStatusUpdate(BaseModel):
    status: PaymentStatus


class DisputeCreate(BaseModel):
    payment_id: int
    reason: str = Field(min_length=10, max_length=2000)


class DisputeResolve(BaseModel):
    status: DisputeStatus
    resolution_note: str | None = Field(default=None, max_length=2000)


class DisputeOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    payment_id: int
    booking_id: int
    opened_by_user_id: int
    reason: str
    status: DisputeStatus
    resolution_note: str | None
