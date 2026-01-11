from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from ..auth.auth_dependencies import get_current_user, get_db
from ..models import UserRoleEnum
from ..payments.payments_schemas import (SubscriptionPaymentRequest,
                                         SubscriptionPaymentResponse)
from .subscriptions_schemas import (SubscriptionCreate, SubscriptionOut,
                                    TransactionOut)
from .subscriptions_service import (cancel_subscription, create_subscription,
                                    create_subscription_with_payment,
                                    get_all_subscriptions,
                                    get_subscription_by_id,
                                    get_subscription_transactions,
                                    get_user_subscriptions)

router = APIRouter()

def get_admin_user(current_user: dict = Depends(get_current_user)):
    """Dependency to check if user is admin"""
    if current_user.role != UserRoleEnum.admin:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only admin users can access this resource"
        )
    return current_user

@router.post("/", response_model=SubscriptionPaymentResponse)
def create_new_subscription(
    subscription_data: SubscriptionCreate,
    card_number: str = None,
    card_expiry: str = None,
    card_cvv: str = None,
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user)
):
    """
    Create a new subscription with payment

    All subscriptions are paid and require payment processing. This endpoint creates
    a subscription and processes the payment through the fake payment gateway.
    """
    subscription, payment, gateway_result = create_subscription_with_payment(
        db=db,
        subscription_data=subscription_data,
        current_user=current_user,
        card_number=card_number,
        card_expiry=card_expiry,
        card_cvv=card_cvv
    )

    #получение суммы из ответа шлюза с учетом успешного и ошибочного сценариев
    gateway_response = gateway_result["gateway_response"]
    amount_cents = gateway_response.get("amount", gateway_response.get("amount_cents", 0))

    return SubscriptionPaymentResponse(
        success=gateway_result["success"],
        payment_id=payment.id,
        subscription_id=subscription.id,
        amount_cents=amount_cents,
        status=str(subscription.status.name),
        error_code=gateway_result["error_code"],
        error_message=gateway_result["error_message"],
        transaction_id=gateway_result["transaction_id"],
    )

@router.get("/me", response_model=list[SubscriptionOut])
def get_my_subscriptions(
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user)
):
    """Get current user's subscriptions"""
    subscriptions = get_user_subscriptions(db, current_user.id)
    return subscriptions

@router.get("/{subscription_id}", response_model=SubscriptionOut)
def get_subscription(
    subscription_id: int,
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user)
):
    """Get subscription by ID"""
    subscription = get_subscription_by_id(db, subscription_id, current_user.id)
    return subscription

@router.get("/{subscription_id}/transactions", response_model=list[TransactionOut])
def get_subscription_transactions_endpoint(
    subscription_id: int,
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user)
):
    """Get transactions for a subscription"""
    transactions = get_subscription_transactions(db, subscription_id, current_user.id)
    return transactions

@router.get("/", response_model=list[SubscriptionOut])
def get_all_subscriptions_endpoint(
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_admin_user)
):
    """Get all subscriptions (admin only)"""
    subscriptions = get_all_subscriptions(db)
    return subscriptions

@router.post("/{subscription_id}/cancel", response_model=SubscriptionOut)
def cancel_subscription_endpoint(
    subscription_id: int,
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user)
):
    """Cancel a subscription (owner or admin)."""
    user_id = None if current_user.role == UserRoleEnum.admin else current_user.id
    subscription = cancel_subscription(db, subscription_id, user_id=user_id)
    return subscription
