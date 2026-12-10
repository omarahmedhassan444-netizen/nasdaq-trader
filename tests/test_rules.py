"""The guide's rules that used to be judged by hand: ICT Ep32's strict outside day, ICT Ep16's mitigation block,
ICT Ep19's Rattlesnake rule on the 1H chart, ICT's trail under the order blocks, the opposing SMT (Powell, Werlein),
Werlein's -2.0/-2.5 band, Powell's other stops, the breakaway gap and the weekend prep."""

import datetime
import os
import unittest
from unittest import mock

from _load import DAY1M, load, run, workdir

E = load("nasdaq-data", "us_data")
I = load("nasdaq-data", "ict")
B = load("nasdaq-data", "bias")
M = load("nasdaq-data", "models")
P = load("nasdaq-data", "pool")
S = load("nasdaq-data", "stock")

D = datetime.date(2026, 12, 11)
FLAT = (10.05, 10.06, 10.04, 10.05)
FLAT_I = 379


def bars_from(rows, start="09:30", step=1, day=D):
    h, m = (int(x) for x in start.split(":"))
    t0 = datetime.datetime.combine(day, datetime.time(h, m))
    return [{"t": E.ts_of(E.et_to_utc(t0 + datetime.timedelta(minutes=step * k))), "o": o, "h": hi, "l": lo, "c": c,
             "v": 1000} for k, (o, hi, lo, c) in enumerate(rows)]


def daily_from(rows, last=datetime.date(2026, 12, 10)):
    """[(o, h, l, c)] -> daily bars on the weekdays up to `last`, oldest first."""
    days, d = [], last
    while len(days) < len(rows):
        if d.weekday() < 5:
            days.append(d)
        d -= datetime.timedelta(days=1)
    days.reverse()
    return [{"t": E.ts_of(E.et_to_utc(datetime.datetime.combine(x, datetime.time(9, 30)))), "o": o, "h": hi,
             "l": lo, "c": c, "v": 1000000} for x, (o, hi, lo, c) in zip(days, rows)]


def setup(**kw):
    s = {"symbol": "TEST", "date": D.isoformat(), "model": "ict2022", "name": "ICT 2022", "variant": "",
         "entry": 10.0, "stop": 9.9, "tp1": 10.1, "target": 11.0, "confirm_i": 0, "live_i": 5, "expire_i": 30,
         "step": 1, "live_hm": "09:35", "expire_hm": "10:00", "confirm_hm": "09:30", "rr": 10.0, "risk": 0.1}
    s.update(kw)
    return s


def kinds(ev):
    return [e["kind"] for e in ev]


def mirror(rows, axis=21.0):
    return [(axis - o, axis - lo, axis - hi, axis - c) for o, hi, lo, c in rows]


class OutsideDay(unittest.TestCase):
    """ICT Ep32: an outside day that closed bearish and stopped just short of an untaken old low."""

    def rows(self, last_low):
        rows = [(100, 101, 99, 100.5)] * 8
        rows += [(100, 100.5, 95.0, 96)]                     # the old daily low, 95.00
        rows += [(96, 101, 96, 100.5)] * 8                   # nobody has gone back under it
        rows += [(100, 101.0, 99.2, 100)]                    # the day before
        rows += [(100.5, 101.5, last_low, 99.0)]             # yesterday: an outside day that closed bearish
        return rows

    def test_a_bearish_outside_day_just_short_of_an_old_low(self):
        near = B.outside_short_of(daily_from(self.rows(95.2)))
        self.assertIsNotNone(near)
        self.assertEqual(near[0], "bearish")
        self.assertEqual(near[1], 95.0)
        self.assertAlmostEqual(near[2], 0.2, places=6)

    def test_far_from_the_old_low_it_is_only_the_open_reading(self):
        self.assertIsNone(B.outside_short_of(daily_from(self.rows(97.5))))

    def test_through_the_old_low_is_not_short_of_it(self):
        self.assertIsNone(B.outside_short_of(daily_from(self.rows(94.8))))


