import csv
import io

_DANGEROUS_PREFIXES = ("=", "+", "-", "@", "\t", "\r")


def _safe(value):
    """Neutralise spreadsheet formula injection in text cells."""
    if isinstance(value, str) and value.startswith(_DANGEROUS_PREFIXES):
        return "'" + value
    return "" if value is None else value


def to_csv(rows: list[dict], columns: list[str]) -> str:
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(columns)
    for row in rows:
        writer.writerow([_safe(row.get(c)) for c in columns])
    return buf.getvalue()


SALES_COLUMNS = ["branch", "sku", "product", "category", "units_sold", "orders", "revenue", "gross_profit"]
INVENTORY_COLUMNS = [
    "sku", "product", "category", "branch", "stock_on_hand", "avg_daily_units", "lead_time_days",
    "safety_stock_units", "reorder_point", "days_of_cover", "status", "reason",
]
