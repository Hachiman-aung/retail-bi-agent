from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.db.session import get_db
from app.services import analytics

router = APIRouter(tags=["meta"])


@router.get("/meta")
def get_meta(db: Session = Depends(get_db)) -> dict:
    s = get_settings()
    return {
        "app_env": s.app_env,
        "llm_provider": s.llm_provider,
        "inventory_window_days": s.inventory_window_days,
        **analytics.filter_options(db),
    }