class MitigationBlock(unittest.TestCase):
    """ICT Ep16: a breaker without the stop run (a higher low), only at the candle that breaks the high."""
    ROWS = [(10.5, 10.6, 10.4, 10.45), (10.45, 10.46, 10.0, 10.1), (10.1, 10.5, 10.05, 10.45),
            (10.45, 10.7, 10.4, 10.6), (10.6, 10.62, 10.3, 10.35), (10.35, 10.38, 10.2, 10.25),
            (10.25, 10.5, 10.24, 10.48), (10.48, 10.8, 10.45, 10.78)]

    def test_bullish(self):
        bars = bars_from(self.ROWS)
        sw = I.swings(bars)
        mb = I.mitigation_block(bars, sw, 7, "bull")
        self.assertEqual(mb, {"top": 10.7, "bottom": 10.4, "i": 3})
        self.assertIsNone(I.breaker(bars, sw, 7, "bull"))     # no lower low: not a breaker
        self.assertIsNone(I.mitigation_block(bars, sw, 6, "bull"))

    def test_only_at_the_breaking_candle(self):
        bars = bars_from(self.ROWS + [(10.78, 10.9, 10.7, 10.85)])
        self.assertIsNone(I.mitigation_block(bars, I.swings(bars), 8, "bull"))

    def test_bearish_mirrors_it(self):
        bars = bars_from(mirror(self.ROWS))
        mb = I.mitigation_block(bars, I.swings(bars), 7, "bear")
        self.assertEqual((round(mb["top"], 4), round(mb["bottom"], 4), mb["i"]), (10.6, 10.3, 3))


class Rattlesnake(unittest.TestCase):
    """ICT Ep19: back away from a muddy chart; the focus picks a clean 1H chart first."""
    MUDDY = [(10.0, 10.2, 9.9, 10.1), (10.1, 10.2, 9.9, 10.0)] * 7
    CLEAN = [(10.0 + 0.2 * k, 10.25 + 0.2 * k, 9.98 + 0.2 * k, 10.2 + 0.2 * k) for k in range(14)]

    def m(self, rows):
        return {"htf": {"1H": {"chop": B.chop(bars_from(rows, step=60))}}}

    def test_chop_measures(self):
        mud, clean = self.m(self.MUDDY)["htf"]["1H"]["chop"], self.m(self.CLEAN)["htf"]["1H"]["chop"]
        self.assertTrue(mud["muddy"])
        self.assertFalse(mud["clean"])
        self.assertTrue(clean["clean"])
        self.assertFalse(clean["muddy"])
        self.assertIsNone(B.chop(bars_from(self.CLEAN[:5], step=60)))

    def test_a_muddy_1h_skips_the_grade(self):
        b = {"bias": "bullish", "weekly": "up"}
        g, why = B.preopen_grade(b, self.m(self.MUDDY))
        self.assertEqual(g, "skip")
        self.assertIn("Rattlesnake", why)
        self.assertEqual(B.preopen_grade(b, self.m(self.CLEAN))[0], "A")
        self.assertIsNone(B.rattlesnake(self.m(self.CLEAN)))

    def test_the_focus_picks_the_clean_chart_first(self):
        clean = {"grade": ("B", ""), "map": self.m(self.CLEAN)}
        plain = {"grade": ("B", ""), "map": {}}
        a_grade = {"grade": ("A", ""), "map": {}}
        info = {"AAA": plain, "BBB": clean, "CCC": a_grade}
        self.assertEqual(P.focus(["AAA", "BBB", "CCC"], info, 1), ["CCC"])        # the grade still comes first
        self.assertEqual(P.focus(["AAA", "BBB", "CCC"], info, 3), ["CCC", "BBB", "AAA"])
        self.assertEqual(M.DEFAULTS["focus"], 1)                                 # TJR D29: one chart


class Trail(unittest.TestCase):
    """ICT Ep10 / Ep13: at breakeven, once an intermediate swing high breaks, the stop goes under the order
    block that broke it."""
    st = M.settings()
    ROWS = [FLAT] * 6 + [
        (10.02, 10.03, 9.99, 10.01),        # 6: the fill
        (10.01, 10.12, 10.01, 10.11),       # 7: TP1, the stop to breakeven
        (10.11, 10.15, 10.10, 10.13),       # 8: a swing high
        (10.13, 10.14, 10.11, 10.12),
        (10.12, 10.20, 10.12, 10.19),       # 10: the intermediate high (lower highs on both sides)
        (10.18, 10.18, 10.13, 10.14),
        (10.14, 10.185, 10.13, 10.15),      # 12: a lower swing high
        (10.15, 10.16, 10.12, 10.13),       # 13-14: the down-close candles: the order block
        (10.13, 10.14, 10.10, 10.11),
        (10.11, 10.25, 10.11, 10.24),       # 15: the close through the intermediate high
        (10.24, 10.24, 10.05, 10.06)]       # 16: back to the trailed stop

    def test_the_stop_trails_under_the_order_block(self):
        res, ev = M.walk(setup(), bars_from(self.ROWS), self.st, FLAT_I)
        tr = [e for e in ev if e["kind"] == "trail-ob"]
        self.assertEqual(len(tr), 1)
        self.assertEqual((tr[0]["at"], tr[0]["price"], tr[0]["stop"]), (16, 10.2, 10.09))
        self.assertEqual(res["status"], "tp1 + be")
        self.assertEqual(res["exit"], 10.09)
        title, body, _ = M.event_text(setup(), tr[0])
        self.assertIn("10.09", body)

    def test_only_the_models_that_trail_this_way(self):
        res, ev = M.walk(setup(model="tjr"), bars_from(self.ROWS), self.st, FLAT_I)
        self.assertNotIn("trail-ob", kinds(ev))


