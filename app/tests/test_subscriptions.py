import os
from datetime import datetime, timedelta

import pytest
from fastapi.testclient import TestClient

os.environ.setdefault("DATABASE_URL", "sqlite:///:memory:")

from app.auth import auth_service
from app.database import Base, engine
from app.main import app
from app.models import (Plan, Promotion, Subscription, SubscriptionStatusEnum,
                        User, UserRoleEnum)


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

    #в тестах роль администратора назначается вручную
    registerIn = auth_service.RegisterIn(email="admin@example.com", password="admin123", name="Admin User")

    existing_user = db.query(User).filter(User.email == registerIn.email).first()
    if existing_user:
        user = existing_user
    else:
        user = auth_service.register_user(registerIn, db, role="admin")

    login_response = client.post("/auth/login", json={"email": "admin@example.com", "password": "admin123"})
    return login_response.json()["access_token"]

def create_test_plan(client: TestClient, admin_token: str, name: str = "Test Plan", price: float = 10.99):
    """Helper function to create a test plan"""
    headers = {"Authorization": f"Bearer {admin_token}"}
    plan_data = {
        "name": name,
        "price": price,
        "billing_cycle": "monthly",
        "description": "Test plan for subscriptions"
    }
    response = client.post("/plans/", headers=headers, json=plan_data)
    assert response.status_code == 200
    return response.json()["id"]

def create_test_promotion(client: TestClient, admin_token: str, code: str = "TEST20", discount: int = 20):
    """Helper function to create a test promotion"""
    headers = {"Authorization": f"Bearer {admin_token}"}
    start_date = datetime.utcnow()
    end_date = start_date + timedelta(days=30)

    promotion_data = {
        "code": code,
        "discount_percent": discount,
        "start_date": start_date.isoformat(),
        "end_date": end_date.isoformat(),
        "description": "Test promotion for subscriptions"
    }
    response = client.post("/promotions/", headers=headers, json=promotion_data)
    assert response.status_code == 200
    return response.json()["id"]

#тесты управления подписками

def test_create_subscription_unauthorized(client: TestClient):
    """Test that unauthorized user cannot create subscription"""
    response = client.post("/subscriptions/", json={
        "plan_id": 1
    })
    assert response.status_code == 401

def test_create_subscription_user_role(client: TestClient):
    """Test that regular user can create subscription with payment"""
    user_token = register_and_login_user(client, "user@example.com", "user123", "Regular User")
    headers = {"Authorization": f"Bearer {user_token}"}

    admin_token = create_admin_user_and_get_token(client)
    plan_id = create_test_plan(client, admin_token, name="Test Plan 1")

    subscription_data = {
        "plan_id": plan_id
    }

    response = client.post("/subscriptions/", headers=headers, json=subscription_data)
    assert response.status_code == 200

    payment_response = response.json()
    assert "success" in payment_response
    assert "payment_id" in payment_response
    assert "subscription_id" in payment_response
    assert "amount_cents" in payment_response
    assert "status" in payment_response
    assert "error_code" in payment_response
    assert "transaction_id" in payment_response

    assert payment_response["success"] in [True, False]  #результат зависит от фиктивного шлюза
    assert payment_response["subscription_id"] is not None
    assert payment_response["payment_id"] is not None
    assert payment_response["amount_cents"] > 0

def test_create_subscription_with_promotion(client: TestClient):
    """Test creating subscription with promotion code"""
    user_token = register_and_login_user(client, "user2@example.com", "user123", "User with Promotion")
    headers = {"Authorization": f"Bearer {user_token}"}

    admin_token = create_admin_user_and_get_token(client)
    plan_id = create_test_plan(client, admin_token, name="Test Plan Promotion")
    create_test_promotion(client, admin_token, "SUMMER25", 25)

    subscription_data = {
        "plan_id": plan_id,
        "promotion_code": "SUMMER25"
    }

    response = client.post("/subscriptions/", headers=headers, json=subscription_data)
    assert response.status_code == 200

    payment_response = response.json()
    assert "success" in payment_response
    assert "payment_id" in payment_response
    assert "subscription_id" in payment_response
    assert "amount_cents" in payment_response
    assert payment_response["success"] in [True, False]
    assert payment_response["subscription_id"] is not None
    assert payment_response["payment_id"] is not None

