import os
from datetime import datetime, timedelta

import pytest
from fastapi.testclient import TestClient

os.environ.setdefault("DATABASE_URL", "sqlite:///:memory:")

from app.auth import auth_service
from app.database import Base, engine
from app.main import app
from app.models import (Payment, PaymentStatusEnum, Plan, Subscription,
                        SubscriptionStatusEnum, User, UserRoleEnum)

#счетчик для уникальных названий тарифов
plan_counter = 0

#инициализация in-memory базы для тестов
@pytest.fixture(autouse=True)
def prepare_db():
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    yield
    Base.metadata.drop_all(bind=engine)

@pytest.fixture
def client():
    return TestClient(app)

def register_and_login_user(client: TestClient, email: str, password: str, name: str = None, role: str = "user"):
    """Helper function to register and login a user"""
    reg_data = {"email": email, "password": password}
    if name:
        reg_data["name"] = name

    reg_response = client.post("/auth/register", json=reg_data)
    if reg_response.status_code not in (201, 400):
        assert reg_response.status_code == 201

    login_response = client.post("/auth/login", json={"email": email, "password": password})
    assert login_response.status_code == 200
    return login_response.json()["access_token"]

def create_admin_user_and_get_token(client: TestClient):
    """Create an admin user and return their auth token"""
    from app.database import SessionLocal
    db = SessionLocal()

    registerIn = auth_service.RegisterIn(email="admin@example.com", password="admin123", name="Admin User")

    existing_user = db.query(User).filter(User.email == registerIn.email).first()
    if existing_user:
        user = existing_user
    else:
        user = auth_service.register_user(registerIn, db, role="admin")

    login_response = client.post("/auth/login", json={"email": "admin@example.com", "password": "admin123"})
    return login_response.json()["access_token"]

def create_test_plan(client: TestClient, admin_token: str):
    """Helper function to create a test plan with unique name"""
    global plan_counter
    plan_counter += 1

    headers = {"Authorization": f"Bearer {admin_token}"}
    plan_data = {
        "name": f"Test Plan {plan_counter}",
        "price": 10.99,
        "description": "Test subscription plan"
    }
    response = client.post("/plans/", headers=headers, json=plan_data)
    assert response.status_code == 200
    return response.json()["id"]

def create_test_subscription(client: TestClient, user_token: str, plan_id: int):
    """Helper function to create a test subscription"""
    headers = {"Authorization": f"Bearer {user_token}"}
    sub_data = {
        "plan_id": plan_id
    }
    response = client.post("/subscriptions/", headers=headers, json=sub_data)
    assert response.status_code == 200
    return response.json()["subscription_id"]

def create_test_payment(client: TestClient, admin_token: str, subscription_id: int, user_id: int):
    """Helper function to create a test payment"""
    from app.database import SessionLocal
    db = SessionLocal()

    payment = Payment(
        subscription_id=subscription_id,
        user_id=user_id,
        amount_cents=1099,
        status=PaymentStatusEnum.success,
        gateway_response="Test payment gateway response"
    )
    db.add(payment)
    db.commit()
    db.refresh(payment)
    return payment.id

def test_get_payments_unauthorized(client: TestClient):
    """Test that unauthorized user cannot access payments list"""
    response = client.get("/payments/")
    assert response.status_code == 401  

def test_get_payments_empty(client: TestClient):
    """Test getting empty payments list as admin"""
    admin_token = create_admin_user_and_get_token(client)
    headers = {"Authorization": f"Bearer {admin_token}"}
    response = client.get("/payments/", headers=headers)
    assert response.status_code == 200
    assert response.json() == []

def test_get_payments_with_data(client: TestClient):
    """Test getting payments list with existing data"""
    admin_token = create_admin_user_and_get_token(client)
    user_token = register_and_login_user(client, "testuser@example.com", "test123", "Test User")

    from app.database import SessionLocal
    db = SessionLocal()
    user = db.query(User).filter(User.email == "testuser@example.com").first()
    user_id = user.id

    plan_id = create_test_plan(client, admin_token)
    subscription_id = create_test_subscription(client, user_token, plan_id)

    payment_id = create_test_payment(client, admin_token, subscription_id, user_id)

    headers = {"Authorization": f"Bearer {admin_token}"}
    response = client.get("/payments/", headers=headers)
    assert response.status_code == 200

    payments = response.json()
    assert len(payments) >= 1
    assert any(p["id"] == payment_id for p in payments)