class OpposingSmt(unittest.TestCase):
    """Powell: breakeven at an opposing SMT (the stock's higher high the index does not make); Werlein: the stop
    trails under the lows between the two highs."""
    st = M.settings()
    ROWS = [FLAT] * 6 + [
        (10.02, 10.03, 9.99, 10.01),        # 6: the fill
        (10.01, 10.05, 10.00, 10.04),
        (10.04, 10.10, 10.03, 10.08),       # 8: a swing high
        (10.08, 10.09, 10.05, 10.06),
        (10.06, 10.14, 10.06, 10.12),       # 10: a higher swing high
        (10.12, 10.13, 10.08, 10.10),
        (10.10, 10.11, 9.99, 10.0)]

    def index(self, second_high):
        rows = [(100, 100.1, 99.9, 100)] * 7 + [(100, 100.2, 99.9, 100.1), (100.1, 100.5, 100, 100.3),
                                                 (100.3, 100.35, 100.1, 100.2), (100.2, second_high, 100.1, 100.25),
                                                 (100.25, 100.3, 100.0, 100.1), (100.1, 100.2, 99.8, 99.9)]
        return bars_from(rows)

    def test_powell_moves_to_breakeven(self):
        s = setup(model="powell10", tp1=None, target=10.5)
        res, ev = M.walk(s, bars_from(self.ROWS), self.st, FLAT_I, index=self.index(100.3))
        sm = [e for e in ev if e["kind"] == "smt"]
        self.assertEqual(len(sm), 1)
        self.assertEqual((sm[0]["at"], sm[0]["price"], sm[0]["stop"]), (12, 10.14, 10.0))
        self.assertEqual(res["status"], "be")

    def test_no_smt_when_the_index_makes_the_high_too(self):
        s = setup(model="powell10", tp1=None, target=10.5)
        res, ev = M.walk(s, bars_from(self.ROWS), self.st, FLAT_I, index=self.index(100.8))
        self.assertNotIn("smt", kinds(ev))
        self.assertEqual(res["status"], "open")                    # the stop stays at 9.90: still open

    def test_werlein_trails_under_the_lows_between(self):
        s = setup(model="werlein", tp1=None, target=10.5)
        res, ev = M.walk(s, bars_from(self.ROWS), self.st, FLAT_I, index=self.index(100.3))
        sm = [e for e in ev if e["kind"] == "smt"]
        self.assertEqual(sm[0]["stop"], 10.02)                 # under the 10.03 low between the highs

    def test_without_the_index_nothing_changes(self):
        s = setup(model="powell10", tp1=None, target=10.5)
        res, ev = M.walk(s, bars_from(self.ROWS), self.st, FLAT_I)
        self.assertNotIn("smt", kinds(ev))


class Breakaway(unittest.TestCase):
    """ICT: an unfilled breakaway gap is not a retracement entry gap; the stronger one leaves without filling."""
    st = M.settings()
    ROWS = [FLAT] * 5 + [(10.05, 10.12, 10.04, 10.11)] + [FLAT] * 5

    def test_a_missed_setup_is_labelled(self):
        s = setup(model="tjr", target=10.3)
        res, ev = M.walk(s, bars_from(self.ROWS), self.st, FLAT_I)
        self.assertEqual(res["status"], "missed")
        self.assertIn("breakaway gap", res["breakaway"])
        self.assertNotIn("index pulled back", res["breakaway"])
        title, body, _ = M.event_text(s, ev[-1])
        self.assertIn("A breakaway gap", body)

    def test_the_index_pulled_back_while_the_stock_held(self):
        idx = bars_from([(100, 100.1, 99.9, 100)] + [(100, 100.1, 99.0, 99.2)] * 4 + [(99.2, 100, 99, 99.9)] * 6)
        res, ev = M.walk(setup(model="tjr", target=10.3), bars_from(self.ROWS), self.st, FLAT_I, index=idx)
        self.assertIn("the index pulled back 1.00%", res["breakaway"])


class PowellPullback(unittest.TestCase):
    """Powell: a 5-minute rejection block at 0.50-0.79 of the leg that swept liquidity; the Double-Tap is the second
    and last block, deeper (0.62+), only after the first one's stop traded."""

    def test_the_double_tap_on_real_sessions(self):
        code, out = run("nasdaq-timemachine", "timemachine", ["run", "TLN", "--offline", os.path.join(
            os.path.dirname(DAY1M), "day"), "--interval", "5m", "--models", "powell10", "--all", "--no-write"],
                        workdir())
        taps = [ln for ln in out.splitlines() if "pullback: the" in ln]
        self.assertTrue(any("the first tap" in ln for ln in taps))
        dt = [ln for ln in taps if "the Double-Tap" in ln]
        self.assertEqual(len(dt), 1)
        pct = int(dt[0].split("rejection block at ")[1].split("%")[0])
        self.assertTrue(62 <= pct <= 79)


