from contextlib import contextmanager
from datetime import date, datetime
from decimal import Decimal
from time import monotonic
from uuid import UUID

from psycopg.errors import LockNotAvailable, QueryCanceled
from sqlalchemy import BigInteger, DateTime, Numeric, String, event, inspect, text
from sqlalchemy.exc import DBAPIError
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
    received_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    reason: Mapped[str | None] = mapped_column(String(32))


controls = user_controls(Base.metadata)
engine = database("orders")


class OrderDeadlineExceeded(Exception):
    pass


def initialize_database():
    Base.metadata.create_all(engine)
    with engine.begin() as connection:
        connection.execute(text("LOCK TABLE orders IN ACCESS EXCLUSIVE MODE"))
        columns = {column["name"] for column in inspect(connection).get_columns("orders")}
        if "received_at" not in columns:
            connection.execute(text("ALTER TABLE orders ADD COLUMN received_at timestamptz"))
        if "pending_price_date" not in columns:
            connection.execute(text("ALTER TABLE orders ADD COLUMN pending_price_date date"))
            # The former single RPC may already have changed the wallet.
            connection.execute(text(
                "UPDATE orders SET status = 'RECOVERING' WHERE status = 'UNCERTAIN' "
                "OR (status = 'IN_PROGRESS' AND price IS NOT NULL)"
            ))


def transaction(bind=engine):
    # Returned snapshots remain readable after the transaction releases the local locks.
    return Session(bind, expire_on_commit=False)


@contextmanager
def order_transaction(deadline):
    def set_remaining_timeout(_connection, cursor, _statement, _parameters, _context, _executemany):
        milliseconds = int((deadline - monotonic()) * 1_000)
        if milliseconds <= 0:
            raise OrderDeadlineExceeded
        # PostgreSQL includes lock waits in statement_timeout. Refresh it for each statement, including ORM flushes.
        cursor.execute("SELECT set_config('statement_timeout', %s, true)", (str(milliseconds),))

    try:
        with engine.connect() as connection:
            event.listen(connection, "before_cursor_execute", set_remaining_timeout)
            with transaction(connection) as session, session.begin():
                yield session
    except (LockNotAvailable, QueryCanceled) as exc:
        raise OrderDeadlineExceeded from exc
    except DBAPIError as exc:
        if isinstance(exc.orig, (LockNotAvailable, QueryCanceled)):
            raise OrderDeadlineExceeded from exc
        raise
