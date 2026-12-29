"""Inventory risk rules. Pure functions, no database access, easy to test.

Rules (spec section 12):
  * avg daily units  = units sold in the look-back window / window days
  * lead-time demand = avg daily units x lead time days
  * reorder point    = lead-time demand + safety stock
  * STOCKOUT_RISK    : stock <= lead-time demand
  * REORDER_SOON     : stock <= reorder point
  * OK               : stock >  reorder point
  * INSUFFICIENT_DATA: no sales in the window (an average would be misleading)

These are simple planning rules, not a forecast or a guarantee of availability.
"""
import math
from dataclasses import dataclass

STOCKOUT_RISK = "STOCKOUT_RISK"
REORDER_SOON = "REORDER_SOON"
OK = "OK"
INSUFFICIENT_DATA = "INSUFFICIENT_DATA"

STATUS_ORDER = {STOCKOUT_RISK: 0, REORDER_SOON: 1, INSUFFICIENT_DATA: 2, OK: 3}
AT_RISK_STATUSES = (STOCKOUT_RISK, REORDER_SOON)


@dataclass(frozen=True)
class StockAssessment:
    status: str
    avg_daily_units: float
    lead_time_demand: float
    reorder_point: int
    days_of_cover: float | None
    reason: str


def assess_stock(
    stock_on_hand: int,
    units_in_window: float,
    window_days: int,
    lead_time_days: int,
    safety_stock_units: int,
) -> StockAssessment:
    avg_daily = units_in_window / window_days if window_days > 0 else 0.0

    if avg_daily <= 0:
        return StockAssessment(
            status=INSUFFICIENT_DATA,
            avg_daily_units=0.0,
            lead_time_demand=0.0,
            reorder_point=safety_stock_units,
            days_of_cover=None,
            reason=f"No sales in the last {window_days} days, so no risk label is given.",
        )

    lead_demand = avg_daily * lead_time_days
    reorder_point_exact = lead_demand + safety_stock_units
    cover = stock_on_hand / avg_daily

    if stock_on_hand <= lead_demand:
        status = STOCKOUT_RISK
        reason = (
            f"Stock {stock_on_hand} <= lead-time demand {lead_demand:.1f} "
            f"({avg_daily:.2f}/day x {lead_time_days} days)."
        )
    elif stock_on_hand <= reorder_point_exact:
        status = REORDER_SOON
        reason = (
            f"Stock {stock_on_hand} <= reorder point {math.ceil(reorder_point_exact)} "
            f"(lead-time demand {lead_demand:.1f} + safety stock {safety_stock_units})."
        )
    else:
        status = OK
        reason = f"Stock {stock_on_hand} > reorder point {math.ceil(reorder_point_exact)}."

    return StockAssessment(
        status=status,
        avg_daily_units=round(avg_daily, 3),
        lead_time_demand=round(lead_demand, 2),
        reorder_point=math.ceil(reorder_point_exact),
        days_of_cover=round(cover, 1),
        reason=reason,
    )
