"""Read-only, parameterised analytics queries. The LLM never touches these directly:
the backend picks one of these functions from an allow-list and passes validated arguments.
"""
from datetime import date, datetime, time, timedelta

from sqlalchemy import distinct, func, select
from sqlalchemy.orm import Session

from app.db.models import AppMeta, Branch, Product, Sale
from app.schemas.common import Filters, Interval, Metric

REVENUE = func.sum(Sale.quantity * Sale.unit_price - Sale.discount_amount)
UNITS = func.sum(Sale.quantity)
ORDERS = func.count(distinct(Sale.order_id))
COST = func.sum(Sale.quantity * Product.unit_cost)
COST_ROWS = func.count(Product.unit_cost)


def _conditions(f: Filters) -> list:
    start_dt = datetime.combine(f.start_date, time.min)
    end_dt = datetime.combine(f.end_date + timedelta(days=1), time.min)  # exclusive upper bound
    conds = [Sale.sold_at >= start_dt, Sale.sold_at < end_dt]
    if f.branch_id is not None:
        conds.append(Sale.branch_id == f.branch_id)
    if f.category:
        conds.append(Product.category == f.category)
    return conds


def _base(columns: list, f: Filters):
    return (
        select(*columns)
        .select_from(Sale)
        .join(Product, Product.id == Sale.product_id)
        .join(Branch, Branch.id == Sale.branch_id)
        .where(*_conditions(f))
    )


def _money(value) -> float:
    return round(float(value or 0), 2)


def _gross_profit(revenue: float, cost, cost_rows) -> float | None:
    return round(revenue - float(cost or 0), 2) if cost_rows else None


def previous_period(f: Filters) -> Filters:
    """Same-length period immediately before `f` (same branch/category filters)."""
    length = (f.end_date - f.start_date).days + 1
    prev_end = f.start_date - timedelta(days=1)
    prev_start = prev_end - timedelta(days=length - 1)
    return f.model_copy(update={"start_date": prev_start, "end_date": prev_end})


def sales_summary(db: Session, f: Filters) -> dict:
    row = db.execute(_base([REVENUE, ORDERS, UNITS, COST, COST_ROWS], f)).one()
    revenue = _money(row[0])
    return {
        "revenue": revenue,
        "orders": int(row[1] or 0),
        "units": int(row[2] or 0),
        "gross_profit": _gross_profit(revenue, row[3], row[4]),
    }


def pct_change(current: float | None, previous: float | None) -> float | None:
    if current is None or previous is None or previous == 0:
        return None
    return round((current - previous) / previous * 100, 1)


def top_products(db: Session, f: Filters, limit: int = 10) -> list[dict]:
    stmt = (
        _base([Product.sku, Product.name, Product.category, UNITS, REVENUE], f)
        .group_by(Product.id, Product.sku, Product.name, Product.category)
        .order_by(REVENUE.desc(), Product.id)
        .limit(limit)
    )
    return [
        {"sku": r[0], "product": r[1], "category": r[2], "units": int(r[3] or 0), "revenue": _money(r[4])}
        for r in db.execute(stmt)
    ]


def _bucket(day: date, interval: Interval) -> date:
    if interval == "week":
        return day - timedelta(days=day.weekday())  # Monday
    if interval == "month":
        return day.replace(day=1)
    return day


def sales_trend(db: Session, f: Filters, interval: Interval = "day") -> list[dict]:
    day_col = func.date(Sale.sold_at)
    stmt = _base([day_col, REVENUE, ORDERS, UNITS], f).group_by(day_col).order_by(day_col)
    buckets: dict[date, dict] = {}
    for r in db.execute(stmt):
        day = date.fromisoformat(str(r[0])[:10])
        b = buckets.setdefault(_bucket(day, interval), {"revenue": 0.0, "orders": 0, "units": 0})
        b["revenue"] += float(r[1] or 0)
        b["orders"] += int(r[2] or 0)  # order ids are unique per day, so daily counts add up
        b["units"] += int(r[3] or 0)
    return [
        {"period": k.isoformat(), "revenue": round(v["revenue"], 2), "orders": v["orders"], "units": v["units"]}
        for k, v in sorted(buckets.items())
    ]


def compare_branches(db: Session, f: Filters, metric: Metric = "revenue") -> list[dict]:
    stmt = _base([Branch.id, Branch.name, Branch.city, REVENUE, ORDERS, UNITS, COST, COST_ROWS], f).group_by(
        Branch.id, Branch.name, Branch.city
    )
    rows = []
    for r in db.execute(stmt):
        revenue = _money(r[3])
        rows.append(
            {
                "branch_id": r[0],
                "branch": r[1],
                "city": r[2],
                "revenue": revenue,
                "orders": int(r[4] or 0),
                "units": int(r[5] or 0),
                "gross_profit": _gross_profit(revenue, r[6], r[7]),
            }
        )
    rows.sort(key=lambda x: (-(x.get(metric) or 0), x["branch_id"]))
    return rows


def sales_report_rows(db: Session, f: Filters) -> list[dict]:
    """Branch x product totals for the CSV export (same filters as the dashboard)."""
    stmt = (
        _base(
            [Branch.name, Product.sku, Product.name, Product.category, UNITS, ORDERS, REVENUE, COST, COST_ROWS],
            f,
        )
        .group_by(Branch.id, Branch.name, Product.id, Product.sku, Product.name, Product.category)
        .order_by(Branch.name, REVENUE.desc(), Product.id)
    )
    rows = []
    for r in db.execute(stmt):
        revenue = _money(r[6])
        rows.append(
            {
                "branch": r[0],
                "sku": r[1],
                "product": r[2],
                "category": r[3],
                "units_sold": int(r[4] or 0),
                "orders": int(r[5] or 0),
                "revenue": revenue,
                "gross_profit": _gross_profit(revenue, r[7], r[8]),
            }
        )
    return rows


def data_range(db: Session) -> tuple[date | None, date | None]:
    lo, hi = db.execute(select(func.min(Sale.sold_at), func.max(Sale.sold_at))).one()
    if lo is None or hi is None:
        return None, None
    return _as_datetime(lo).date(), _as_datetime(hi).date()


def _as_datetime(value) -> datetime:
    return value if isinstance(value, datetime) else datetime.fromisoformat(str(value))


def data_end_date(db: Session) -> date | None:
    return data_range(db)[1]


def filter_options(db: Session) -> dict:
    branches = [
        {"id": b.id, "name": b.name, "city": b.city}
        for b in db.execute(select(Branch).order_by(Branch.name)).scalars()
    ]
    categories = list(db.execute(select(Product.category).distinct().order_by(Product.category)).scalars())
    start, end = data_range(db)
    meta = {m.key: m.value for m in db.execute(select(AppMeta)).scalars()}
    return {
        "branches": branches,
        "categories": categories,
        "data_start": start.isoformat() if start else None,
        "data_end": end.isoformat() if end else None,
        "refreshed_at": meta.get("refreshed_at"),
        "data_source": meta.get("data_source", "synthetic"),
    }
