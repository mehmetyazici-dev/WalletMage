from decimal import Decimal

from pydantic import BaseModel


class CategoryTotal(BaseModel):
    category: str
    total_amount: Decimal
    expense_count: int


class MonthlySummaryResponse(BaseModel):
    year: int
    month: int
    total_amount: Decimal
    expense_count: int
    categories: list[CategoryTotal]


class CategoryBreakdownResponse(BaseModel):
    start_date: str
    end_date: str
    total_amount: Decimal
    categories: list[CategoryTotal]


class MonthComparisonItem(BaseModel):
    year: int
    month: int
    total_amount: Decimal
    expense_count: int


class CompareMonthsResponse(BaseModel):
    month_a: MonthComparisonItem
    month_b: MonthComparisonItem
    difference: Decimal
