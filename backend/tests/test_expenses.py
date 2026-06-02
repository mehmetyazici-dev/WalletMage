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


def register_and_login(client, email: str) -> str:
    password = "secretpass123"
    client.post("/auth/register", json={"email": email, "password": password})
    response = client.post("/auth/login", json={"email": email, "password": password})
    return response.json()["access_token"]


def auth_headers(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def expense_payload(category: str = "Food") -> dict[str, str]:
    return {
        "amount": "12.50",
        "currency": "usd",
        "category": category,
        "description": "Lunch",
        "spent_at": "2026-06-02T12:00:00Z",
    }


def test_user_can_crud_own_expense(client) -> None:
    token = register_and_login(client, "owner@example.com")

    create_response = client.post(
        "/expenses",
        json=expense_payload(),
        headers=auth_headers(token),
    )
    assert create_response.status_code == 201
    expense_id = create_response.json()["id"]
    assert create_response.json()["currency"] == "USD"

    list_response = client.get("/expenses", headers=auth_headers(token))
    assert list_response.status_code == 200
    assert len(list_response.json()) == 1

    read_response = client.get(f"/expenses/{expense_id}", headers=auth_headers(token))
    assert read_response.status_code == 200
    assert read_response.json()["id"] == expense_id

    update_response = client.patch(
        f"/expenses/{expense_id}",
        json={"category": "Groceries"},
        headers=auth_headers(token),
    )
    assert update_response.status_code == 200
    assert update_response.json()["category"] == "Groceries"

    delete_response = client.delete(
        f"/expenses/{expense_id}",
        headers=auth_headers(token),
    )
    assert delete_response.status_code == 204

    read_after_delete = client.get(
        f"/expenses/{expense_id}",
        headers=auth_headers(token),
    )
    assert read_after_delete.status_code == 404


def test_users_only_see_their_own_expenses(client) -> None:
    first_token = register_and_login(client, "first@example.com")
    second_token = register_and_login(client, "second@example.com")

    client.post(
        "/expenses",
        json=expense_payload("First user"),
        headers=auth_headers(first_token),
    )
    client.post(
        "/expenses",
        json=expense_payload("Second user"),
        headers=auth_headers(second_token),
    )

    first_list = client.get("/expenses", headers=auth_headers(first_token))
    second_list = client.get("/expenses", headers=auth_headers(second_token))

    assert [expense["category"] for expense in first_list.json()] == ["First user"]
    assert [expense["category"] for expense in second_list.json()] == ["Second user"]


def test_user_cannot_access_another_users_expense(client) -> None:
    owner_token = register_and_login(client, "expense-owner@example.com")
    other_token = register_and_login(client, "other-user@example.com")
    create_response = client.post(
        "/expenses",
        json=expense_payload(),
        headers=auth_headers(owner_token),
    )
    expense_id = create_response.json()["id"]

    read_response = client.get(f"/expenses/{expense_id}", headers=auth_headers(other_token))
    update_response = client.patch(
        f"/expenses/{expense_id}",
        json={"category": "Blocked"},
        headers=auth_headers(other_token),
    )
    delete_response = client.delete(
        f"/expenses/{expense_id}",
        headers=auth_headers(other_token),
    )

    assert read_response.status_code == 404
    assert update_response.status_code == 404
    assert delete_response.status_code == 404

    owner_read_response = client.get(
        f"/expenses/{expense_id}",
        headers=auth_headers(owner_token),
    )
    assert owner_read_response.status_code == 200
    assert owner_read_response.json()["category"] == "Food"


def test_expenses_require_authentication(client) -> None:
    response = client.get("/expenses")

    assert response.status_code == 401
