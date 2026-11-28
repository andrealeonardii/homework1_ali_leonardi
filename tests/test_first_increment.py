import json
import os
import unittest
from concurrent.futures import ThreadPoolExecutor
from urllib.error import HTTPError
from urllib.request import Request, urlopen
from uuid import UUID, uuid4


USERS_URL = os.getenv("USERS_TEST_URL", "http://127.0.0.1:8001")
PORTFOLIO_URL = os.getenv("PORTFOLIO_TEST_URL", "http://127.0.0.1:8002")


def call(method, url, payload=None):
    data = json.dumps(payload).encode() if payload is not None else None
    request = Request(url, data=data, method=method, headers={"Content-Type": "application/json"})
    try:
        with urlopen(request, timeout=10) as response:
            return response.status, json.load(response) if response.status != 204 else None
    except HTTPError as error:
        with error:
            return error.code, json.load(error)


class FirstIncrementTest(unittest.TestCase):
    def test_registration_opens_portfolio_automatically(self):
        email = f"{uuid4().hex}@example.org"
        status, user = call("POST", f"{USERS_URL}/users", {"email": email})
        self.assertEqual(status, 201)
        user_id = str(UUID(user["user_id"]))
        self.assertEqual(user["email"], email)
        self.assertEqual(call("GET", f"{USERS_URL}/users/{user_id}"), (200, user))

        url = f"{PORTFOLIO_URL}/portfolios/{user_id}"
        expected = (200, {"user_id": user_id, "cash": "10000.00", "positions": {}})
        self.assertEqual(call("GET", url), expected)
        with ThreadPoolExecutor(max_workers=8) as pool:
            results = list(pool.map(lambda _: call("PUT", url), range(8)))
        self.assertEqual(results, [expected] * 8)
        self.assertEqual(call("GET", url), expected)

    def test_concurrent_registrations_reuse_the_same_user(self):
        email = f"{uuid4().hex}@example.org"
        with ThreadPoolExecutor(max_workers=8) as pool:
            results = list(pool.map(lambda _: call("POST", f"{USERS_URL}/users", {"email": email}), range(8)))
        self.assertCountEqual([status for status, _ in results], [201] + [200] * 7)
        user = results[0][1]
        self.assertTrue(all(body == user for _, body in results))
        self.assertEqual(
            call("GET", f"{PORTFOLIO_URL}/portfolios/{user['user_id']}"),
            (200, {"user_id": user["user_id"], "cash": "10000.00", "positions": {}}),
        )

    def test_portfolio_opening_requires_a_registered_user(self):
        user_id = uuid4()
        self.assertEqual(
            call("PUT", f"{PORTFOLIO_URL}/portfolios/{user_id}"),
            (404, {"reason": "USER_NOT_FOUND"}),
        )
        self.assertEqual(
            call("GET", f"{PORTFOLIO_URL}/portfolios/{user_id}"),
            (404, {"reason": "PORTFOLIO_NOT_FOUND"}),
        )


if __name__ == "__main__":
    unittest.main(verbosity=2)
