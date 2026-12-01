import json
import os
import unittest
from concurrent.futures import ThreadPoolExecutor
from http.cookiejar import CookieJar
from urllib.error import HTTPError
from urllib.request import HTTPCookieProcessor, Request, build_opener, urlopen
from uuid import UUID, uuid4


USERS_URL = os.getenv("USERS_TEST_URL", "http://127.0.0.1:8001")
PORTFOLIO_URL = os.getenv("PORTFOLIO_TEST_URL", "http://127.0.0.1:8002")
PASSWORD = "Test-password-42"


def registration(email=None):
    return {
        "first_name": "Ada", "last_name": "Rossi", "email": email or f"{uuid4().hex}@example.org",
        "password": PASSWORD,
    }


def browser_session():
    cookies = CookieJar()
    return build_opener(HTTPCookieProcessor(cookies)).open, cookies


def call(method, url, payload=None, *, opener=urlopen, headers=None):
    data = json.dumps(payload).encode() if payload is not None else None
    request = Request(url, data=data, method=method, headers={"Content-Type": "application/json", **(headers or {})})
    try:
        with opener(request, timeout=10) as response:
            return response.status, json.load(response) if response.status != 204 else None
    except HTTPError as error:
        with error:
            return error.code, json.load(error)


class FirstIncrementTest(unittest.TestCase):
    def test_registration_opens_portfolio_automatically(self):
        email = f"{uuid4().hex}@example.org"
        status, user = call("POST", f"{USERS_URL}/users", registration(email))
        self.assertEqual(status, 201)
        user_id = str(UUID(user["user_id"]))
        self.assertEqual(user["email"], email)
        self.assertEqual((user["first_name"], user["last_name"]), ("Ada", "Rossi"))
        self.assertNotIn("password", user)
        self.assertNotIn("password_hash", user)
        self.assertEqual(call("GET", f"{USERS_URL}/users/{user_id}"), (200, {"user_id": user_id, "email": email}))

        url = f"{PORTFOLIO_URL}/portfolios/{user_id}"
        expected = (200, {"user_id": user_id, "cash": "10000.00", "positions": {}})
        self.assertEqual(call("GET", url), expected)
        with ThreadPoolExecutor(max_workers=8) as pool:
            results = list(pool.map(lambda _: call("PUT", url), range(8)))
        self.assertEqual(results, [expected] * 8)
        self.assertEqual(call("GET", url), expected)

    def test_concurrent_registrations_create_one_account(self):
        email = f"{uuid4().hex}@example.org"
        with ThreadPoolExecutor(max_workers=8) as pool:
            results = list(pool.map(lambda _: call("POST", f"{USERS_URL}/users", registration(email)), range(8)))
        self.assertCountEqual([status for status, _ in results], [201] + [409] * 7)
        user = next(body for status, body in results if status == 201)
        self.assertTrue(all(body == {"reason": "EMAIL_ALREADY_REGISTERED"} for status, body in results if status == 409))
        self.assertEqual(
            call("GET", f"{PORTFOLIO_URL}/portfolios/{user['user_id']}"),
            (200, {"user_id": user["user_id"], "cash": "10000.00", "positions": {}}),
        )

    def test_invalid_registration_does_not_echo_password(self):
        body = registration()
        body.update(first_name="   ", password="sh0rt!!")
        status, error = call("POST", f"{USERS_URL}/users", body)
        self.assertEqual(status, 422)
        self.assertNotIn(body["password"], json.dumps(error))
        self.assertEqual({detail["loc"][-1] for detail in error["detail"]}, {"first_name", "password"})

    def test_duplicate_email_login_and_logout(self):
        data = registration()
        status, account = call("POST", f"{USERS_URL}/users", data)
        self.assertEqual(status, 201)
        duplicate = dict(data, email=data["email"].upper(), password="Different-password")
        self.assertEqual(call("POST", f"{USERS_URL}/users", duplicate), (409, {"reason": "EMAIL_ALREADY_REGISTERED"}))

        opener, cookies = browser_session()
        url = f"{USERS_URL}/session"
        login = {"email": data["email"].upper(), "password": data["password"]}
        invalid = (401, {"reason": "INVALID_CREDENTIALS"})
        self.assertEqual(call("POST", url, dict(login, email=f"{uuid4().hex}@example.org"), opener=opener), invalid)
        self.assertEqual(call("POST", url, dict(login, password=duplicate["password"]), opener=opener), invalid)
        self.assertEqual(call("POST", url, login, opener=opener), (200, account))
        cookie = next(iter(cookies))
        self.assertEqual(call("GET", url, opener=opener), (200, account))
        self.assertEqual(call("DELETE", url, opener=opener), (204, None))
        self.assertEqual(list(cookies), [])
        self.assertEqual(call("GET", url, headers={"Cookie": f"{cookie.name}={cookie.value}"}),
                         (401, {"reason": "LOGIN_REQUIRED"}))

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
