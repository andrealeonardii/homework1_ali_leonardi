from datetime import date
from decimal import Decimal
from uuid import UUID

from sqlalchemy import BigInteger, CheckConstraint, Numeric, String
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column

from common.local import database, user_controls


class Base(DeclarativeBase):
    pass


class Portfolio(Base):
    __tablename__ = "portfolios"
    __table_args__ = (CheckConstraint("cash >= 0", name="cash_nonnegative"),)

    user_id: Mapped[UUID] = mapped_column(primary_key=True)
    cash: Mapped[Decimal] = mapped_column(Numeric)


class Position(Base):
    __tablename__ = "positions"
    __table_args__ = (CheckConstraint("quantity > 0", name="quantity_positive"),)

    user_id: Mapped[UUID] = mapped_column(primary_key=True)
    symbol: Mapped[str] = mapped_column(String(20), primary_key=True)
    quantity: Mapped[Decimal] = mapped_column(Numeric)


class AppliedOrder(Base):
    __tablename__ = "applied_orders"

    order_id: Mapped[UUID] = mapped_column(primary_key=True)
    user_id: Mapped[UUID] = mapped_column(index=True)
    symbol: Mapped[str] = mapped_column(String(20))
    side: Mapped[int]
    quantity: Mapped[int] = mapped_column(BigInteger)
    price: Mapped[Decimal] = mapped_column(Numeric)
    price_date: Mapped[date]
    status: Mapped[int] = mapped_column(default=0)
    reason: Mapped[int] = mapped_column(default=0)


controls = user_controls(Base.metadata)
engine = database("portfolio")


def get_session():
    with Session(engine) as session:
        yield session
