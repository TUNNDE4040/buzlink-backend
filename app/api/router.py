from fastapi import APIRouter

from app.api.routes.auth import router as auth_router
from app.api.routes.admin import router as admin_router
from app.api.routes.bookings import router as bookings_router
from app.api.routes.metrics import router as metrics_router
from app.api.routes.notifications import router as notifications_router
from app.api.routes.payments import router as payments_router
from app.api.routes.services import router as services_router

api_router = APIRouter()
api_router.include_router(auth_router)
api_router.include_router(admin_router)
api_router.include_router(services_router)
api_router.include_router(bookings_router)
api_router.include_router(notifications_router)
api_router.include_router(metrics_router)
api_router.include_router(payments_router)
