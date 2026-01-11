import asyncio
import logging
import os
from datetime import datetime, timedelta

from sqlalchemy.orm import Session

from ..database import SessionLocal
from ..models import Subscription, SubscriptionStatusEnum
from ..notifications.notifications_service import create_notification
from .subscriptions_service import renew_subscription

logger = logging.getLogger(__name__)

def scheduler_enabled() -> bool:
    if os.getenv("PYTEST_CURRENT_TEST"):
        return False
    return os.getenv("SCHEDULER_ENABLED", "true").lower() in {"1", "true", "yes"}

def _retry_delay() -> timedelta:
    minutes = int(os.getenv("RENEWAL_RETRY_DELAY_MINUTES", "60"))
    return timedelta(minutes=minutes)

def _max_retries() -> int:
    return int(os.getenv("RENEWAL_MAX_RETRIES", "3"))

def process_due_subscriptions(db: Session) -> int:
    now = datetime.utcnow()
    processed = 0

    expiring = (
        db.query(Subscription)
        .filter(
            Subscription.auto_renew_enabled.is_(False),
            Subscription.status == SubscriptionStatusEnum.active,
            Subscription.end_date.isnot(None),
            Subscription.end_date <= now,
        )
        .all()
    )
    for subscription in expiring:
        subscription.status = SubscriptionStatusEnum.expired
        create_notification(
            db,
            subscription.user_id,
            "subscription_expired",
            "Subscription expired.",
            commit=False,
        )
        processed += 1
    if expiring:
        db.commit()

    due_active = (
        db.query(Subscription)
        .filter(
            Subscription.auto_renew_enabled.is_(True),
            Subscription.status == SubscriptionStatusEnum.active,
            Subscription.end_date.isnot(None),
            Subscription.end_date <= now,
        )
        .all()
    )
    for subscription in due_active:
        renew_subscription(db, subscription, max_retries=_max_retries())
        processed += 1

    retry_after = now - _retry_delay()
    _ = retry_after

    return processed

async def renewal_loop(stop_event: asyncio.Event):
    interval_seconds = int(os.getenv("RENEWAL_INTERVAL_SECONDS", "60"))
    while not stop_event.is_set():
        try:
            with SessionLocal() as db:
                processed = process_due_subscriptions(db)
                if processed:
                    logger.info("Renewal cycle processed %s subscriptions", processed)
        except Exception:
            logger.exception("Renewal cycle failed")

        try:
            await asyncio.wait_for(stop_event.wait(), timeout=interval_seconds)
        except asyncio.TimeoutError:
            continue
