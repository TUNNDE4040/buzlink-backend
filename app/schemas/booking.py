from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.models.booking import BookingStatus


class BookingCreate(BaseModel):
    service_id: int
    requested_date: str = Field(description="ISO date string e.g. 2026-02-20")
    note: str | None = None
    location: str

    @field_validator("location")
    @classmethod
    def lagos_only(cls, v: str) -> str:
        if "lagos" not in v.lower():
            raise ValueError("Location must be in Lagos")
        return v


class BookingStatusUpdate(BaseModel):
    status: BookingStatus


class BookingOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    service_id: int
    customer_id: int
    provider_id: int
    requested_date: str
    note: str | None
    location: str
    status: BookingStatus
