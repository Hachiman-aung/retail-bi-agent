from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.deps import get_filters
from app.db.session import get_db
from app.schemas.common import Filters, Interval, Metric
from app.services import analytics

router = APIRouter(prefix="/analytics", tags=["analytics"])


@router.get("/top-products")
def top_products(
    limit: int = Query(10, ge=1, le=50),
    f: Filters = Depends(get_filters),
    db: Session = Depends(get_db),
) -> dict:
    return {"items": analytics.top_products(db, f, limit)}


@router.get("/sales-trend")
def sales_trend(
    interval: Interval = Query("day"),
    f: Filters = Depends(get_filters),
    db: Session = Depends(get_db),
) -> dict:
    return {"interval": interval, "items": analytics.sales_trend(db, f, interval)}


@router.get("/branch-comparison")
def branch_comparison(
    metric: Metric = Query("revenue"),
    f: Filters = Depends(get_filters),
    db: Session = Depends(get_db),
) -> dict:
    return {"metric": metric, "items": analytics.compare_branches(db, f, metric)}
