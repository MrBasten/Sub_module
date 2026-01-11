import enum
from datetime import datetime

from sqlalchemy import (Boolean, Column, DateTime, Enum, ForeignKey, Integer,
                        Numeric, String)
from sqlalchemy.orm import relationship

from .database import Base


#перечисление ролей пользователей
class UserRoleEnum(str, enum.Enum):
    user = "user"
    admin = "admin"


class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    email = Column(String, unique=True, nullable=False, index=True)
    password_hash = Column(String, nullable=False)
    name = Column(String, nullable=True)
    role = Column(Enum(UserRoleEnum), default=UserRoleEnum.user, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    subscriptions = relationship("Subscription", back_populates="user")
    payments = relationship("Payment", back_populates="user")
    transactions = relationship("Transaction", back_populates="user")
    notifications = relationship("Notification", back_populates="user")

#план
class Plan(Base):
    __tablename__ = "plans"
    id = Column(Integer, primary_key=True, index=True)
    name = Column(String, unique=True, nullable=False)
    description = Column(String)
    price_cents = Column(Integer, nullable=False)
    billing_cycle_days = Column(Integer, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow)
    subscriptions = relationship("Subscription", back_populates="plan")

#перечисление статусов подписки
class SubscriptionStatusEnum(str, enum.Enum):
    active = "active"
    canceled = "canceled"
    expired = "expired"

#подписка
class Subscription(Base):
    __tablename__ = "subscriptions"
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    plan_id = Column(Integer, ForeignKey("plans.id"), nullable=False)
    status = Column(Enum(SubscriptionStatusEnum), default=SubscriptionStatusEnum.canceled, nullable=False)
    start_date = Column(DateTime, default=datetime.utcnow, nullable=False)
    end_date = Column(DateTime)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    auto_renew_enabled = Column(Boolean, default=True, nullable=False)
    retry_count = Column(Integer, default=0, nullable=False)
    last_payment_attempt_at = Column(DateTime)
    user = relationship("User", back_populates="subscriptions")
    plan = relationship("Plan", back_populates="subscriptions")
    payments = relationship("Payment", back_populates="subscription")
    transactions = relationship("Transaction", back_populates="subscription")
    promotion_id = Column(Integer, ForeignKey("promotions.id"))
    promotion = relationship("Promotion")

    @property
    def promotion_code(self):
        """Get the promotion code if promotion exists"""
        return self.promotion.code if self.promotion else None

#промоакция
class Promotion(Base):
    __tablename__ = "promotions"
    id = Column(Integer, primary_key=True, index=True)
    code = Column(String, unique=True, nullable=False)
    discount_percent = Column(Integer, nullable=False)
    start_date = Column(DateTime, nullable=False)
    end_date = Column(DateTime, nullable=False)
    description = Column(String, nullable=True)
    subscriptions = relationship("Subscription", back_populates="promotion")

#перечисление статусов платежа
class PaymentStatusEnum(str, enum.Enum):
    success = "success"
    failed = "failed"

#платеж
class Payment(Base):
    __tablename__ = "payments"
    id = Column(Integer, primary_key=True, index=True)
    subscription_id = Column(Integer, ForeignKey("subscriptions.id"), nullable=False)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    amount_cents = Column(Integer, nullable=False)
    status = Column(Enum(PaymentStatusEnum), default=PaymentStatusEnum.failed, nullable=False)
    gateway_response = Column(String)
    gateway_payment_id = Column(String)
    gateway_transaction_id = Column(String)
    created_at = Column(DateTime, default=datetime.utcnow)
    subscription = relationship("Subscription", back_populates="payments")
    user = relationship("User", back_populates="payments")
    transaction = relationship("Transaction", back_populates="payment", uselist=False)
    refunds = relationship("Refund", back_populates="payment")

#перечисление статусов транзакции
class TransactionStatusEnum(str, enum.Enum):
    completed = "completed"
    failed = "failed"

#перечисление типов транзакции
class TransactionTypeEnum(str, enum.Enum):
    charge = "charge"
    refund = "refund"

#транзакция
class Transaction(Base):
    __tablename__ = "transactions"
    id = Column(Integer, primary_key=True, index=True)
    payment_id = Column(Integer, ForeignKey("payments.id"), nullable=False)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    subscription_id = Column(Integer, ForeignKey("subscriptions.id"), nullable=False)
    amount_cents = Column(Integer, nullable=False)
    kind = Column(Enum(TransactionTypeEnum), default=TransactionTypeEnum.charge, nullable=False)
    status = Column(Enum(TransactionStatusEnum), default=TransactionStatusEnum.completed, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow)
    payment = relationship("Payment", back_populates="transaction")
    user = relationship("User", back_populates="transactions")
    subscription = relationship("Subscription", back_populates="transactions")

#возврат
class Refund(Base):
    __tablename__ = "refunds"
    id = Column(Integer, primary_key=True, index=True)
    refund_id = Column(String, unique=True, nullable=False)
    payment_id = Column(Integer, ForeignKey("payments.id"), nullable=False)
    amount_cents = Column(Integer, nullable=False)
    status = Column(String, default="success", nullable=False)
    reason = Column(String)
    created_at = Column(DateTime, default=datetime.utcnow)
    payment = relationship("Payment", back_populates="refunds")

#уведомление
class Notification(Base):
    __tablename__ = "notifications"
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    type = Column(String, nullable=False)
    message = Column(String, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow)
    read_at = Column(DateTime)
    user = relationship("User", back_populates="notifications")
