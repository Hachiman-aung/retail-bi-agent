"""Synthetic retail dataset generator (no database code, so it is easy to test).

Everything is driven by a seeded random generator, so the same seed always produces the
same data. The data is entirely made up: it contains no real company or customer data.

Patterns built in so the dashboard looks realistic:
  * weekends are busier, with a slight upward trend over time
  * some products and some branches sell much more than others
  * a 3-day Beverages promotion (extra volume + discounts) about three weeks before the end
  * a few deliberately low-stock items, plus a few products discontinued at a branch
    (no sales) so every inventory status appears in the demo.
"""
from datetime import date, timedelta

import numpy as np
import pandas as pd

BRANCHES = [
    # (name, city, relative size)
    ("Downtown", "Yangon", 1.30),
    ("Hlaing", "Yangon", 1.00),
    ("Central", "Mandalay", 0.90),
    ("Riverside", "Mandalay", 0.70),
    ("Capital", "Naypyitaw", 0.80),
]

# (name, unit_cost, unit_price) per category. Currency is "demo money".
CATALOG: dict[str, list[tuple[str, float, float]]] = {
    "Grocery": [
        ("Jasmine Rice 5kg", 9.20, 11.50), ("Cooking Oil 1L", 2.60, 3.40),
        ("White Sugar 1kg", 1.10, 1.60), ("Table Salt 500g", 0.30, 0.55),
        ("Instant Noodles 5-pack", 1.70, 2.45), ("Canned Tuna 185g", 1.40, 2.10),
        ("Soy Sauce 500ml", 1.20, 1.90), ("Fish Sauce 700ml", 1.60, 2.50),
        ("Wheat Flour 1kg", 0.90, 1.35), ("Chickpeas 500g", 1.00, 1.60),
    ],
    "Beverages": [
        ("Bottled Water 1.5L", 0.35, 0.70), ("Green Tea 500ml", 0.60, 1.10),
        ("Cola 1.25L", 0.95, 1.60), ("Orange Juice 1L", 1.50, 2.40),
        ("Energy Drink 250ml", 0.90, 1.55), ("Instant Coffee 3-in-1 (20)", 2.80, 4.20),
        ("Black Tea 100 bags", 2.10, 3.30), ("Soy Milk 1L", 1.10, 1.85),
        ("Sparkling Water 500ml", 0.50, 0.95), ("Iced Coffee 240ml", 0.80, 1.40),
    ],
    "Dairy & Eggs": [
        ("Fresh Milk 1L", 1.20, 1.80), ("UHT Milk 1L", 1.05, 1.60),
        ("Plain Yogurt 400g", 1.00, 1.65), ("Cheddar Cheese 200g", 2.30, 3.60),
        ("Butter 250g", 2.40, 3.50), ("Eggs 10-pack", 1.60, 2.30),
        ("Condensed Milk 380g", 1.00, 1.55), ("Cream Cheese 150g", 1.70, 2.70),
        ("Drinking Yogurt 200ml", 0.45, 0.85), ("Mozzarella 200g", 2.20, 3.40),
    ],
    "Snacks": [
        ("Potato Chips 100g", 0.80, 1.45), ("Chocolate Bar 50g", 0.70, 1.30),
        ("Assorted Biscuits 300g", 1.30, 2.10), ("Roasted Peanuts 200g", 0.95, 1.65),
        ("Cream Crackers 250g", 0.85, 1.50), ("Gummy Candy 100g", 0.55, 1.05),
        ("Rice Crackers 120g", 0.75, 1.35), ("Popcorn 90g", 0.60, 1.15),
        ("Chocolate Chip Cookies 200g", 1.10, 1.95), ("Seaweed Snack 6-pack", 1.20, 2.00),
    ],
    "Household": [
        ("Laundry Detergent 2kg", 4.40, 6.60), ("Dish Soap 750ml", 1.10, 1.85),
        ("Toilet Paper 10 rolls", 3.20, 4.70), ("Facial Tissue Box", 0.60, 1.10),
        ("Trash Bags 30pc", 1.00, 1.70), ("Floor Cleaner 1L", 1.50, 2.45),
        ("Kitchen Sponge 3-pack", 0.55, 1.05), ("Aluminium Foil 10m", 1.20, 2.00),
        ("LED Light Bulb 9W", 1.30, 2.40), ("Hand Soap 250ml", 0.90, 1.60),
    ],
    "Personal Care": [
        ("Shampoo 400ml", 2.60, 4.10), ("Toothpaste 150g", 1.30, 2.20),
        ("Body Wash 500ml", 2.50, 3.90), ("Roll-on Deodorant 50ml", 1.70, 2.80),
        ("Toothbrush 2-pack", 0.90, 1.70), ("Sanitary Pads 20pc", 1.60, 2.60),
        ("Razor 3-pack", 1.80, 3.00), ("Hand Cream 75ml", 1.40, 2.35),
        ("Cotton Buds 200pc", 0.45, 0.90), ("Face Wash 100ml", 2.00, 3.30),
    ],
}
CATEGORY_CODES = {
    "Grocery": "GRO", "Beverages": "BEV", "Dairy & Eggs": "DAI",
    "Snacks": "SNK", "Household": "HOU", "Personal Care": "PER",
}
LEAD_TIME_RANGE = {  # (min, max) supplier lead time in days
    "Grocery": (3, 7), "Beverages": (2, 5), "Dairy & Eggs": (1, 3),
    "Snacks": (3, 8), "Household": (5, 10), "Personal Care": (5, 10),
}

