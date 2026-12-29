from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Index, Integer, Numeric, String
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    pass


# asdecimal=False keeps arithmetic simple (floats) for this demo. A production system
# handling real money should use Decimal end to end.
Money = Numeric(12, 2, asdecimal=False)


class Branch(Base):
    __tablename__ = "branches"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(100))
    city: Mapped[str] = mapped_column(String(100))


class Product(Base):
    __tablename__ = "products"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    sku: Mapped[str] = mapped_column(String(32), unique=True)
    name: Mapped[str] = mapped_column(String(150))
    category: Mapped[str] = mapped_column(String(60), index=True)
    unit_cost: Mapped[float | None] = mapped_column(Money, nullable=True)
    unit_price: Mapped[float] = mapped_column(Money)


class Sale(Base):
    __tablename__ = "sales"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    order_id: Mapped[str] = mapped_column(String(40), index=True)
    sold_at: Mapped[datetime] = mapped_column(DateTime, index=True)
    branch_id: Mapped[int] = mapped_column(ForeignKey("branches.id"))
    product_id: Mapped[int] = mapped_column(ForeignKey("products.id"))
    quantity: Mapped[int] = mapped_column(Integer)
    unit_price: Mapped[float] = mapped_column(Money)
    discount_amount: Mapped[float] = mapped_column(Money, default=0)

    __table_args__ = (Index("ix_sales_branch_product", "branch_id", "product_id"),)


class Inventory(Base):
    __tablename__ = "inventory"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    branch_id: Mapped[int] = mapped_column(ForeignKey("branches.id"))
    product_id: Mapped[int] = mapped_column(ForeignKey("products.id"))
    stock_on_hand: Mapped[int] = mapped_column(Integer)
    lead_time_days: Mapped[int] = mapped_column(Integer)
    safety_stock_units: Mapped[int] = mapped_column(Integer, default=0)

    __table_args__ = (Index("ix_inventory_branch_product", "branch_id", "product_id", unique=True),)


class AppMeta(Base):
    """Key/value facts about the loaded dataset (e.g. last refresh time)."""

    __tablename__ = "app_meta"
    key: Mapped[str] = mapped_column(String(50), primary_key=True)
    value: Mapped[str] = mapped_column(String(200))
