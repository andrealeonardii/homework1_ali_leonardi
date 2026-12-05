from collections import Counter
from datetime import date, timedelta
from http.server import BaseHTTPRequestHandler, HTTPServer
import json
from urllib.parse import parse_qs, urlsplit

calls = Counter()
unavailable = set()
gaps = set()


class Provider(BaseHTTPRequestHandler):
    def json(self, data, status=200):
        content = json.dumps(data).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(content)))
        self.end_headers()
        self.wfile.write(content)

    def do_PUT(self):
        parts = self.path.split("/")
        if parts[1] == "gap":
            gaps.add((parts[2], date.fromisoformat(parts[3])))
        else:
            unavailable.add(parts[-1])
        self.json({})

    def do_DELETE(self):
        parts = self.path.split("/")
        if parts[1] == "gap":
            gaps.discard((parts[2], date.fromisoformat(parts[3])))
        else:
            unavailable.discard(parts[-1])
        self.json({})

    def do_GET(self):
        url = urlsplit(self.path)
        if url.path.startswith("/calls/"):
            self.json({"calls": calls[url.path.split("/")[-1]]})
            return
        if url.path != "/time_series":
            self.json({}, 404)
            return
        if self.headers.get("Authorization") != "apikey fixture-key":
            self.json({}, 401)
            return
        params = parse_qs(url.query)
        symbol = params["symbol"][0]
        calls[symbol] += 1
        if symbol.startswith("NOQUOTE") or symbol in unavailable:
            self.json({"status": "error", "code": 503}, 503)
            return
        if symbol.startswith("MISSING"):
            self.json({"status": "error", "code": 400, "message": "**symbol** not found"}, 400)
            return
        if symbol.startswith("EMPTY"):
            self.json({"status": "ok", "meta": {"currency": "USD"}, "values": []})
            return
        start, end = (date.fromisoformat(params[key][0]) for key in ("start_date", "end_date"))
        if start >= end:
            self.json({"status": "error", "code": 400}, 400)
            return
        values = []
        while start < end:
            if start.weekday() < 5 and (symbol, start) not in gaps:
                values.append({
                    "datetime": start.isoformat(), "open": "98.00", "high": "105.00",
                    "low": "96.00", "close": "100.00", "volume": "1000000",
                })
            start += timedelta(days=1)
        self.json({"meta": {"currency": "USD"}, "values": values})


if __name__ == "__main__":
    HTTPServer(("0.0.0.0", 8005), Provider).serve_forever()
