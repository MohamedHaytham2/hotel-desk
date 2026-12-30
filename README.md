# ليلة (Layla) — a hotel desk where two guests cannot take the same night

A small reception desk: six rooms, a date range, a booking form, and a live
demonstration of the one bug every first version of this screen has. English by default,
with an العربية switch that mirrors the page to RTL.

## What it does

* Shows which rooms are free for the chosen nights.
* Books a stay, writing **one row per night** into a table whose primary key is
  `(room_id, night)`, so the database itself refuses the second guest.
* Keeps a naive check-then-insert version next to it, and a button that sends 30
  guests at the same room-night at the same moment through both paths and shows
  what each one did.

## How to run

```bash
python3 bench.py      # runs the race, writes results.json
python3 server.py     # the desk on http://127.0.0.1:8040
python3 -m unittest test_desk -q
```

Standard library only, no packages (see requirements.txt).

## Measured result

`results.json`, 30 threads released together by a barrier, each booking the same
room for 2026-02-01 → 2026-02-04, with 2 ms of work between the check and the write
(the gap a real handler has while it prepares the confirmation):

| | guests who got the room | nights sold twice |
| --- | --- | --- |
| check, then insert | 24 | 3 |
| insert under a primary key | 1 | 0 |

The naive version accepted 24 guests for one room on one night; the other 6 were
refused. Run it again and the naive count moves between roughly 23 and 26; the correct
path accepts exactly one every time. The version that lets the database decide accepted exactly one and refused
29 with an integrity error, no retries needed, and sold no night twice.

The 2 ms of work is modelled, not measured: without a gap between reading and
writing, the race is too narrow to show on one machine. The gap is the same in both
paths, so the comparison is like for like.

## Limitations

* SQLite serialises writers, which is why the correct path is slower in wall time
  under contention; on a network database the same guarantee costs a round trip.
* The 2 ms gap is a stand-in for real request work, and the numbers move with it.
* Six rooms and a synthetic calendar: this is a demonstration of the write path, not
  a property-management system. No payments, no cancellation policy, no auth.
* The in-page race runs 30 guests; the benchmark runs the same 30 so the page and the
  README quote one number.

## In plain language, for an interview

The first version of a booking screen reads whether the room is free and then writes
the booking. Between those two steps another request can do the same thing, and both
guests get a confirmation for the same night. I reproduced that with 30 threads
starting together: two dozen of them took one room on one night.

The fix is not a lock in the application code, it is putting the night itself in the
database as a key, so the second write cannot exist. Then the second guest gets a
clear refusal instead of a room that is already taken. I measured both, and the page
shows the two numbers side by side so the claim is visible rather than asserted.
