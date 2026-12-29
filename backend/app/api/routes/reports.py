from fastapi import APIRouter, Depends, Query, Response
from sqlalchemy.orm import Session

from app.api.deps import get_filters
from app.db.session import get_db
from app.schemas.common import Filters
from app.services import analytics, inventory, reports

router = APIRouter(prefix="/reports", tags=["reports"])


def _csv_response(content: str, filename: str) -> Response:
    return Response(
        content=content,
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.get("/sales.csv")
def sales_report(f: Filters = Depends(get_filters), db: Session = Depends(get_db)) -> Response:
    rows = analytics.sales_report_rows(db, f)
    name = f"sales_{f.start_date}_{f.end_date}.csv"
    return _csv_response(reports.to_csv(rows, reports.SALES_COLUMNS), name)


@router.get("/inventory.csv")
def inventory_report(
    branch_id: int | None = Query(None, ge=1),
    category: str | None = Query(None, max_length=60),
    db: Session = Depends(get_db),
) -> Response:
    rows = inventory.inventory_risks(db, branch_id=branch_id, category=category or None)
    return _csv_response(reports.to_csv(rows, reports.INVENTORY_COLUMNS), "inventory_risks.csv")
