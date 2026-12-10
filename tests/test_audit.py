"""The rules the 2026-12-10 audit of the guide found missing: the 1H and 4H charts (ICT Ep12 and Ep40, TJR D34,
Werlein's and Powell's higher time frames), ICT's lunch rule for an open trade (Ep16, Ep31), the surgical targets
of a mid-range day (Ep7) and the PM lunch-low raid window (checklist 12)."""

import datetime
import unittest

from _load import load
from test_reference import D, FLAT, FILL, ST, bars_from, ctx, kinds, setup

E = load("nasdaq-data", "us_data")
M = load("nasdaq-data", "models")
I = load("nasdaq-data", "ict")
B = load("nasdaq-data", "bias")


def sessions(paths, last=D - datetime.timedelta(days=1)):
    """5-minute regular-session bars: one session per [(o, h, l, c)] list of 78 bars, ending the day before `last`
    + 1 (business days back from `last`)."""
    days, d = [], last
    while len(days) < len(paths):
        if d.weekday() < 5:
            days.append(d)
        d -= datetime.timedelta(days=1)
    out = []
    for day, rows in zip(reversed(days), paths):
        out += bars_from(rows, step=5, day=day)
    return out


def drift(a, b, n=78):
    """A session drifting from a to b in n 5-minute bars, each bar a small up/down wiggle."""
    rows = []
    for k in range(n):
        p = a + (b - a) * k / float(n - 1)
        rows.append((p, p + 0.05, p - 0.05, p + (0.02 if k % 2 else -0.02)))
    return rows


class HigherTimeFrames(unittest.TestCase):
    def test_candles_are_anchored_at_the_open_as_tradingview_draws_them(self):
        bars = sessions([drift(10, 11)])
        h1 = I.aggregate(bars, 60, anchor="09:30")
        h4 = I.aggregate(bars, 240, anchor="09:30")
        self.assertEqual([I.et(b).strftime("%H:%M") for b in h1],
                         ["09:30", "10:30", "11:30", "12:30", "13:30", "14:30", "15:30"])
        self.assertEqual([I.et(b).strftime("%H:%M") for b in h4], ["09:30", "13:30"])
        self.assertEqual(h4[0]["o"], bars[0]["o"])
        self.assertEqual(h4[1]["c"], bars[-1]["c"])
        # without an anchor nothing changes: an hour bar starts on the hour
        self.assertEqual(I.et(I.aggregate(bars, 60)[1]).strftime("%H:%M"), "10:00")

    def test_the_4h_trend_and_levels_come_from_the_sessions_before_today_only(self):
        # a falling 4H: up and down sessions making lower highs and lower lows, the last one under the 4H low
        legs = [(50, 53), (52.8, 48), (48.2, 51), (50.8, 45), (45.2, 48), (47.8, 42), (42.2, 45), (44.8, 39)]
        hist = sessions([drift(a, b) for a, b in legs])
        today = bars_from([(40, 60, 39, 59)] * 10, step=5)        # today's bars are never read
        h = B.htf(hist + today, D)
        self.assertEqual(set(h), {"1H", "4H"})
        self.assertEqual(h["4H"]["n"], 16)
        self.assertEqual(h["4H"]["bos"]["dir"], "down")
        self.assertIn("Cairo (", h["4H"]["bos"]["at"])
        self.assertTrue(all(p > hist[-1]["c"] for p, _ in h["1H"]["draws"]["above"]))
        self.assertTrue(h["1H"]["draws"]["above"][0][1].startswith("1H "))
        self.assertEqual(B.htf([], D), {})
        m = {"htf": h}
        self.assertIn("TJR D34", B.h4_conflict(m))
        bull = {"bias": "bullish", "weekly": "up"}
        self.assertEqual(B.preopen_grade(bull, m)[0], "B")         # a 4H against the daily lowers the grade
        self.assertEqual(B.preopen_grade(bull)[0], "A")

    def test_tjr_skips_a_4h_against_the_daily_the_others_read_it_as_context(self):
        c = ctx([FLAT] * 10)
        c["map"]["htf"] = {"4H": {"bos": {"dir": "down", "level": 9.8, "at": "12-10 16:30 Cairo (09:30 ET)"},
                                  "draws": {"above": [], "below": [], "zones_below": [], "zones_above": []}}}
        ok, _, why = M.bias_check(c, ST, "tjr")
        self.assertFalse(ok)
        self.assertIn("the 4H's last break of structure was DOWN through 9.80", why)
        self.assertIn("TJR D34", why)
        self.assertTrue(M.bias_check(c, ST, "ict2022")[0])
        c["map"]["htf"]["4H"]["bos"]["dir"] = "up"
        self.assertTrue(M.bias_check(c, ST, "tjr")[0])

    def test_1h_and_4h_levels_are_liquidity_and_their_arrays_are_taps(self):
        fr = {"bos": None, "atr": 0.1, "draws": {
            "above": [(10.6, "1H swing high 12-10 18:30 Cairo (11:30 ET)")],
            "below": [(9.95, "1H bullish FVG 9.90-9.95"), (9.7, "1H swing low 12-10 17:30 Cairo (10:30 ET)")],
            "zones_below": [{"top": 9.95, "bottom": 9.9, "kind": "fvg", "name": "1H bullish FVG 9.90-9.95"}],
            "zones_above": []}}
        c = ctx([FLAT] * 10, levels={"PDH": 10.5, "PWH": 10.4})
        c["map"]["htf"] = {"1H": fr}
        self.assertIn((9.7, "1H swing low 12-10 17:30 Cairo (10:30 ET)"), M.static_below(c))
        self.assertNotIn(9.95, [p for p, _ in M.static_below(c)])     # a gap is a zone, not a level
        self.assertIn((10.6, "1H swing high 12-10 18:30 Cairo (11:30 ET)"), M.static_above(c))
        # ICT Ep12's chain: the limit inside the 1H array
        self.assertIn("chain", [k for k, _ in M.common_extras(c, 9.92)])
        self.assertNotIn("chain", [k for k, _ in M.common_extras(c, 10.02)])
        # ICT Ep24's second trigger: a tap into the older 1H bullish FVG
        rows = [FLAT] * 5 + [(10.0, 10.0, 9.93, 9.97)] + [FLAT] * 3
        c = ctx(rows, atr_d=0.5)
        c["map"]["htf"] = {"1H": fr}
        taps = [r for r in M.raids(c, ST, len(rows) - 1, taps=True) if r["kind"] == "tap"]
        self.assertEqual(taps[0]["levels"][0][1], "the 1H bullish FVG 9.90-9.95")


