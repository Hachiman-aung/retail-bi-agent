"""Offline fallback used when no LLM key is configured (LLM_PROVIDER=mock).

* `mock_classify` is a small keyword router that maps a question to an allowed tool.
* `template_explain` writes the summary sentence from the computed rows only.
Both are deterministic, which also makes them handy for tests.
"""
import re
from calendar import monthrange
from datetime import date, timedelta

from app.agent.tools import ToolCall, ToolOutcome

NUMBER_WORDS = {
    "one": 1, "two": 2, "three": 3, "four": 4, "five": 5,
    "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10,
}

SUPPORTED_HELP = (
    "I can answer questions about top products, sales summaries (including comparison with the "
    "previous period), branch comparisons, sales trends and inventory risk. Try: "
    "\"Show the top five products by revenue this month.\""
)


def parse_period(q: str, as_of: date) -> tuple[date, date] | None:
    """Resolve simple relative periods against the latest data date."""
    if "last month" in q:
        first_this = as_of.replace(day=1)
        last_prev = first_this - timedelta(days=1)
        return last_prev.replace(day=1), last_prev
    if "this month" in q:
        return as_of.replace(day=1), as_of
    if "last week" in q:
        monday = as_of - timedelta(days=as_of.weekday())
        return monday - timedelta(days=7), monday - timedelta(days=1)
    if "this week" in q:
        return as_of - timedelta(days=as_of.weekday()), as_of
    m = re.search(r"last (\d{1,3}) days", q)
    if m:
        n = max(1, min(int(m.group(1)), 365))
        return as_of - timedelta(days=n - 1), as_of
    return None


def _find_limit(q: str) -> int:
    for word, n in NUMBER_WORDS.items():
        if re.search(rf"\b{word}\b", q):
            return n
    m = re.search(r"\b(\d{1,2})\b", q)
    return max(1, min(int(m.group(1)), 20)) if m else 5


def mock_classify(question: str, as_of: date, branches: list[dict], categories: list[str]) -> ToolCall:
    q = question.lower().strip()

    kwargs: dict = {}
    period = parse_period(q, as_of)
    if period:
        kwargs["start_date"], kwargs["end_date"] = period
    for b in branches:
        if re.search(rf"\b{re.escape(b['name'].lower())}\b", q):
            kwargs["branch_id"] = b["id"]
            break
    for c in categories:
        if c.lower() in q:
            kwargs["category"] = c
            break

    if re.search(r"\b(why|cause|reason for|because)\b", q):
        return ToolCall(
            tool="none",
            message=(
                "I can't tell why sales changed from this data alone. I can show the trend, a branch "
                "comparison or top products so you can look for patterns yourself."
            ),
        )
    if re.search(r"\b(delete|drop|update|insert|order|purchase|refund|approve)\b", q) and not re.search(
        r"\b(top|best|highest)\b", q
    ):
        return ToolCall(tool="none", message="This assistant is read-only. It can't create orders or change records.")

    if re.search(r"reorder|stock|inventory|replenish|run(ning)? out", q):
        return ToolCall(tool="get_inventory_risks", **kwargs)
    if re.search(r"compar|versus|\bvs\b|which|most|best|highest|rank", q) and re.search(r"branch|store|location", q):
        metric = "revenue"
        if "profit" in q:
            metric = "gross_profit"
        elif re.search(r"\borders?\b", q):
            metric = "orders"
        elif re.search(r"units|quantity", q):
            metric = "units"
        return ToolCall(tool="compare_branches", metric=metric, **kwargs)
    if re.search(r"previous period|compared|prior period|\bvs\b|versus|last period", q):
        return ToolCall(tool="get_sales_summary", compare_previous=True, **kwargs)
    if re.search(r"trend|over time|daily|weekly|monthly|by day|by week|by month", q):
        interval = "week" if re.search(r"weekly|by week", q) else "month" if re.search(r"monthly|by month", q) else "day"
        return ToolCall(tool="get_sales_trend", interval=interval, **kwargs)
    if re.search(r"top|best|highest|most|bestsell|best-sell|selling|products?", q):
        return ToolCall(tool="get_top_products", limit=_find_limit(q), **kwargs)
    if re.search(r"summar|total|overall|kpi|how much|revenue|sales", q):
        return ToolCall(tool="get_sales_summary", **kwargs)
    return ToolCall(tool="none", message=SUPPORTED_HELP)


def _money(v) -> str:
    return "n/a" if v is None else f"{v:,.2f}"


def _pct(v) -> str:
    return "n/a" if v is None else f"{v:+.1f}%"


def template_explain(outcome: ToolOutcome) -> str:
    rows, p = outcome.rows, outcome.period
    when = f"{p.start_date} to {p.end_date}" if p else "the selected period"
    scope = []
    if outcome.filters:
        if outcome.filters.category:
            scope.append(f"category {outcome.filters.category}")
        if outcome.filters.branch_id and outcome.tool != "compare_branches":
            scope.append(f"branch #{outcome.filters.branch_id}")
    suffix = f" ({', '.join(scope)})" if scope else ""

    if not rows:
        return f"No matching data was found for {when}{suffix}. Try widening the dates or removing a filter."

    if outcome.tool == "get_top_products":
        parts = [f"{r['product']} ({_money(r['revenue'])})" for r in rows]
        return f"Top {len(rows)} products by revenue for {when}{suffix}: " + "; ".join(parts) + "."

    if outcome.tool == "get_sales_summary":
        cur = rows[0]
        text = (
            f"For {when}{suffix}, revenue was {_money(cur['revenue'])} from {cur['orders']:,} orders "
            f"and {cur['units']:,} units."
        )
        if cur.get("gross_profit") is not None:
            text += f" Gross profit was {_money(cur['gross_profit'])}."
        if len(rows) == 3:
            ch = rows[2]
            text += (
                f" Compared with the previous period, revenue changed {_pct(ch['revenue'])}, "
                f"orders {_pct(ch['orders'])} and units {_pct(ch['units'])}."
            )
        return text

    if outcome.tool == "compare_branches":
        top, low = rows[0], rows[-1]
        return (
            f"For {when}{suffix}, {top['branch']} ranked first with revenue of {_money(top['revenue'])}; "
            f"{low['branch']} ranked last with {_money(low['revenue'])}. See the table for orders, units and profit."
        )

    if outcome.tool == "get_sales_trend":
        peak = max(rows, key=lambda r: r["revenue"])
        total = sum(r["revenue"] for r in rows)
        return (
            f"Across {len(rows)} periods in {when}{suffix}, revenue totalled {_money(total)}. "
            f"The highest period was {peak['period']} at {_money(peak['revenue'])}."
        )

    if outcome.tool == "get_inventory_risks":
        stock = sum(1 for r in rows if r["status"] == "STOCKOUT_RISK")
        soon = sum(1 for r in rows if r["status"] == "REORDER_SOON")
        first = rows[0]
        return (
            f"{stock} stock line(s) are at stock-out risk and {soon} should be reordered soon{suffix}. "
            f"Most urgent: {first['product']} at {first['branch']} with {first['stock_on_hand']} units on hand. "
            "Please review before ordering."
        )

    return "Result computed from the demo data."
