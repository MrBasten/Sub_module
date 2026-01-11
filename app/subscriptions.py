from fastapi import APIRouter

from .subscriptions_routes import router as subscriptions_router

router = APIRouter()

router.include_router(subscriptions_router, prefix="")