BASE_ORDERS_PER_DAY = 38  # for a branch with relative size 1.0
HOURS = np.arange(8, 22)
HOUR_WEIGHTS = np.array([2, 3, 4, 6, 9, 8, 5, 4, 4, 6, 9, 8, 5, 3], dtype=float)
HOUR_PROBS = HOUR_WEIGHTS / HOUR_WEIGHTS.sum()
PROMO_CATEGORY = "Beverages"
PROMO_DISCOUNT = 0.10


def build_products() -> pd.DataFrame:
    rows = []
    pid = 1
    for category, items in CATALOG.items():
        for n, (name, cost, price) in enumerate(items, start=1):
            rows.append(
                {
                    "id": pid,
                    "sku": f"{CATEGORY_CODES[category]}-{n:03d}",
                    "name": name,
                    "category": category,
                    "unit_cost": cost,
                    "unit_price": price,
                }
            )
            pid += 1
    return pd.DataFrame(rows)


def generate_dataset(end_date: date, days: int = 150, seed: int = 42, window_days: int = 30) -> dict[str, pd.DataFrame]:
    """Return DataFrames: branches, products, sales, inventory (+ attrs about the period)."""
    rng = np.random.default_rng(seed)

    branches = pd.DataFrame(
        [{"id": i, "name": n, "city": c} for i, (n, c, _) in enumerate(BRANCHES, start=1)]
    )
    branch_weights = {i: w for i, (_, _, w) in enumerate(BRANCHES, start=1)}
    products = build_products()
    n_products = len(products)
    categories = products["category"].to_numpy()
    prices = products["unit_price"].to_numpy()

    # Product popularity: log-normal gives a few best-sellers and a long tail.
    popularity = rng.lognormal(mean=0.0, sigma=0.8, size=n_products)

    # A few products are discontinued at a branch (never sold there) -> INSUFFICIENT_DATA.
    discontinued: set[tuple[int, int]] = set()
    while len(discontinued) < 4:
        discontinued.add((int(rng.integers(1, len(BRANCHES) + 1)), int(rng.integers(0, n_products))))

    start_date = end_date - timedelta(days=days - 1)
    promo_start = end_date - timedelta(days=21)
    promo_days = {promo_start + timedelta(days=i) for i in range(3)}

    chunks: list[pd.DataFrame] = []
    for day_index in range(days):
        d = start_date + timedelta(days=day_index)
        dow = d.weekday()
        dow_mult = 1.30 if dow >= 5 else (1.10 if dow == 4 else 1.0)
        trend = 1.0 + 0.001 * day_index
        is_promo = d in promo_days

        for branch_id in branches["id"]:
            n_orders = int(rng.poisson(BASE_ORDERS_PER_DAY * branch_weights[branch_id] * dow_mult * trend))
            if n_orders == 0:
                continue

            weights = popularity.copy()
            for b, p in discontinued:
                if b == branch_id:
                    weights[p] = 0.0
            if is_promo:
                weights[categories == PROMO_CATEGORY] *= 2.0
            probs = weights / weights.sum()

            lines_per_order = np.clip(rng.poisson(1.8, n_orders) + 1, 1, 8)
            total = int(lines_per_order.sum())
            order_idx = np.repeat(np.arange(n_orders), lines_per_order)
            prod_idx = rng.choice(n_products, size=total, p=probs)
            qty = np.clip(rng.poisson(0.9, total) + 1, 1, 10)

            secs = (
                rng.choice(HOURS, size=n_orders, p=HOUR_PROBS) * 3600
                + rng.integers(0, 60, n_orders) * 60
                + rng.integers(0, 60, n_orders)
            )
            ts = pd.Timestamp(d) + pd.to_timedelta(secs, unit="s")
            order_ids = np.array([f"B{branch_id}-{d:%Y%m%d}-{i + 1:05d}" for i in range(n_orders)])

            line_price = prices[prod_idx]
            discount_pct = np.where(rng.random(total) < 0.04, 0.05, 0.0)
            if is_promo:
                discount_pct = np.where(categories[prod_idx] == PROMO_CATEGORY, PROMO_DISCOUNT, discount_pct)

            chunk = pd.DataFrame(
                {
                    "order_id": order_ids[order_idx],
                    "sold_at": ts[order_idx],
                    "branch_id": branch_id,
                    "product_id": products["id"].to_numpy()[prod_idx],
                    "quantity": qty,
                    "unit_price": line_price,
                    "discount_amount": np.round(qty * line_price * discount_pct, 2),
                }
            )
            # One line per product per order.
            chunk = chunk.drop_duplicates(subset=["order_id", "product_id"], keep="first")
            chunks.append(chunk)

    sales = pd.concat(chunks, ignore_index=True)

    inventory = _build_inventory(
        sales, products, branches, discontinued, end_date, window_days, rng
    )
    return {"branches": branches, "products": products, "sales": sales, "inventory": inventory}


