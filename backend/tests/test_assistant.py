from datetime import UTC, datetime

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import StaticPool, create_engine
from sqlalchemy.orm import sessionmaker

from app.core.config import settings
from app.db.base import Base
from app.db.session import get_db
from app.main import app
from app.services.assistant import extract_openai_text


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
    settings.openai_api_key = "test-openai-key"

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


def create_expense(client, token: str, amount: str, category: str) -> None:
    spent_at = datetime.now(UTC).replace(hour=12, minute=0, second=0, microsecond=0)

    response = client.post(
        "/expenses",
        headers=auth_headers(token),
        json={
            "amount": amount,
            "currency": "USD",
            "category": category,
            "description": "Should not be sent to OpenAI",
            "spent_at": spent_at.isoformat().replace("+00:00", "Z"),
        },
    )
    assert response.status_code == 201


def test_assistant_chat_uses_authenticated_user_analytics(client, monkeypatch) -> None:
    captured = {}

    def fake_ask_openai(message, analytics_context):
        captured["message"] = message
        captured["analytics_context"] = analytics_context
        return "You spent 12.50 this month."

    monkeypatch.setattr("app.api.routes.assistant.ask_openai", fake_ask_openai)

    first_token = register_and_login(client, "assistant-first@example.com")
    second_token = register_and_login(client, "assistant-second@example.com")
    create_expense(client, first_token, "12.50", "Food")
    create_expense(client, second_token, "99.00", "Other user")

    response = client.post(
        "/assistant/chat",
        headers=auth_headers(first_token),
        json={"message": "Give me my monthly spending summary."},
    )

    assert response.status_code == 200
    assert response.json() == {
        "answer": "You spent 12.50 this month.",
        "used_tools": ["monthly_summary"],
    }
    assert captured["analytics_context"]["monthly_summary"]["total_amount"] == "12.50"
    assert "Should not be sent to OpenAI" not in str(captured["analytics_context"])
    assert "assistant-first@example.com" not in str(captured["analytics_context"])


def test_assistant_rejects_out_of_scope_questions(client, monkeypatch) -> None:
    def fake_ask_openai(message, analytics_context):
        raise AssertionError("OpenAI should not be called for unsupported questions.")

    monkeypatch.setattr("app.api.routes.assistant.ask_openai", fake_ask_openai)

    token = register_and_login(client, "assistant-scope@example.com")
    response = client.post(
        "/assistant/chat",
        headers=auth_headers(token),
        json={"message": "Can you write me a poem?"},
    )

    assert response.status_code == 400


def test_assistant_requires_authentication(client) -> None:
    response = client.post(
        "/assistant/chat",
        json={"message": "Give me my monthly spending summary."},
    )

    assert response.status_code == 401


def test_extract_openai_text_supports_sdk_convenience_shape() -> None:
    assert extract_openai_text({"output_text": " You spent 12.50 this month. "}) == (
        "You spent 12.50 this month."
    )


def test_extract_openai_text_supports_raw_responses_api_shape() -> None:
    payload = {
        "output": [
            {
                "type": "message",
                "role": "assistant",
                "content": [
                    {
                        "type": "output_text",
                        "text": "You spent 12.50 this month.",
                    }
                ],
            }
        ]
    }

    assert extract_openai_text(payload) == "You spent 12.50 this month."
