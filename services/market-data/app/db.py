from datetime import date, datetime
from decimal import Decimal
from uuid import UUID

from sqlalchemy import BigInteger, DateTime, Numeric, String, select, text, update
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column

from common.local import database, user_controls


class Base(DeclarativeBase):
    pass


class Followed(Base):
    __tablename__ = "watchlist"

    user_id: Mapped[UUID] = mapped_column(primary_key=True)
    symbol: Mapped[str] = mapped_column(String(20), primary_key=True, index=True)
    followed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class Bar(Base):
    __tablename__ = "ohlcv"

    symbol: Mapped[str] = mapped_column(String(20), primary_key=True)
    price_date: Mapped[date] = mapped_column(primary_key=True)
    open: Mapped[Decimal] = mapped_column(Numeric)
    high: Mapped[Decimal] = mapped_column(Numeric)
    low: Mapped[Decimal] = mapped_column(Numeric)
    close: Mapped[Decimal] = mapped_column(Numeric)
    volume: Mapped[int] = mapped_column(BigInteger)


class Collection(Base):
    __tablename__ = "collections"

    symbol: Mapped[str] = mapped_column(String(20), primary_key=True)
    status: Mapped[str] = mapped_column(String(16))
    covered_start: Mapped[date | None]
    covered_through: Mapped[date | None]
    initial_start: Mapped[date | None]
    failed_for: Mapped[date | None]
    deferred_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class RequiredPrice(Base):
    __tablename__ = "required_prices"

    symbol: Mapped[str] = mapped_column(String(20), primary_key=True)
    price_date: Mapped[date] = mapped_column(primary_key=True)
    requested_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class Credits(Base):
    __tablename__ = "provider_credits"

    id: Mapped[int] = mapped_column(primary_key=True)
    minute: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    day: Mapped[date]
    minute_used: Mapped[int]
    day_used: Mapped[int]
    blocked_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


controls = user_controls(Base.metadata)
engine = database("market")


def initialize_database():
    Base.metadata.create_all(engine)
    with engine.begin() as connection:
        connection.execute(text("ALTER TABLE watchlist ADD COLUMN IF NOT EXISTS followed_at timestamptz"))
        # Reclassify older imports that already saved the expected closing price.
        connection.execute(update(Collection).where(
            Collection.status == "FAILED",
            select(Bar.price_date).where(
                Bar.symbol == Collection.symbol, Bar.price_date == Collection.failed_for,
            ).exists(),
        ).values(status="PARTIAL"))


def transaction():
    return Session(engine, expire_on_commit=False)