def _build_inventory(
    sales: pd.DataFrame,
    products: pd.DataFrame,
    branches: pd.DataFrame,
    discontinued: set[tuple[int, int]],
    end_date: date,
    window_days: int,
    rng: np.random.Generator,
) -> pd.DataFrame:
    window_start = pd.Timestamp(end_date - timedelta(days=window_days - 1))
    recent = sales[sales["sold_at"] >= window_start]
    units = recent.groupby(["branch_id", "product_id"])["quantity"].sum().to_dict()
    pid_by_index = products["id"].to_numpy()

    rows = []
    for branch_id in branches["id"]:
        for p_index, product in enumerate(products.itertuples(index=False)):
            pid = int(pid_by_index[p_index])
            avg = units.get((branch_id, pid), 0) / window_days
            lo, hi = LEAD_TIME_RANGE[product.category]
            lead = int(rng.integers(lo, hi + 1))
            lead_demand = avg * lead
            safety = max(3, int(round(0.35 * lead_demand)))

            if (branch_id, p_index) in discontinued or avg == 0:
                stock = int(rng.integers(0, 15))  # leftover units, no recent sales
            else:
                u = rng.random()
                if u < 0.07:  # stock-out risk
                    stock = int(lead_demand * rng.uniform(0.2, 0.95))
                elif u < 0.20:  # reorder soon
                    stock = int(lead_demand + safety * rng.uniform(0.15, 0.9))
                    stock = max(stock, int(lead_demand) + 1)
                else:  # healthy
                    stock = int(np.ceil((lead_demand + safety) * rng.uniform(1.2, 3.5)))
            rows.append(
                {
                    "branch_id": int(branch_id),
                    "product_id": pid,
                    "stock_on_hand": max(stock, 0),
                    "lead_time_days": lead,
                    "safety_stock_units": safety,
                }
            )
    return pd.DataFrame(rows)
