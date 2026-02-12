import sys
from pathlib import Path

from sqlalchemy.orm import Session
from sqlalchemy.exc import OperationalError, ProgrammingError

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.core.security import hash_password
from app.db.session import SessionLocal
from app.models.booking import Booking, BookingStatus
from app.models.service import Service
from app.models.user import User, UserRole


def get_or_create_user(
    db: Session,
    email: str,
    full_name: str,
    role: UserRole,
    location: str,
    password: str = "password123",
) -> User:
    user = db.query(User).filter(User.email == email).first()
    if user:
        return user

    user = User(
        email=email,
        full_name=full_name,
        hashed_password=hash_password(password),
        role=role,
        location=location,
    )
    db.add(user)
    db.flush()
    return user


def seed() -> None:
    db = SessionLocal()
    try:
        # If migrations were not applied yet, this query will fail.
        db.query(User).limit(1).all()

        provider = get_or_create_user(
            db=db,
            email="provider@buzlink.dev",
            full_name="Demo Provider",
            role=UserRole.provider,
            location="Ikeja, Lagos",
        )
        customer = get_or_create_user(
            db=db,
            email="customer@buzlink.dev",
            full_name="Demo Customer",
            role=UserRole.customer,
            location="Yaba, Lagos",
        )

        electrician = (
            db.query(Service)
            .filter(Service.provider_id == provider.id, Service.title == "24/7 Electrical Repair")
            .first()
        )
        if not electrician:
            electrician = Service(
                provider_id=provider.id,
                category="electrician",
                title="24/7 Electrical Repair",
                description="Emergency and home wiring fixes across Lagos.",
                location="Ikeja, Lagos",
            )
            db.add(electrician)
            db.flush()

        plumber = (
            db.query(Service)
            .filter(Service.provider_id == provider.id, Service.title == "Home Plumbing Fix")
            .first()
        )
        if not plumber:
            plumber = Service(
                provider_id=provider.id,
                category="plumber",
                title="Home Plumbing Fix",
                description="Leak repairs and pipe replacement in Lagos mainland.",
                location="Surulere, Lagos",
            )
            db.add(plumber)
            db.flush()

        existing_booking = (
            db.query(Booking)
            .filter(
                Booking.customer_id == customer.id,
                Booking.provider_id == provider.id,
                Booking.service_id == electrician.id,
            )
            .first()
        )
        if not existing_booking:
            booking = Booking(
                service_id=electrician.id,
                customer_id=customer.id,
                provider_id=provider.id,
                requested_date="2026-02-20",
                note="Power socket sparks in living room.",
                location="Yaba, Lagos",
                status=BookingStatus.pending,
            )
            db.add(booking)

        db.commit()
    except (OperationalError, ProgrammingError) as exc:
        raise RuntimeError("Database is not initialized. Run `alembic upgrade head` first.") from exc
    finally:
        db.close()

    print("Seed complete.")
    print("provider@buzlink.dev / password123")
    print("customer@buzlink.dev / password123")


if __name__ == "__main__":
    seed()
