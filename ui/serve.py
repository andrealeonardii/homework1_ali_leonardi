"""Serve the optional local UI and relay its requests to the existing APIs."""

import argparse
from http.client import HTTPConnection, HTTPException
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from json import dumps
from os import environ
from pathlib import Path
from re import compile
from urllib.parse import urlsplit

STATIC = {
    "/": ("index.html", "text/html"),
    "/styles.css": ("styles.css", "text/css"),
    "/app.js": ("app.js", "text/javascript"),
}
UI_DIR = Path(__file__).resolve().parent
UUID_PATH = r"[0-9a-fA-F-]{36}"
SYMBOL_PATH = r"[A-Za-z0-9][A-Za-z0-9.\-]{0,19}"
ROUTES = [
    ({"POST"}, compile(r"/api/users/users"), "USERS", 8001),
    ({"GET"}, compile(rf"/api/portfolio/portfolios/{UUID_PATH}"), "PORTFOLIO", 8002),
    ({"GET"}, compile(rf"/api/market/users/{UUID_PATH}/watchlist"), "MARKET_DATA", 8004),
    ({"PUT", "DELETE"}, compile(rf"/api/market/users/{UUID_PATH}/watchlist/{SYMBOL_PATH}"), "MARKET_DATA", 8004),
    ({"GET"}, compile(rf"/api/market/quotes/{SYMBOL_PATH}/latest"), "MARKET_DATA", 8004),
    ({"POST"}, compile(r"/api/orders/orders"), "ORDERS", 8003),
    ({"GET"}, compile(rf"/api/orders/users/{UUID_PATH}/orders"), "ORDERS", 8003),
]


class UIHandler(BaseHTTPRequestHandler):
    def respond(self, status, content=b"", content_type="application/json"):
        self.send_response(status)
        self.send_header("Content-Length", str(len(content)))
        self.send_header("Content-Type", f"{content_type}; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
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

        for methods, pattern, service, _ in ROUTES:
            if self.command in methods and pattern.fullmatch(path):
                self.relay(path.split("/", 3)[3], service)
                return
        self.fail(404, "UI_ROUTE_NOT_FOUND")

    def relay(self, path, service):
        length = self.headers.get("Content-Length", "0")
        if not length.isdecimal() or int(length) > 65536:
            self.fail(400, "INVALID_REQUEST_SIZE")
            return
        content = self.rfile.read(int(length)) if int(length) else None
        headers = {"Content-Type": "application/json"} if content is not None else {}
        upstream = HTTPConnection("127.0.0.1", self.server.api_ports[service], timeout=8)
        try:
            upstream.request(self.command, f"/{path}", body=content, headers=headers)
            response = upstream.getresponse()
            status, body = response.status, response.read()
        except (OSError, HTTPException):
            self.fail(503, "DEPENDENCY_UNAVAILABLE")
            return
        finally:
            upstream.close()
        self.respond(status, body)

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
