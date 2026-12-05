import logging
import os
from datetime import UTC, date, datetime, time, timedelta
from decimal import Decimal, InvalidOperation
from zoneinfo import ZoneInfo

import exchange_calendars
import httpx
from sqlalchemy import delete, func, or_, select
from sqlalchemy.dialects.postgresql import insert

from app.db import Bar, Collection, Credits, Followed, RequiredPrice, transaction

CALENDAR = exchange_calendars.get_calendar("XNYS")
NEW_YORK = ZoneInfo("America/New_York")
MINUTE_LIMIT = int(os.environ.get("TWELVE_DATA_MINUTE_LIMIT", "8"))
DAY_LIMIT = int(os.environ.get("TWELVE_DATA_DAY_LIMIT", "800"))
COLLECTION_START = time(0, 15)
COLLECTION_WINDOW = timedelta(hours=2)
INITIAL_HISTORY_DAYS = 30
LOG = logging.getLogger("uvicorn.error")


def exchange_day(now):
    return now.astimezone(NEW_YORK).date()


def first_order_session(received_at):
    session = CALENDAR.date_to_session(exchange_day(received_at).isoformat(), direction="next")
    if CALENDAR.session_close(session) <= received_at:
        session = CALENDAR.next_session(session)
    return session.date()


def expected_session(now):
    local = now.astimezone(NEW_YORK)
    trading_day = CALENDAR.date_to_session(local.date().isoformat(), direction="previous")
    if trading_day.date() == local.date() and local.time() < COLLECTION_START:
        trading_day = CALENDAR.previous_session(trading_day)
    return CALENDAR.previous_session(trading_day).date()


def collection_window(now):
    local = now.astimezone(NEW_YORK)
    start = datetime.combine(local.date(), COLLECTION_START, NEW_YORK)
    if start <= local < start + COLLECTION_WINDOW and CALENDAR.is_session(local.date().isoformat()):
        return start
    return None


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
        code = str(payload.get("code", ""))
        if reply.status_code == 429 or code == "429":
            return "FAILED", provider_limit(reply, payload, now), []
        if reply.status_code in (200, 400, 404) and payload.get("status") == "error":
            message = str(payload.get("message", "")).lower().replace("*", "")
            symbol_error = "symbol" in message and any(
                reason in message for reason in ("invalid", "not found", "missing")
            )
            if code == "404" or (code == "400" and (symbol_error or "no data is available" in message)):
                return "NO_DATA", None, []
        reply.raise_for_status()
        if payload.get("meta", {}).get("currency", "USD") != "USD":
            raise ValueError("Unexpected quote currency")
        values = payload["values"]
        if payload.get("status") == "error" or not isinstance(values, list):
            raise ValueError("Unexpected time series response")
        bars = []
        dates = set()
        for raw in values:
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
        return ("OK" if bars else "NO_DATA"), None, bars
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


def collect(provider, key, symbol, now, *, watched=True, batch_start=None, timeout=5):
    if not key:
        return
    expected = expected_session(now)
    with transaction() as session, session.begin():
        lock = select(func.pg_try_advisory_xact_lock(func.hashtext(symbol)))
        if not session.scalar(lock):
            return
        session.execute(insert(Collection).values(symbol=symbol, status="PENDING").on_conflict_do_nothing())
        state = session.get(Collection, symbol)
        if state.status == "NO_HISTORY":
            return
        if state.failed_for is not None and state.failed_for >= expected:
            return
        if state.deferred_until and state.deferred_until > now:
            return
        fulfilled = delete(RequiredPrice).where(
            RequiredPrice.symbol == symbol, RequiredPrice.price_date <= expected,
            select(Bar.price_date).where(
                Bar.symbol == RequiredPrice.symbol, Bar.price_date == expected,
            ).exists(),
        )
        session.execute(fulfilled)
        needs_price = session.scalar(select(RequiredPrice.symbol).where(
            RequiredPrice.symbol == symbol, RequiredPrice.price_date <= expected,
            RequiredPrice.requested_at <= (batch_start or now),
        ).limit(1)) is not None
        history_start = None
        if watched and state.initial_start is not None:
            if state.covered_through is None:
                history_start = state.initial_start
            elif state.covered_through < expected:
                history_start = state.covered_through + timedelta(days=1)
        if not needs_price and history_start is None:
            return
        initial_lookup = (
            history_start is not None and state.covered_through is None and last_bar(session, symbol) is None
        )
        if initial_lookup:
            history_start = max(history_start, expected - timedelta(days=INITIAL_HISTORY_DAYS - 1))
        start = history_start or expected
        end = min(expected, start + timedelta(days=364))
        if needs_price and end < expected:
            # A long historical backlog must not delay the closing price for pending orders.
            start = end = expected
        status, until, bars = fetch(provider, key, symbol, start, end, timeout)
        if status == "NO_DATA":
            status = "NO_HISTORY" if initial_lookup else "FAILED"
        save_bars(session, bars)
        if status == "OK":
            missing = first_missing_session(session, symbol, start, end)
            if missing is not None:
                status = "FAILED"
                LOG.warning("Twelve Data left a gap for %s on %s", symbol, missing)
            if history_start == start:
                state.covered_start = state.covered_start or start
                state.covered_through = end if missing is None else missing - timedelta(days=1)
        if bars:
            session.execute(fulfilled)
        state.deferred_until = until
        if status == "FAILED":
            state.failed_for = expected
            if session.get(Bar, (symbol, expected)) is not None:
                status = "PARTIAL"
        elif status in ("OK", "NO_HISTORY"):
            state.failed_for = None
        state.status = status
        LOG.info("Collection %s for %s (%s to %s)", status, symbol, start, end)


def collect_batch(stop, provider, key, clock):
    now = clock()
    batch = collection_window(now)
    if not key or batch is None:
        return
    with transaction() as session:
        watched = set(session.scalars(select(Followed.symbol).where(or_(
            Followed.followed_at.is_(None), Followed.followed_at <= batch,
        )).distinct()))
        requested = set(session.scalars(select(RequiredPrice.symbol).where(
            RequiredPrice.requested_at <= batch,
        ).distinct()))
    for symbol in sorted(watched | requested):
        if stop.is_set() or collection_window(clock()) is None:
            break
        collect(provider, key, symbol, now, watched=symbol in watched, batch_start=batch)


def worker(stop, provider, key, interval):
    while not stop.is_set():
        try:
            collect_batch(stop, provider, key, lambda: datetime.now(UTC))
        except Exception:
            LOG.exception("Daily collection interrupted")
        stop.wait(interval)
