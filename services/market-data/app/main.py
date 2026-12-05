import logging
import os
import threading
from contextlib import asynccontextmanager
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from typing import Annotated
from uuid import UUID

import httpx
from fastapi import FastAPI, HTTPException, Query, Response
from fastapi.responses import JSONResponse
from pydantic import AwareDatetime, BaseModel
from sqlalchemy import delete, select, update
from sqlalchemy.dialects.postgresql import insert

from app.collection import (
    CALENDAR, INITIAL_HISTORY_DAYS, exchange_day, expected_session, first_order_session,
    last_bar, recheck_coverage, worker,
)
from app.db import Bar, Collection, Followed, RequiredPrice, controls, engine, initialize_database, transaction
from common.local import check_user, error, symbol_code, user_deleted

USERS_TIMEOUT = float(os.environ.get("USERS_TIMEOUT_SECONDS", "1"))
LOG = logging.getLogger("uvicorn.error")


class BarInfo(BaseModel):
    price_date: date
    open: Decimal
    high: Decimal
    low: Decimal
    close: Decimal
    volume: int


class LatestInfo(BaseModel):
    symbol: str
    close: Decimal
    price_date: date
    collection_status: str
    stale: bool


class HistoryInfo(BaseModel):
    symbol: str
    collection_status: str
    items: list[BarInfo]


class AverageInfo(BaseModel):
    symbol: str
    average_close: Decimal
    sessions_requested: int
    sessions_used: int
    start_date: date
    end_date: date
    collection_status: str


@asynccontextmanager
async def lifespan(app):
    initialize_database()
    recheck_coverage()
    with (
        httpx.Client(base_url=os.environ["USERS_URL"]) as users,
        httpx.Client(base_url=os.environ.get("TWELVE_DATA_URL", "https://api.twelvedata.com")) as provider,
    ):
        app.state.users = users
        key = os.environ.get("TWELVE_DATA_API_KEY", "")
        if not key:
            LOG.warning("TWELVE_DATA_API_KEY is unset. Collection requires a provider key.")
        stop = threading.Event()
        thread = threading.Thread(target=worker, args=(
            stop, provider, key, float(os.environ.get("COLLECTION_POLL_SECONDS", "5"))
        ), daemon=True, name="daily-collection")
        thread.start()
        try:
            yield
        finally:
            stop.set()
            thread.join(timeout=10)
            engine.dispose()


app = FastAPI(title="market-data", lifespan=lifespan)


def ticker(symbol):
    try:
        return symbol_code(symbol)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


def status(session, symbol):
    state = session.get(Collection, symbol)
    return state.status if state else "NOT_COLLECTED"


def summary(session, symbol):
    return {
        "symbol": symbol, "has_history": last_bar(session, symbol) is not None,
        "collection_status": status(session, symbol),
    }


@app.get("/users/{user_id}/watchlist")
def get_watchlist(user_id: UUID):
    if (failure := check_user(app.state.users, user_id, USERS_TIMEOUT)) is not None:
        return failure
    with transaction() as session:
        symbols = session.scalars(select(Followed.symbol).where(Followed.user_id == user_id).order_by(Followed.symbol))
        return {"user_id": user_id, "items": [summary(session, symbol) for symbol in symbols]}


@app.put("/users/{user_id}/watchlist/{symbol}")
def follow(user_id: UUID, symbol: str, response: Response):
    symbol = ticker(symbol)
    if (failure := check_user(app.state.users, user_id, USERS_TIMEOUT)) is not None:
        return failure
    with transaction() as session, session.begin():
        if user_deleted(session, controls, user_id):
            return error(409, "USER_WRITE_BLOCKED")
        now = datetime.now(UTC)
        created = session.scalar(insert(Followed).values(user_id=user_id, symbol=symbol, followed_at=now)
                                 .on_conflict_do_nothing().returning(Followed.symbol))
        initial = exchange_day(now) - timedelta(days=INITIAL_HISTORY_DAYS - 1)
        session.execute(insert(Collection).values(symbol=symbol, status="PENDING", initial_start=initial)
                        .on_conflict_do_nothing())
        session.execute(update(Collection).where(Collection.symbol == symbol, Collection.initial_start.is_(None))
                        .values(initial_start=initial, status="PENDING"))
        response.status_code = 201 if created else 200
        return summary(session, symbol)