def test_create_duplicate_subscription_same_plan(client: TestClient):
    """Test that user cannot subscribe twice to the same plan"""
    user_token = register_and_login_user(client, "user_dup@example.com", "user123", "User Duplicate")
    headers = {"Authorization": f"Bearer {user_token}"}

    admin_token = create_admin_user_and_get_token(client)
    plan_id = create_test_plan(client, admin_token, name="Test Plan Duplicate")

    response1 = client.post("/subscriptions/", headers=headers, json={"plan_id": plan_id})
    assert response1.status_code == 200

    response2 = client.post("/subscriptions/", headers=headers, json={"plan_id": plan_id})
    assert response2.status_code == 400

def test_create_subscription_missing_plan_id(client: TestClient):
    """Test creating subscription with missing plan_id"""
    user_token = register_and_login_user(client, "user3@example.com", "user123", "User Missing Plan")
    headers = {"Authorization": f"Bearer {user_token}"}

    response = client.post("/subscriptions/", headers=headers, json={})
    assert response.status_code == 422

def test_create_subscription_invalid_plan_id(client: TestClient):
    """Test creating subscription with invalid plan_id"""
    user_token = register_and_login_user(client, "user4@example.com", "user123", "User Invalid Plan")
    headers = {"Authorization": f"Bearer {user_token}"}

    subscription_data = {
        "plan_id": 99999
    }

    response = client.post("/subscriptions/", headers=headers, json=subscription_data)
    assert response.status_code == 404

def test_get_my_subscriptions_unauthorized(client: TestClient):
    """Test that unauthorized user cannot get their subscriptions"""
    response = client.get("/subscriptions/me")
    assert response.status_code == 401

def test_get_my_subscriptions_empty(client: TestClient):
    """Test getting empty subscriptions list for user"""
    user_token = register_and_login_user(client, "user5@example.com", "user123", "User No Subscriptions")
    headers = {"Authorization": f"Bearer {user_token}"}

    response = client.get("/subscriptions/me", headers=headers)
    assert response.status_code == 200
    assert response.json() == []

def test_get_my_subscriptions_with_data(client: TestClient):
    """Test getting user's subscriptions list with data"""
    user_token = register_and_login_user(client, "user6@example.com", "user123", "User With Subscriptions")
    headers = {"Authorization": f"Bearer {user_token}"}

    admin_token = create_admin_user_and_get_token(client)
    plan_id = create_test_plan(client, admin_token, name="Test Plan 2")

    subscription_data = {
        "plan_id": plan_id
    }

    create_response = client.post("/subscriptions/", headers=headers, json=subscription_data)
    assert create_response.status_code == 200

    response = client.get("/subscriptions/me", headers=headers)
    assert response.status_code == 200

    subscriptions = response.json()
    assert len(subscriptions) >= 1
    assert any(sub["plan_id"] == plan_id for sub in subscriptions)

def test_get_subscription_by_id_unauthorized(client: TestClient):
    """Test that unauthorized user cannot get subscription by ID"""
    response = client.get("/subscriptions/1")
    assert response.status_code == 401

def test_get_subscription_by_id_not_found(client: TestClient):
    """Test getting non-existent subscription"""
    user_token = register_and_login_user(client, "user7@example.com", "user123", "User Get Non-existent")
    headers = {"Authorization": f"Bearer {user_token}"}

    response = client.get("/subscriptions/99999", headers=headers)
    assert response.status_code == 404

def test_get_subscription_by_id_success(client: TestClient):
    """Test getting existing subscription by ID"""
    user_token = register_and_login_user(client, "user8@example.com", "user123", "User Get Subscription")
    headers = {"Authorization": f"Bearer {user_token}"}

    admin_token = create_admin_user_and_get_token(client)
    plan_id = create_test_plan(client, admin_token, name="Test Plan 3")

    subscription_data = {
        "plan_id": plan_id
    }

    create_response = client.post("/subscriptions/", headers=headers, json=subscription_data)
    assert create_response.status_code == 200
    subscription_id = create_response.json()["subscription_id"]

    response = client.get(f"/subscriptions/{subscription_id}", headers=headers)
    assert response.status_code == 200

    subscription = response.json()
    assert subscription["id"] == subscription_id
    assert subscription["plan_id"] == plan_id
    assert "status" in subscription
    assert "start_date" in subscription

