from datetime import date, datetime, time, timezone
from decimal import Decimal

from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.db.session import get_db
from app.models.expense import Expense
from app.models.user import User
from app.schemas.analytics import (
    CategoryBreakdownResponse,
    CategoryTotal,
    CompareMonthsResponse,
    MonthComparisonItem,
    MonthlySummaryResponse,
)

router = APIRouter(prefix="/analytics", tags=["analytics"])


def month_range(year: int, month: int) -> tuple[datetime, datetime]:
    start = datetime(year, month, 1, tzinfo=timezone.utc)

    if month == 12:
        end = datetime(year + 1, 1, 1, tzinfo=timezone.utc)
    else:
        end = datetime(year, month + 1, 1, tzinfo=timezone.utc)

    return start, end


def date_range(start_date: date, end_date: date) -> tuple[datetime, datetime]:
    start = datetime.combine(start_date, time.min, tzinfo=timezone.utc)
    end = datetime.combine(end_date, time.min, tzinfo=timezone.utc)
    return start, end


def total_for_range(
    db: Session,
    user_id: int,
    start: datetime,
    end: datetime,
) -> tuple[Decimal, int]:
    total, count = db.execute(
        select(func.coalesce(func.sum(Expense.amount), 0), func.count(Expense.id)).where(
            Expense.user_id == user_id,
            Expense.spent_at >= start,
            Expense.spent_at < end,
        )
    ).one()

    return Decimal(total), count


def categories_for_range(
    db: Session,
    user_id: int,
    start: datetime,
    end: datetime,
) -> list[CategoryTotal]:
    rows = db.execute(
        select(
            Expense.category,
            func.coalesce(func.sum(Expense.amount), 0),
            func.count(Expense.id),
        )
        .where(
            Expense.user_id == user_id,
            Expense.spent_at >= start,
            Expense.spent_at < end,
        )
        .group_by(Expense.category)
        .order_by(func.sum(Expense.amount).desc(), Expense.category.asc())
    ).all()

    return [
        CategoryTotal(category=category, total_amount=Decimal(total), expense_count=count)
        for category, total, count in rows
    ]


@router.get("/monthly-summary", response_model=MonthlySummaryResponse)
def monthly_summary(
    year: int = Query(ge=1900, le=3000),
    month: int = Query(ge=1, le=12),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> MonthlySummaryResponse:
    start, end = month_range(year, month)
    total, count = total_for_range(db, current_user.id, start, end)

    return MonthlySummaryResponse(
        year=year,
        month=month,
        total_amount=total,
        expense_count=count,
        categories=categories_for_range(db, current_user.id, start, end),
    )


@router.get("/category-breakdown", response_model=CategoryBreakdownResponse)
def category_breakdown(
    start_date: date,
    end_date: date,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> CategoryBreakdownResponse:
    start, end = date_range(start_date, end_date)
    total, _ = total_for_range(db, current_user.id, start, end)

    return CategoryBreakdownResponse(
        start_date=start_date.isoformat(),
        end_date=end_date.isoformat(),
        total_amount=total,
        categories=categories_for_range(db, current_user.id, start, end),
    )


@router.get("/compare-months", response_model=CompareMonthsResponse)
def compare_months(
    year_a: int = Query(ge=1900, le=3000),
    month_a: int = Query(ge=1, le=12),
    year_b: int = Query(ge=1900, le=3000),
    month_b: int = Query(ge=1, le=12),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> CompareMonthsResponse:
    start_a, end_a = month_range(year_a, month_a)
    start_b, end_b = month_range(year_b, month_b)
    total_a, count_a = total_for_range(db, current_user.id, start_a, end_a)
    total_b, count_b = total_for_range(db, current_user.id, start_b, end_b)

    return CompareMonthsResponse(
        month_a=MonthComparisonItem(
            year=year_a,
            month=month_a,
            total_amount=total_a,
            expense_count=count_a,
        ),
        month_b=MonthComparisonItem(
            year=year_b,
            month=month_b,
            total_amount=total_b,
            expense_count=count_b,
        ),
        difference=total_b - total_a,
    )
