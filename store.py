"""A hotel desk where two guests cannot take the same night.

The room-night is the unit of truth: one row per (room, date) with a primary key,
so the database itself refuses the second booking. The naive path in this file does
the check-then-insert that a first version usually has, and keeps its reservations
in a separate table with no such key, which is why it can sell the same night twice.
"""
from __future__ import annotations

import sqlite3
import threading
import time
from contextlib import contextmanager
from datetime import date, timedelta

ROOMS = [
    ("101", "فردية", 850), ("102", "فردية", 850), ("103", "مزدوجة", 1250),
    ("201", "مزدوجة", 1250), ("202", "جناح", 2400), ("203", "مزدوجة", 1250),
]


def nights_between(check_in: str, check_out: str):
    start = date.fromisoformat(check_in)
    end = date.fromisoformat(check_out)
    out = []
    while start < end:
        out.append(start.isoformat())
        start += timedelta(days=1)
    return out


class Desk:
    def __init__(self, path=":memory:"):
        self.path = path
        self._local = threading.local()
        self._lock = threading.Lock()
        self._setup()

    def conn(self):
        if self.path == ":memory:":
            if not hasattr(self._local, "conn"):
                self._local.conn = sqlite3.connect(":memory:", check_same_thread=False)
                self._local.conn.execute("PRAGMA foreign_keys=ON")
            return self._local.conn
        return sqlite3.connect(self.path, timeout=10, isolation_level=None)

    @contextmanager
    def tx(self):
        conn = self.conn()
        conn.execute("BEGIN IMMEDIATE")
        try:
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise

    def _setup(self):
        conn = self.conn()
        conn.executescript("""
            CREATE TABLE IF NOT EXISTS rooms(id TEXT PRIMARY KEY, kind TEXT, price INTEGER);
            CREATE TABLE IF NOT EXISTS nights(room_id TEXT, night TEXT, guest TEXT,
                PRIMARY KEY(room_id, night));
            CREATE TABLE IF NOT EXISTS reservations(id INTEGER PRIMARY KEY AUTOINCREMENT,
                room_id TEXT, guest TEXT, check_in TEXT, check_out TEXT, nights INTEGER);
            CREATE TABLE IF NOT EXISTS naive_reservations(id INTEGER PRIMARY KEY AUTOINCREMENT,
                room_id TEXT, guest TEXT, check_in TEXT, check_out TEXT);
        """)
        conn.executemany("INSERT OR IGNORE INTO rooms(id, kind, price) VALUES (?,?,?)", ROOMS)
        conn.commit()

    # --- the correct path ---------------------------------------------------
    def book(self, room_id, guest, check_in, check_out, work=0.0):
        nights = nights_between(check_in, check_out)
        if not nights:
            raise ValueError("no nights")
        with self.tx() as conn:
            if work:
                time.sleep(work)
            conn.executemany(
                "INSERT INTO nights(room_id, night, guest) VALUES (?,?,?)",
                [(room_id, night, guest) for night in nights],
            )
            cur = conn.execute(
                "INSERT INTO reservations(room_id, guest, check_in, check_out, nights) VALUES (?,?,?,?,?)",
                (room_id, guest, check_in, check_out, len(nights)),
            )
            return cur.lastrowid

    # --- the first version, kept for the measurement -------------------------
    def book_naive(self, room_id, guest, check_in, check_out, work=0.0):
        conn = self.conn()
        busy = conn.execute(
            "SELECT 1 FROM naive_reservations WHERE room_id=? AND NOT (check_out<=? OR check_in>=?)",
            (room_id, check_in, check_out),
        ).fetchone()
        if busy:
            return None
        if work:
            time.sleep(work)
        cur = conn.execute(
            "INSERT INTO naive_reservations(room_id, guest, check_in, check_out) VALUES (?,?,?,?)",
            (room_id, guest, check_in, check_out),
        )
        conn.commit()
        return cur.lastrowid

    # --- reads ---------------------------------------------------------------
    def free_rooms(self, check_in, check_out):
        nights = nights_between(check_in, check_out)
        conn = self.conn()
        taken = {row[0] for row in conn.execute(
            f"SELECT DISTINCT room_id FROM nights WHERE night IN ({','.join('?' * len(nights))})",
            nights,
        )} if nights else set()
        rows = conn.execute("SELECT id, kind, price FROM rooms ORDER BY id").fetchall()
        return [{"id": r[0], "kind": r[1], "price": r[2], "free": r[0] not in taken} for r in rows]

    def booked_nights(self, room_id):
        return [r[0] for r in self.conn().execute(
            "SELECT night FROM nights WHERE room_id=? ORDER BY night", (room_id,)
        )]

    def reservations(self, limit=20):
        rows = self.conn().execute(
            "SELECT id, room_id, guest, check_in, check_out, nights FROM reservations ORDER BY id DESC LIMIT ?",
            (limit,),
        ).fetchall()
        return [{"id": r[0], "room": r[1], "guest": r[2], "check_in": r[3], "check_out": r[4], "nights": r[5]} for r in rows]

    def double_bookings(self, table="naive_reservations"):
        """How many nights in this table are sold more than once."""
        if table == "nights":
            rows = self.conn().execute(
                "SELECT room_id, night, COUNT(*) FROM nights GROUP BY room_id, night"
            ).fetchall()
            return sum(1 for row in rows if row[2] > 1)
        rows = self.conn().execute(f"SELECT room_id, check_in, check_out FROM {table}").fetchall()
        seen = {}
        for room_id, check_in, check_out in rows:
            for night in nights_between(check_in, check_out):
                seen.setdefault((room_id, night), 0)
                seen[(room_id, night)] += 1
        return sum(1 for count in seen.values() if count > 1)
