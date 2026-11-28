"""HTTP integration tests against Compose and the deterministic provider fixture."""

import os
import unittest
from concurrent.futures import ThreadPoolExecutor
from time import monotonic, sleep
from uuid import uuid4

from test_first_increment import PORTFOLIO_URL, USERS_URL, call

ORDERS = os.getenv("ORDERS_TEST_URL", "http://127.0.0.1:8003")
MARKET = os.getenv("MARKET_TEST_URL", "http://127.0.0.1:8004")
PROVIDER = os.getenv("PROVIDER_TEST_URL", "http://127.0.0.1:8005")


def eventually(operation, condition, timeout=15):
    deadline = monotonic() + timeout
    while True:
        response = operation()
        if condition(response) or monotonic() >= deadline:
            return response
        sleep(0.2)


class TradingTest(unittest.TestCase):
    def register(self):
        status, user = call("POST", f"{USERS_URL}/users", {"email": f"{uuid4().hex}@example.org"})
        self.assertEqual(status, 201)
        return user["user_id"]

    def watch(self, user_id, symbol):
        return call("PUT", f"{MARKET}/users/{user_id}/watchlist/{symbol}")

    def fresh_symbol(self, user_id):
        symbol = f"TEST{uuid4().hex[:8].upper()}"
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
        status, result = self.post_order(self.order(user, symbol, "BUY", 1))
        self.assertEqual((status, result["status"], result["reason"]), (201, "REJECTED", "NO_PRICE"))
        self.assert_wallet(user, "10000.00", {})

    def test_same_new_order_in_parallel_changes_balance_once(self):
        user = self.register()
        symbol, _ = self.fresh_symbol(user)
        order = self.order(user, symbol, "BUY", 2)
        with ThreadPoolExecutor(max_workers=6) as executor:
            replies = list(executor.map(self.post_order, [order] * 6))
        self.assertCountEqual([status for status, _ in replies], [201] + [200] * 5)
        self.assertTrue(all(body == replies[0][1] for _, body in replies))
        self.assert_wallet(user, "9800.00", {symbol: 2})

    def test_orders_recover_missing_session_without_refreshing_plain_reads(self):
        user = self.register()
        symbol = f"DIRECT{uuid4().hex[:8].upper()}"
        url = f"{MARKET}/quotes/{symbol}/latest"
        provider_calls = f"{PROVIDER}/calls/{symbol}"
        self.assertEqual(call("GET", url), (404, {"reason": "NO_PRICE"}))
        self.assertEqual(call("GET", provider_calls), (200, {"calls": 0}))

        requests = [self.order(user, symbol, "BUY", 1) for _ in range(3)]
        with ThreadPoolExecutor(max_workers=3) as executor:
            replies = list(executor.map(self.post_order, requests))
        self.assertEqual([(status, body["status"]) for status, body in replies], [(201, "EXECUTED")] * 3)
        status, quote = call("GET", url)
        self.assertEqual(status, 200)
        self.assertFalse(quote["stale"])
        self.assertTrue(all(body["price_date"] == quote["price_date"] for _, body in replies))
        self.assertEqual(call("GET", provider_calls), (200, {"calls": 1}))
        self.assert_wallet(user, "9700.00", {symbol: 3})

    def test_cascade_removes_user_data_and_retains_shared_quotes(self):
        user, other = self.register(), self.register()
        symbol, _ = self.fresh_symbol(user)
        self.assertEqual(self.watch(other, symbol)[0], 201)
        order = self.order(user, symbol, "BUY", 1)
        self.assertEqual(self.post_order(order)[1]["status"], "EXECUTED")
        self.assertEqual(call("DELETE", f"{USERS_URL}/users/{user}"), (204, None))
        self.assertEqual(call("DELETE", f"{USERS_URL}/users/{user}"), (204, None))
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
