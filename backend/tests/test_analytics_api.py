from tests.conftest import SEPT

URL = "/api/v1/dashboard/summary"


def test_health(client):
    assert client.get("/health").json() == {"status": "ok"}


def test_dashboard_kpis_match_known_fixture(client):
    body = client.get(URL, params=SEPT).json()
    k = body["kpis"]
    assert k["revenue"] == 50.0
    assert k["orders"] == 4
    assert k["units"] == 20
    assert k["gross_profit"] == 28.0
    assert k["products_at_risk"] == 2  # one STOCKOUT_RISK + one REORDER_SOON
    assert body["period"] == {"start_date": "2026-09-01", "end_date": "2026-09-30"}


def test_date_range_includes_both_boundary_days(client):
    first_half = client.get(URL, params={"start_date": "2026-09-01", "end_date": "2026-09-15"}).json()["kpis"]
    second_half = client.get(URL, params={"start_date": "2026-09-16", "end_date": "2026-09-30"}).json()["kpis"]
    assert first_half["revenue"] == 20.0 and first_half["orders"] == 2  # includes 23:59:59 on the 15th
    assert second_half["revenue"] == 30.0 and second_half["orders"] == 2  # includes 00:00:00 on the 16th


def test_top_products_sorted_by_revenue(client):
    items = client.get("/api/v1/analytics/top-products", params={**SEPT, "limit": 3}).json()["items"]
    assert [i["sku"] for i in items] == ["GRO-001", "SNK-001", "BEV-001"]
    assert [i["revenue"] for i in items] == [35.0, 10.0, 5.0]


def test_branch_and_category_filters(client):
    beta = client.get(URL, params={**SEPT, "branch_id": 2}).json()["kpis"]
    assert beta["revenue"] == 30.0 and beta["orders"] == 2
    beverages = client.get(URL, params={**SEPT, "category": "Beverages"}).json()["kpis"]
    assert beverages["revenue"] == 5.0 and beverages["orders"] == 1


def test_branch_comparison_ranked(client):
    items = client.get("/api/v1/analytics/branch-comparison", params={**SEPT, "metric": "revenue"}).json()["items"]
    assert [i["branch"] for i in items] == ["Beta", "Alpha"]
    assert items[0]["revenue"] == 30.0


def test_trend_month_interval_rolls_up(client):
    items = client.get("/api/v1/analytics/sales-trend", params={**SEPT, "interval": "month"}).json()["items"]
    assert items == [{"period": "2026-09-01", "revenue": 50.0, "orders": 4, "units": 20}]


def test_empty_range_returns_zeroes_not_errors(client):
    body = client.get(URL, params={"start_date": "2026-01-01", "end_date": "2026-01-31"}).json()
    assert body["kpis"]["revenue"] == 0 and body["kpis"]["orders"] == 0
    assert body["top_products"] == []


def test_end_before_start_is_rejected_with_consistent_error(client):
    r = client.get(URL, params={"start_date": "2026-09-30", "end_date": "2026-09-01"})
    assert r.status_code == 422
    err = r.json()["error"]
    assert err["code"] == "invalid_filters"
    assert err["request_id"]


def test_invalid_inputs_are_rejected(client):
    assert client.get(URL, params={"start_date": "not-a-date", "end_date": "2026-09-01"}).status_code == 422
    assert client.get(URL, params={**SEPT, "branch_id": 0}).status_code == 422
    assert client.get("/api/v1/analytics/top-products", params={**SEPT, "limit": 0}).status_code == 422
    assert client.get("/api/v1/analytics/top-products", params={**SEPT, "limit": 500}).status_code == 422
    assert client.get("/api/v1/analytics/sales-trend", params={**SEPT, "interval": "hour"}).status_code == 422
    assert client.get(URL).status_code == 422  # dates are required


def test_overlong_range_is_rejected(client):
    r = client.get(URL, params={"start_date": "2020-01-01", "end_date": "2026-09-30"})
    assert r.status_code == 422


def test_meta_lists_filter_options(client):
    meta = client.get("/api/v1/meta").json()
    assert [b["name"] for b in meta["branches"]] == ["Alpha", "Beta"]
    assert "Beverages" in meta["categories"]
    assert meta["data_start"] == "2026-08-31" and meta["data_end"] == "2026-09-30"
    assert meta["app_env"] == "demo"
