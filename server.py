"""The hotel desk: standard library only.

GET  /                      the page
GET  /api/rooms?in=&out=    rooms with a free/busy chip for those nights
POST /api/book              {"room":"101","guest":"...","check_in":"...","check_out":"..."}
POST /api/race              runs the 100-guest race and returns both outcomes
GET  /api/results           the numbers from results.json
GET  /api/reservations      the latest bookings
"""
from __future__ import annotations

import json
import os
import sqlite3
import tempfile
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

import store

ROOT = Path(__file__).parent
STATIC = ROOT / "static"
PORT = 8040
DB = os.path.join(tempfile.gettempdir(), "hotel-desk.db")
if os.path.exists(DB):
    os.remove(DB)
DESK = store.Desk(path=DB)
RESULTS = json.loads((ROOT / "results.json").read_text(encoding="utf-8"))
TYPES = {".css": "text/css; charset=utf-8", ".js": "application/javascript; charset=utf-8",
         ".html": "text/html; charset=utf-8"}


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, *args):
        pass

    def send(self, body, status=200, ctype="application/json; charset=utf-8"):
        if isinstance(body, (dict, list)):
            body = json.dumps(body, ensure_ascii=False)
        if isinstance(body, str):
            body = body.encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        url = urlparse(self.path)
        if url.path in ("/", "/index.html"):
            return self.send((STATIC / "index.html").read_bytes(), ctype=TYPES[".html"])
        if url.path.startswith("/static/"):
            target = (STATIC / url.path[len("/static/"):]).resolve()
            if not str(target).startswith(str(STATIC.resolve())) or not target.is_file():
                return self.send({"error": "not found"}, 404)
            return self.send(target.read_bytes(), ctype=TYPES.get(target.suffix, "application/octet-stream"))
        if url.path == "/api/rooms":
            q = parse_qs(url.query)
            check_in = (q.get("in") or ["2026-02-01"])[0]
            check_out = (q.get("out") or ["2026-02-04"])[0]
            return self.send({"rooms": DESK.free_rooms(check_in, check_out), "check_in": check_in, "check_out": check_out})
        if url.path == "/api/results":
            return self.send(RESULTS)
        if url.path == "/api/reservations":
            return self.send({"rows": DESK.reservations()})
        return self.send({"error": "not found"}, 404)

    def do_POST(self):
        url = urlparse(self.path)
        length = int(self.headers.get("Content-Length") or 0)
        try:
            payload = json.loads(self.rfile.read(length) or b"{}")
        except json.JSONDecodeError:
            return self.send({"error": "bad json"}, 400)
        if url.path == "/api/book":
            try:
                booking_id = DESK.book(payload["room"], payload.get("guest", "زائر"),
                                       payload["check_in"], payload["check_out"])
            except sqlite3.IntegrityError:
                return self.send({"error": "الليلة محجوزة بالفعل"}, 409)
            except (KeyError, ValueError):
                return self.send({"error": "طلب ناقص"}, 400)
            return self.send({"id": booking_id, "rows": DESK.reservations()})
        if url.path == "/api/race":
            return self.send(run_race(payload.get("threads", 60), payload.get("work_ms", 3) / 1000))
        return self.send({"error": "not found"}, 404)


def run_race(threads=60, work=0.003):
    out = {}
    for mode in ("naive", "safe"):
        path = os.path.join(tempfile.gettempdir(), f"race-{mode}-{os.getpid()}.db")
        if os.path.exists(path):
            os.remove(path)
        desk = store.Desk(path=path)
        barrier = threading.Barrier(threads)
        accepted = []
        refused = []
        errors = []

        def attempt(i):
            barrier.wait()
            try:
                if mode == "naive":
                    got = desk.book_naive("101", f"ضيف {i}", "2026-02-01", "2026-02-04", work=work)
                    (accepted if got else refused).append(i)
                else:
                    for _ in range(4):
                        try:
                            accepted.append(desk.book("101", f"ضيف {i}", "2026-02-01", "2026-02-04", work=work))
                            break
                        except sqlite3.OperationalError:
                            continue
            except sqlite3.IntegrityError:
                refused.append(i)
            except sqlite3.OperationalError:
                errors.append(i)

        workers = [threading.Thread(target=attempt, args=(i,)) for i in range(threads)]
        for w in workers:
            w.start()
        for w in workers:
            w.join()
        out[mode] = {
            "accepted": len(accepted),
            "refused": len(refused),
            "errors": len(errors),
            "double_nights": desk.double_bookings("nights" if mode == "safe" else "naive_reservations"),
        }
    out["threads"] = threads
    return out


def main():
    server = ThreadingHTTPServer(("127.0.0.1", PORT), Handler)
    print(f"desk on http://127.0.0.1:{PORT}")
    server.serve_forever()


if __name__ == "__main__":
    main()
