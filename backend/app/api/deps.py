from datetime import date

from fastapi import Query
from pydantic import ValidationError

from app.core.errors import AppError
from app.schemas.common import Filters


def get_filters(
    start_date: date = Query(..., description="YYYY-MM-DD, inclusive"),
    end_date: date = Query(..., description="YYYY-MM-DD, inclusive"),
    branch_id: int | None = Query(None, ge=1),
    category: str | None = Query(None, max_length=60),
) -> Filters:
    try:
        return Filters(start_date=start_date, end_date=end_date, branch_id=branch_id, category=category or None)
    except ValidationError as exc:
        message = exc.errors()[0]["msg"].removeprefix("Value error, ")
        raise AppError(422, "invalid_filters", message) from exc
