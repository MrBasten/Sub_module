from datetime import datetime
from typing import Optional

from pydantic import BaseModel


class PaymentBase(BaseModel):
    subscription_id: int
    user_id: int
    amount_cents: int
    status: str
    gateway_response: Optional[str] = None

class PaymentCreate(PaymentBase):
    pass

class PaymentResponse(PaymentBase):
    id: int
    created_at: datetime

    class Config:
        from_attributes = True

class RefundBase(BaseModel):
    reason: Optional[str] = None

class RefundResponse(BaseModel):
    refund_id: str
    payment_id: int
    amount: float
    status: str
    refund_date: datetime
    reason: Optional[str] = None

    class Config:
        from_attributes = True

class SubscriptionPaymentRequest(BaseModel):
    subscription_id: int
    card_number: Optional[str] = None
    card_expiry: Optional[str] = None
    card_cvv: Optional[str] = None

class SubscriptionPaymentResponse(BaseModel):
    success: bool
    payment_id: int
    subscription_id: int
    amount_cents: int
    status: str
    error_code: Optional[str] = None
    error_message: Optional[str] = None
    transaction_id: Optional[str] = None