@app.delete("/users/{user_id}/watchlist/{symbol}", status_code=204)
def unfollow(user_id: UUID, symbol: str):
    symbol = ticker(symbol)
    with transaction() as session, session.begin():
        if user_deleted(session, controls, user_id):
            return error(409, "USER_WRITE_BLOCKED")
        session.execute(delete(Followed).where(Followed.user_id == user_id, Followed.symbol == symbol))
    return Response(status_code=204)


@app.delete("/internal/users/{user_id}/watchlist", status_code=204)
def delete_watchlist(user_id: UUID):
    with transaction() as session, session.begin():
        user_deleted(session, controls, user_id)
        session.execute(update(controls).where(controls.c.user_id == user_id).values(deleted=True))
        session.execute(delete(Followed).where(Followed.user_id == user_id))
    return Response(status_code=204)


@app.get("/quotes/{symbol}/latest", response_model=LatestInfo,
         responses={202: {"description": "Chiusura attesa ancora in raccolta"}})
def latest(symbol: str, for_order: bool = False, price_date: date | None = None,
           refresh: Annotated[bool, Query(deprecated=True)] = False, received_at: AwareDatetime | None = None):
    symbol = ticker(symbol)
    now = datetime.now(UTC)
    expected = expected_session(now)
    order_lookup = for_order or refresh
    first_session = CALENDAR.first_session.date()
    if received_at is not None and (
        not order_lookup or not first_session <= exchange_day(received_at) <= exchange_day(now)
    ):
        raise HTTPException(status_code=422, detail="received_at requires for_order and a valid reception date")
    if order_lookup and received_at is None and price_date is None:
        received_at = now
    target = max(expected, first_order_session(received_at)) if received_at is not None else expected
    if price_date is not None and (
        not order_lookup or not first_session <= price_date <= target
        or not CALENDAR.is_session(price_date.isoformat())
    ):
        raise HTTPException(status_code=422, detail="price_date requires for_order and an eligible trading session")
    with transaction() as session, session.begin():
        if order_lookup:
            bar = session.get(Bar, (symbol, target)) if target <= expected else None
        else:
            bar = last_bar(session, symbol)
        if bar is None:
            if order_lookup and (price_date is not None or last_bar(session, symbol) is not None):
                if status(session, symbol) == "NO_HISTORY":
                    return error(404, "NO_PRICE")
                # Keep the symbol scheduled while an order waits, even without watchers.
                session.execute(insert(RequiredPrice).values(symbol=symbol, price_date=target, requested_at=now)
                                .on_conflict_do_nothing())
                return JSONResponse(status_code=202, content={
                    "reason": "PRICE_PENDING",
                    "price_date": target.isoformat(),
                })
            return error(404, "NO_PRICE")
        return LatestInfo(
            symbol=symbol, close=bar.close, price_date=bar.price_date,
            collection_status=status(session, symbol), stale=bar.price_date < expected,
        )


@app.get("/quotes/{symbol}/history", response_model=HistoryInfo)
def history(symbol: str, start_date: date, end_date: date):
    symbol = ticker(symbol)
    if start_date > end_date:
        raise HTTPException(status_code=422, detail="start_date must precede end_date")
    with transaction() as session:
        rows = session.scalars(select(Bar).where(
            Bar.symbol == symbol, Bar.price_date.between(start_date, end_date),
        ).order_by(Bar.price_date))
        return HistoryInfo(symbol=symbol, collection_status=status(session, symbol), items=[
            BarInfo.model_validate(row, from_attributes=True) for row in rows
        ])


@app.get("/quotes/{symbol}/average", response_model=AverageInfo)
def average(symbol: str, sessions: Annotated[int, Query(ge=1, le=2**31 - 1)] = 5):
    symbol = ticker(symbol)
    with transaction() as session:
        bars = session.scalars(select(Bar).where(Bar.symbol == symbol)
                               .order_by(Bar.price_date.desc()).limit(sessions)).all()
        if not bars:
            return error(404, "NO_PRICE")
        return AverageInfo(
            symbol=symbol, average_close=sum(bar.close for bar in bars) / len(bars),
            sessions_requested=sessions, sessions_used=len(bars),
            start_date=bars[-1].price_date, end_date=bars[0].price_date, collection_status=status(session, symbol),
        )
