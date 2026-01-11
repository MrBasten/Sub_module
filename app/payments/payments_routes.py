import json
from datetime import datetime, timedelta

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.orm import Session

from ..auth.auth_dependencies import get_current_user, get_db
from ..models import (Payment, PaymentStatusEnum, Subscription,
                      SubscriptionStatusEnum, Transaction,
                      TransactionStatusEnum, TransactionTypeEnum, UserRoleEnum)
from .payments_schemas import PaymentResponse, RefundBase, RefundResponse
from .payments_service import (get_all_payments, get_payment_by_id,
                               process_payment, refund_payment)

router = APIRouter(tags=["payments"])

def get_admin_user(current_user: UserRoleEnum = Depends(get_current_user)):
    """Dependency to check if user is admin"""
    if current_user.role != UserRoleEnum.admin:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only admin users can access this resource"
        )
    return current_user

@router.get("/", response_model=list[PaymentResponse])
def get_payments_list(
    db: Session = Depends(get_db),
    current_user: UserRoleEnum = Depends(get_admin_user)
):
    """Get list of all payments (admin only)"""
    payments = get_all_payments(db)
    return payments

@router.get("/{payment_id}", response_model=PaymentResponse)
def get_payment_details(
    payment_id: int,
    db: Session = Depends(get_db),
    current_user: UserRoleEnum = Depends(get_admin_user)
):
    """Get details of a specific payment (admin only)"""
    payment = get_payment_by_id(db, payment_id)
    if not payment:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Payment not found"
        )
    return payment

@router.post("/{payment_id}/refund", response_model=RefundResponse)
def refund_payment_endpoint(
    payment_id: int,
    refund_data: RefundBase,
    db: Session = Depends(get_db),
    current_user: UserRoleEnum = Depends(get_admin_user)
):
    """Refund a payment (admin only)"""
    refund = refund_payment(db, payment_id, refund_data.reason)
    if not refund:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Payment not found"
        )
    return refund

#эндпоинт вебхука для уведомлений от фиктивного платежного шлюза
@router.post("/webhook")
async def payment_webhook(request: Request, db: Session = Depends(get_db)):
    """
    Webhook endpoint for receiving payment notifications from the fake payment gateway

    Expected JSON payload:
    {
        "payment_id": "unique-payment-id",
        "subscription_id": 123,
        "user_id": 456,
        "amount_cents": 1000,
        "status": "success|failed",
        "error_code": "error-code",
        "error_message": "error-message",
        "transaction_id": "gateway-transaction-id",
        "gateway_response": {},
        "timestamp": "iso-timestamp"
    }
    """
    try:
        #разбор данных вебхука
        webhook_data = await request.json()

        #проверка обязательных полей
        required_fields = ["subscription_id", "user_id", "amount_cents", "status", "transaction_id"]
        for field in required_fields:
            if field not in webhook_data:
                raise HTTPException(
                    status_code=400,
                    detail=f"Missing required field: {field}"
                )

        #защита от повторной обработки
        existing = (
            db.query(Payment)
            .filter(Payment.gateway_payment_id == webhook_data.get("payment_id"))
            .first()
        )
        if existing:
            return {
                "success": True,
                "message": "Payment webhook already processed",
                "payment_id": existing.id,
                "status": str(existing.status)
            }

        #создание записи платежа из данных вебхука
        payment_status = PaymentStatusEnum.success if webhook_data["status"] == "success" else PaymentStatusEnum.failed

        db_payment = Payment(
            subscription_id=webhook_data["subscription_id"],
            user_id=webhook_data["user_id"],
            amount_cents=webhook_data["amount_cents"],
            status=payment_status,
            gateway_response=json.dumps(webhook_data.get("gateway_response", {})),
            gateway_payment_id=webhook_data.get("payment_id"),
            gateway_transaction_id=webhook_data.get("transaction_id"),
        )

        db.add(db_payment)
        db.commit()
        db.refresh(db_payment)

        transaction_status = (
            TransactionStatusEnum.completed if payment_status == PaymentStatusEnum.success else TransactionStatusEnum.failed
        )
        db_transaction = Transaction(
            payment_id=db_payment.id,
            user_id=db_payment.user_id,
            subscription_id=db_payment.subscription_id,
            amount_cents=db_payment.amount_cents,
            status=transaction_status,
            kind=TransactionTypeEnum.charge,
        )
        db.add(db_transaction)
        db.commit()

        subscription = db.query(Subscription).filter(Subscription.id == db_payment.subscription_id).first()
        if subscription and subscription.plan:
            if payment_status == PaymentStatusEnum.success:
                if subscription.status != SubscriptionStatusEnum.canceled:
                    subscription.status = SubscriptionStatusEnum.active
                    subscription.end_date = datetime.utcnow() + timedelta(days=subscription.plan.billing_cycle_days)
                    subscription.last_payment_attempt_at = datetime.utcnow()
                    subscription.retry_count = 0
            else:
                subscription.status = SubscriptionStatusEnum.canceled
                subscription.auto_renew_enabled = False
                subscription.end_date = datetime.utcnow()
                subscription.last_payment_attempt_at = datetime.utcnow()
                subscription.retry_count += 1
            db.commit()

        return {
            "success": True,
            "message": "Payment webhook processed successfully",
            "payment_id": db_payment.id,
            "status": str(db_payment.status)
        }

    except json.JSONDecodeError:
        raise HTTPException(status_code=400, detail="Invalid JSON payload")
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Webhook processing error: {str(e)}")

#эндпоинт для запуска платежа через вебхук
@router.post("/initiate-webhook-payment")
async def initiate_webhook_payment(
    subscription_id: int,
    amount_cents: int,
    card_number: str = None,
    card_expiry: str = None,
    card_cvv: str = None,
    current_user: UserRoleEnum = Depends(get_current_user)
):
    """
    Initiate payment processing via webhook to the fake payment gateway

    This endpoint sends a payment request to the standalone fake payment gateway
    which will process it and send back a webhook notification.
    """
    try:
        import uuid

        import httpx

        #подготовка данных платежа для фиктивного шлюза
        payment_data = {
            "payment_id": str(uuid.uuid4()),
            "subscription_id": subscription_id,
            "user_id": current_user.id,
            "amount_cents": amount_cents,
            "webhook_url": "http://localhost:8000/payments/webhook",  #основной url вебхука приложения
            "card_number": card_number,
            "card_expiry": card_expiry,
            "card_cvv": card_cvv
        }

        #отправка запроса в фиктивный платежный шлюз
        async with httpx.AsyncClient() as client:
            response = await client.post(
                "http://localhost:8001/process-payment",  #url фиктивного платежного шлюза
                json=payment_data,
                timeout=30.0
            )

        if response.status_code != 200:
            raise HTTPException(
                status_code=response.status_code,
                detail=f"Payment gateway error: {response.text}"
            )

        return response.json()

    except httpx.HTTPError as e:
        raise HTTPException(
            status_code=500,
            detail=f"Failed to communicate with payment gateway: {str(e)}"
        )
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"Payment initiation error: {str(e)}"
        )
