from datetime import date
from decimal import Decimal
from uuid import UUID

from sqlalchemy import BigInteger, Numeric, String
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column

from common.local import database, user_controls


class Base(DeclarativeBase):
    pass


class Order(Base):
    __tablename__ = "orders"

    order_id: Mapped[UUID] = mapped_column(primary_key=True)
    user_id: Mapped[UUID] = mapped_column(index=True)
    symbol: Mapped[str] = mapped_column(String(20))
    side: Mapped[str] = mapped_column(String(4))
    quantity: Mapped[int] = mapped_column(BigInteger)
    status: Mapped[str] = mapped_column(String(16), index=True)
    price: Mapped[Decimal | None] = mapped_column(Numeric)
    price_date: Mapped[date | None]
    reason: Mapped[str | None] = mapped_column(String(32))


controls = user_controls(Base.metadata)
engine = database("orders")


def transaction():
    # Returned snapshots remain readable after the transaction releases the local locks.
    return Session(engine, expire_on_commit=False)