def test_get_payment_by_id_not_found(client: TestClient):
    """Test getting non-existent payment"""
    admin_token = create_admin_user_and_get_token(client)
    headers = {"Authorization": f"Bearer {admin_token}"}

    response = client.get("/payments/999", headers=headers)
    assert response.status_code == 404

def test_get_payment_by_id_success(client: TestClient):
    """Test getting existing payment by ID"""
    admin_token = create_admin_user_and_get_token(client)
    user_token = register_and_login_user(client, "testuser2@example.com", "test123", "Test User 2")

    from app.database import SessionLocal
    db = SessionLocal()
    user = db.query(User).filter(User.email == "testuser2@example.com").first()
    user_id = user.id

    plan_id = create_test_plan(client, admin_token)
    subscription_id = create_test_subscription(client, user_token, plan_id)

    payment_id = create_test_payment(client, admin_token, subscription_id, user_id)

    headers = {"Authorization": f"Bearer {admin_token}"}
    response = client.get(f"/payments/{payment_id}", headers=headers)
    assert response.status_code == 200

    payment = response.json()
    assert payment["id"] == payment_id
    assert payment["amount_cents"] == 1099
    assert payment["status"] == "success"

def test_refund_payment_unauthorized(client: TestClient):
    """Test that unauthorized user cannot refund payments"""
    response = client.post("/payments/1/refund", json={"reason": "Test refund"})
    assert response.status_code == 401

def test_refund_payment_user_role(client: TestClient):
    """Test that regular user cannot refund payments"""
    create_admin_user_and_get_token(client)
    user_token = register_and_login_user(client, "user3@example.com", "user123", "Regular User")
    headers = {"Authorization": f"Bearer {user_token}"}
    response = client.post("/payments/1/refund", headers=headers, json={"reason": "Test refund"})
    assert response.status_code == 403  #запрет для неадмина

def test_refund_payment_not_found(client: TestClient):
    """Test refunding non-existent payment"""
    admin_token = create_admin_user_and_get_token(client)
    headers = {"Authorization": f"Bearer {admin_token}"}

    response = client.post("/payments/999/refund", headers=headers, json={"reason": "Test refund"})
    assert response.status_code == 404

def test_refund_payment_success(client: TestClient):
    """Test successful payment refund"""
    admin_token = create_admin_user_and_get_token(client)
    user_token = register_and_login_user(client, "testuser3@example.com", "test123", "Test User 3")

    from app.database import SessionLocal
    db = SessionLocal()
    user = db.query(User).filter(User.email == "testuser3@example.com").first()
    user_id = user.id

    plan_id = create_test_plan(client, admin_token)
    subscription_id = create_test_subscription(client, user_token, plan_id)

    payment_id = create_test_payment(client, admin_token, subscription_id, user_id)

    headers = {"Authorization": f"Bearer {admin_token}"}
    refund_data = {
        "reason": "Customer requested refund"
    }

    response = client.post(f"/payments/{payment_id}/refund", headers=headers, json=refund_data)
    assert response.status_code == 200

    refund = response.json()
    assert "refund_id" in refund
    assert refund["payment_id"] == payment_id
    assert refund["amount"] > 0
    assert refund["status"] == "success"
    assert refund["reason"] == "Customer requested refund"
    assert "refund_date" in refund

    from app.database import SessionLocal
    db = SessionLocal()
    subscription = db.query(Subscription).filter(Subscription.id == subscription_id).first()
    assert subscription.status == SubscriptionStatusEnum.canceled

def test_refund_payment_without_reason(client: TestClient):
    """Test successful payment refund without reason"""
    admin_token = create_admin_user_and_get_token(client)
    user_token = register_and_login_user(client, "testuser4@example.com", "test123", "Test User 4")

    from app.database import SessionLocal
    db = SessionLocal()
    user = db.query(User).filter(User.email == "testuser4@example.com").first()
    user_id = user.id

    plan_id = create_test_plan(client, admin_token)
    subscription_id = create_test_subscription(client, user_token, plan_id)

    payment_id = create_test_payment(client, admin_token, subscription_id, user_id)

    headers = {"Authorization": f"Bearer {admin_token}"}

    response = client.post(f"/payments/{payment_id}/refund", headers=headers, json={})
    assert response.status_code == 200

    refund = response.json()
    assert "refund_id" in refund
    assert refund["payment_id"] == payment_id
    assert refund["amount"] > 0
    assert refund["status"] == "success"
    
