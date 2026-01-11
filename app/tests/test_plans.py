import os

import pytest
from fastapi.testclient import TestClient

os.environ.setdefault("DATABASE_URL", "sqlite:///:memory:")

from app.auth import auth_service
from app.database import Base, engine
from app.main import app
from app.models import User, UserRoleEnum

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

    #в тестах роль администратора назначается вручную
    from app.database import SessionLocal
    db = SessionLocal()
    
    registerIn = auth_service.RegisterIn(email="admin@example.com", password="admin123", name="Oleg")

    existing_user = db.query(User).filter(User.email == registerIn.email).first()
    if existing_user:
        user = existing_user
    else:
        user = auth_service.register_user(registerIn, db, role="admin")

    login_response = client.post("/auth/login", json={"email": "admin@example.com", "password": "admin123"})
    return login_response.json()["access_token"]

def test_get_plans_unauthorized(client: TestClient):
    """Test that unauthorized user cannot access plans list"""
    response = client.get("/plans/")
    assert response.status_code == 401

def test_get_plans_user_role(client: TestClient):
    """Test that regular user can access plans list"""
    create_admin_user_and_get_token(client)
    user_token = register_and_login_user(client, "user@example.com", "user123", "Regular User")
    headers = {"Authorization": f"Bearer {user_token}"}
    response = client.get("/plans/", headers=headers)
    assert response.status_code == 200

def test_get_plans_empty(client: TestClient):
    """Test getting empty plans list as admin"""
    admin_token = create_admin_user_and_get_token(client)
    headers = {"Authorization": f"Bearer {admin_token}"}
    response = client.get("/plans/", headers=headers)
    assert response.status_code == 200
    assert response.json() == []

def test_create_plan_missing_required_fields(client: TestClient):
    """Test creating plan with missing required fields"""
    admin_token = create_admin_user_and_get_token(client)
    headers = {"Authorization": f"Bearer {admin_token}"}

    #пропущено имя
    response = client.post("/plans/", headers=headers, json={
        "price": 10.99
    })
    assert response.status_code == 422

    #пропущена цена
    response = client.post("/plans/", headers=headers, json={
        "name": "Basic Plan"
    })

    assert response.status_code == 422

def test_create_plan_success(client: TestClient):
    """Test successful plan creation"""
    admin_token = create_admin_user_and_get_token(client)
    headers = {"Authorization": f"Bearer {admin_token}"}

    plan_data = {
        "name": "Basic Plan",
        "price": 10.99,
        "description": "Basic subscription plan"
    }

    response = client.post("/plans/", headers=headers, json=plan_data)
    assert response.status_code == 200

    created_plan = response.json()
    assert created_plan["name"] == plan_data["name"]
    assert created_plan["price"] == plan_data["price"]
    assert created_plan["description"] == plan_data["description"]
    assert "id" in created_plan


def test_get_plan_by_id_not_found(client: TestClient):
    """Test getting non-existent plan"""
    admin_token = create_admin_user_and_get_token(client)
    headers = {"Authorization": f"Bearer {admin_token}"}

    response = client.get("/plans/999", headers=headers)
    assert response.status_code == 404

def test_get_plan_by_id_success(client: TestClient, created_plan_id):
    """Test getting existing plan by ID"""
    admin_token = create_admin_user_and_get_token(client)
    headers = {"Authorization": f"Bearer {admin_token}"}

    response = client.get(f"/plans/{created_plan_id}", headers=headers)
    assert response.status_code == 200

    plan = response.json()
    assert plan["id"] == created_plan_id
    assert "name" in plan
    assert "price" in plan

def test_update_plan_not_found(client: TestClient):
    """Test updating non-existent plan"""
    admin_token = create_admin_user_and_get_token(client)
    headers = {"Authorization": f"Bearer {admin_token}"}

    response = client.put("/plans/999", headers=headers, json={
        "name": "Updated Plan"
    })
    assert response.status_code == 404

def test_update_plan_success(client: TestClient, created_plan_id):
    """Test successful plan update"""
    admin_token = create_admin_user_and_get_token(client)
    headers = {"Authorization": f"Bearer {admin_token}"}

    update_data = {
        "name": "Updated Basic Plan",
        "price": 12.99,
        "description": "Updated description"
    }

    response = client.put(f"/plans/{created_plan_id}", headers=headers, json=update_data)
    assert response.status_code == 200

    updated_plan = response.json()
    assert updated_plan["id"] == created_plan_id
    assert updated_plan["name"] == update_data["name"]
    assert updated_plan["price"] == update_data["price"]
    assert updated_plan["description"] == update_data["description"]

def test_delete_plan_not_found(client: TestClient):
    """Test deleting non-existent plan"""
    admin_token = create_admin_user_and_get_token(client)
    headers = {"Authorization": f"Bearer {admin_token}"}

    response = client.delete("/plans/999", headers=headers)
    assert response.status_code == 404

def test_delete_plan_success(client: TestClient, created_plan_id):
    """Test successful plan deletion"""
    admin_token = create_admin_user_and_get_token(client)
    headers = {"Authorization": f"Bearer {admin_token}"}

    response = client.delete(f"/plans/{created_plan_id}", headers=headers)
    assert response.status_code == 200

    assert response.json()["message"] == "Plan deleted successfully"

    #проверка удаления плана
    response = client.get(f"/plans/{created_plan_id}", headers=headers)
    assert response.status_code == 404

def test_get_plans_with_data(client: TestClient):
    """Test getting plans list with existing data"""
    admin_token = create_admin_user_and_get_token(client)
    headers = {"Authorization": f"Bearer {admin_token}"}

    plan1 = {
        "name": "Basic Plan Test",
        "price": 10.99,
    }

    plan2 = {
        "name": "Premium Plan Test",
        "price": 29.99,
    }

    client.post("/plans/", headers=headers, json=plan1)
    client.post("/plans/", headers=headers, json=plan2)

    response = client.get("/plans/", headers=headers)
    assert response.status_code == 200

    plans = response.json()
    assert len(plans) >= 2
    assert any(p["name"] == "Basic Plan Test" for p in plans)
    assert any(p["name"] == "Premium Plan Test" for p in plans)

@pytest.fixture
def created_plan_id(client: TestClient):
    """Fixture that creates a plan and returns its ID"""
    admin_token = create_admin_user_and_get_token(client)
    headers = {"Authorization": f"Bearer {admin_token}"}
    global plan_counter
    plan_counter += 1

    import time
    plan_data = {
        "name": f"Test Plan {plan_counter}",
        "price": 15.99,
    }

    response = client.post("/plans/", headers=headers, json=plan_data)
    return response.json()["id"]
