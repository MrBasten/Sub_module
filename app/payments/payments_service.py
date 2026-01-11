import json
import logging
import os
import uuid
from datetime import datetime

import httpx
from sqlalchemy.orm import Session

from ..models import (Payment, PaymentStatusEnum, Refund, Subscription,
                      SubscriptionStatusEnum, Transaction,
                      TransactionStatusEnum, TransactionTypeEnum)
from ..notifications.notifications_service import create_notification
from .payments_schemas import PaymentCreate, RefundResponse

logger = logging.getLogger(__name__)

#конфигурация api платежного шлюза
FAKE_PAYMENT_GATEWAY_URL = os.environ.get("FAKE_PAYMENT_GATEWAY_URL", "http://localhost:8001")
FAKE_PAYMENT_ERROR_INVALID_AMOUNT = "9001"
FAKE_PAYMENT_ERROR_BANK_UNAVAILABLE = "5001"
FAKE_PAYMENT_ERROR_GATEWAY = "2002"

def get_all_payments(db: Session, skip: int = 0, limit: int = 100):
    """Get all payments from database"""
    logger.debug(f"Retrieving all payments with skip={skip}, limit={limit}")
    return db.query(Payment).offset(skip).limit(limit).all()

def get_payment_by_id(db: Session, payment_id: int):
    """Get payment by ID"""
    logger.debug(f"Retrieving payment by ID: {payment_id}")
    return db.query(Payment).filter(Payment.id == payment_id).first()


def create_payment(db: Session, payment: PaymentCreate):
    """Create a new payment"""
    logger.info(f"Creating new payment for subscription {payment.subscription_id}, user {payment.user_id}, amount {payment.amount_cents} cents, status {payment.status}")

    db_payment = Payment(
        subscription_id=payment.subscription_id,
        user_id=payment.user_id,
        amount_cents=payment.amount_cents,
        status=payment.status,
        gateway_response=payment.gateway_response
    )
    db.add(db_payment)
    db.commit()
    db.refresh(db_payment)

    logger.info(f"Payment created successfully, ID: {db_payment.id}")
    return db_payment

def process_payment(db: Session, subscription_id: int, user_id: int, amount_cents: int,
                   card_number: str = None, card_expiry: str = None, card_cvv: str = None):
    """
    Process a payment through the fake payment gateway via HTTP API

    Args:
        db: Database session
        subscription_id: Subscription ID
        user_id: User ID
        amount_cents: Payment amount in cents
        card_number: Card number (optional)
        card_expiry: Card expiry date (optional)
        card_cvv: Card CVV (optional)

    Returns:
        Tuple of (Payment, gateway_response)
    """
    logger.info(f"Starting payment processing for subscription {subscription_id}, user {user_id}, amount {amount_cents} cents")

    if amount_cents <= 0:
        gateway_result = {
            "success": False,
            "error_code": FAKE_PAYMENT_ERROR_INVALID_AMOUNT,
            "error_message": "Invalid payment amount",
            "transaction_id": None,
            "gateway_response": {},
        }
    else:
        gateway_result = None

    payment_data = {
        "payment_id": str(uuid.uuid4()),
        "subscription_id": subscription_id,
        "user_id": user_id,
        "amount_cents": amount_cents,
        "webhook_url": "http://localhost:8000/payments/webhook",
        "card_number": card_number,
        "card_expiry": card_expiry,
        "card_cvv": card_cvv
    }

    logger.debug(f"Payment data being sent to gateway: {json.dumps(payment_data, default=str)}")

    if gateway_result is None:
        #отправка запроса в фиктивный платежный шлюз по http
        try:
            with httpx.Client() as client:
                response = client.post(
                    f"{FAKE_PAYMENT_GATEWAY_URL}/process-payment",
                    json=payment_data,
                    timeout=30.0
                )

            if response.status_code != 200:
                raise Exception(f"Payment gateway error: {response.text}")

            gateway_result = response.json()
        except httpx.HTTPError as e:
            gateway_result = {
                "success": False,
                "error_code": FAKE_PAYMENT_ERROR_BANK_UNAVAILABLE,
                "error_message": f"Failed to communicate with payment gateway: {str(e)}",
                "transaction_id": None,
                "gateway_response": {},
            }
        except Exception as e:
            gateway_result = {
                "success": False,
                "error_code": FAKE_PAYMENT_ERROR_GATEWAY,
                "error_message": f"Payment processing error: {str(e)}",
                "transaction_id": None,
                "gateway_response": {},
            }

    payment_status = PaymentStatusEnum.success if gateway_result["success"] else PaymentStatusEnum.failed

    #получение ответа шлюза с учетом успешного и ошибочного сценариев
    gateway_response_data = gateway_result.get("gateway_response", {})
    if not gateway_response_data:
        #формирование минимального ответа при отсутствии данных шлюза
        gateway_response_data = {
            "status": "success" if gateway_result["success"] else "failed",
            "error_code": gateway_result.get("error_code", "unknown"),
            "error_message": gateway_result.get("error_message", "Payment processing error")
        }

    db_payment = Payment(
        subscription_id=subscription_id,
        user_id=user_id,
        amount_cents=amount_cents,
        status=payment_status,
        gateway_response=json.dumps(gateway_response_data),
        gateway_payment_id=payment_data["payment_id"],
        gateway_transaction_id=gateway_result.get("transaction_id"),
    )

    db.add(db_payment)
    db.commit()
    db.refresh(db_payment)

    transaction_status = (
        TransactionStatusEnum.completed if gateway_result["success"] else TransactionStatusEnum.failed
    )
    db_transaction = Transaction(
        payment_id=db_payment.id,
        user_id=user_id,
        subscription_id=subscription_id,
        amount_cents=amount_cents,
        status=transaction_status,
        kind=TransactionTypeEnum.charge,
    )
    db.add(db_transaction)
    db.commit()

    if gateway_result["success"]:
        logger.info(f"Payment processed successfully for subscription {subscription_id}, payment ID: {db_payment.id}, status: {payment_status}")
    else:
        logger.warning(f"Payment failed for subscription {subscription_id}, payment ID: {db_payment.id}, status: {payment_status}, error: {gateway_response_data.get('error_message', 'Unknown error')}")

    return db_payment, gateway_result

