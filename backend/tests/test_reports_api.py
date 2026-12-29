import csv
import io

from app.services.reports import SALES_COLUMNS

URL = "/api/v1/reports/sales.csv"


def test_sales_csv_has_expected_columns_and_respects_filters(client):
    r = client.get(URL, params={"start_date": "2026-09-01", "end_date": "2026-09-15"})
    assert r.status_code == 200
    assert "attachment" in r.headers["content-disposition"]
    rows = list(csv.reader(io.StringIO(r.text)))
    assert rows[0] == SALES_COLUMNS
    body = rows[1:]
    assert len(body) == 2  # Alpha: Rice + Cola only (Beta sales are on/after the 16th)
    assert all(row[0] == "Alpha" for row in body)
    rice = next(row for row in body if row[1] == "GRO-001")
    assert float(rice[SALES_COLUMNS.index("revenue")]) == 15.0
    assert float(rice[SALES_COLUMNS.index("gross_profit")]) == 9.0


def test_sales_csv_validates_filters(client):
    assert client.get(URL, params={"start_date": "2026-09-30", "end_date": "2026-09-01"}).status_code == 422
