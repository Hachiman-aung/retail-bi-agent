from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.deps import get_filters
from app.db.session import get_db
from app.schemas.api import DashboardSummary, Kpis
from app.schemas.common import Filters, Period
from app.services import analytics, inventory

router = APIRouter(prefix="/dashboard", tags=["dashboard"])


@router.get("/summary", response_model=DashboardSummary)
def dashboard_summary(f: Filters = Depends(get_filters), db: Session = Depends(get_db)) -> DashboardSummary:
    summary = analytics.sales_summary(db, f)
    at_risk = inventory.count_at_risk(inventory.inventory_risks(db, branch_id=f.branch_id, category=f.category))
    return DashboardSummary(
        period=Period(start_date=f.start_date, end_date=f.end_date),
        kpis=Kpis(**summary, products_at_risk=at_risk),
        revenue_trend=analytics.sales_trend(db, f, "day"),
        top_products=analytics.top_products(db, f, 10),
        branch_revenue=analytics.compare_branches(db, f, "revenue"),
    )
