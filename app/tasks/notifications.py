from app.core.celery_app import celery_app
from app.services.notifications import queue_booking_created_notification, queue_booking_status_notification


@celery_app.task(name="notifications.booking_created")
def booking_created_task(
    customer_email: str,
    provider_email: str,
    service_title: str,
    requested_date: str,
    location: str,
) -> None:
    queue_booking_created_notification(
        customer_email=customer_email,
        provider_email=provider_email,
        service_title=service_title,
        requested_date=requested_date,
        location=location,
    )


@celery_app.task(name="notifications.booking_status_updated")
def booking_status_updated_task(
    customer_email: str,
    provider_email: str,
    service_title: str,
    status: str,
    requested_date: str,
) -> None:
    queue_booking_status_notification(
        customer_email=customer_email,
        provider_email=provider_email,
        service_title=service_title,
        status=status,
        requested_date=requested_date,
    )
