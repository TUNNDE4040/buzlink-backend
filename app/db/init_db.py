from app.db.session import engine
from app.models.base import Base
from app.models.audit_log import AuditLog
from app.models.booking import Booking
from app.models.dispute import Dispute
from app.models.notification import Notification
from app.models.payment import Payment
from app.models.service import Service
from app.models.user import User


def init_db() -> None:
    # Deprecated for production. Prefer Alembic migrations.
    # Kept for local experiments only.
    _ = (User, Service, Booking, Notification, AuditLog, Payment, Dispute)
    Base.metadata.create_all(bind=engine)
