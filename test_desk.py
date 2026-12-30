import os
import tempfile
import threading
import unittest

import store


class NightsTest(unittest.TestCase):
    def test_nights_between(self):
        self.assertEqual(store.nights_between("2026-02-01", "2026-02-04"),
                         ["2026-02-01", "2026-02-02", "2026-02-03"])
        self.assertEqual(store.nights_between("2026-02-01", "2026-02-01"), [])


class DeskTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.desk = store.Desk(path=os.path.join(self.tmp.name, "t.db"))

    def tearDown(self):
        self.tmp.cleanup()

    def test_second_booking_of_the_same_night_is_refused(self):
        self.desk.book("101", "سارة", "2026-02-01", "2026-02-03")
        with self.assertRaises(Exception):
            self.desk.book("101", "منى", "2026-02-02", "2026-02-04")

    def test_a_different_room_is_free(self):
        self.desk.book("101", "سارة", "2026-02-01", "2026-02-03")
        self.desk.book("102", "منى", "2026-02-01", "2026-02-03")
        self.assertEqual(len(self.desk.reservations()), 2)

    def test_back_to_back_stays_are_allowed(self):
        self.desk.book("101", "سارة", "2026-02-01", "2026-02-03")
        self.desk.book("101", "منى", "2026-02-03", "2026-02-05")
        self.assertEqual(len(self.desk.reservations()), 2)

    def test_free_rooms_marks_the_taken_ones(self):
        self.desk.book("101", "سارة", "2026-02-01", "2026-02-03")
        rooms = {r["id"]: r["free"] for r in self.desk.free_rooms("2026-02-02", "2026-02-03")}
        self.assertFalse(rooms["101"])
        self.assertTrue(rooms["102"])

    def test_the_race_leaves_one_guest_on_the_night(self):
        threads = 30
        barrier = threading.Barrier(threads)
        wins = []

        def attempt(i):
            barrier.wait()
            try:
                wins.append(self.desk.book("201", f"ضيف {i}", "2026-03-01", "2026-03-03"))
            except Exception:
                pass

        workers = [threading.Thread(target=attempt, args=(i,)) for i in range(threads)]
        for w in workers:
            w.start()
        for w in workers:
            w.join()
        self.assertEqual(len(wins), 1)
        self.assertEqual(self.desk.double_bookings("nights"), 0)


if __name__ == "__main__":
    unittest.main()
