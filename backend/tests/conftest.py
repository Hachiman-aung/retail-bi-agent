import os

# Must be set before the app (and its cached settings) are imported.
os.environ["DATABASE_URL"] = "sqlite://"
os.environ["LLM_PROVIDER"] = "mock"
os.environ["ASSISTANT_RATE_LIMIT_PER_MINUTE"] = "1000"

from datetime import datetime  # noqa: E402

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import create_engine  # noqa: E402
from sqlalchemy.orm import sessionmaker  # noqa: E402
from sqlalchemy.pool import StaticPool  # noqa: E402

from app.agent.llm import get_llm_client  # noqa: E402
from app.core.ratelimit import reset_rate_limiter  # noqa: E402
from app.db.models import AppMeta, Base, Branch, Inventory, Product, Sale  # noqa: E402
from app.db.session import get_db  # noqa: E402
from app.main import app  # noqa: E402

"""
Fixture data (all numbers are hand-checkable):

Sales, 2026-09-01..2026-09-30 (data ends 2026-09-30):
  A1  09-01 00:00:00  Alpha  Rice x2 @5.0            -> revenue 10, cost 4
  A1  09-01 00:00:00  Alpha  Cola x3 @2.0, disc 1.0  -> revenue 5,  cost 3
  A2  09-15 23:59:59  Alpha  Rice x1 @5.0            -> revenue 5,  cost 2   (last second of the 15th)
  B1  09-16 00:00:00  Beta   Rice x4 @5.0            -> revenue 20, cost 8   (first second of the 16th)
  B2  09-30 12:00:00  Beta   Chips x10 @1.0          -> revenue 10, cost 5
  C1  08-31 10:00:00  Alpha  Rice x2 @5.0            -> revenue 10  (previous period for September)

September totals: revenue 50, orders 4, units 20, gross profit 28.
"""


def _seed(session):
    session.add_all(
        [
            Branch(id=1, name="Alpha", city="Yangon"),
            Branch(id=2, name="Beta", city="Mandalay"),
            Product(id=1, sku="GRO-001", name="Rice 5kg", category="Grocery", unit_cost=2.0, unit_price=5.0),
            Product(id=2, sku="BEV-001", name="Cola", category="Beverages", unit_cost=1.0, unit_price=2.0),
            Product(id=3, sku="SNK-001", name="Chips", category="Snacks", unit_cost=0.5, unit_price=1.0),
            Product(id=4, sku="HOU-001", name="Soap", category="Household", unit_cost=0.5, unit_price=1.0),
        ]
    )
    sales = [
        ("A1", datetime(2026, 9, 1, 0, 0, 0), 1, 1, 2, 5.0, 0.0),
        ("A1", datetime(2026, 9, 1, 0, 0, 0), 1, 2, 3, 2.0, 1.0),
        ("A2", datetime(2026, 9, 15, 23, 59, 59), 1, 1, 1, 5.0, 0.0),
        ("B1", datetime(2026, 9, 16, 0, 0, 0), 2, 1, 4, 5.0, 0.0),
        ("B2", datetime(2026, 9, 30, 12, 0, 0), 2, 3, 10, 1.0, 0.0),
        ("C1", datetime(2026, 8, 31, 10, 0, 0), 1, 1, 2, 5.0, 0.0),
    ]
    for oid, ts, b, p, q, price, disc in sales:
        session.add(Sale(order_id=oid, sold_at=ts, branch_id=b, product_id=p, quantity=q, unit_price=price, discount_amount=disc))

    # Inventory (window = last 30 days -> September)
    session.add_all(
        [
            Inventory(branch_id=1, product_id=1, stock_on_hand=0, lead_time_days=5, safety_stock_units=2),    # STOCKOUT_RISK
            Inventory(branch_id=1, product_id=2, stock_on_hand=2, lead_time_days=10, safety_stock_units=2),   # REORDER_SOON
            Inventory(branch_id=2, product_id=1, stock_on_hand=50, lead_time_days=3, safety_stock_units=1),   # OK
            Inventory(branch_id=2, product_id=3, stock_on_hand=100, lead_time_days=6, safety_stock_units=0),  # OK
            Inventory(branch_id=1, product_id=4, stock_on_hand=9, lead_time_days=4, safety_stock_units=1),    # INSUFFICIENT_DATA
        ]
    )
    session.add(AppMeta(key="refreshed_at", value="2026-10-01T00:00:00+00:00"))
    session.commit()


@pytest.fixture
def session_factory():
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(engine)
    factory = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)
    with factory() as s:
        _seed(s)
    return factory


@pytest.fixture
def client(session_factory):
    def override_db():
        db = session_factory()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_db
    app.dependency_overrides[get_llm_client] = lambda: None  # mock assistant by default
    reset_rate_limiter()
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()


SEPT = {"start_date": "2026-09-01", "end_date": "2026-09-30"}