class WerleinBand(unittest.TestCase):
    """Werlein: -2.0 to -2.5 SD is the terminus: the -2.5 the exit, the -2.0 the scale-out before it."""

    def test_tp2_is_forced_between_tp1_and_the_final(self):
        st = M.settings()
        lv = [(10.25, "a high"), (10.4, "another high")]          # Werlein's TP1 needs 2R: 10.20
        with mock.patch.object(M, "targets_above", return_value=lv), mock.patch.object(M, "mid_range",
                                                                                       return_value=False):
            t = M.pick_targets({}, "werlein", 0, 10.0, 9.9, st, final=(10.6, "-2.5 SD"),
                               tp2_force=(10.45, "-2.0 SD"))
            self.assertEqual((t["tp1"], t["tp2"], t["target"]), (10.25, 10.45, 10.6))
            t = M.pick_targets({}, "werlein", 0, 10.0, 9.9, st, final=(10.6, "-2.5 SD"))
            self.assertEqual(t["tp2"], 10.4)                      # without it: the next level


class PowellStops(unittest.TestCase):
    """Powell's dynamic stops: (1) beyond the block's wick by default; (3) past 0.62 in a fast market."""
    st = M.settings()

    def ctx(self, fast):
        rows = [(10.0 + 0.1 * k, 10.12 + 0.1 * k, 9.98 + 0.1 * k, 10.1 + 0.1 * k) for k in range(10)]
        return {"bars": bars_from(rows, step=5), "step": 5, "_fast": fast}

    def test_stop_one_by_default(self):
        leg = {"origin": 9.0, "end": 11.0, "end_i": 9}
        stop, name = M.powell_stop(self.ctx(False), self.st, leg, {"stop_at": 9.9}, 10.0)
        self.assertEqual(round(stop, 4), 9.88)
        self.assertIn("stop 1", name)

    def test_stop_three_in_a_fast_market_at_a_shallow_entry(self):
        leg = {"origin": 9.0, "end": 11.0, "end_i": 9}
        stop, name = M.powell_stop(self.ctx(True), self.st, leg, {"stop_at": 9.95}, 10.0)   # 0.50 of the leg
        self.assertLess(stop, I.fib(9.0, 11.0, 0.62))
        self.assertIn("stop 3", name)

    def test_the_other_stops_line(self):
        line = M.powell_alternatives(self.ctx(False), self.st, 9, 10.0, 9.0, 11.0, None)
        self.assertIn("(4) R:R-anchored at 1:5 to the target: 9.80", line)


class WeekendPrep(unittest.TestCase):
    """ICT checklist step 3, TJR D43: where the indexes should expand next week, never where they close."""
    MON = datetime.date(2026, 12, 14)

    def daily(self, sym):
        return [b for b in S.read_bars(S.find_file(DAY1M, "1d", sym))[0] if I.et(b).date() < self.MON]

    def test_a_rising_chart_expands_higher_toward_the_nearest_draw(self):
        w = B.week_outlook(self.daily("NET"), self.MON)
        self.assertEqual(w["expect"], "higher")
        self.assertEqual(w["draw"], w["above"][0])
        self.assertTrue(all(p > self.daily("NET")[-1]["c"] for p, _ in w["above"]))
        self.assertIsNone(w["seasonal"])

    def test_no_bias_is_no_expansion_call(self):
        w = B.week_outlook(self.daily("GDDY"), self.MON)
        self.assertEqual(w["expect"], "unclear")
        self.assertIsNone(w["draw"])
        self.assertIn("no clear expansion", S.week_line("GDDY", w))

    def test_mays_seasonal(self):
        self.assertIn("May", B.week_outlook(self.daily("NET"), datetime.date(2027, 5, 3))["seasonal"])

    def test_scan_week(self):
        work = workdir()
        code, out = run("nasdaq-scanner", "scan", ["week", "--offline", DAY1M, "--symbols", "NET,GDDY", "--now",
                                                   "2026-12-12 10:00"], work)
        self.assertEqual(code, 0)
        self.assertIn("Weekend prep for the week of Mon 2026-12-14", out)
        self.assertIn("Tue 2026-12-15: NO TRADING", out)                 # PPI
        self.assertIn("The week (NET): expected to expand higher", out)
        self.assertTrue(os.path.exists(os.path.join(work, "week.json")))


if __name__ == "__main__":
    unittest.main()
