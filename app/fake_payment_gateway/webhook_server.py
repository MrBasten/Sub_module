"""
Fake Payment Gateway Webhook Server

This module provides a standalone webhook server for the fake payment gateway
that can be run separately and communicate with the main application via webhooks.
"""

import json
import os
import random
import uuid
from datetime import datetime
from typing import Any, Dict, Optional

import httpx
import uvicorn
from fastapi import BackgroundTasks, FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware

from .gateway import FakePaymentErrorCodes, FakePaymentGateway

#инициализация fastapi для вебхуков
app = FastAPI(
    title="Fake Payment Gateway Webhook Server",
    description="Standalone fake payment gateway service with webhook support",
    version="1.0.0"
)

#настройка cors
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

#инициализация платежного шлюза
fake_payment_gateway = FakePaymentGateway(error_probability=0.3)

#конфигурация вебхука
class WebhookConfig:
    def __init__(self):
        self.webhook_url = os.environ.get("WEBHOOK_URL", "http://localhost:8000/payments/webhook")
        self.webhook_timeout = float(os.environ.get("WEBHOOK_TIMEOUT", "10.0"))
        self.webhook_retry_attempts = int(os.environ.get("WEBHOOK_RETRY_ATTEMPTS", "3"))

webhook_config = WebhookConfig()

async def send_webhook_notification(payment_data: Dict[str, Any]):
    """
    Send webhook notification to the main application

    Args:
        payment_data: Payment data to send in webhook
    """
    async with httpx.AsyncClient(timeout=webhook_config.webhook_timeout) as client:
        for attempt in range(webhook_config.webhook_retry_attempts):
            try:
                response = await client.post(
                    webhook_config.webhook_url,
                    json=payment_data,
                    headers={"Content-Type": "application/json"}
                )
                if response.status_code in (200, 201, 204):
                    print(f"Webhook sent successfully (attempt {attempt + 1})")
                    return True
                else:
                    print(f"Webhook failed with status {response.status_code} (attempt {attempt + 1})")
            except Exception as e:
                print(f"Webhook failed with error: {str(e)} (attempt {attempt + 1})")

            #ожидание перед повтором с экспоненциальной задержкой
            import asyncio
            await asyncio.sleep(2 ** attempt)

    print("Webhook failed after all retry attempts")
    return False

@app.post("/process-payment")
async def process_payment_endpoint(
    request: Request,
    background_tasks: BackgroundTasks
):
    """
    Process payment request via webhook

    Expected JSON payload:
    {
        "payment_id": "unique-payment-id",
        "subscription_id": 123,
        "user_id": 456,
        "amount_cents": 1000,
        "webhook_url": "optional-webhook-url",
        "card_number": "optional-card-number",
        "card_expiry": "optional-card-expiry",
        "card_cvv": "optional-card-cvv"
    }
    """
    try:
        data = await request.json()

        #извлечение параметров платежа
        payment_id = data.get("payment_id", str(uuid.uuid4()))
        subscription_id = data.get("subscription_id")
        user_id = data.get("user_id")
        amount_cents = data.get("amount_cents")

        #проверка обязательных полей
        if subscription_id is None or user_id is None or amount_cents is None:
            raise HTTPException(
                status_code=400,
                detail="Missing required fields: subscription_id, user_id, amount_cents"
            )

        #обработка платежа через шлюз
        gateway_result = fake_payment_gateway.process_payment(
            amount_cents=amount_cents,
            card_number=data.get("card_number"),
            card_expiry=data.get("card_expiry"),
            card_cvv=data.get("card_cvv")
        )

        #подготовка данных платежа для вебхука
        payment_data = {
            "payment_id": payment_id,
            "subscription_id": subscription_id,
            "user_id": user_id,
            "amount_cents": amount_cents,
            "status": "success" if gateway_result["success"] else "failed",
            "error_code": gateway_result["error_code"],
            "error_message": gateway_result["error_message"],
            "transaction_id": gateway_result["transaction_id"],
            "gateway_response": gateway_result["gateway_response"],
            "timestamp": datetime.utcnow().isoformat()
        }

        #выбор адреса вебхука из запроса или по умолчанию
        webhook_url = data.get("webhook_url") or webhook_config.webhook_url

        #отправка уведомления вебхука в фоне
        background_tasks.add_task(send_webhook_notification, payment_data)

        return {
            "success": gateway_result["success"],
            "payment_id": payment_id,
            "transaction_id": gateway_result["transaction_id"],
            "error_code": gateway_result["error_code"],
            "error_message": gateway_result["error_message"],
            "gateway_response": gateway_result["gateway_response"],
            "webhook_url": webhook_url
        }

    except json.JSONDecodeError:
        raise HTTPException(status_code=400, detail="Invalid JSON payload")
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Payment processing error: {str(e)}")

@app.get("/error-codes")
async def get_error_codes():
    """Get all available error codes"""
    return fake_payment_gateway.get_error_codes()


def run_webhook_server():
    """Run the webhook server"""
    uvicorn.run(
        app,
        host="0.0.0.0",
        port=8001,
        log_level="info"
    )

if __name__ == "__main__":
    run_webhook_server()
