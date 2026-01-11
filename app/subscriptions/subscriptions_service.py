from datetime import datetime, timedelta
from typing import Optional

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from ..models import (Plan, Promotion, Subscription, SubscriptionStatusEnum,
                      User)
from ..notifications.notifications_service import create_notification
from ..payments.payments_service import process_payment
from .subscriptions_schemas import SubscriptionCreate


def create_subscription(db: Session, subscription_data: SubscriptionCreate, current_user: User):
    """Create a new subscription for the current user"""
    plan = db.query(Plan).filter(Plan.id == subscription_data.plan_id).first()
    if not plan:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Plan not found")

    existing_subscription = (
        db.query(Subscription)
        .filter(
            Subscription.user_id == current_user.id,
            Subscription.plan_id == subscription_data.plan_id,
            Subscription.status == SubscriptionStatusEnum.active,
        )
        .first()
    )
    if existing_subscription:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Subscription for this plan already exists",
        )

    promotion = None
    if subscription_data.promotion_code:
        promotion = db.query(Promotion).filter(
            Promotion.code == subscription_data.promotion_code,
            Promotion.start_date <= datetime.utcnow(),
            Promotion.end_date >= datetime.utcnow()
        ).first()

        if not promotion:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Invalid promotion code")

    db_subscription = Subscription(
        user_id=current_user.id,
        plan_id=subscription_data.plan_id,
        status=SubscriptionStatusEnum.canceled,
        start_date=datetime.utcnow(),
        promotion_id=promotion.id if promotion else None
    )

    db.add(db_subscription)
    db.commit()
    db.refresh(db_subscription)

    return db_subscription

def _calculate_amount_cents(plan: Plan, promotion: Optional[Promotion], now: datetime) -> int:
    if promotion and promotion.start_date <= now <= promotion.end_date:
        discount = max(0, min(100, promotion.discount_percent))
        return int(plan.price_cents * (100 - discount) / 100)
    return int(plan.price_cents)

def _get_active_promotion(subscription: Subscription, now: datetime) -> Optional[Promotion]:
    if subscription.promotion and subscription.promotion.start_date <= now <= subscription.promotion.end_date:
        return subscription.promotion
    return None

def get_user_subscriptions(db: Session, user_id: int):
    """Get all subscriptions for a specific user"""
    subscriptions = db.query(Subscription).filter(Subscription.user_id == user_id).all()
    return subscriptions

def get_subscription_by_id(db: Session, subscription_id: int, user_id: int = None):
    """Get subscription by ID, optionally checking if it belongs to the user"""
    subscription = db.query(Subscription).filter(Subscription.id == subscription_id).first()
    if not subscription:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Subscription not found")

    if user_id and subscription.user_id != user_id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Subscription not found")

    return subscription

def get_all_subscriptions(db: Session):
    """Get all subscriptions (admin only)"""
    subscriptions = db.query(Subscription).all()
    return subscriptions

def get_subscription_transactions(db: Session, subscription_id: int, user_id: int):
    """Get transactions for a subscription"""
    subscription = get_subscription_by_id(db, subscription_id, user_id)
    return subscription.transactions

def create_subscription_with_payment(db: Session, subscription_data: SubscriptionCreate, current_user: User,
                                   card_number: str = None, card_expiry: str = None, card_cvv: str = None):
    """
    Create a new subscription and process payment

    Args:
        db: Database session
        subscription_data: Subscription data
        current_user: Current user
        card_number: Card number (optional)
        card_expiry: Card expiry date (optional)
        card_cvv: Card CVV (optional)

    Returns:
        Tuple of (subscription, payment, gateway_result)
    """
    subscription = create_subscription(db, subscription_data, current_user)

    plan = db.query(Plan).filter(Plan.id == subscription_data.plan_id).first()
    if not plan:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Plan not found")

    now = datetime.utcnow()
    promotion = subscription.promotion
    amount_cents = _calculate_amount_cents(plan, promotion, now)

    payment, gateway_result = process_payment(
        db=db,
        subscription_id=subscription.id,
        user_id=current_user.id,
        amount_cents=amount_cents,
        card_number=card_number,
        card_expiry=card_expiry,
        card_cvv=card_cvv
    )

    subscription.last_payment_attempt_at = now
    if gateway_result["success"]:
        subscription.status = SubscriptionStatusEnum.active
        subscription.end_date = now + timedelta(days=plan.billing_cycle_days)
        subscription.retry_count = 0
        create_notification(
            db,
            current_user.id,
            "payment_success",
            f"Subscription activated. Next charge on {subscription.end_date.isoformat()}.",
            commit=False,
        )
    else:
        subscription.status = SubscriptionStatusEnum.canceled
        subscription.auto_renew_enabled = False
        subscription.retry_count += 1
        create_notification(
            db,
            current_user.id,
            "payment_failed",
            f"Payment failed for your subscription: {gateway_result.get('error_message', 'Unknown error')}",
            commit=False,
        )

    db.commit()
    db.refresh(subscription)

    return subscription, payment, gateway_result

def renew_subscription(db: Session, subscription: Subscription, max_retries: int = 3):
    now = datetime.utcnow()

    subscription = (
        db.query(Subscription)
        .filter(Subscription.id == subscription.id)
        .with_for_update()
        .first()
    )
    if not subscription:
        return None

    if not subscription.auto_renew_enabled:
        return subscription

    if subscription.status != SubscriptionStatusEnum.active:
        return subscription

    plan = db.query(Plan).filter(Plan.id == subscription.plan_id).first()
    if not plan:
        subscription.status = SubscriptionStatusEnum.expired
        db.commit()
        return subscription

    promotion = _get_active_promotion(subscription, now)
    amount_cents = _calculate_amount_cents(plan, promotion, now)

    payment, gateway_result = process_payment(
        db=db,
        subscription_id=subscription.id,
        user_id=subscription.user_id,
        amount_cents=amount_cents,
    )

    subscription.last_payment_attempt_at = now
    if gateway_result["success"]:
        subscription.status = SubscriptionStatusEnum.active
        subscription.end_date = now + timedelta(days=plan.billing_cycle_days)
        subscription.retry_count = 0
        create_notification(
            db,
            subscription.user_id,
            "renewal_success",
            f"Subscription renewed. Next charge on {subscription.end_date.isoformat()}.",
            commit=False,
        )
    else:
        subscription.retry_count += 1
        subscription.status = SubscriptionStatusEnum.canceled
        subscription.auto_renew_enabled = False
        create_notification(
            db,
            subscription.user_id,
            "renewal_canceled",
            "Subscription canceled after failed renewal.",
            commit=False,
        )

    db.commit()
    db.refresh(subscription)
    return subscription

def cancel_subscription(db: Session, subscription_id: int, user_id: Optional[int] = None):
    subscription = db.query(Subscription).filter(Subscription.id == subscription_id).first()
    if not subscription:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Subscription not found")

    if user_id and subscription.user_id != user_id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Subscription not found")

    subscription.status = SubscriptionStatusEnum.canceled
    subscription.auto_renew_enabled = False

    create_notification(
        db,
        subscription.user_id,
        "subscription_canceled",
        "Subscription canceled.",
        commit=False,
    )

    db.commit()
    db.refresh(subscription)
    return subscription
