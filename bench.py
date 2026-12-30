"""Race 200 receptionists onto the same room-night, twice.

First against the check-then-insert version, then against the one that lets the
database refuse the second booking. Writes results.json.
"""
from __future__ import annotations

import json
import os
import sqlite3
import tempfile
import threading
import time

import store

THREADS = 30
STAY = ("2026-02-01", "2026-02-04")


WORK = 0.002  # the gap a real desk has between checking a room and writing the booking


def race(path, mode):
    desk = store.Desk(path=path)
    barrier = threading.Barrier(THREADS)
    wins, rejected, errors = [], [], []

    def attempt(i):
        barrier.wait()
        try:
            if mode == "naive":
                booking = desk.book_naive("101", f"ضيف {i}", *STAY, work=WORK)
                (wins if booking else rejected).append(booking)
            else:
                for _ in range(4):
                    try:
                        wins.append(desk.book("101", f"ضيف {i}", *STAY, work=WORK))
                        break
                    except sqlite3.OperationalError:
                        continue
        except sqlite3.IntegrityError:
            rejected.append(i)
        except sqlite3.OperationalError:
            errors.append("locked")
        except Exception as exc:  # a locked database is an answer too
            errors.append(type(exc).__name__)

    threads = [threading.Thread(target=attempt, args=(i,)) for i in range(THREADS)]
    start = time.perf_counter()
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    wall = (time.perf_counter() - start) * 1000
    return desk, len(wins), len(rejected), len(errors), wall


def main():
    results = {"threads": THREADS, "stay": list(STAY), "work_ms": int(WORK * 1000)}

    with tempfile.TemporaryDirectory() as tmp:
        naive_path = os.path.join(tmp, "naive.db")
        desk, wins, rejected, errors, wall = race(naive_path, "naive")
        results.update({
            "naive_accepted": wins,
            "naive_rejected": rejected,
            "naive_double_nights": desk.double_bookings(),
            "naive_wall_ms": round(wall, 1),
        })

    with tempfile.TemporaryDirectory() as tmp:
        safe_path = os.path.join(tmp, "safe.db")
        desk, wins, rejected, errors, wall = race(safe_path, "safe")
        results.update({
            "safe_accepted": wins,
            "safe_rejected": rejected,
            "safe_errors": errors,
            "safe_double_nights": desk.double_bookings("nights"),
            "safe_wall_ms": round(wall, 1),
        })

    results["nights_per_stay"] = 3
    results["naive_extra_guests"] = results["naive_accepted"] - 1
    with open("results.json", "w", encoding="utf-8") as fh:
        json.dump(results, fh, ensure_ascii=False, indent=2)
    print(json.dumps(results, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
