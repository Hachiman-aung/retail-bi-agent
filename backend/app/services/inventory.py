from datetime import datetime, time, timedelta

from sqlalchemy import and_, func, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.db.models import Branch, Inventory, Product, Sale
from app.services import rules
from app.services.analytics import data_end_date

RULE_DESCRIPTION = (
    "Average daily units = units sold in the last {window} days / {window}. "
    "STOCKOUT_RISK: stock <= average daily units x lead time. "
    "REORDER_SOON: stock <= reorder point (lead-time demand + safety stock). "
    "INSUFFICIENT_DATA: no sales in the window. "
    "These are simple planning rules, not a forecast; a person should review before ordering."
)


def rule_description() -> str:
    return RULE_DESCRIPTION.format(window=get_settings().inventory_window_days)


def inventory_risks(db: Session, *, branch_id: int | None = None, category: str | None = None) -> list[dict]:
    """Evaluate every branch/product stock line. The 'as of' date is the last day with sales data."""
    as_of = data_end_date(db)
    if as_of is None:
        return []
    window = get_settings().inventory_window_days
    win_start = datetime.combine(as_of - timedelta(days=window - 1), time.min)
    win_end = datetime.combine(as_of + timedelta(days=1), time.min)

    units_sq = (
        select(Sale.branch_id, Sale.product_id, func.sum(Sale.quantity).label("units"))
        .where(Sale.sold_at >= win_start, Sale.sold_at < win_end)
        .group_by(Sale.branch_id, Sale.product_id)
        .subquery()
    )
    stmt = (
        select(Inventory, Product, Branch, units_sq.c.units)
        .select_from(Inventory)
        .join(Product, Product.id == Inventory.product_id)
        .join(Branch, Branch.id == Inventory.branch_id)
        .outerjoin(
            units_sq,
            and_(units_sq.c.branch_id == Inventory.branch_id, units_sq.c.product_id == Inventory.product_id),
        )
    )
    if branch_id is not None:
        stmt = stmt.where(Inventory.branch_id == branch_id)
    if category:
        stmt = stmt.where(Product.category == category)

    items = []
    for inv, product, branch, units in db.execute(stmt):
        a = rules.assess_stock(
            stock_on_hand=inv.stock_on_hand,
            units_in_window=float(units or 0),
            window_days=window,
            lead_time_days=inv.lead_time_days,
            safety_stock_units=inv.safety_stock_units,
        )
        items.append(
            {
                "sku": product.sku,
                "product": product.name,
                "category": product.category,
                "branch_id": branch.id,
                "branch": branch.name,
                "stock_on_hand": inv.stock_on_hand,
                "avg_daily_units": a.avg_daily_units,
                "lead_time_days": inv.lead_time_days,
                "safety_stock_units": inv.safety_stock_units,
                "reorder_point": a.reorder_point,
                "days_of_cover": a.days_of_cover,
                "status": a.status,
                "reason": a.reason,
            }
        )
    items.sort(
        key=lambda x: (
            rules.STATUS_ORDER[x["status"]],
            x["days_of_cover"] if x["days_of_cover"] is not None else 1e9,
            x["branch"],
            x["sku"],
        )
    )
    return items


def status_counts(items: list[dict]) -> dict[str, int]:
    counts = {s: 0 for s in rules.STATUS_ORDER}
    for it in items:
        counts[it["status"]] += 1
    return counts


def count_at_risk(items: list[dict]) -> int:
    return sum(1 for it in items if it["status"] in rules.AT_RISK_STATUSES)