class MidRange(unittest.TestCase):
    def test_a_mid_range_day_targets_nearby_session_liquidity_only(self):
        c = ctx([FLAT] * 10, levels={"PDH": 10.5, "PWH": 10.4})
        t = M.pick_targets(c, "ict2022", 9, 10.0, 9.9, ST)
        self.assertEqual(t["target_label"], "last week's high")
        c["map"]["three_day"]["flags"].append({"kind": "mid-range", "caution": True, "text": "near 50%"})
        self.assertTrue(M.mid_range(c))
        t = M.pick_targets(c, "ict2022", 9, 10.0, 9.9, ST)
        self.assertEqual(t["target_label"], "yesterday's high")       # ICT Ep7: surgical strikes, not the weekly


class Lunch(unittest.TestCase):
    def test_ict_secures_the_partial_before_lunch(self):
        up = (10.03, 10.06, 10.02, 10.05)
        rows = [FLAT] * 60 + [FILL] + [up] * 100                       # filled 10:30, still open at 12:00
        s = setup(model="ict2022", tp1=10.1, target=10.3, confirm_i=50, live_i=55, expire_i=70, live_hm="10:25",
                  expire_hm="10:40", confirm_hm="10:20")
        res, ev = M.walk(s, bars_from(rows), ST, 379)
        self.assertIn("lunch", kinds(ev))
        e = ev[kinds(ev).index("lunch")]
        self.assertEqual((e["i"], e["price"], e["stop"]), (150, 10.05, 10.0))
        self.assertEqual(res["lunch_partial"], 10.05)
        self.assertFalse(res["tp1_hit"])
        title, msg, urgent = M.event_text(s, e, qty=10, st=ST)
        self.assertEqual(title, "LUNCH TEST: sell half")
        self.assertIn("Lunch starts at 19:00 Cairo (12:00 ET)", msg)
        self.assertIn("sell half (5 of 10 shares) now at about $10.05 and move the stop to breakeven $10.00", msg)
        self.assertTrue(urgent)
        # under water at 12:00: nothing to secure; TJR does not have the rule
        res, ev = M.walk(s, bars_from([FLAT] * 60 + [FILL] + [(9.99, 10.0, 9.95, 9.98)] * 100), ST, 379)
        self.assertNotIn("lunch", kinds(ev))
        res, ev = M.walk(dict(s, model="tjr"), bars_from(rows), ST, 379)
        self.assertNotIn("lunch", kinds(ev))
        self.assertIn("lunch start", " ".join(M.management(s, ST)))
        self.assertNotIn("lunch start", " ".join(M.management(dict(s, model="tjr"), ST)))

    def test_the_pm_raid_is_the_1_30_to_2_30_lunch_sweep(self):
        self.assertEqual(ST["pm_raid"], "13:30-14:30")                 # checklist 12; Ep30's ~2:00 PM sweep


if __name__ == "__main__":
    unittest.main()
