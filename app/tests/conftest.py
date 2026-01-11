import os
import sys

import httpx
import pytest

#добавление корня репозитория в sys.path для тестов
ROOT_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
if ROOT_DIR not in sys.path:
    sys.path.insert(0, ROOT_DIR)


class _MockGatewayResponse:
    def __init__(self, payload, status_code=200):
        self._payload = payload
        self.status_code = status_code
        self.text = "OK"

    def json(self):
        return self._payload


@pytest.fixture(autouse=True)
def _mock_payment_gateway(monkeypatch):
    original_post = httpx.Client.post
    gateway_base = os.getenv("FAKE_PAYMENT_GATEWAY_URL", "http://localhost:8001")

    def _mock_post(self, url, json=None, timeout=None, **kwargs):
        if isinstance(url, str) and url.startswith(gateway_base):
            payload = {
                "success": True,
                "error_code": "0000",
                "error_message": "Payment successful",
                "transaction_id": "test-transaction-id",
                "gateway_response": {
                    "status": "success",
                    "transaction_id": "test-transaction-id",
                    "amount": (json or {}).get("amount_cents", 0),
                    "currency": "RUB",
                },
            }
            return _MockGatewayResponse(payload)
        return original_post(self, url, json=json, timeout=timeout, **kwargs)

    monkeypatch.setattr(httpx.Client, "post", _mock_post)
