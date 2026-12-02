"""HTTP integration tests against Compose and the deterministic provider fixture."""

import os
import subprocess
import unittest
from concurrent.futures import ThreadPoolExecutor
from time import monotonic, sleep
from uuid import uuid4

from test_first_increment import PASSWORD, PORTFOLIO_URL, USERS_URL, browser_session, call, registration

ORDERS = os.getenv("ORDERS_TEST_URL", "http://127.0.0.1:8003")
MARKET = os.getenv("MARKET_TEST_URL", "http://127.0.0.1:8004")
PROVIDER = os.getenv("PROVIDER_TEST_URL", "http://127.0.0.1:8005")
TEST_PROJECT = os.getenv("TEST_COMPOSE_PROJECT")


def eventually(operation, condition, timeout=15):
    deadline = monotonic() + timeout
    while True:
        response = operation()
        if condition(response) or monotonic() >= deadline:
            return response
        sleep(0.2)


class TradingTest(unittest.TestCase):
    def register(self):
        status, user = call("POST", f"{USERS_URL}/users", registration())
        self.assertEqual(status, 201)
        return user["user_id"]

    def watch(self, user_id, symbol):
        return call("PUT", f"{MARKET}/users/{user_id}/watchlist/{symbol}")

    def fresh_symbol(self, user_id, prefix="TEST"):
        symbol = f"{prefix}{uuid4().hex[:8].upper()}"
        self.assertEqual(self.watch(user_id, symbol)[0], 201)
        status, quote = eventually(
            lambda: call("GET", f"{MARKET}/quotes/{symbol}/latest"),
            lambda reply: reply[0] == 200,
        )
        self.assertEqual(status, 200)
        self.assertEqual(quote["close"], "100.00")
        self.assertFalse(quote["stale"])
        return symbol, quote["price_date"]

    def order(self, user_id, symbol, side, quantity):
        return {"order_id": str(uuid4()), "user_id": user_id, "symbol": symbol, "side": side, "quantity": quantity}

    def post_order(self, order):
        return call("POST", f"{ORDERS}/orders", order)

    def assert_wallet(self, user_id, cash, positions):
        self.assertEqual(call("GET", f"{PORTFOLIO_URL}/portfolios/{user_id}"),
                         (200, {"cash": cash, "positions": positions, "user_id": user_id}))

    def test_watchlist_history_and_shared_collection(self):
        user, other = self.register(), self.register()
        symbol, _ = self.fresh_symbol(user)
        self.assertEqual(self.watch(other, symbol)[0], 201)
        self.assertEqual(self.watch(other, symbol)[0], 200)
        _, watchlist = call("GET", f"{MARKET}/users/{other}/watchlist")
        self.assertEqual(watchlist["items"], [
            {"symbol": symbol, "has_history": True, "collection_status": "OK"},
        ])
        _, history = call("GET", f"{MARKET}/quotes/{symbol}/history?start_date=2000-01-01&end_date=2099-12-31")
        dates = [item["price_date"] for item in history["items"]]
        self.assertGreater(len(dates), 5)
        self.assertEqual(dates, sorted(set(dates)))
        self.assertEqual(set(history["items"][0]), {"price_date", "open", "high", "low", "close", "volume"})
        _, average = call("GET", f"{MARKET}/quotes/{symbol}/average?sessions=5")
        self.assertEqual((average["sessions_used"], average["average_close"]), (5, "100.00"))
        self.assertEqual(call("GET", f"{PROVIDER}/calls/{symbol}"), (200, {"calls": 1}))

    @unittest.skipUnless(TEST_PROJECT, "Set TEST_COMPOSE_PROJECT to the isolated Compose test project")
    def test_collection_only_in_daily_window_with_watchlist_cutoff(self):
        subprocess.run(
            ["docker", "compose", "-p", TEST_PROJECT, "exec", "-T", "market-data", "python", "-"],
            input="""import os
from datetime import UTC, datetime, timedelta
from threading import Event
from uuid import uuid4

import httpx

from app.collection import CALENDAR, COLLECTION_START, NEW_YORK, collect_batch, exchange_day, expected_session
from app.db import Bar, Collection, Followed, transaction

today = CALENDAR.date_to_session(exchange_day(datetime.now(UTC)).isoformat(), direction="next")
first = CALENDAR.next_session(today)
second = CALENDAR.next_session(first)
batch = datetime.combine(first.date(), COLLECTION_START, NEW_YORK)
tomorrow = datetime.combine(second.date(), COLLECTION_START, NEW_YORK)
early, late = [f"SCHEDULE{uuid4().hex[:8].upper()}" for _ in range(2)]
user = uuid4()
minute = timedelta(minutes=1)
with transaction() as session, session.begin():
    for symbol, added in ((early, batch - minute), (late, batch + minute)):
        session.add(Collection(symbol=symbol, status="PENDING", initial_start=expected_session(batch)))
        session.add(Followed(symbol=symbol, user_id=user, followed_at=added))

with httpx.Client(base_url=os.environ["TWELVE_DATA_URL"]) as provider:
    key = os.environ["TWELVE_DATA_API_KEY"]
    def run(now):
        collect_batch(Event(), provider, key, lambda: now)

    def calls(symbol):
        return provider.get(f"/calls/{symbol}").json()["calls"]

    run(batch - minute)
    assert calls(early) == calls(late) == 0
    run(batch + 2 * minute)
    assert (calls(early), calls(late)) == (1, 0)
    run(batch + 3 * minute)
    assert (calls(early), calls(late)) == (1, 0)
    run(batch + timedelta(hours=3))
    assert calls(late) == 0
    run(tomorrow)
    assert calls(late) == 1
    with transaction() as session:
        assert session.get(Bar, (late, expected_session(tomorrow))) is not None
""",
            text=True, check=True, timeout=20,
        )

    @unittest.skipUnless(TEST_PROJECT, "Set TEST_COMPOSE_PROJECT to the isolated Compose test project")
    def test_collection_recovers_an_intermediate_session(self):
        user = self.register()
        subprocess.run(
            ["docker", "compose", "-p", TEST_PROJECT, "exec", "-T", "market-data", "python", "-", user],
            input="""import os
import sys
from datetime import UTC, datetime, time, timedelta
from uuid import uuid4

import httpx
from sqlalchemy import select

from app.collection import CALENDAR, collect, expected_session, recheck_coverage
from app.db import Bar, Collection, initialize_database, transaction

user_id = sys.argv[1]
symbol = "GAP" + uuid4().hex[:8].upper()
now = datetime.now(UTC)
expected = expected_session(now)
missing = CALENDAR.previous_session(expected.isoformat()).date()
start = CALENDAR.previous_session(missing.isoformat()).date()
publication = CALENDAR.next_session(expected.isoformat())
next_day = CALENDAR.next_session(publication).date()
next_now = datetime.combine(next_day, time(12), UTC)
next_expected = expected_session(next_now)

with transaction() as session, session.begin():
    session.add(Collection(symbol=symbol, status="PENDING", initial_start=start))
with httpx.Client(base_url=os.environ["TWELVE_DATA_URL"]) as provider:
    key = os.environ["TWELVE_DATA_API_KEY"]
    gap = f"/gap/{symbol}/{missing}"
    provider.put(gap).raise_for_status()
    collect(provider, key, symbol, now)
    with transaction() as session, session.begin():
        state = session.get(Collection, symbol)
        assert state.status == "PARTIAL", state.status
        assert state.covered_through == missing - timedelta(days=1), state.covered_through
        assert session.get(Bar, (symbol, expected)) is not None
        assert session.get(Bar, (symbol, missing)) is None
        state.status = "FAILED"
    initialize_database()
    quote = httpx.get(f"http://127.0.0.1:8004/quotes/{symbol}/latest").json()
    assert (quote["collection_status"], quote["stale"], quote["price_date"]) == (
        "PARTIAL", False, expected.isoformat(),
    )
    order = httpx.post("http://orders:8003/orders", json={
        "order_id": str(uuid4()), "user_id": user_id, "symbol": symbol, "side": "BUY", "quantity": 1,
    })
    assert (order.status_code, order.json()["status"], order.json()["price_date"]) == (
        201, "EXECUTED", expected.isoformat(),
    )
    with transaction() as session, session.begin():
        state = session.get(Collection, symbol)
        # Reproduce persisted coverage written by the previous version.
        state.status, state.covered_through = "OK", expected
    recheck_coverage()
    with transaction() as session:
        state = session.get(Collection, symbol)
        assert state.covered_through < missing
    provider.delete(gap).raise_for_status()
    collect(provider, key, symbol, now)
    assert provider.get(f"/calls/{symbol}").json()["calls"] == 1
    collect(provider, key, symbol, next_now)
    with transaction() as session:
        state = session.get(Collection, symbol)
        assert (state.status, state.covered_through) == ("OK", next_expected)
        assert session.get(Bar, (symbol, missing)) is not None
        dates = list(session.scalars(select(Bar.price_date).where(
            Bar.symbol == symbol, Bar.price_date.in_([start, missing, expected, next_expected]),
        )))
        assert set(dates) == {start, missing, expected, next_expected}
        assert len(dates) == 4
    assert provider.get(f"/calls/{symbol}").json()["calls"] == 2
""",
            text=True, check=True, timeout=20,
        )

    def test_concurrent_orders_and_conservation(self):
        user = self.register()
        symbol, price_date = self.fresh_symbol(user)
        purchases = [self.order(user, symbol, "BUY", 60), self.order(user, symbol, "BUY", 60)]
        with ThreadPoolExecutor(max_workers=2) as executor:
            replies = list(executor.map(self.post_order, purchases))
        self.assertCountEqual([(status, body["status"]) for status, body in replies],
                              [(201, "EXECUTED"), (201, "REJECTED")])
        executed = next(body for _, body in replies if body["status"] == "EXECUTED")
        rejected = next(body for _, body in replies if body["status"] == "REJECTED")
        self.assertEqual((executed["price"], executed["price_date"]), ("100.00", price_date))
        self.assertEqual(rejected["reason"], "INSUFFICIENT_CASH")
        self.assert_wallet(user, "4000.00", {symbol: 60})

        purchase = next(item for item in purchases if item["order_id"] == executed["order_id"])
        with ThreadPoolExecutor(max_workers=8) as executor:
            replies = list(executor.map(self.post_order, [purchase] * 8))
        self.assertEqual(replies, [(200, executed)] * 8)
        self.assertEqual(self.post_order(dict(purchase, quantity=1)), (409, {"reason": "ORDER_ID_CONFLICT"}))

        sells = [self.order(user, symbol, "SELL", 60), self.order(user, symbol, "SELL", 60)]
        with ThreadPoolExecutor(max_workers=2) as executor:
            replies = list(executor.map(self.post_order, sells))
        self.assertCountEqual([body.get("reason") for _, body in replies], [None, "INSUFFICIENT_QUANTITY"])
        self.assert_wallet(user, "10000.00", {})
        self.assertEqual(call("GET", f"{ORDERS}/orders/{executed['order_id']}"), (200, executed))
        _, orders = call("GET", f"{ORDERS}/users/{user}/orders")
        self.assertEqual(len(orders), 4)

    def test_no_quote_leaves_wallet_unchanged(self):
        user = self.register()
        symbol = f"NOQUOTE{uuid4().hex[:8].upper()}"
        self.assertEqual(self.watch(user, symbol)[0], 201)
        _, watchlist = eventually(
            lambda: call("GET", f"{MARKET}/users/{user}/watchlist"),
            lambda reply: reply[1]["items"][0]["collection_status"] == "FAILED",
        )
        self.assertEqual(watchlist["items"], [
            {"symbol": symbol, "has_history": False, "collection_status": "FAILED"},
        ])
        order = self.order(user, symbol, "BUY", 1)
        status, result = self.post_order(order)
        self.assertEqual((status, result["status"], result["reason"]), (201, "REJECTED", "NO_PRICE"))
        self.assertNotIn("pending_price_date", result)
        self.assertNotIn("price", result)
        self.assertEqual(self.post_order(order), (200, result))
        self.assertEqual(call("GET", f"{PROVIDER}/calls/{symbol}"), (200, {"calls": 1}))
        self.assert_wallet(user, "10000.00", {})

    @unittest.skipUnless(TEST_PROJECT, "Set TEST_COMPOSE_PROJECT to the isolated Compose test project")
    def test_pending_waits_for_exact_session_and_resumes_without_client(self):
        def collect_on(symbol, step):
            # Exercise the actual collector for another trading day without changing the system clock.
            subprocess.run(
                ["docker", "compose", "-p", TEST_PROJECT, "exec", "-T", "market-data",
                 "python", "-", symbol, step],
                input="""import os
import sys
from datetime import UTC, datetime, time, timedelta
import httpx
from sqlalchemy.dialects.postgresql import insert
from app.collection import CALENDAR, collect, expected_session
from app.db import RequiredPrice, transaction

symbol, step = sys.argv[1:]
target = expected_session(datetime.now(UTC))
publication = CALENDAR.next_session(target.isoformat())
if step == "prior":
    day = CALENDAR.previous_session(publication).date()
    target = CALENDAR.previous_session(target.isoformat()).date()
else:
    day = CALENDAR.next_session(publication).date()
simulated = datetime.combine(day, time(12), UTC)
if step == "prior":
    with transaction() as session, session.begin():
        session.execute(insert(RequiredPrice).values(symbol=symbol, price_date=target,
                        requested_at=simulated - timedelta(minutes=1)).on_conflict_do_nothing())
with httpx.Client(base_url=os.environ["TWELVE_DATA_URL"]) as provider:
    collect(provider, os.environ["TWELVE_DATA_API_KEY"], symbol, simulated, watched=False)
""",
                text=True, check=True, timeout=15,
            )

        user = self.register()
        symbol = f"LATE{uuid4().hex[:8].upper()}"
        collect_on(symbol, "prior")
        _, previous = call("GET", f"{MARKET}/quotes/{symbol}/latest")
        self.assertTrue(previous["stale"])
        provider_state = f"{PROVIDER}/unavailable/{symbol}"
        self.assertEqual(call("PUT", provider_state)[0], 200)
        self.assertEqual(self.watch(user, symbol)[0], 201)
        watch_url = f"{MARKET}/users/{user}/watchlist"
        _, watchlist = eventually(lambda: call("GET", watch_url),
                                   lambda reply: reply[1]["items"][0]["collection_status"] == "FAILED")
        self.assertEqual(watchlist["items"][0]["collection_status"], "FAILED")
        order = self.order(user, symbol, "BUY", 1)
        url = f"{ORDERS}/orders/{order['order_id']}"
        status, pending = self.post_order(order)
        self.assertEqual((status, pending["status"]), (202, "PENDING"))
        self.assertGreater(pending["pending_price_date"], previous["price_date"])
        self.assert_wallet(user, "10000.00", {})

        self.assertEqual(call("DELETE", f"{watch_url}/{symbol}")[0], 204)
        self.assertEqual(call("DELETE", provider_state)[0], 200)
        self.assertEqual(self.post_order(order), (202, pending))
        self.assertEqual(call("GET", f"{PROVIDER}/calls/{symbol}"), (200, {"calls": 2}))
        collect_on(symbol, "next")
        status, result = eventually(lambda: call("GET", url), lambda reply: reply[1]["status"] == "EXECUTED")
        self.assertEqual((status, result["status"], result["price_date"]),
                         (200, "EXECUTED", pending["pending_price_date"]))
        self.assert_wallet(user, "9900.00", {symbol: 1})

    def test_two_lost_preparation_responses_fail_without_debit(self):
        user = self.register()
        symbol, _ = self.fresh_symbol(user, "PREPFAIL")
        order = self.order(user, symbol, "BUY", 2)
        status, result = self.post_order(order)
        self.assertEqual((status, result["status"], result["reason"]), (201, "FAILED", "PORTFOLIO_NO_RESPONSE"))
        self.assertEqual(self.post_order(order), (200, result))
        self.assertEqual(call("GET", f"{ORDERS}/orders/{order['order_id']}"), (200, result))
        self.assert_wallet(user, "10000.00", {})

    def test_one_lost_preparation_response_retries_and_executes_once(self):
        user = self.register()
        symbol, _ = self.fresh_symbol(user, "PREPRETRY")
        order = self.order(user, symbol, "BUY", 2)
        status, result = self.post_order(order)
        self.assertEqual((status, result["status"]), (201, "EXECUTED"))
        self.assertEqual(self.post_order(order), (200, result))
        self.assert_wallet(user, "9800.00", {symbol: 2})

    def test_lost_commit_response_recovers_without_second_debit(self):
        user = self.register()
        symbol, _ = self.fresh_symbol(user, "COMMITRETRY")
        order = self.order(user, symbol, "BUY", 2)
        status, result = self.post_order(order)
        self.assertIn((status, result["status"]), {(202, "COMMITTING"), (201, "EXECUTED")})
        url = f"{ORDERS}/orders/{order['order_id']}"
        _, final = eventually(lambda: call("GET", url), lambda reply: reply[1]["status"] == "EXECUTED")
        self.assertEqual(final["status"], "EXECUTED")
        self.assertEqual(self.post_order(order), (200, final))
        self.assert_wallet(user, "9800.00", {symbol: 2})

    def test_same_new_order_in_parallel_changes_balance_once(self):
        user = self.register()
        symbol, _ = self.fresh_symbol(user)
        order = self.order(user, symbol, "BUY", 2)
        with ThreadPoolExecutor(max_workers=6) as executor:
            replies = list(executor.map(self.post_order, [order] * 6))
        self.assertCountEqual([status for status, _ in replies], [201] + [200] * 5)
        self.assertTrue(all(body == replies[0][1] for _, body in replies))
        self.assert_wallet(user, "9800.00", {symbol: 2})

    def test_orders_do_not_request_prices_outside_the_collection(self):
        user = self.register()
        symbol = f"DIRECT{uuid4().hex[:8].upper()}"
        url = f"{MARKET}/quotes/{symbol}/latest"
        provider_calls = f"{PROVIDER}/calls/{symbol}"
        self.assertEqual(call("GET", url), (404, {"reason": "NO_PRICE"}))
        self.assertEqual(call("GET", provider_calls), (200, {"calls": 0}))

        requests = [self.order(user, symbol, "BUY", 1) for _ in range(3)]
        with ThreadPoolExecutor(max_workers=3) as executor:
            replies = list(executor.map(self.post_order, requests))
        self.assertEqual([(status, body["status"], body["reason"]) for status, body in replies],
                         [(201, "REJECTED", "NO_PRICE")] * 3)
        self.assertEqual(call("GET", f"{url}?refresh=true"), (404, {"reason": "NO_PRICE"}))
        self.assertEqual(call("GET", provider_calls), (200, {"calls": 0}))
        self.assert_wallet(user, "10000.00", {})

    def test_cascade_removes_user_data_and_retains_shared_quotes(self):
        user, other = self.register(), self.register()
        symbol, _ = self.fresh_symbol(user)
        self.assertEqual(self.watch(other, symbol)[0], 201)
        order = self.order(user, symbol, "BUY", 1)
        self.assertEqual(self.post_order(order)[1]["status"], "EXECUTED")
        url = f"{USERS_URL}/users/{user}"
        self.assertEqual(call("DELETE", url), (401, {"reason": "LOGIN_REQUIRED"}))
        opener, _ = browser_session()
        _, account = call("GET", url)
        credentials = {"email": account["email"], "password": PASSWORD}
        self.assertEqual(call("POST", f"{USERS_URL}/session", credentials, opener=opener)[0], 200)
        self.assertEqual(call("DELETE", f"{USERS_URL}/users/{other}", opener=opener), (403, {"reason": "PROFILE_FORBIDDEN"}))
        self.assertEqual(call("DELETE", url, opener=opener), (204, None))
        self.assertEqual(call("GET", f"{USERS_URL}/session", opener=opener), (401, {"reason": "LOGIN_REQUIRED"}))
        self.assertEqual(call("POST", f"{USERS_URL}/session", credentials), (401, {"reason": "INVALID_CREDENTIALS"}))
        self.assertEqual(call("GET", f"{USERS_URL}/users/{user}/deletion"),
                         (200, {"user_id": user, "state": "DELETED"}))
        self.assertEqual(call("GET", f"{USERS_URL}/users/{user}")[0], 404)
        self.assertEqual(call("GET", f"{PORTFOLIO_URL}/portfolios/{user}")[0], 404)
        self.assertEqual(call("GET", f"{ORDERS}/orders/{order['order_id']}")[0], 404)
        self.assertEqual(self.post_order(order), (404, {"reason": "USER_NOT_FOUND"}))
        self.assertEqual(call("GET", f"{MARKET}/users/{user}/watchlist")[0], 404)
        self.assertEqual(call("GET", f"{MARKET}/users/{other}/watchlist")[1]["items"][0]["symbol"], symbol)
        self.assertEqual(call("GET", f"{MARKET}/quotes/{symbol}/latest")[0], 200)

    def test_order_reaching_portfolio_after_cleanup_gets_conflict(self):
        user = self.register()
        symbol, _ = self.fresh_symbol(user)
        order = self.order(user, symbol, "BUY", 1)

        # Reproduce the local state seen by an ApplyOrder sent before the cascade.
        self.assertEqual(call("DELETE", f"{PORTFOLIO_URL}/internal/users/{user}/portfolio"), (204, None))
        expected = (409, {"reason": "USER_WRITE_BLOCKED"})
        self.assertEqual(self.post_order(order), expected)
        self.assertEqual(self.post_order(order), expected)
        self.assertEqual(call("GET", f"{PORTFOLIO_URL}/portfolios/{user}"),
                         (404, {"reason": "PORTFOLIO_NOT_FOUND"}))


if __name__ == "__main__":
    unittest.main(verbosity=2)
