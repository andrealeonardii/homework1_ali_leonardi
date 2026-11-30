from datetime import date
from decimal import Decimal
from uuid import UUID

from sqlalchemy import BigInteger, Numeric, String, inspect, text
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
    pending_price_date: Mapped[date | None]
    reason: Mapped[str | None] = mapped_column(String(32))


controls = user_controls(Base.metadata)
engine = database("orders")


def initialize_database():
    Base.metadata.create_all(engine)
    with engine.begin() as connection:
        connection.execute(text("LOCK TABLE orders IN ACCESS EXCLUSIVE MODE"))
        columns = {column["name"] for column in inspect(connection).get_columns("orders")}
        if "pending_price_date" not in columns:
            connection.execute(text("ALTER TABLE orders ADD COLUMN pending_price_date date"))
            # The former single RPC may already have changed the wallet.
            connection.execute(text(
                "UPDATE orders SET status = 'RECOVERING' WHERE status = 'UNCERTAIN' "
                "OR (status = 'IN_PROGRESS' AND price IS NOT NULL)"
            ))


def transaction():
    # Returned snapshots remain readable after the transaction releases the local locks.
    return Session(engine, expire_on_commit=False)
