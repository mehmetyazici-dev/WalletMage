import pytest
from fastapi.testclient import TestClient
from sqlalchemy import StaticPool, create_engine
from sqlalchemy.orm import sessionmaker

from app.core.config import settings
from app.db.base import Base
from app.db.session import get_db
from app.main import app


@pytest.fixture()
def client():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    TestingSessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    Base.metadata.create_all(bind=engine)

    settings.jwt_secret_key = "test-secret-that-is-long-enough-32"

    def override_get_db():
        db = TestingSessionLocal()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db

    with TestClient(app) as test_client:
        yield test_client

    app.dependency_overrides.clear()


def test_register_creates_user_without_returning_password(client) -> None:
    response = client.post(
        "/auth/register",
        json={"email": "NewUser@Example.com", "password": "secretpass123"},
    )

    assert response.status_code == 201
    body = response.json()
    assert body["email"] == "newuser@example.com"
    assert "id" in body
    assert "created_at" in body
    assert "hashed_password" not in body
    assert "password" not in body


def test_login_returns_access_token(client) -> None:
    client.post(
        "/auth/register",
        json={"email": "user@example.com", "password": "secretpass123"},
    )

    response = client.post(
        "/auth/login",
        json={"email": "user@example.com", "password": "secretpass123"},
    )

    assert response.status_code == 200
    body = response.json()
    assert body["token_type"] == "bearer"
    assert body["access_token"]


def test_protected_route_returns_current_user_with_token(client) -> None:
    register_response = client.post(
        "/auth/register",
        json={"email": "me@example.com", "password": "secretpass123"},
    )
    login_response = client.post(
        "/auth/login",
        json={"email": "me@example.com", "password": "secretpass123"},
    )
    token = login_response.json()["access_token"]

    response = client.get(
        "/users/me",
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 200
    assert response.json()["id"] == register_response.json()["id"]
    assert response.json()["email"] == "me@example.com"


def test_protected_route_rejects_missing_token(client) -> None:
    response = client.get("/users/me")

    assert response.status_code == 401
