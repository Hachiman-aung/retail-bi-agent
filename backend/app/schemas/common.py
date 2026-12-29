from datetime import date
from typing import Literal

from pydantic import BaseModel, Field, model_validator

from app.core.config import get_settings

Metric = Literal["revenue", "orders", "units", "gross_profit"]
Interval = Literal["day", "week", "month"]


class Filters(BaseModel):
    """Validated analytics filters shared by the dashboard, reports and the assistant."""

    start_date: date
    end_date: date
    branch_id: int | None = Field(default=None, ge=1)
    category: str | None = Field(default=None, max_length=60)

    @model_validator(mode="after")
    def _check_range(self) -> "Filters":
        if self.end_date < self.start_date:
            raise ValueError("end_date must be on or after start_date")
        days = (self.end_date - self.start_date).days + 1
        if days > get_settings().max_date_range_days:
            raise ValueError(f"date range is too long (max {get_settings().max_date_range_days} days)")
        return self


class Period(BaseModel):
    start_date: date
    end_date: date
