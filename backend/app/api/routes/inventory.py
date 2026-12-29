from typing import Literal

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.schemas.api import InventoryPage
from app.services import inventory

router = APIRouter(prefix="/inventory", tags=["inventory"])

StatusFilter = Literal["OK", "REORDER_SOON", "STOCKOUT_RISK", "INSUFFICIENT_DATA"]


@router.get("/risks", response_model=InventoryPage)
def inventory_risks(
    branch_id: int | None = Query(None, ge=1),
    category: str | None = Query(None, max_length=60),
    status: StatusFilter | None = Query(None),
    limit: int = Query(25, ge=1, le=200),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db),
) -> InventoryPage:
    items = inventory.inventory_risks(db, branch_id=branch_id, category=category or None)
    counts = inventory.status_counts(items)
    if status:
        items = [i for i in items if i["status"] == status]
    return InventoryPage(
        total=len(items),
        limit=limit,
        offset=offset,
        status_counts=counts,
        rule_description=inventory.rule_description(),
        items=items[offset : offset + limit],
    )
