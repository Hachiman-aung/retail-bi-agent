"""Create tables and load the synthetic dataset.

Usage:
    python -m app.db.seed                 # seed only if the database is empty
    python -m app.db.seed --force         # drop everything and re-seed
    python -m app.db.seed --end-date 2026-10-15 --days 150

Uses SEED_DATABASE_URL (owner account) if set, otherwise DATABASE_URL.
"""
import argparse
from datetime import date, datetime, timedelta, timezone

import pandas as pd
from sqlalchemy import func, insert, select

from app.core.config import get_settings
from app.db.generator import generate_dataset
from app.db.models import AppMeta, Base, Branch, Inventory, Product, Sale
from app.db.session import make_engine


def _insert_frame(conn, model, frame: pd.DataFrame, chunk: int = 5000) -> None:
    records = frame.to_dict("records")
    for i in range(0, len(records), chunk):
        conn.execute(insert(model.__table__), records[i : i + chunk])


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="Seed the Retail BI demo database")
    parser.add_argument("--force", action="store_true", help="drop all tables and reload")
    parser.add_argument("--end-date", type=date.fromisoformat, default=None)
    parser.add_argument("--days", type=int, default=None)
    args = parser.parse_args(argv)

    settings = get_settings()
    url = settings.seed_database_url or settings.database_url
    engine = make_engine(url)

    if args.force:
        Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)

    with engine.connect() as conn:
        existing = conn.execute(select(func.count()).select_from(Branch)).scalar_one()
    if existing and not args.force:
        print("Database already seeded - nothing to do (use --force to reload).")
        return

    end_date = args.end_date or (date.today() - timedelta(days=1))
    days = args.days or settings.seed_days
    print(f"Generating {days} days of synthetic data ending {end_date} ...")
    data = generate_dataset(
        end_date=end_date,
        days=days,
        seed=settings.seed_random_seed,
        window_days=settings.inventory_window_days,
    )

    with engine.begin() as conn:
        _insert_frame(conn, Branch, data["branches"])
        _insert_frame(conn, Product, data["products"])
        _insert_frame(conn, Sale, data["sales"])
        _insert_frame(conn, Inventory, data["inventory"])
        conn.execute(
            insert(AppMeta.__table__),
            [
                {"key": "refreshed_at", "value": datetime.now(timezone.utc).isoformat(timespec="seconds")},
                {"key": "data_source", "value": "synthetic"},
            ],
        )
    print(
        f"Loaded {len(data['branches'])} branches, {len(data['products'])} products, "
        f"{len(data['sales']):,} sale lines, {len(data['inventory'])} inventory rows."
    )


if __name__ == "__main__":
    main()
