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


def create_expense(
    client,
    token: str,
    amount: str,
    category: str,
    spent_at: str,
) -> None:
    response = client.post(
        "/expenses",
        headers=auth_headers(token),
        json={
            "amount": amount,
            "currency": "USD",
            "category": category,
            "description": None,
            "spent_at": spent_at,
        },
    )
    assert response.status_code == 201


def test_monthly_summary_uses_only_authenticated_users_expenses(client) -> None:
    first_token = register_and_login(client, "analytics-first@example.com")
    second_token = register_and_login(client, "analytics-second@example.com")
    create_expense(client, first_token, "10.00", "Food", "2026-06-02T12:00:00Z")
    create_expense(client, first_token, "25.50", "Transport", "2026-06-10T12:00:00Z")
    create_expense(client, first_token, "99.00", "Food", "2026-05-10T12:00:00Z")
    create_expense(client, second_token, "500.00", "Other user", "2026-06-02T12:00:00Z")

    response = client.get(
        "/analytics/monthly-summary?year=2026&month=6",
        headers=auth_headers(first_token),
    )

    assert response.status_code == 200
    body = response.json()
    assert body["year"] == 2026
    assert body["month"] == 6
    assert body["total_amount"] == "35.50"
    assert body["expense_count"] == 2
    assert body["categories"] == [
        {"category": "Transport", "total_amount": "25.50", "expense_count": 1},
        {"category": "Food", "total_amount": "10.00", "expense_count": 1},
    ]


def test_category_breakdown_groups_authenticated_users_expenses(client) -> None:
    token = register_and_login(client, "breakdown@example.com")
    create_expense(client, token, "10.00", "Food", "2026-06-01T12:00:00Z")
    create_expense(client, token, "15.00", "Food", "2026-06-02T12:00:00Z")
    create_expense(client, token, "7.25", "Books", "2026-06-03T12:00:00Z")
    create_expense(client, token, "40.00", "Rent", "2026-07-01T12:00:00Z")

    response = client.get(
        "/analytics/category-breakdown?start_date=2026-06-01&end_date=2026-07-01",
        headers=auth_headers(token),
    )

    assert response.status_code == 200
    assert response.json() == {
        "start_date": "2026-06-01",
        "end_date": "2026-07-01",
        "total_amount": "32.25",
        "categories": [
            {"category": "Food", "total_amount": "25.00", "expense_count": 2},
            {"category": "Books", "total_amount": "7.25", "expense_count": 1},
        ],
    }


def test_compare_months_returns_totals_and_difference(client) -> None:
    token = register_and_login(client, "compare@example.com")
    create_expense(client, token, "20.00", "Food", "2026-05-15T12:00:00Z")
    create_expense(client, token, "35.00", "Food", "2026-06-15T12:00:00Z")
    create_expense(client, token, "5.00", "Books", "2026-06-20T12:00:00Z")

    response = client.get(
        "/analytics/compare-months?year_a=2026&month_a=5&year_b=2026&month_b=6",
        headers=auth_headers(token),
    )

    assert response.status_code == 200
    assert response.json() == {
        "month_a": {
            "year": 2026,
            "month": 5,
            "total_amount": "20.00",
            "expense_count": 1,
        },
        "month_b": {
            "year": 2026,
            "month": 6,
            "total_amount": "40.00",
            "expense_count": 2,
        },
        "difference": "20.00",
    }


def test_analytics_require_authentication(client) -> None:
    response = client.get("/analytics/monthly-summary?year=2026&month=6")

    assert response.status_code == 401
