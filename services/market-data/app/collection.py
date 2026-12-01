import logging
import os
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal, InvalidOperation
from time import monotonic, sleep
from zoneinfo import ZoneInfo

import exchange_calendars
import httpx
from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert

from app.db import Bar, Collection, Credits, Followed, transaction

CALENDAR = exchange_calendars.get_calendar("XNYS")
NEW_YORK = ZoneInfo("America/New_York")
MINUTE_LIMIT = int(os.environ.get("TWELVE_DATA_MINUTE_LIMIT", "8"))
DAY_LIMIT = int(os.environ.get("TWELVE_DATA_DAY_LIMIT", "800"))
LOG = logging.getLogger("uvicorn.error")


def exchange_day(now):
    return now.astimezone(NEW_YORK).date()


def expected_session(now):
    # Twelve Data publishes a US session from midnight ET on the next trading day.
    trading_day = CALENDAR.date_to_session(exchange_day(now).isoformat(), direction="previous")
    return CALENDAR.previous_session(trading_day).date()


def last_bar(session, symbol):
    return session.scalar(select(Bar).where(Bar.symbol == symbol).order_by(Bar.price_date.desc()).limit(1))


def first_missing_session(session, symbol, start, end):
    if start > end:
        return None
    stored = set(session.scalars(select(Bar.price_date).where(
        Bar.symbol == symbol, Bar.price_date.between(start, end),
    )))
    return next(
        (day.date() for day in CALENDAR.sessions_in_range(start.isoformat(), end.isoformat())
         if day.date() not in stored),
        None,
    )


def recheck_coverage():
    # Older versions advanced the checkpoint whenever the last requested bar was present.
    with transaction() as session:
        symbols = list(session.scalars(select(Collection.symbol).where(Collection.covered_through.is_not(None))))
    for symbol in symbols:
        with transaction() as session, session.begin():
            session.execute(select(func.pg_advisory_xact_lock(func.hashtext(symbol))))
            state = session.get(Collection, symbol)
            if state is None or state.covered_start is None or state.covered_through is None:
                continue
            missing = first_missing_session(session, symbol, state.covered_start, state.covered_through)
            if missing is not None:
                state.covered_through = missing - timedelta(days=1)
                if state.status == "OK":
                    state.status = "PENDING"
                LOG.warning("Coverage reset for %s at the missing session %s", symbol, missing)


def acquire_credit(now):
    minute = now.replace(second=0, microsecond=0)
    day = now.date()
    with transaction() as session, session.begin():
        session.execute(insert(Credits).values(
            id=1, minute=minute, day=day, minute_used=0, day_used=0
        ).on_conflict_do_nothing())
        credits = session.get(Credits, 1, with_for_update=True)
        if credits.blocked_until and credits.blocked_until > now:
            return credits.blocked_until
        if credits.minute != minute:
            credits.minute, credits.minute_used = minute, 0
        if credits.day != day:
            credits.day, credits.day_used = day, 0
        if credits.day_used >= DAY_LIMIT:
            return minute.replace(hour=0, minute=0) + timedelta(days=1)
        if credits.minute_used >= MINUTE_LIMIT:
            return minute + timedelta(minutes=1)
        credits.minute_used += 1
        credits.day_used += 1
        return None


def provider_limit(reply, payload, now):
    day_limit = any(word in str(payload.get("message", "")).lower() for word in ("daily", "per day", "day limit"))
    end = (now.replace(hour=0, minute=0, second=0, microsecond=0) + timedelta(days=1)
           if day_limit else now.replace(second=0, microsecond=0) + timedelta(minutes=1))
    retry_after = reply.headers.get("Retry-After", "")
    if retry_after.isdecimal():
        end = max(end, now + timedelta(seconds=int(retry_after)))
    with transaction() as session, session.begin():
        credits = session.get(Credits, 1, with_for_update=True)
        credits.blocked_until = max(credits.blocked_until or end, end)
    return end


