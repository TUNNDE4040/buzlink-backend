import logging
import smtplib
from datetime import datetime, timezone
from email.message import EmailMessage

from sqlalchemy.orm import Session

from app.core.config import settings
from app.db.session import SessionLocal
from app.models.notification import Notification, NotificationStatus

logger = logging.getLogger("buzlink.notifications")


def _smtp_ready() -> bool:
    return bool(
        settings.EMAIL_NOTIFICATIONS_ENABLED
        and settings.SMTP_HOST
        and settings.SMTP_FROM_EMAIL
        and settings.SMTP_USERNAME
        and settings.SMTP_PASSWORD
    )


def send_email(to_email: str, subject: str, body: str) -> bool:
    if not _smtp_ready():
        return False

    message = EmailMessage()
    message["From"] = settings.SMTP_FROM_EMAIL
    message["To"] = to_email
    message["Subject"] = subject
    message.set_content(body)

    with smtplib.SMTP(settings.SMTP_HOST, settings.SMTP_PORT, timeout=10) as server:
        if settings.SMTP_USE_TLS:
            server.starttls()
        server.login(settings.SMTP_USERNAME, settings.SMTP_PASSWORD)
        server.send_message(message)
    return True


def _create_notification(event_type: str, recipient_email: str, subject: str, body: str) -> int:
    db = SessionLocal()
    try:
        notification = Notification(
            event_type=event_type,
            recipient_email=recipient_email,
            subject=subject,
            body=body,
            status=NotificationStatus.pending,
        )
        db.add(notification)
        db.commit()
        db.refresh(notification)
        return notification.id
    finally:
        db.close()


def _to_utc(dt: datetime | None) -> datetime | None:
    if dt is None:
        return None
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def _retry_delay_seconds(attempt_count: int) -> int:
    # Exponential backoff: 30s, 60s, 120s, ... capped at 1h.
    base = 30
    return min(3600, base * (2 ** max(0, attempt_count - 1)))


def _can_retry(notification: Notification, now: datetime) -> bool:
    last_attempt = _to_utc(notification.last_attempt_at)
    if last_attempt is None:
        return True
    delay = _retry_delay_seconds(notification.attempt_count)
    return (now - last_attempt).total_seconds() >= delay


def _send_and_update(notification: Notification, db: Session) -> bool:
    notification.attempt_count += 1
    notification.last_attempt_at = datetime.now(timezone.utc)

    try:
        delivered = send_email(
            to_email=notification.recipient_email,
            subject=notification.subject,
            body=notification.body,
        )
        if delivered:
            notification.status = NotificationStatus.sent
            notification.sent_at = datetime.now(timezone.utc)
            notification.error_message = None
            db.commit()
            return True

        notification.status = NotificationStatus.failed
        notification.error_message = "SMTP not configured or notifications disabled"
        db.commit()
        return False
    except Exception as exc:
        notification.status = NotificationStatus.failed
        notification.error_message = str(exc)[:500]
        db.commit()
        logger.exception("Failed sending notification id=%s", notification.id)
        return False


def _dispatch_notification(notification_id: int) -> None:
    db = SessionLocal()
    try:
        notification = db.get(Notification, notification_id)
        if not notification:
            return

        _send_and_update(notification, db)
    finally:
        db.close()


def list_failed_notifications(limit: int = 100) -> list[Notification]:
    db = SessionLocal()
    try:
        return (
            db.query(Notification)
            .filter(Notification.status == NotificationStatus.failed)
            .order_by(Notification.created_at.asc())
            .limit(limit)
            .all()
        )
    finally:
        db.close()


def retry_failed_notifications(limit: int = 100) -> dict[str, int]:
    db = SessionLocal()
    try:
        rows = (
            db.query(Notification)
            .filter(Notification.status == NotificationStatus.failed)
            .order_by(Notification.created_at.asc())
            .limit(limit)
            .all()
        )
        now = datetime.now(timezone.utc)
        checked = 0
        retried = 0
        sent = 0
        failed = 0

        for notification in rows:
            checked += 1
            if not _can_retry(notification, now):
                continue

            retried += 1
            if _send_and_update(notification, db):
                sent += 1
            else:
                failed += 1

        return {
            "checked": checked,
            "retried": retried,
            "sent": sent,
            "failed": failed,
        }
    finally:
        db.close()


def queue_booking_created_notification(
    customer_email: str,
    provider_email: str,
    service_title: str,
    requested_date: str,
    location: str,
) -> None:
    subject = "New Buzlink Booking Request"
    customer_body = (
        f"Your booking request for '{service_title}' was created.\n"
        f"Requested date: {requested_date}\n"
        f"Location: {location}\n"
        "You will be notified when the provider responds."
    )
    provider_body = (
        f"You have a new booking request for '{service_title}'.\n"
        f"Requested date: {requested_date}\n"
        f"Location: {location}\n"
        "Log in to Buzlink to accept or reject this booking."
    )

    customer_notification_id = _create_notification(
        event_type="booking_created",
        recipient_email=customer_email,
        subject=subject,
        body=customer_body,
    )
    provider_notification_id = _create_notification(
        event_type="booking_created",
        recipient_email=provider_email,
        subject=subject,
        body=provider_body,
    )
    _dispatch_notification(customer_notification_id)
    _dispatch_notification(provider_notification_id)


def queue_booking_status_notification(
    customer_email: str,
    provider_email: str,
    service_title: str,
    status: str,
    requested_date: str,
) -> None:
    pretty_status = status.capitalize()
    subject = f"Buzlink Booking {pretty_status}"
    customer_body = (
        f"Your booking for '{service_title}' is now '{status}'.\n"
        f"Requested date: {requested_date}\n"
        "Check your dashboard for details."
    )
    provider_body = (
        f"You updated a booking for '{service_title}' to '{status}'.\n"
        f"Requested date: {requested_date}\n"
        "This is a confirmation copy."
    )

    customer_notification_id = _create_notification(
        event_type="booking_status_updated",
        recipient_email=customer_email,
        subject=subject,
        body=customer_body,
    )
    provider_notification_id = _create_notification(
        event_type="booking_status_updated",
        recipient_email=provider_email,
        subject=subject,
        body=provider_body,
    )
    _dispatch_notification(customer_notification_id)
    _dispatch_notification(provider_notification_id)


def dispatch_booking_created_notification(**kwargs) -> None:
    if settings.ASYNC_TASKS_ENABLED:
        try:
            from app.tasks.notifications import booking_created_task

            booking_created_task.delay(**kwargs)
            return
        except Exception:
            logger.exception("Failed to enqueue booking-created task; falling back to sync send")
    queue_booking_created_notification(**kwargs)


def dispatch_booking_status_notification(**kwargs) -> None:
    if settings.ASYNC_TASKS_ENABLED:
        try:
            from app.tasks.notifications import booking_status_updated_task

            booking_status_updated_task.delay(**kwargs)
            return
        except Exception:
            logger.exception("Failed to enqueue booking-status task; falling back to sync send")
    queue_booking_status_notification(**kwargs)
