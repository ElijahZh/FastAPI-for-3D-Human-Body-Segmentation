from fastapi import APIRouter

from fastapi_seg.backend.app.api.routes import items, login, private, users, utils, payment
from fastapi_seg.backend.app.core.config import settings

api_router = APIRouter()
api_router.include_router(login.router)
api_router.include_router(users.router)
api_router.include_router(utils.router)
api_router.include_router(items.router)
api_router.include_router(payment.router)


if settings.ENVIRONMENT == "local":
    api_router.include_router(private.router)