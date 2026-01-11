import os

import pytest
from fastapi.testclient import TestClient

os.environ.setdefault("DATABASE_URL", "sqlite:///:memory:")

from app.database import Base, engine
from app.main import app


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

def test_register_and_login(client: TestClient):
    reg_response = client.post(
        "/auth/register",
        json={"email": "user@example.com", "password": "secret123", "name": "oleg"},
    )
    assert reg_response.status_code == 201
    reg_data = reg_response.json()
    assert reg_data["email"] == "user@example.com"
    assert reg_data["name"] == "oleg"
    assert "id" in reg_data

    login_response = client.post(
        "/auth/login",
        json={"email": "user@example.com", "password": "secret123"},
    )
    assert login_response.status_code == 200
    login_data = login_response.json()
    assert "access_token" in login_data
    assert login_data["token_type"] == "bearer"

    token = login_data["access_token"]
    auth_header = {"Authorization": f"Bearer {token}"}
    me_response = client.get("/users/me", headers=auth_header)
    assert me_response.status_code in (200,)
