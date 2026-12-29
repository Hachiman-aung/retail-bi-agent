URL = "/api/v1/inventory/risks"


def test_statuses_and_reasons(client):
    body = client.get(URL).json()
    assert body["total"] == 5
    assert body["status_counts"] == {"STOCKOUT_RISK": 1, "REORDER_SOON": 1, "INSUFFICIENT_DATA": 1, "OK": 2}
    by_sku_branch = {(i["sku"], i["branch"]): i for i in body["items"]}
    assert by_sku_branch[("GRO-001", "Alpha")]["status"] == "STOCKOUT_RISK"
    assert by_sku_branch[("BEV-001", "Alpha")]["status"] == "REORDER_SOON"
    assert by_sku_branch[("HOU-001", "Alpha")]["status"] == "INSUFFICIENT_DATA"
    assert all(i["reason"] for i in body["items"])
    assert "planning rules" in body["rule_description"]


def test_most_urgent_first(client):
    items = client.get(URL).json()["items"]
    assert items[0]["status"] == "STOCKOUT_RISK"
    assert items[1]["status"] == "REORDER_SOON"


def test_filters_and_pagination(client):
    beta = client.get(URL, params={"branch_id": 2}).json()
    assert beta["total"] == 2 and {i["status"] for i in beta["items"]} == {"OK"}
    page = client.get(URL, params={"limit": 2, "offset": 1}).json()
    assert page["total"] == 5 and len(page["items"]) == 2
    only_risk = client.get(URL, params={"status": "STOCKOUT_RISK"}).json()
    assert only_risk["total"] == 1
    assert client.get(URL, params={"status": "BOGUS"}).status_code == 422
    assert client.get(URL, params={"limit": 0}).status_code == 422


def test_inventory_csv_export(client):
    r = client.get("/api/v1/reports/inventory.csv", params={"branch_id": 1})
    assert r.status_code == 200
    assert r.headers["content-type"].startswith("text/csv")
    lines = r.text.strip().splitlines()
    assert lines[0].startswith("sku,product,category,branch")
    assert len(lines) == 1 + 3  # header + three Alpha stock lines
