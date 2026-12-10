"""The news all session (day.py): the Fed's RSS read again during the session, the focus stocks' own headlines and
SEC filings, and the waits they bring (TJR D19: price action over the headline)."""

import datetime
import os
import unittest

from _load import FIX, load

D = load("nasdaq-data", "day")
O = D.O
N = D.N
NW = D.NW

DAY = datetime.date(2026, 12, 10)


def verdict():
    return {"blackouts": [], "date": DAY.isoformat()}


class FedRed(unittest.TestCase):
    """Which of the Fed's own releases move the market like a Red event."""

    def test_policy_actions_and_the_chair_are_red(self):
        red = [{"title": "Federal Reserve issues FOMC statement", "category": "Monetary Policy"},
               {"title": "Minutes of the Federal Open Market Committee, October 27-28, 2026",
                "category": "Monetary Policy"},
               {"title": "Federal Reserve Board announces an emergency cut to interest rates",
                "category": "Monetary Policy"},
               {"title": "Warsh, Semiannual Monetary Policy Report to the Congress", "category": "Testimony"},
               {"title": "Warsh, The Economic Outlook", "category": "Speech"}]
        for h in red:
            self.assertTrue(O.fed_red(h, "Warsh"), h["title"])

    def test_routine_releases_and_other_speakers_are_not(self):
        calm = [{"title": "Minutes of the Board's discount rate meetings on October 19 and October 28, 2026",
                 "category": "Monetary Policy"},
                {"title": "Federal Reserve announces revised tentative schedule of Federal Open Market Committee "
                          "meetings in 2027", "category": "Monetary Policy"},
                {"title": "Bowman, Supervision and Regulation", "category": "Testimony"},
                {"title": "Waller, The Economic Outlook", "category": "Speech"}]
        for h in calm:
            self.assertFalse(O.fed_red(h, "Warsh"), h["title"])
        self.assertFalse(O.fed_red({"title": "Warsh, The Economic Outlook", "category": "Speech"}, None))


class Unscheduled(unittest.TestCase):

    def test_a_release_in_the_session_blocks_entries_like_a_listed_one(self):
        v = verdict()
        bo = N.add_release(v, "14:00", 30, "the Fed: FOMC statement")
        self.assertEqual(bo, ("13:55", "14:30", "the Fed: FOMC statement"))
        self.assertEqual(N.blocked_at(v, "14:10"), "the Fed: FOMC statement")
        self.assertIsNone(N.blocked_at(v, "14:30"))
        self.assertEqual(N.add_release(v, "14:00", 30, "the Fed: FOMC statement"), bo)
        self.assertEqual(len(v["blackouts"]), 1)                 # heard twice, one blackout

    def test_outside_the_session_nothing_is_blocked(self):
        v = verdict()
        self.assertIsNone(N.add_release(v, "08:30", 30, "x"))
        self.assertIsNone(N.add_release(v, "16:00", 30, "x"))
        self.assertIsNone(N.add_release(v, "12:30", 30, "x", close="12:00"))     # an early close
        self.assertEqual(v["blackouts"], [])


class FedUpdate(unittest.TestCase):
    """day.py reads the Fed's RSS every 10 minutes: what is new today, and a Red one's blackout."""

    def doc(self):
        return {"chair": "Warsh", "headlines": [
            # 15:00 New York today: an unscheduled statement inside the session
            {"utc": "2026-12-10T20:00:00Z", "title": "Federal Reserve Board announces an emergency cut to interest "
                                                     "rates", "category": "Monetary Policy",
             "link": "https://www.federalreserve.gov/newsevents/pressreleases/monetary20261210a.htm"},
            {"utc": "2026-12-10T18:00:00Z", "title": "Waller, The Economic Outlook", "category": "Speech",
             "link": "https://www.federalreserve.gov/newsevents/speech/waller20261210a.htm"},
            {"utc": "2026-12-09T19:00:00Z", "title": "Federal Reserve issues FOMC statement",
             "category": "Monetary Policy", "link": "https://www.federalreserve.gov/x/monetary20261209a.htm"}]}

    def test_a_red_release_today_gets_its_blackout_and_is_heard_once(self):
        v, seen = verdict(), set()
        got, err = D.fed_update(v, DAY, seen, 30, read=lambda: (self.doc(), []))
        self.assertIsNone(err)
        self.assertEqual([(h["title"].split(",")[0], red, bo is not None) for h, red, bo in got],
                         [("Waller", False, False), ("Federal Reserve Board announces an emergency cut to interest rates",
                                                     True, True)])        # yesterday's statement is not today's news
        self.assertEqual(v["blackouts"][0][:2], ("14:55", "15:30"))
        self.assertIn("emergency cut", N.blocked_at(v, "15:10"))
        self.assertIn("TJR D19", N.blocked_at(v, "15:10"))
        again, _ = D.fed_update(v, DAY, seen, 30, read=lambda: (self.doc(), []))
        self.assertEqual(again, [])                              # nothing new: no second alert
        self.assertEqual(len(v["blackouts"]), 1)

    def test_what_was_already_known_at_the_start_is_not_new(self):
        v = verdict()
        seen = set(D.fed_key(h) for h in self.doc()["headlines"])
        self.assertEqual(D.fed_update(v, DAY, seen, 30, read=lambda: (self.doc(), []))[0], [])

    def test_a_feed_that_cannot_be_read_is_a_note_not_a_crash(self):
        def boom():
            raise D.E.USDataError("www.federalreserve.gov: timed out")
        got, err = D.fed_update(verdict(), DAY, set(), 30, read=boom)
        self.assertEqual(got, [])
        self.assertIn("timed out", err)


class StockNews(unittest.TestCase):
    """The focus stocks' own headlines and SEC filings, read every 5 minutes (nasdaq-news news.py)."""

    def test_new_items_once_with_the_important_ones_marked(self):
        f = NW.Fetcher(offline=os.path.join(FIX, "news"))
        now = datetime.datetime(2026, 12, 8, 13, 50)        # 08:50 New York, naive UTC as day.py keeps it
        seen = set()
        items, errs = D.stock_news(["MGNI"], now, seen, f, first_hours=18)
        self.assertEqual(errs, [])
        titles = [i["title"] for i in items]
        self.assertTrue(any("Magnite To Acquire Yospace" in t for t in titles), titles)
        self.assertTrue(all(i["important"] for i in items if "Acquire" in i["title"]))
        self.assertTrue(all("MGNI" in i["touches"] for i in items))
        times = [NW.naive(i["time"]) for i in items]
        self.assertEqual(times, sorted(times))                 # oldest first, as they happened
        self.assertTrue(all(now - datetime.timedelta(hours=18) <= t <= now + datetime.timedelta(minutes=10)
                            for t in times))
        self.assertEqual(D.stock_news(["MGNI"], now, seen, f)[0], [])     # already told

    def test_a_short_look_back_keeps_old_news_out(self):
        f = NW.Fetcher(offline=os.path.join(FIX, "news"))
        now = datetime.datetime(2026, 12, 8, 13, 50)
        items, _ = D.stock_news(["MGNI"], now, set(), f, first_hours=1)
        self.assertEqual(items, [])


if __name__ == "__main__":
    unittest.main()
