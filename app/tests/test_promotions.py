import os
from datetime import datetime, timedelta

import pytest
from fastapi.testclient import TestClient

os.environ.setdefault("DATABASE_URL", "sqlite:///:memory:")

from app.auth import auth_service
from app.database import Base, engine
from app.main import app
from app.models import User, UserRoleEnum

promo_counter = 0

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

def test_get_promotions_unauthorized(client: TestClient):
    """Test that unauthorized user cannot access promotions list"""
    response = client.get("/promotions/")
    assert response.status_code == 401

def test_get_promotions_user_role(client: TestClient):
    """Test that regular user cannot access promotions list"""
    create_admin_user_and_get_token(client)
    user_token = register_and_login_user(client, "user@example.com", "user123", "Regular User")
    headers = {"Authorization": f"Bearer {user_token}"}
    response = client.get("/promotions/", headers=headers)
    assert response.status_code == 403

def test_get_promotions_empty(client: TestClient):
    """Test getting empty promotions list as admin"""
    admin_token = create_admin_user_and_get_token(client)
    headers = {"Authorization": f"Bearer {admin_token}"}
    response = client.get("/promotions/", headers=headers)
    assert response.status_code == 200
    assert response.json() == []

def test_create_promotion_missing_required_fields(client: TestClient):
    """Test creating promotion with missing required fields"""
    admin_token = create_admin_user_and_get_token(client)
    headers = {"Authorization": f"Bearer {admin_token}"}

    #пропущен код
    response = client.post("/promotions/", headers=headers, json={
        "discount_percent": 10,
        "start_date": datetime.utcnow().isoformat(),
        "end_date": (datetime.utcnow() + timedelta(days=7)).isoformat()
    })
    assert response.status_code == 422

    #пропущена скидка
    response = client.post("/promotions/", headers=headers, json={
        "code": "SUMMER2023",
        "start_date": datetime.utcnow().isoformat(),
        "end_date": (datetime.utcnow() + timedelta(days=7)).isoformat()
    })
    assert response.status_code == 422

    #пропущена дата начала
    response = client.post("/promotions/", headers=headers, json={
        "code": "SUMMER2023",
        "discount_percent": 10,
        "end_date": (datetime.utcnow() + timedelta(days=7)).isoformat()
    })
    assert response.status_code == 422

    #пропущена дата окончания
    response = client.post("/promotions/", headers=headers, json={
        "code": "SUMMER2023",
        "discount_percent": 10,
        "start_date": datetime.utcnow().isoformat()
    })
    assert response.status_code == 422

def test_create_promotion_invalid_discount(client: TestClient):
    """Test creating promotion with invalid discount values"""
    admin_token = create_admin_user_and_get_token(client)
    headers = {"Authorization": f"Bearer {admin_token}"}

    #отрицательная скидка
    response = client.post("/promotions/", headers=headers, json={
        "code": "SUMMER2023",
        "discount_percent": -10,
        "start_date": datetime.utcnow().isoformat(),
        "end_date": (datetime.utcnow() + timedelta(days=7)).isoformat()
    })
    assert response.status_code == 422

    #скидка больше 100
    response = client.post("/promotions/", headers=headers, json={
        "code": "SUMMER2023",
        "discount_percent": 110,
        "start_date": datetime.utcnow().isoformat(),
        "end_date": (datetime.utcnow() + timedelta(days=7)).isoformat()
    })
    assert response.status_code == 422

def test_create_promotion_invalid_dates(client: TestClient):
    """Test creating promotion with invalid date ranges"""
    admin_token = create_admin_user_and_get_token(client)
    headers = {"Authorization": f"Bearer {admin_token}"}

    #дата окончания раньше даты начала
    response = client.post("/promotions/", headers=headers, json={
        "code": "SUMMER2023",
        "discount_percent": 10,
        "start_date": (datetime.utcnow() + timedelta(days=7)).isoformat(),
        "end_date": datetime.utcnow().isoformat()
    })
    assert response.status_code == 422

def test_create_promotion_success(client: TestClient):
    """Test successful promotion creation"""
    admin_token = create_admin_user_and_get_token(client)
    headers = {"Authorization": f"Bearer {admin_token}"}

    now = datetime.utcnow()
    promotion_data = {
        "code": "SUMMER2023",
        "discount_percent": 15,
        "start_date": now.isoformat(),
        "end_date": (now + timedelta(days=30)).isoformat(),
        "description": "Summer sale - 15% off"
    }

    response = client.post("/promotions/", headers=headers, json=promotion_data)
    assert response.status_code == 200

    created_promotion = response.json()
    assert created_promotion["code"] == promotion_data["code"]
    assert created_promotion["discount_percent"] == promotion_data["discount_percent"]
    assert created_promotion["description"] == promotion_data["description"]
    assert "id" in created_promotion

def test_get_promotion_by_id_not_found(client: TestClient):
    """Test getting non-existent promotion"""
    admin_token = create_admin_user_and_get_token(client)
    headers = {"Authorization": f"Bearer {admin_token}"}

    response = client.get("/promotions/999", headers=headers)
    assert response.status_code == 404