def fetch(provider, key, symbol, start, end, timeout):
    now = datetime.now(UTC)
    deferred_until = acquire_credit(now)
    if deferred_until is not None:
        return "DEFERRED", deferred_until, []
    try:
        reply = provider.get("/time_series", params={
            "symbol": symbol, "interval": "1day", "start_date": start.isoformat(),
            "end_date": (end + timedelta(days=1)).isoformat(), "outputsize": 5000, "country": "United States",
        }, headers={"Authorization": f"apikey {key}"}, timeout=timeout)
        try:
            payload = reply.json()
        except ValueError:
            payload = {}
        if reply.status_code == 429 or payload.get("code") in (429, "429"):
            return "FAILED", provider_limit(reply, payload, now), []
        reply.raise_for_status()
        if payload.get("meta", {}).get("currency", "USD") != "USD":
            raise ValueError("Unexpected quote currency")
        bars = []
        dates = set()
        for raw in payload["values"]:
            price_date = date.fromisoformat(raw["datetime"])
            if not start <= price_date <= end or price_date in dates:
                continue
            prices = {field: Decimal(raw[field]) for field in ("open", "high", "low", "close")}
            if any(not price.is_finite() or price <= 0 or not -100 <= price.adjusted() <= 100
                   for price in prices.values()):
                raise ValueError("Invalid OHLC price")
            volume = int(raw["volume"])
            if not 0 <= volume < 2**63:
                raise ValueError("Invalid volume")
            dates.add(price_date)
            bars.append(dict(symbol=symbol, price_date=price_date, volume=volume, **prices))
        return "OK", None, bars
    except (httpx.HTTPError, KeyError, ValueError, TypeError, AttributeError, InvalidOperation):
        LOG.warning("Twelve Data collection failed for %s (%s to %s)", symbol, start, end)
        return "FAILED", None, []


def save_bars(session, bars):
    if not bars:
        return
    statement = insert(Bar).values(bars)
    session.execute(statement.on_conflict_do_update(
        index_elements=[Bar.symbol, Bar.price_date],
        set_={key: getattr(statement.excluded, key) for key in ("open", "high", "low", "close", "volume")},
    ))


def collect(provider, key, symbol, now, *, refresh=False, timeout=5, price_date=None):
    if not key:
        return
    expected = expected_session(now)
    deadline = monotonic() + timeout
    with transaction() as session, session.begin():
        # Only one collector per symbol, including across replicas. Reads can use the stored price.
        lock = select(func.pg_try_advisory_xact_lock(func.hashtext(symbol)))
        while not session.scalar(lock):
            # Concurrent quote requests share the first result, within their own budgets.
            remaining = deadline - monotonic()
            if not refresh or remaining <= 0:
                return
            sleep(min(0.02, remaining))
        session.execute(insert(Collection).values(symbol=symbol, status="PENDING").on_conflict_do_nothing())
        state = session.get(Collection, symbol)
        if state.failed_for is not None and state.failed_for >= expected:
            return
        if state.deferred_until and state.deferred_until > now:
            return
        if refresh:
            start = end = price_date or expected
            if session.get(Bar, (symbol, end)) or (state.refresh_after and state.refresh_after > now):
                return
        else:
            if state.initial_start is None:
                return
            if state.covered_through is not None and state.covered_through >= expected:
                return
            start = state.initial_start if state.covered_through is None else state.covered_through + timedelta(days=1)
            end = min(expected, start + timedelta(days=364))

        remaining = deadline - monotonic()
        if remaining <= 0:
            return
        status, until, bars = fetch(provider, key, symbol, start, end, remaining)
        save_bars(session, bars)
        if status == "OK":
            missing = first_missing_session(session, symbol, start, end)
            if missing is not None:
                status = "FAILED"
                LOG.warning("Twelve Data left a gap for %s on %s", symbol, missing)
            if not refresh:
                state.covered_start = state.covered_start or start
                state.covered_through = end if missing is None else missing - timedelta(days=1)
        if not (refresh and status == "OK" and state.initial_start is not None
                and (state.covered_through is None or state.covered_through < expected)):
            state.status = status
        state.deferred_until = until
        if status == "FAILED":
            state.failed_for = expected
        if refresh:
            state.refresh_after = now + timedelta(minutes=1)
        elif status == "OK":
            state.failed_for = None
        LOG.info("Collection %s for %s (%s to %s)", status, symbol, start, end)


def worker(stop, provider, key, interval):
    while not stop.is_set():
        try:
            with transaction() as session:
                symbols = list(session.scalars(select(Followed.symbol).distinct().order_by(Followed.symbol)))
            for symbol in symbols:
                if stop.is_set():
                    return
                collect(provider, key, symbol, datetime.now(UTC))
        except Exception:
            LOG.exception("Daily collection interrupted")
        stop.wait(interval)