def refund_payment(db: Session, payment_id: int, reason: str = None):
    """Refund a payment"""
    logger.info(f"Starting refund process for payment ID: {payment_id}")

    payment = db.query(Payment).filter(Payment.id == payment_id).first()
    if not payment:
        logger.warning(f"Refund failed: Payment ID {payment_id} not found")
        return None
    if payment.status != PaymentStatusEnum.success:
        logger.warning(f"Refund failed: Payment ID {payment_id} not successful")
        return None
    existing_refund = db.query(Refund).filter(Refund.payment_id == payment_id).first()
    if existing_refund:
        logger.warning(f"Refund failed: Payment ID {payment_id} already refunded")
        return None

    subscription = (
        db.query(Subscription)
        .filter(Subscription.id == payment.subscription_id)
        .first()
    )
    if subscription:
        subscription.status = SubscriptionStatusEnum.canceled
        subscription.auto_renew_enabled = False
        subscription.end_date = datetime.utcnow()

    logger.info(f"Refunding payment {payment_id} for subscription {payment.subscription_id}, amount: {payment.amount_cents} cents")

    refund_id = str(uuid.uuid4())
    refund_amount_cents = payment.amount_cents

    db_refund = Refund(
        refund_id=refund_id,
        payment_id=payment.id,
        amount_cents=refund_amount_cents,
        status="success",
        reason=reason,
    )
    db.add(db_refund)
    db.commit()
    db.refresh(db_refund)

    db_transaction = Transaction(
        payment_id=payment.id,
        user_id=payment.user_id,
        subscription_id=payment.subscription_id,
        amount_cents=-refund_amount_cents,
        status=TransactionStatusEnum.completed,
        kind=TransactionTypeEnum.refund,
    )
    db.add(db_transaction)
    db.commit()

    refund_response = RefundResponse(
        refund_id=refund_id,
        payment_id=payment.id,
        amount=float(refund_amount_cents / 100),
        status="success",
        refund_date=datetime.utcnow(),
        reason=reason
    )

    create_notification(
        db,
        payment.user_id,
        "refund_success",
        "Refund processed."
    )

    logger.info(f"Refund completed successfully for payment ID: {payment_id}, refund ID: {refund_response.refund_id}, amount: {refund_response.amount}")

    return refund_response