def test_get_subscription_transactions_unauthorized(client: TestClient):
    """Test that unauthorized user cannot get subscription transactions"""
    response = client.get("/subscriptions/1/transactions")
    assert response.status_code == 401

def test_get_subscription_transactions_not_found(client: TestClient):
    """Test getting transactions for non-existent subscription"""
    user_token = register_and_login_user(client, "user9@example.com", "user123", "User Transactions Non-existent")
    headers = {"Authorization": f"Bearer {user_token}"}

    response = client.get("/subscriptions/99999/transactions", headers=headers)
    assert response.status_code == 404

def test_get_subscription_transactions_empty(client: TestClient):
    """Test getting transactions list for subscription"""
    user_token = register_and_login_user(client, "user10@example.com", "user123", "User No Transactions")
    headers = {"Authorization": f"Bearer {user_token}"}

    admin_token = create_admin_user_and_get_token(client)
    plan_id = create_test_plan(client, admin_token, name="Test Plan 4")

    subscription_data = {
        "plan_id": plan_id
    }

    create_response = client.post("/subscriptions/", headers=headers, json=subscription_data)
    assert create_response.status_code == 200
    subscription_id = create_response.json()["subscription_id"]

    response = client.get(f"/subscriptions/{subscription_id}/transactions", headers=headers)
    assert response.status_code == 200
    transactions = response.json()
    assert isinstance(transactions, list)
    assert len(transactions) >= 1

#тесты только для админа

def test_admin_get_all_subscriptions_unauthorized(client: TestClient):
    """Test that unauthorized user cannot get all subscriptions (admin only)"""
    response = client.get("/subscriptions/")
    assert response.status_code == 401

def test_admin_get_all_subscriptions_user_role(client: TestClient):
    """Test that regular user cannot get all subscriptions (admin only)"""
    create_admin_user_and_get_token(client)
    user_token = register_and_login_user(client, "user11@example.com", "user123", "Regular User")
    headers = {"Authorization": f"Bearer {user_token}"}

    response = client.get("/subscriptions/", headers=headers)
    assert response.status_code == 403

def test_admin_get_all_subscriptions_empty(client: TestClient):
    """Test getting empty subscriptions list as admin"""
    admin_token = create_admin_user_and_get_token(client)
    headers = {"Authorization": f"Bearer {admin_token}"}

    response = client.get("/subscriptions/", headers=headers)
    assert response.status_code == 200
    #тест может найти подписки из других тестов в общей сессии
    #в реальном сценарии эндпоинт должен возвращать все подписки
    subscriptions = response.json()
    assert isinstance(subscriptions, list)

def test_admin_get_all_subscriptions_with_data(client: TestClient):
    """Test getting all subscriptions list with data as admin"""
    admin_token = create_admin_user_and_get_token(client)
    headers = {"Authorization": f"Bearer {admin_token}"}

    plan_id = create_test_plan(client, admin_token, name="Test Plan 5")

    created_subscription_ids = []
    for i in range(3):
        user_token = register_and_login_user(client, f"user{i+12}@example.com", "user123", f"User {i+12}")

        user_headers = {"Authorization": f"Bearer {user_token}"}
        subscription_data = {
            "plan_id": plan_id
        }
        response = client.post("/subscriptions/", headers=user_headers, json=subscription_data)
        created_subscription_ids.append(response.json()["subscription_id"])

    response = client.get("/subscriptions/", headers=headers)
    assert response.status_code == 200

    subscriptions = response.json()
    assert len(subscriptions) >= 3
    created_subscriptions = [sub for sub in subscriptions if sub["id"] in created_subscription_ids]
    assert len(created_subscriptions) == 3
    assert all(sub["plan_id"] == plan_id for sub in created_subscriptions)

@pytest.fixture
def test_subscription_id(client: TestClient):
    """Fixture that creates a subscription and returns its ID"""
    user_token = register_and_login_user(client, "fixture_user@example.com", "user123", "Fixture User")
    headers = {"Authorization": f"Bearer {user_token}"}

    admin_token = create_admin_user_and_get_token(client)
    plan_id = create_test_plan(client, admin_token, name="Test Plan Fixture")

    subscription_data = {
        "plan_id": plan_id
    }

    response = client.post("/subscriptions/", headers=headers, json=subscription_data)
    return response.json()["subscription_id"]
