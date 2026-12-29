from typing import Any, Literal

from pydantic import BaseModel, Field

from app.schemas.common import Period


class Kpis(BaseModel):
    revenue: float
    orders: int
    units: int
    gross_profit: float | None
    products_at_risk: int


class DashboardSummary(BaseModel):
    period: Period
    kpis: Kpis
    revenue_trend: list[dict[str, Any]]
    top_products: list[dict[str, Any]]
    branch_revenue: list[dict[str, Any]]


class InventoryPage(BaseModel):
    total: int
    limit: int
    offset: int
    status_counts: dict[str, int]
    rule_description: str
    items: list[dict[str, Any]]


class AskFilters(BaseModel):
    start_date: str | None = None
    end_date: str | None = None
    branch_id: int | None = Field(default=None, ge=1)
    category: str | None = Field(default=None, max_length=60)


class AskRequest(BaseModel):
    question: str = Field(min_length=3, max_length=500)
    filters: AskFilters = Field(default_factory=AskFilters)


class AskResponse(BaseModel):
    answer: str
    explanation_source: Literal["ai", "template"]
    tool_used: str | None
    result: list[dict[str, Any]]
    period: Period | None
    applied_filters: dict[str, Any]
    caveats: list[str]
    request_id: str | None
