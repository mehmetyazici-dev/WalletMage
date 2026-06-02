import json
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.api.routes.analytics import (
    categories_for_range,
    date_range,
    month_range,
    total_for_range,
)
from app.core.config import settings

OPENAI_RESPONSES_URL = "https://api.openai.com/v1/responses"
OPENAI_MODEL = "gpt-4.1-mini"


def choose_tools(message: str) -> list[str]:
    normalized = message.lower()
    tools: list[str] = []

    if any(word in normalized for word in ["compare", "vs", "versus"]):
        tools.append("compare_months")

    if any(word in normalized for word in ["category", "categories", "breakdown"]):
        tools.append("category_breakdown")

    if any(word in normalized for word in ["summary", "month", "monthly", "spend", "spent"]):
        tools.append("monthly_summary")

    return tools


def build_analytics_context(message: str, user_id: int, db: Session) -> tuple[list[str], dict[str, Any]]:
    used_tools = choose_tools(message)

    if not used_tools:
        return [], {}

    today = datetime.now(UTC).date()
    context: dict[str, Any] = {
        "note": "All totals are calculated only from the authenticated user's expenses.",
        "month_used": {"year": today.year, "month": today.month},
    }

    if "monthly_summary" in used_tools:
        start, end = month_range(today.year, today.month)
        total, count = total_for_range(db, user_id, start, end)
        context["monthly_summary"] = {
            "year": today.year,
            "month": today.month,
            "total_amount": str(total),
            "expense_count": count,
            "categories": serialize_categories(categories_for_range(db, user_id, start, end)),
        }

    if "category_breakdown" in used_tools:
        start_date = date(today.year, today.month, 1)
        end_date = today + timedelta(days=1)
        start, end = date_range(start_date, end_date)
        total, _ = total_for_range(db, user_id, start, end)
        context["category_breakdown"] = {
            "start_date": start_date.isoformat(),
            "end_date": end_date.isoformat(),
            "total_amount": str(total),
            "categories": serialize_categories(categories_for_range(db, user_id, start, end)),
        }

    if "compare_months" in used_tools:
        previous_year = today.year if today.month > 1 else today.year - 1
        previous_month = today.month - 1 if today.month > 1 else 12
        start_a, end_a = month_range(previous_year, previous_month)
        start_b, end_b = month_range(today.year, today.month)
        total_a, count_a = total_for_range(db, user_id, start_a, end_a)
        total_b, count_b = total_for_range(db, user_id, start_b, end_b)
        context["compare_months"] = {
            "month_a": {
                "year": previous_year,
                "month": previous_month,
                "total_amount": str(total_a),
                "expense_count": count_a,
            },
            "month_b": {
                "year": today.year,
                "month": today.month,
                "total_amount": str(total_b),
                "expense_count": count_b,
            },
            "difference": str(total_b - total_a),
        }

    return used_tools, context


def serialize_categories(categories: list[Any]) -> list[dict[str, Any]]:
    return [
        {
            "category": category.category,
            "total_amount": str(category.total_amount),
            "expense_count": category.expense_count,
        }
        for category in categories
    ]


def ask_openai(message: str, analytics_context: dict[str, Any]) -> str:
    if not settings.openai_api_key:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="AI assistant is not configured.",
        )

    body = {
        "model": OPENAI_MODEL,
        "input": [
            {
                "role": "system",
                "content": (
                    "You are WalletMage's finance assistant. Answer only questions about "
                    "expenses and spending summaries. Use only the provided analytics context. "
                    "If the question is outside that scope, say you can only help with expense summaries."
                ),
            },
            {
                "role": "user",
                "content": json.dumps(
                    {"question": message, "analytics_context": analytics_context},
                    default=decimal_to_str,
                ),
            },
        ],
    }

    request = Request(
        OPENAI_RESPONSES_URL,
        data=json.dumps(body).encode("utf-8"),
        headers={
            "Authorization": f"Bearer {settings.openai_api_key}",
            "Content-Type": "application/json",
        },
        method="POST",
    )

    try:
        with urlopen(request, timeout=30) as response:
            payload = json.loads(response.read().decode("utf-8"))
    except (HTTPError, URLError, TimeoutError) as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="AI assistant request failed.",
        ) from exc

    answer = extract_openai_text(payload)
    if answer:
        return answer

    raise HTTPException(
        status_code=status.HTTP_502_BAD_GATEWAY,
        detail="AI assistant returned an unexpected response.",
    )


def extract_openai_text(payload: dict[str, Any]) -> str | None:
    sdk_output_text = payload.get("output_text")
    if isinstance(sdk_output_text, str) and sdk_output_text.strip():
        return sdk_output_text.strip()

    text_parts: list[str] = []
    output_items = payload.get("output")
    if not isinstance(output_items, list):
        return None

    for output_item in output_items:
        if not isinstance(output_item, dict):
            continue

        content_items = output_item.get("content")
        if not isinstance(content_items, list):
            continue

        for content_item in content_items:
            if not isinstance(content_item, dict):
                continue

            if content_item.get("type") == "output_text":
                text = content_item.get("text")
                if isinstance(text, str) and text.strip():
                    text_parts.append(text.strip())

    if text_parts:
        return "\n".join(text_parts)

    return None


def decimal_to_str(value: Any) -> str:
    if isinstance(value, Decimal):
        return str(value)
    raise TypeError(f"Object of type {type(value).__name__} is not JSON serializable")
