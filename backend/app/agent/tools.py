"""Allow-listed analytics tools. This is the ONLY way the assistant can reach data.

The LLM (or the mock router) proposes a ToolCall; pydantic validates it; we run one of the
fixed, parameterised functions below. No SQL is ever generated or executed from user text.
"""
from dataclasses import dataclass, field
from datetime import date, datetime, time, timedelta
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.schemas.common import Filters, Interval, Metric, Period
from app.services import analytics, inventory
from app.services.rules import AT_RISK_STATUSES

ToolName = Literal[
    "get_sales_summary",
    "get_top_products",
    "compare_branches",
    "get_sales_trend",
    "get_inventory_risks",
]
MAX_ROWS = 50


class ToolCall(BaseModel):
    """Structured proposal from the classifier. Anything outside this schema is rejected."""

    model_config = ConfigDict(extra="ignore")

    tool: ToolName | Literal["none"]
    start_date: date | None = None
    end_date: date | None = None
    branch_id: int | None = Field(default=None, ge=1)
    category: str | None = Field(default=None, max_length=60)
    limit: int = Field(default=5, ge=1, le=20)
    metric: Metric = "revenue"
    interval: Interval = "day"
    compare_previous: bool = False
    message: str | None = Field(default=None, max_length=400)


@dataclass
class ToolOutcome:
    tool: str
    rows: list[dict]
    period: Period | None
    filters: Filters | None
    caveats: list[str] = field(default_factory=list)


def _label(f: Filters) -> str:
    return f"{f.start_date.isoformat()} to {f.end_date.isoformat()}"


def resolve_filters(call: ToolCall, base: Filters) -> Filters:
    """Merge classifier-provided values over the user's selected filters, then validate."""
    return Filters(
        start_date=call.start_date or base.start_date,
        end_date=call.end_date or base.end_date,
        branch_id=call.branch_id if call.branch_id is not None else base.branch_id,
        category=call.category if call.category else base.category,
    )


def run_tool(db: Session, call: ToolCall, base: Filters) -> ToolOutcome:
    f = resolve_filters(call, base)
    settings = get_settings()

    if call.tool == "get_sales_summary":
        current = analytics.sales_summary(db, f)
        rows = [{"period": f"Selected period ({_label(f)})", **current}]
        if call.compare_previous:
            pf = analytics.previous_period(f)
            prev = analytics.sales_summary(db, pf)
            rows.append({"period": f"Previous period ({_label(pf)})", **prev})
            rows.append(
                {
                    "period": "Change (%)",
                    **{k: analytics.pct_change(current[k], prev[k]) for k in ("revenue", "orders", "units", "gross_profit")},
                }
            )
        return ToolOutcome(call.tool, rows, Period(start_date=f.start_date, end_date=f.end_date), f)

    if call.tool == "get_top_products":
        rows = [{"rank": i, **r} for i, r in enumerate(analytics.top_products(db, f, call.limit), start=1)]
        return ToolOutcome(call.tool, rows, Period(start_date=f.start_date, end_date=f.end_date), f)

    if call.tool == "compare_branches":
        f_all = f.model_copy(update={"branch_id": None})
        rows = analytics.compare_branches(db, f_all, call.metric)
        out = ToolOutcome(call.tool, rows, Period(start_date=f.start_date, end_date=f.end_date), f_all)
        out.caveats.append(f"Branches ranked by {call.metric.replace('_', ' ')}.")
        return out

    if call.tool == "get_sales_trend":
        rows = analytics.sales_trend(db, f, call.interval)[:MAX_ROWS]
        return ToolOutcome(call.tool, rows, Period(start_date=f.start_date, end_date=f.end_date), f)

    if call.tool == "get_inventory_risks":
        items = inventory.inventory_risks(db, branch_id=f.branch_id, category=f.category)
        risky = [i for i in items if i["status"] in AT_RISK_STATUSES]
        cols = ["sku", "product", "branch", "stock_on_hand", "avg_daily_units", "lead_time_days",
                "reorder_point", "days_of_cover", "status", "reason"]
        rows = [{c: i[c] for c in cols} for i in risky[:MAX_ROWS]]
        as_of = analytics.data_end_date(db)
        window = settings.inventory_window_days
        period = None
        if as_of:
            period = Period(start_date=as_of - timedelta(days=window - 1), end_date=as_of)
        out = ToolOutcome(call.tool, rows, period, f.model_copy(), [])
        out.caveats.append(
            f"{len(risky)} of {len(items)} stock lines are at risk; sales window is the last {window} days of data."
        )
        if len(risky) > MAX_ROWS:
            out.caveats.append(f"Showing the {MAX_ROWS} most urgent. Use the Inventory page for the full list.")
        out.caveats.append("Simple planning rules, not a forecast. A person should review before ordering.")
        return out

    raise ValueError(f"Unsupported tool: {call.tool}")
