"""Serve the optional local UI and relay its requests to the existing APIs."""

import argparse
from http.client import HTTPConnection, HTTPException
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from json import dumps, loads
from os import environ
from pathlib import Path
from re import compile
from urllib.parse import urlsplit
from uuid import UUID

STATIC = {
    "/": ("index.html", "text/html"),
    "/styles.css": ("styles.css", "text/css"),
    "/app.js": ("app.js", "text/javascript"),
}
UI_DIR = Path(__file__).resolve().parent
UUID_PATH = r"[0-9a-fA-F-]{36}"
USER_PATH = rf"(?P<user>{UUID_PATH})"
SYMBOL_PATH = r"[A-Za-z0-9][A-Za-z0-9.\-]{0,19}"
ROUTES = [
    ({"POST"}, compile(r"/api/users/users"), "USERS", 8001),
    ({"GET", "POST", "DELETE"}, compile(r"/api/users/session"), "USERS", 8001),
    ({"DELETE"}, compile(rf"/api/users/users/{UUID_PATH}"), "USERS", 8001),
    ({"GET"}, compile(rf"/api/users/users/{UUID_PATH}/deletion"), "USERS", 8001),
    ({"GET"}, compile(rf"/api/portfolio/portfolios/{USER_PATH}"), "PORTFOLIO", 8002),
    ({"GET"}, compile(rf"/api/market/users/{USER_PATH}/watchlist"), "MARKET_DATA", 8004),
    ({"PUT", "DELETE"}, compile(rf"/api/market/users/{USER_PATH}/watchlist/{SYMBOL_PATH}"), "MARKET_DATA", 8004),
    ({"GET"}, compile(rf"/api/market/quotes/{SYMBOL_PATH}/latest"), "MARKET_DATA", 8004),
    ({"POST"}, compile(r"/api/orders/orders"), "ORDERS", 8003),
    ({"GET"}, compile(rf"/api/orders/users/{USER_PATH}/orders"), "ORDERS", 8003),
]


class UIHandler(BaseHTTPRequestHandler):
    def respond(self, status, content=b"", content_type="application/json", headers=()):
        self.send_response(status)
        self.send_header("Content-Length", str(len(content)))
        self.send_header("Content-Type", f"{content_type}; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        for name, value in headers:
            self.send_header(name, value)
        self.end_headers()
        if content:
            self.wfile.write(content)

    def fail(self, status, reason):
        self.respond(status, dumps({"reason": reason}).encode())

    def dispatch(self):
        path = urlsplit(self.path).path
        if self.command == "GET" and path in STATIC:
            filename, content_type = STATIC[path]
            self.respond(200, (UI_DIR / filename).read_bytes(), content_type)
            return

        origin = self.headers.get("Origin")
        if self.command != "GET" and origin is not None and origin != f"http://{self.headers.get('Host')}":
            self.fail(403, "ORIGIN_FORBIDDEN")
            return
        for methods, pattern, service, _ in ROUTES:
            route = pattern.fullmatch(path)
            if self.command in methods and route:
                self.relay(path.split("/", 3)[3], service, route.groupdict().get("user"))
                return
        self.fail(404, "UI_ROUTE_NOT_FOUND")

    def relay(self, path, service, user):
        length = self.headers.get("Content-Length", "0")
        if not length.isdecimal() or int(length) > 65536:
            self.fail(400, "INVALID_REQUEST_SIZE")
            return
        content = self.rfile.read(int(length)) if int(length) else None
        cookie = self.headers.get("Cookie", "")
        if service == "ORDERS" and self.command == "POST":
            try:
                order = loads(content or b"")
                user = str(UUID(str(order["user_id"])))
            except (TypeError, KeyError, ValueError):
                self.fail(422, "INVALID_ORDER")
                return
        headers = {"Content-Type": "application/json"} if content is not None else {}
        if service == "USERS" and cookie:
            headers["Cookie"] = cookie
        try:
            if user is not None:
                status, body, _ = self.request_api("USERS", "GET", "session", None, {"Cookie": cookie})
                if status != 200:
                    self.respond(status, body)
                    return
                owner = loads(body)
                if owner["user_id"].lower() != user.lower():
                    self.fail(403, "PROFILE_FORBIDDEN")
                    return
                if owner["deleting"]:
                    self.fail(409, "USER_DELETION_IN_PROGRESS")
                    return
            status, body, forwarded = self.request_api(service, self.command, path, content, headers)
        except (OSError, HTTPException, KeyError, ValueError):
            self.fail(503, "DEPENDENCY_UNAVAILABLE")
            return
        self.respond(status, body, headers=forwarded)

    def request_api(self, service, method, path, content, headers):
        upstream = HTTPConnection("127.0.0.1", self.server.api_ports[service], timeout=8)
        try:
            upstream.request(method, f"/{path}", body=content, headers=headers)
            response = upstream.getresponse()
            forwarded = [(name, value) for name, value in response.getheaders()
                         if service == "USERS" and name.lower() in {"set-cookie", "location"}]
            return response.status, response.read(), forwarded
        finally:
            upstream.close()

    do_GET = do_POST = do_PUT = do_DELETE = dispatch


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=8080, help="Porta locale della UI")
    args = parser.parse_args()
    ports = {service: int(environ.get(f"{service}_PORT", str(default)))
             for _, _, service, default in ROUTES}
    with ThreadingHTTPServer(("127.0.0.1", args.port), UIHandler) as server:
        server.api_ports = ports
        print(f"Paper Trading UI: http://127.0.0.1:{server.server_port}", flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__ == "__main__":
    main()
