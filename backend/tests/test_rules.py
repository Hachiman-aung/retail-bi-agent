from app.services import rules
from app.services.reports import to_csv


def test_ok_when_stock_above_reorder_point():
    a = rules.assess_stock(stock_on_hand=100, units_in_window=30, window_days=30, lead_time_days=5, safety_stock_units=2)
    assert a.status == rules.OK
    assert a.avg_daily_units == 1.0
    assert a.reorder_point == 7  # 1.0 x 5 + 2
    assert a.days_of_cover == 100.0


def test_reorder_soon_between_lead_demand_and_reorder_point():
    a = rules.assess_stock(stock_on_hand=6, units_in_window=30, window_days=30, lead_time_days=5, safety_stock_units=2)
    assert a.status == rules.REORDER_SOON  # lead demand 5 < 6 <= 7


def test_stockout_risk_when_stock_below_lead_time_demand():
    a = rules.assess_stock(stock_on_hand=3, units_in_window=30, window_days=30, lead_time_days=5, safety_stock_units=2)
    assert a.status == rules.STOCKOUT_RISK
    assert "lead-time demand" in a.reason


def test_boundaries_are_inclusive():
    # stock == lead-time demand (5.0) -> stock-out risk
    assert rules.assess_stock(5, 30, 30, 5, 2).status == rules.STOCKOUT_RISK
    # stock == reorder point (7.0) -> reorder soon
    assert rules.assess_stock(7, 30, 30, 5, 2).status == rules.REORDER_SOON
    # one above -> OK
    assert rules.assess_stock(8, 30, 30, 5, 2).status == rules.OK


def test_zero_sales_is_insufficient_data_not_a_risk_label():
    a = rules.assess_stock(stock_on_hand=0, units_in_window=0, window_days=30, lead_time_days=5, safety_stock_units=2)
    assert a.status == rules.INSUFFICIENT_DATA
    assert a.days_of_cover is None


def test_csv_neutralises_formula_injection():
    out = to_csv([{"name": "=SUM(A1:A9)", "n": 1}], ["name", "n"])
    assert "'=SUM(A1:A9)" in out
