import asyncio
import logging
import os

import uvicorn
from dotenv import load_dotenv
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from .auth.auth_routes import router as auth_router
from .database import Base, SessionLocal, engine
from .notifications.notifications_routes import router as notifications_router
from .payments.payments_routes import router as payments_router
from .plans.plans_routes import router as plans_router
from .promotions.promotions_routes import router as promotions_router
from .subscriptions import router as sub_router
from .subscriptions.renewal_tasks import renewal_loop, scheduler_enabled
from .user import router as user_router

#защита от случайного сброса схемы при импорте
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger(__name__)

app = FastAPI(title="Subscription Service", version="1.0.0")

#cors с разрешением всех источников для локальной разработки
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth_router, prefix="/auth", tags=["auth"])
app.include_router(sub_router, prefix="/subscriptions", tags=["subscriptions"])
app.include_router(user_router, prefix="/users", tags=["users"])
app.include_router(plans_router, prefix="/plans", tags=["plans"])
app.include_router(promotions_router, prefix="/promotions", tags=["promotions"])
app.include_router(payments_router, prefix="/payments", tags=["payments"])
app.include_router(notifications_router, prefix="/notifications", tags=["notifications"])

@app.on_event("startup")
async def startup_event():
    if os.getenv("RESET_DB", "false").lower() in {"1", "true", "yes"}:
        Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    logger.info("Application startup")
    if scheduler_enabled():
        stop_event = asyncio.Event()
        task = asyncio.create_task(renewal_loop(stop_event))
        app.state.renewal_stop_event = stop_event
        app.state.renewal_task = task
        logger.info("Renewal scheduler started")

@app.on_event("shutdown")
async def shutdown_event():
    logger.info("Application shutdown")
    stop_event = getattr(app.state, "renewal_stop_event", None)
    task = getattr(app.state, "renewal_task", None)
    if stop_event and task:
        stop_event.set()
        await task

if __name__ == "__main__":
    uvicorn.run("app.main:app", host="0.0.0.0", port=8000, reload=True)
