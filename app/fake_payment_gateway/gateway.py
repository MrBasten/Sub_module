"""
Fake Payment Gateway Implementation

This module provides a fake payment gateway service that simulates payment processing
with configurable error probability and various error codes.
"""

import json
import random
import uuid
from datetime import datetime
from typing import Any, Dict, Optional


#коды ошибок фиктивного платежного шлюза
class FakePaymentErrorCodes:
    """Error codes for the fake payment gateway"""
    PAYMENT_SUCCESS = "0000"
    INVALID_CARD = "1001"
    INSUFFICIENT_FUNDS = "1002"
    CARD_EXPIRED = "1003"
    CARD_DECLINED = "1004"
    PAYMENT_GATEWAY_TIMEOUT = "2001"
    PAYMENT_GATEWAY_ERROR = "2002"
    FRAUD_SUSPECTED = "3001"
    DAILY_LIMIT_EXCEEDED = "4001"
    BANK_UNAVAILABLE = "5001"
    INVALID_CURRENCY = "6001"
    THREE_D_SECURE_FAILED = "7001"
    PAYMENT_ALREADY_PROCESSED = "8001"
    INVALID_AMOUNT = "9001"

class FakePaymentGateway:
    """
    Fake payment gateway service with configurable error probability

    This class simulates a payment gateway that can randomly fail with various
    error codes to test payment processing scenarios.
    """

    def __init__(self, error_probability: float = 0.3):
        """
        Initialize fake payment gateway with error probability

        Args:
            error_probability: Probability of payment failure (0.0 to 1.0)
        """
        self.error_probability = error_probability
        self.error_code_weights = {
            FakePaymentErrorCodes.INVALID_CARD: 0.1,
            FakePaymentErrorCodes.INSUFFICIENT_FUNDS: 0.2,
            FakePaymentErrorCodes.CARD_EXPIRED: 0.1,
            FakePaymentErrorCodes.CARD_DECLINED: 0.2,
            FakePaymentErrorCodes.PAYMENT_GATEWAY_TIMEOUT: 0.1,
            FakePaymentErrorCodes.PAYMENT_GATEWAY_ERROR: 0.1,
            FakePaymentErrorCodes.FRAUD_SUSPECTED: 0.05,
            FakePaymentErrorCodes.DAILY_LIMIT_EXCEEDED: 0.05,
            FakePaymentErrorCodes.BANK_UNAVAILABLE: 0.05,
            FakePaymentErrorCodes.INVALID_CURRENCY: 0.02,
            FakePaymentErrorCodes.THREE_D_SECURE_FAILED: 0.02,
            FakePaymentErrorCodes.PAYMENT_ALREADY_PROCESSED: 0.01,
            FakePaymentErrorCodes.INVALID_AMOUNT: 0.01
        }

    def process_payment(self, amount_cents: int, card_number: str = None,
                       card_expiry: str = None, card_cvv: str = None) -> Dict[str, Any]:
        """
        Process a payment through the fake gateway

        Args:
            amount_cents: Payment amount in cents
            card_number: Card number (optional)
            card_expiry: Card expiry date (optional)
            card_cvv: Card CVV (optional)

        Returns:
            Dictionary with payment result including:
            - success: bool
            - error_code: str
            - error_message: str
            - transaction_id: str
            - gateway_response: dict
        """
        #генерация идентификатора транзакции
        transaction_id = str(uuid.uuid4())

        #определение ошибки по вероятности
        should_fail = random.random() < self.error_probability

        if should_fail:
            #выбор случайного кода ошибки по весам
            error_code = random.choices(
                list(self.error_code_weights.keys()),
                weights=list(self.error_code_weights.values()),
                k=1
            )[0]

            #формирование сообщения об ошибке
            error_messages = {
                FakePaymentErrorCodes.INVALID_CARD: "Invalid card number",
                FakePaymentErrorCodes.INSUFFICIENT_FUNDS: "Insufficient funds",
                FakePaymentErrorCodes.CARD_EXPIRED: "Card has expired",
                FakePaymentErrorCodes.CARD_DECLINED: "Card declined by bank",
                FakePaymentErrorCodes.PAYMENT_GATEWAY_TIMEOUT: "Payment gateway timeout",
                FakePaymentErrorCodes.PAYMENT_GATEWAY_ERROR: "Payment gateway error",
                FakePaymentErrorCodes.FRAUD_SUSPECTED: "Fraud suspected",
                FakePaymentErrorCodes.DAILY_LIMIT_EXCEEDED: "Daily transaction limit exceeded",
                FakePaymentErrorCodes.BANK_UNAVAILABLE: "Bank unavailable",
                FakePaymentErrorCodes.INVALID_CURRENCY: "Invalid currency",
                FakePaymentErrorCodes.THREE_D_SECURE_FAILED: "3D Secure authentication failed",
                FakePaymentErrorCodes.PAYMENT_ALREADY_PROCESSED: "Payment already processed",
                FakePaymentErrorCodes.INVALID_AMOUNT: "Invalid payment amount"
            }

            return {
                "success": False,
                "error_code": error_code,
                "error_message": error_messages.get(error_code, "Payment failed"),
                "transaction_id": transaction_id,
                "gateway_response": {
                    "status": "failed",
                    "error_code": error_code,
                    "error_message": error_messages.get(error_code, "Payment failed"),
                    "amount": amount_cents,
                    "timestamp": datetime.utcnow().isoformat()
                }
            }
        else:
            #успешный платеж
            return {
                "success": True,
                "error_code": FakePaymentErrorCodes.PAYMENT_SUCCESS,
                "error_message": "Payment successful",
                "transaction_id": transaction_id,
                "gateway_response": {
                    "status": "success",
                    "transaction_id": transaction_id,
                    "amount": amount_cents,
                    "currency": "RUB",
                    "timestamp": datetime.utcnow().isoformat(),
                    "auth_code": f"AUTH{random.randint(100000, 999999)}"
                }
            }

    def set_error_probability(self, probability: float):
        """
        Set the error probability for the payment gateway

        Args:
            probability: Probability of payment failure (0.0 to 1.0)
        """
        if 0.0 <= probability <= 1.0:
            self.error_probability = probability
        else:
            raise ValueError("Error probability must be between 0.0 and 1.0")

    def get_error_probability(self) -> float:
        """
        Get the current error probability

        Returns:
            Current error probability (0.0 to 1.0)
        """
        return self.error_probability

    def get_error_codes(self) -> Dict[str, str]:
        """
        Get all available error codes and their descriptions

        Returns:
            Dictionary of error codes and descriptions
        """
        return {
            FakePaymentErrorCodes.PAYMENT_SUCCESS: "Payment successful",
            FakePaymentErrorCodes.INVALID_CARD: "Invalid card number",
            FakePaymentErrorCodes.INSUFFICIENT_FUNDS: "Insufficient funds",
            FakePaymentErrorCodes.CARD_EXPIRED: "Card has expired",
            FakePaymentErrorCodes.CARD_DECLINED: "Card declined by bank",
            FakePaymentErrorCodes.PAYMENT_GATEWAY_TIMEOUT: "Payment gateway timeout",
            FakePaymentErrorCodes.PAYMENT_GATEWAY_ERROR: "Payment gateway error",
            FakePaymentErrorCodes.FRAUD_SUSPECTED: "Fraud suspected",
            FakePaymentErrorCodes.DAILY_LIMIT_EXCEEDED: "Daily transaction limit exceeded",
            FakePaymentErrorCodes.BANK_UNAVAILABLE: "Bank unavailable",
            FakePaymentErrorCodes.INVALID_CURRENCY: "Invalid currency",
            FakePaymentErrorCodes.THREE_D_SECURE_FAILED: "3D Secure authentication failed",
            FakePaymentErrorCodes.PAYMENT_ALREADY_PROCESSED: "Payment already processed",
            FakePaymentErrorCodes.INVALID_AMOUNT: "Invalid payment amount"
        }