def test_get_promotion_by_id_success(client: TestClient, created_promotion_id):
    """Test getting existing promotion by ID"""
    admin_token = create_admin_user_and_get_token(client)
    headers = {"Authorization": f"Bearer {admin_token}"}

    response = client.get(f"/promotions/{created_promotion_id}", headers=headers)
    assert response.status_code == 200

    promotion = response.json()
    assert promotion["id"] == created_promotion_id
    assert "code" in promotion
    assert "discount_percent" in promotion
    assert "start_date" in promotion
    assert "end_date" in promotion

def test_update_promotion_not_found(client: TestClient):
    """Test updating non-existent promotion"""
    admin_token = create_admin_user_and_get_token(client)
    headers = {"Authorization": f"Bearer {admin_token}"}

    response = client.put("/promotions/999", headers=headers, json={
        "code": "UPDATED_CODE"
    })
    assert response.status_code == 404

def test_update_promotion_success(client: TestClient, created_promotion_id):
    """Test successful promotion update"""
    admin_token = create_admin_user_and_get_token(client)
    headers = {"Authorization": f"Bearer {admin_token}"}

    update_data = {
        "code": "WINTER2023",
        "discount_percent": 20,
        "description": "Updated winter sale"
    }

    response = client.put(f"/promotions/{created_promotion_id}", headers=headers, json=update_data)
    assert response.status_code == 200

    updated_promotion = response.json()
    assert updated_promotion["id"] == created_promotion_id
    assert updated_promotion["code"] == update_data["code"]
    assert updated_promotion["discount_percent"] == update_data["discount_percent"]
    assert updated_promotion["description"] == update_data["description"]

def test_delete_promotion_not_found(client: TestClient):
    """Test deleting non-existent promotion"""
    admin_token = create_admin_user_and_get_token(client)
    headers = {"Authorization": f"Bearer {admin_token}"}

    response = client.delete("/promotions/999", headers=headers)
    assert response.status_code == 404

def test_delete_promotion_success(client: TestClient, created_promotion_id):
    """Test successful promotion deletion"""
    admin_token = create_admin_user_and_get_token(client)
    headers = {"Authorization": f"Bearer {admin_token}"}

    response = client.delete(f"/promotions/{created_promotion_id}", headers=headers)
    assert response.status_code == 200

    assert response.json()["message"] == "Promotion deleted successfully"

    #проверка удаления акции
    response = client.get(f"/promotions/{created_promotion_id}", headers=headers)
    assert response.status_code == 404

def test_get_promotions_with_data(client: TestClient):
    """Test getting promotions list with existing data"""
    admin_token = create_admin_user_and_get_token(client)
    headers = {"Authorization": f"Bearer {admin_token}"}

    now = datetime.utcnow()

    promotion1 = {
        "code": "SUMMER2023",
        "discount_percent": 10,
        "start_date": now.isoformat(),
        "end_date": (now + timedelta(days=30)).isoformat()
    }

    promotion2 = {
        "code": "WINTER2023",
        "discount_percent": 20,
        "start_date": now.isoformat(),
        "end_date": (now + timedelta(days=60)).isoformat()
    }

    client.post("/promotions/", headers=headers, json=promotion1)
    client.post("/promotions/", headers=headers, json=promotion2)

    response = client.get("/promotions/", headers=headers)
    assert response.status_code == 200

    promotions = response.json()
    assert len(promotions) >= 2
    assert any(p["code"] == "SUMMER2023" for p in promotions)
    assert any(p["code"] == "WINTER2023" for p in promotions)

def test_create_promotion_duplicate_code(client: TestClient):
    """Test creating promotion with duplicate code"""
    admin_token = create_admin_user_and_get_token(client)
    headers = {"Authorization": f"Bearer {admin_token}"}

    now = datetime.utcnow()
    promotion_data = {
        "code": "UNIQUE_CODE",
        "discount_percent": 15,
        "start_date": now.isoformat(),
        "end_date": (now + timedelta(days=30)).isoformat()
    }

    response1 = client.post("/promotions/", headers=headers, json=promotion_data)
    assert response1.status_code == 200

    response2 = client.post("/promotions/", headers=headers, json=promotion_data)
    assert response2.status_code == 400  #ошибка из-за уникальности кода

@pytest.fixture
def created_promotion_id(client: TestClient):
    """Fixture that creates a promotion and returns its ID"""
    admin_token = create_admin_user_and_get_token(client)
    headers = {"Authorization": f"Bearer {admin_token}"}

    import time
    now = datetime.utcnow()

    global promo_counter
    promo_counter += 1

    promotion_data = {
        "code": f"TEST_PROMO_{promo_counter}",
        "discount_percent": 10,
        "start_date": now.isoformat(),
        "end_date": (now + timedelta(days=7)).isoformat()
    }

    response = client.post("/promotions/", headers=headers, json=promotion_data)
    return response.json()["id"]
