"""The guide's rules that used to be judged by hand: ICT Ep32's strict outside day, ICT Ep16's mitigation block,
ICT Ep19's Rattlesnake rule on the 1H chart, ICT's trail under the order blocks, the opposing SMT (Powell, Werlein),
Werlein's -2.0/-2.5 band, Powell's other stops, the breakaway gap, the weekend prep, ICT Ep35's order block mean
threshold and the paper shorts (the guide teaches both sides: the long models run on a mirror of the chart)."""

import datetime
import os
import unittest
from unittest import mock

from _load import DAY1M, ROOT, load, run, workdir

E = load("nasdaq-data", "us_data")
I = load("nasdaq-data", "ict")
B = load("nasdaq-data", "bias")
M = load("nasdaq-data", "models")
P = load("nasdaq-data", "pool")
S = load("nasdaq-data", "stock")
J = load("nasdaq-data", "journal")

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


class Shorts(unittest.TestCase):
    """The short side (paper only: a cash account cannot short): the long models on the chart's mirror around
    P = 2 x the 09:30 open, so every rule, distance and R is the same, and the setup flipped back."""
    st = M.settings()
    AX = 21.0

    def test_the_words_and_prices_flip(self):
        t = M.translate
        self.assertEqual(t("liquidity sweep of the 09:59 swing low at 10.40, entry in discount, under 1:2", self.AX),
                         "liquidity sweep of the 09:59 swing high at 10.60, entry in premium, under 1:2")
        self.assertEqual(t("the bullish FVG 10.20-10.40 below the 3-day high", self.AX),
                         "the bearish FVG 10.60-10.80 above the 3-day low")             # a range stays low-high
        self.assertEqual(t("a +1.5% gap, the higher time frame, at or under 50% of the leg", self.AX),
                         "a -1.5% gap, the higher time frame, at or above 50% of the leg")
        self.assertEqual(t("premium of the daily range (30%)", self.AX), "discount of the daily range (70%)")
        self.assertEqual(t("over 0.25R, under 15%, a long", self.AX), "over 0.25R, under 15%, a short")
        self.assertEqual(t("risk 0.10 at 10.40", self.AX, (9.0, 12.0)), "risk 0.10 at 10.60")   # only prices flip
        fact = M.fact({"mirror": self.AX}, "the dollar is falling")
        self.assertEqual(t("the news: %s; the stock is falling" % fact, self.AX),
                         "the news: the dollar is falling; the stock is rising")        # a real-world fact stays

    def test_the_mirror(self):
        self.assertEqual(M.pivot(101.33), 202.66)
        self.assertEqual(M.pivot(0.5123), 1.0246)                                 # the sub-dollar grid
        b = bars_from([(10.0, 10.2, 9.9, 10.1)])
        m = M.mirror_bars(b, self.AX)[0]
        self.assertEqual((m["o"], m["h"], m["l"], m["c"]), (11.0, 11.1, 10.8, 10.9))
        self.assertEqual(M.mirror_bars(M.mirror_bars(b, self.AX), self.AX), b)
        sh = M.mirror_setup(dict(setup(), pivot=self.AX))
        self.assertEqual((sh["entry"], sh["stop"], sh["tp1"], sh["target"], sh["side"]),
                         (11.0, 11.1, 10.9, 10.0, "short"))                       # the stop above, targets under
        back = M.mirror_setup(sh)
        self.assertEqual((back["entry"], back["stop"], back["side"]), (10.0, 9.9, "long"))

    def test_a_short_plays_out_as_its_mirror(self):
        sh = M.mirror_setup(dict(setup(), pivot=self.AX))
        res, ev = M.walk(sh, bars_from(mirror(Trail.ROWS, self.AX)), self.st, FLAT_I)
        rl, _ = M.walk(setup(), bars_from(Trail.ROWS), self.st, FLAT_I)
        self.assertEqual((res["status"], rl["status"]), ("tp1 + be", "tp1 + be"))  # the same rules
        self.assertEqual((res["R"], rl["R"]), (0.916, 0.919))      # the short pays its costs on $11.00, not $10.00
        self.assertEqual(res["exit"], 10.91)                                      # 21 - 10.09
        tr = [e for e in ev if e["kind"] == "trail-ob"][0]
        self.assertEqual((tr["price"], tr["stop"]), (10.8, 10.91))
        texts = dict((e["kind"], M.event_text(sh, e, qty=10)) for e in ev)
        self.assertIn("Place the SELL SHORT LIMIT 10 TEST at $11.00", texts["place"][1])
        self.assertIn("at $10.90 buy back half", texts["place"][1])
        self.assertIn("A paper short", texts["place"][1])
        self.assertEqual(texts["tp1"][0], "TP1 TEST: buy back half")
        self.assertIn("buy back half (5 of 10 shares)", texts["tp1"][1])
        self.assertIn("closed under the intermediate low $10.80: move the stop down to $10.91, above the order "
                      "block", texts["trail-ob"][1])

    def test_the_plan_of_a_short(self):
        sh = M.mirror_setup(dict(setup(), pivot=self.AX))
        pl = M.plan_of(sh, self.st)
        self.assertEqual((pl["side"], pl["entry"], pl["stop"], pl["target"]), ("sell_short", 11.0, 11.1, 10.0))
        self.assertEqual(pl["ladder"], {"50": 10.5, "75": 10.25, "stop_at_50": 11.08})    # 11.075, rounded away from the price
        self.assertEqual(pl["stop_label"], "above the swept high")

    def test_the_market_read_flips(self):
        mkt = {"indexes": {"QQQ": {"bias": "bullish"}}, "dxy": {"bias": "bearish", "state": "falling",
                                                                 "change_5d_pct": -1.2}, "risk": "on",
               "pre7": {"run_pct": 0.8}, "week": {"QQQ": {"expect": "higher"}}}
        m = B.mirror_market(mkt)
        self.assertEqual((m["indexes"]["QQQ"]["bias"], m["dxy"]["state"], m["dxy"]["change_5d_pct"], m["risk"],
                          m["pre7"]["run_pct"], m["week"]["QQQ"]["expect"]),
                         ("bearish", "rising", 1.2, "off", -0.8, "lower"))
        self.assertEqual(mkt["risk"], "on")                                       # the real read is untouched

    def test_the_side_a_stock_trades(self):
        bear = {"grade": ("skip", "daily bias bearish"), "map": {}, "short": {"grade": ("B", ""), "map": {}}}
        bull = {"grade": ("B", ""), "map": {}, "short": {"grade": ("skip", ""), "map": {}}}
        flat = {"grade": ("skip", ""), "map": {}, "short": {"grade": ("skip", ""), "map": {}}}
        self.assertEqual(P.side_of(bear)[0], "short")
        self.assertEqual(P.side_of(bull)[0], "long")
        self.assertEqual(P.side_of(flat)[1][0], "skip")
        info = {"AAA": bear, "BBB": bull, "CCC": flat}
        self.assertEqual(P.focus(["AAA", "BBB", "CCC"], info, 2), ["BBB", "AAA"])   # a long before a short
        self.assertEqual(P.focus(["AAA", "BBB", "CCC"], info, 1), ["BBB"])

    def test_the_journal_keeps_both_sides(self):
        sh = M.mirror_setup(dict(setup(), pivot=self.AX))
        self.assertEqual(J.key(sh), J.key(setup()) + "|short")
        self.assertNotEqual(M.idea(sh), M.idea(setup()))

    def test_the_time_machine_replays_the_short_side(self):
        code, out = run("nasdaq-timemachine", "timemachine", ["run", "GDDY", "--offline", DAY1M, "--models",
                                                              "ict2022,tjr", "--no-write"], workdir())
        self.assertEqual(code, 0, out)
        self.assertIn("daily bias bearish, pre-open grade skip (short: B, paper)", out)
        self.assertIn("I planned a SELL SHORT LIMIT at $101.66, the stop $102.40, the target $100.47", out)
        self.assertIn("a candle closed above the intermediate high $101.49 that rebalanced an FVG (ICT Ep12)) and "
                      "I bought back", out)
        self.assertIn("I mark it a breakaway gap", out)

    def test_a_paper_short_ticket(self):
        """day.py with "focus": 2: NET's long and GDDY's paper short both get the focus."""
        w = workdir()
        cfg = {k: v for k, v in E.read_json(os.path.join(ROOT, "nasdaq-budget", "config.example.json")).items()
               if not k.startswith("_")}
        cfg.setdefault("models_settings", {})["focus"] = 2
        E.write_json(os.path.join(w, "config.json"), cfg)
        code, out = run("nasdaq-data", "day", ["--offline", DAY1M, "--now", "2026-12-07 09:20", "--models", "tjr",
                                               "--models-journal", os.path.join(w, "j.json")], w)
        self.assertEqual(code, 0, out)
        self.assertIn("GDDY   RVOL   1.97x  green range  FOCUS  daily bias bearish  SHORT (paper) B:", out)
        self.assertIn("Focus: NET, GDDY", out)
        self.assertIn("SELL SHORT LIMIT 67 GDDY at $101.66, bracket stop $102.40, take-profit $100.47", out)
        self.assertIn("buy back 33 and move the stop to breakeven $101.66", out)
        self.assertIn("a limit in premium", out)
        self.assertIn("A paper short: a cash account cannot short", out)
        self.assertIn("ALERT  Buy back the rest of GDDY now", out)
        self.assertIn("Your ticket: GDDY TJR invalid -0.17R", out)
        doc = E.read_json(os.path.join(w, "j.json"))
        t = [s for s in doc["setups"] if s.get("ticketed")]
        self.assertEqual([(s["symbol"], s["side"]) for s in t], [("GDDY", "short")])

    def test_shorts_off(self):
        D_ = load("nasdaq-data", "day")
        self.assertEqual(D_.short_setups("GDDY", {"short": {"pivot": 1}}, D, [], 1, {}, None, None,
                                         {"shorts": "off"}, M.MODELS), [])
        ok, why, o = D_.short_ticket({"entry": 101.66, "stop": 102.40}, {"budget": 25000}, 50.0)
        self.assertEqual((ok, o["qty"], o["side"], o["plan"]["max_loss"]), (True, 67, "sell_short", 49.58))
        self.assertEqual(D_.short_ticket({"entry": 101.66, "stop": 102.40}, {"budget": 1000}, 50.0)[2]["qty"], 9)
        self.assertFalse(D_.short_ticket({"entry": 101.66, "stop": 101.0}, {}, 50.0)[0])


class Connection(unittest.TestCase):
    """day.py: a market that could not be read before the open (no internet, the computer asleep) is read again."""

    def test_an_outage_is_most_of_the_market(self):
        D_ = load("nasdaq-data", "day")
        syms = ["S%d" % k for k in range(100)]
        self.assertTrue(D_.outage(dict((s, "x") for s in syms[:60]), syms))
        self.assertFalse(D_.outage(dict((s, "x") for s in syms[:5]), syms))    # a few unknown tickers
        self.assertFalse(D_.outage({}, syms))

    def test_the_failed_stocks_are_read_again(self):
        D_ = load("nasdaq-data", "day")
        intraday, daily = {"A": [1]}, {"A": [1]}
        failed = {"B": "no internet", "C": "no internet"}
        with mock.patch.object(D_.P, "history", return_value=({"B": [2]}, {"B": [2]}, {"C": "no internet"})) as h:
            self.assertEqual(D_.reread(intraday, daily, failed), 1)
            self.assertEqual(h.call_args[0][0], ["B", "C"])
        self.assertEqual((sorted(intraday), sorted(daily), failed), (["A", "B"], ["A", "B"], {"C": "no internet"}))
        self.assertEqual(D_.reread(intraday, daily, {}), 0)


class ObMeanThreshold(unittest.TestCase):
    """ICT Ep35: a daily candle through a bearish order block's mean threshold means strength; through a
    bullish one's, weakness (the paper short's mirror reads it as strength)."""
    ROWS = [(10.05, 10.1, 9.9, 10.0)] * 4 + [
        (10.05, 10.5, 10.0, 10.45),         # 4-5: the up-close candles at the swing high: the bearish block
        (10.45, 10.8, 10.4, 10.7),          #      (the bodies 10.05-10.70: the mean threshold 10.375)
        (10.7, 10.72, 9.8, 9.85),           # 6: it worked: a close under the block
        (9.85, 9.95, 9.6, 9.7),
        (9.7, 9.9, 9.5, 9.8),               # held: no close above 10.375 since
        (9.8, 10.7, 9.75, 10.6)]            # yesterday: through it

    def test_strength(self):
        r = B.ob_through(daily_from(self.ROWS))
        self.assertEqual((r["dir"], r["mean"]), ("up", 10.375))
        self.assertIn("closed above the mean threshold 10.38 of the daily bearish order block", r["text"])
        self.assertIsNone(B.ob_through(daily_from(self.ROWS[:-1] + [(9.8, 10.3, 9.75, 10.2)])))   # under it

    def test_the_mirror_is_weakness(self):
        self.assertEqual(B.ob_through(M.mirror_bars(daily_from(self.ROWS), 21.0))["dir"], "down")

    def test_on_a_real_chart(self):
        daily = [b for b in S.read_bars(S.find_file(DAY1M, "1d", "MOD"))[0]][:-1]
        r = B.ob_through(daily)
        self.assertEqual((r["dir"], r["mean"], r["date"]), ("down", 143.48, "2026-12-02"))
        self.assertIn(r["text"], B.bias(daily)["why"])


if __name__ == "__main__":
    unittest.main()


class ReviewFixes(unittest.TestCase):
    """The review's seven fixes: the Mac's power, the gate on the longs, no DATA LATE after the close, a short's
    costs on its real price, the paper shorts never blocking a real-money long, text cut at a word, and Forex
    Factory's next week not posted yet."""
    st = M.settings()
    DAY = datetime.date(2026, 12, 10)

    def row(self, side, r, date="2026-12-09", model="tjr", hm="10:00", ticketed=True):
        return {"date": date, "symbol": "X%s" % hm.replace(":", ""), "model": model, "confirm_hm": hm,
                "side": side, "ticketed": ticketed, "why_not": None,
                "result": {"status": "loss" if r < 0 else "win", "R": r}}

    def doc(self):
        return {"setups": [self.row("long", 2.0, hm="09:40"), self.row("short", -1.0, hm="10:00"),
                           self.row("short", -1.0, hm="10:20")]}

    def test_1_the_macs_power(self):
        D_ = load("nasdaq-data", "day")
        batt = ("Now drawing from 'Battery Power'\n -InternalBattery-0 (id=123)\t13%; discharging; 2:01 remaining "
                "present: true")
        ps = D_.power_state(batt, '    | |   "AppleClamshellState" = No\n')
        self.assertEqual(ps, {"ac": False, "pct": 13, "lid_closed": False})
        text, urgent = D_.power_warning(ps)
        self.assertIn("The Mac is on battery at 13%: plug the charger in.", text)
        self.assertTrue(urgent)                                               # 20% or under
        self.assertEqual(D_.BATTERY_OK, 50)
        for pct in (51, 80, 100):                                             # above 50% it may run on battery
            self.assertIsNone(D_.power_warning(dict(ps, pct=pct)), pct)
        half = D_.power_warning(dict(ps, pct=50))
        self.assertEqual(half, ("The Mac is on battery at 50%: plug the charger in. A Mac that runs out of battery "
                                "or has its lid closed goes to sleep, and asleep it reads no prices, so no ticket and "
                                "no alert can come until it wakes.", False))
        self.assertTrue(D_.power_warning(dict(ps, pct=None)))                 # a level it cannot read: plug it in
        # falling from 51% to 50% changes what the phone was told, so it rings then (and again, urgent, at 20%)
        keys = [D_.power_key(dict(ps, pct=p), D_.power_warning(dict(ps, pct=p))) for p in (80, 51, 50, 21, 20)]
        self.assertEqual(keys, [(False, False, False)] * 2 + [(True, False, False)] * 2 + [(True, False, True)])
        self.assertEqual(D_.power_ok_text(dict(ps, pct=80)), "on battery at 80% with the lid open: fine above 50%; "
                                                             "your phone rings when it is down to 50%.")
        ok = D_.power_state("Now drawing from 'AC Power'\n -InternalBattery-0\t100%; charged;",
                            '"AppleClamshellState" = No')
        self.assertIsNone(D_.power_warning(ok))
        self.assertEqual(D_.power_ok_text(ok), "plugged in with the lid open now.")
        shut = D_.power_state("Now drawing from 'AC Power'\n\t90%; charging", '"AppleClamshellState" = Yes')
        self.assertEqual(D_.power_warning(shut), ("The Mac's lid is closed: open it. A Mac that runs out of battery "
                                                  "or has its lid closed goes to sleep, and asleep it reads no prices, "
                                                  "so no ticket and no alert can come until it wakes.", True))
        self.assertEqual(D_.power_warning(dict(shut, ac=False, pct=80)), D_.power_warning(shut))   # the lid only
        both = D_.power_warning(dict(ps, lid_closed=True))
        self.assertTrue(both[0].startswith("The Mac is on battery at 13%: plug the charger in. Its lid is closed: "
                                           "open it. "), both)
        self.assertIsNone(D_.power_warning(D_.power_state("", "")))           # not a Mac: nothing to say
        with open(os.path.join(ROOT, "nasdaq-data", "day.py")) as f:
            src = f.read()                                                    # the session's check uses all three
        self.assertIn("key = power_key(ps, w)", src)
        self.assertIn('"NASDAQ PLUG IN THE MAC" if key[0] else "NASDAQ OPEN THE MAC LID"', src)
        self.assertIn("power_ok_text(ps)", src)
        c = D_.Clock()
        got = []
        c.on_sleep = lambda a, b: got.append((a, b))
        t0 = datetime.datetime(2026, 12, 10, 14, 0)
        mins = [0, 1, 30, 36]                       # the wall clock
        mono = [0, 60, 120, 480]                    # asleep 28 minutes, then 6 minutes reading stocks
        with mock.patch.object(D_.E, "utc_now", side_effect=[t0 + datetime.timedelta(minutes=x) for x in mins]), \
                mock.patch.object(D_.time, "monotonic", side_effect=mono), mock.patch.object(D_, "say"):
            c.now(), c.now(), c.now(), c.now()
        self.assertEqual(got, [(t0 + datetime.timedelta(minutes=1), t0 + datetime.timedelta(minutes=30))])

    def test_2_the_gate_counts_the_longs(self):
        doc = self.doc()
        self.assertEqual([s["side"] for s in J.record(doc, "tjr")], ["long"])
        self.assertEqual(J.gate(doc, "tjr")["n"], 1)
        self.assertEqual(len(J.record(doc, "tjr", side="short")), 2)
        self.assertEqual(len(J.record(doc, None, side=None)), 3)
        self.assertEqual(J.shorts_text(doc), "Paper shorts: 2 trades, win rate 0%, average -1.00R, total -2.0R, "
                                             "profit factor 0.00 (never placed; not in the edge gate)")
        self.assertIsNone(J.shorts_text({"setups": [self.row("long", 1.0)]}))
        old = dict(self.row("long", 1.0), side=None)                         # a row from before the shorts
        self.assertEqual(len(J.record({"setups": [old]}, "tjr")), 1)

    def test_3_no_data_late_after_the_close(self):
        D_ = load("nasdaq-data", "day")
        close = E.et_to_utc(datetime.datetime(2026, 12, 9, 16, 0))
        last = E.ts_of(close) - 60                                            # the 15:59 bar
        series = {"QQQ": {"bars": [{"t": last}]}, "SPY": {"bars": [{"t": last}]}}
        late_now = close + datetime.timedelta(minutes=11)                     # a Mac that woke at 16:11
        self.assertEqual(D_.lateness(series, late_now), 660)
        self.assertEqual(D_.lateness(series, min(late_now, close)), 0)
        with open(os.path.join(ROOT, "nasdaq-data", "day.py")) as f:
            src = f.read()
        self.assertIn('lateness(r["ok"], min(now, E.et_to_utc(close_et)))', src)

    def make(self, mirror=None, st=None):
        tr = load("tests", "test_reference")
        c = tr.ctx([tr.FLAT] * 400, market={"dxy": {"state": "falling"}})
        if mirror:
            c["mirror"] = mirror
        st = dict(self.st, chop_check=False, **(st or {}))
        return M.make(c, "tjr", "model 3", 40, 10.0, 9.9, {"target": 10.33}, ["sweep"], [("x", "one")], st,
                      extra={"drivers": ["hunt liquidity: the sweep of a low"]})

    def test_4_a_shorts_costs_on_its_real_price(self):
        self.assertEqual(self.make()["cost_r"], 0.056)                        # $10.00: 10 x 0.056% / 0.10
        self.assertEqual(self.make(30.0)["cost_r"], 0.112)                    # the mirror's 10.00 is $20.00
        self.assertEqual(self.make(12.0)["cost_r"], 0.011)                    # and here $2.00
        self.assertIn("a stop too tight for a stock's costs", self.make(30.0, {"max_cost_r": 0.1})["why_not"])
        self.assertNotIn("costs", self.make(12.0, {"max_cost_r": 0.05})["why_not"] or "")
        sh = M.mirror_setup(dict(setup(), pivot=21.0))                        # a short at $11.00, its mirror $10.00
        free = dict(self.st, fee_pct=0, slippage_pct=0)
        bars = bars_from(mirror(Trail.ROWS, 21.0))
        r0 = M.walk(sh, bars, free, FLAT_I)[0]["R"]
        r1 = M.walk(sh, bars, self.st, FLAT_I)[0]["R"]
        l0 = M.walk(setup(), bars_from(Trail.ROWS), free, FLAT_I)[0]["R"]
        l1 = M.walk(setup(), bars_from(Trail.ROWS), self.st, FLAT_I)[0]["R"]
        self.assertEqual(r0, l0)                                              # the same trade before costs
        self.assertAlmostEqual((r0 - r1) / (l0 - l1), 1.1, places=1)          # $11.00 pays 1.1 x $10.00's costs

    def test_5_a_paper_short_never_blocks_a_real_long(self):
        D_ = load("nasdaq-data", "day")
        now = datetime.datetime(2026, 12, 10, 16, 0)

        def tk(side, status, r=None, hm="09:45"):
            t = D_.Ticket(dict(setup(confirm_hm=hm), side=side), 10, {}, False, 1.0, 50.0)
            t.res = {"status": status, "R": r, "fill_i": 3}
            return t
        tickets = [tk("short", "loss", -1.0), tk("short", "loss", -1.0, "10:05"), tk("short", "open", None, "10:30")]
        tickets[1].cool_until = now + datetime.timedelta(minutes=2)
        paper = D_.day_counts(tickets, now)
        self.assertEqual((len(paper["pool"]), len(paper["open"]), len(paper["filled"]), len(paper["losses"]),
                          paper["used"], paper["cooling"], paper["rs"]), (3, 1, 3, 2, 150.0, True, [-1.0, -1.0]))
        real = D_.day_counts(tickets, now, real_long=True)
        self.assertEqual((real["pool"], real["open"], real["filled"], real["losses"], real["used"], real["cooling"],
                          real["rs"], real["am_won"]), ([], [], [], [], 0, False, [], False))
        win = tk("long", "win", 2.0)
        self.assertTrue(D_.day_counts(tickets + [win], now, True)["am_won"])  # a long still counts for a long
        doc = self.doc()
        self.assertEqual(J.week_trades(doc, self.DAY), 3)
        self.assertEqual(J.week_trades(doc, self.DAY, side="long"), 1)
        self.assertEqual(J.week_trades(doc, self.DAY, "tjr", side="long"), 1)
        self.assertEqual(J.ladder(doc, self.DAY)["factor"], 0.25)             # two losses in a row
        self.assertEqual(J.ladder(doc, self.DAY, side="long")["factor"], 1.0)  # the paper shorts' losses
        cfg = {"guide_risk": False, "max_loss_per_trade_usd": 50}
        v = {"trade": True, "size": 1.0}
        self.assertEqual(J.ticket_risk(cfg, "tjr", doc, v, self.DAY, real=True)["max_loss"], 50.0)
        self.assertEqual(J.ticket_risk(cfg, "tjr", doc, v, self.DAY, real=False)["max_loss"], 12.5)  # all paper
        today = {"setups": [self.row("short", -1.0, date="2026-12-10")]}
        self.assertEqual(J.day_state(today, self.DAY, side="long")["losses"], 0)
        self.assertEqual(J.day_state(today, self.DAY)["losses"], 1)

    def test_5b_one_filled_trade_a_day_the_double_tap_included(self):
        # your rule (2026-12-14): the Double-Tap no longer follows a stopped first tap, and no setting raises the cap
        D_ = load("nasdaq-data", "day")
        now = datetime.datetime(2026, 12, 10, 16, 0)
        first = D_.Ticket(dict(setup(confirm_hm="10:05"), model="powell10"), 10, {}, False, 1.0, 50.0)
        first.res = {"status": "loss", "R": -1.06, "outcome": "loss", "fill_i": 3}
        filled = D_.day_counts([first], now)["filled"]
        tap = dict(setup(confirm_hm="10:25"), model="powell10", double_tap=True)
        self.assertEqual(D_.trades_full(filled, 1, tap),
                         "1 trade today already (trades_per_day; TJR D21: 1 a day; your rule: the Double-Tap counts "
                         "too)")
        self.assertEqual(D_.MAX_FILLED_A_DAY, 1)
        self.assertTrue(D_.trades_full(filled, 3, setup()))             # trades_per_day 3 or --trades 3: still 1
        self.assertIsNone(D_.trades_full([], 3, tap))                   # the first trade of the day is free
        # a breakeven that paid its costs counts toward the two-losses rule (the R after costs, your rule)
        be = D_.Ticket(setup(confirm_hm="09:45"), 10, {}, False, 1.0, 50.0)
        be.res = {"status": "be", "R": -0.006, "outcome": "loss", "fill_i": 3}
        self.assertEqual(len(D_.day_counts([first, be], now)["losses"]), 2)

    def test_6_text_cut_at_a_word(self):
        self.assertEqual(E.clip("FOMC day (TJR D19 bans FOMC days and the day after)", 30), "FOMC day...")
        self.assertEqual(E.clip("a news day; CPI at 08:30 New York, PPI at 08:30", 24), "a news day; CPI at...")
        self.assertEqual(E.clip("short", 30), "short")
        self.assertEqual(E.clip(None, 30), "")
        self.assertLessEqual(len(E.clip("word " * 40, 50)), 50)

    def test_7_next_weeks_forex_factory_file_not_posted_yet(self):
        N = load("nasdaq-data", "newsday")

        def http(url, host=None):
            if "nextweek" in url:
                raise N.U.USDataError("HTTP 404")
            return "[]"
        evs, covered, src, errs = N.fetch_live(datetime.datetime(2026, 12, 7, 15, 0), http)
        self.assertEqual((src, errs, len(covered)), ("Forex Factory", [], 1))

        def down(url, host=None):
            if "nextweek" in url:
                raise N.U.USDataError("HTTP 503")
            return "[]"
        self.assertEqual(N.fetch_live(datetime.datetime(2026, 12, 7, 15, 0), down)[3],
                         ["Forex Factory next week: HTTP 503"])


class QuietStocks(unittest.TestCase):
    """2026-12-11: GL's pre-market was one print of 1 share (no range: Seek & Destroy fired on nothing); SUN, on
    AMEX, first traded at 09:33 (no 09:30 minute: the models saw no bars all day) and was asked for on NASDAQ."""

    def ext(self, n, v=500):
        t0 = datetime.datetime.combine(D, datetime.time(8, 0))
        return [{"t": E.ts_of(E.et_to_utc(t0 + datetime.timedelta(minutes=5 * k))), "o": 10.0, "h": 10.1 + k / 100.0,
                 "l": 9.9, "c": 10.0, "v": v} for k in range(n)]

    def test_a_few_odd_prints_are_no_premarket(self):
        one = [{"t": E.ts_of(E.et_to_utc(datetime.datetime.combine(D, datetime.time(9, 20)))), "o": 149.16,
                "h": 149.16, "l": 149.16, "c": 149.16, "v": 1}]
        self.assertIsNone(B.premarket(one, D))
        self.assertIsNone(B.premarket(self.ext(4), D))                      # under 5 bars
        self.assertIsNone(B.premarket(self.ext(6, v=100), D))               # under 1,000 shares
        pm = B.premarket(self.ext(6), D)
        self.assertEqual((pm["high"], pm["low"], pm["open"]), (10.15, 9.9, 10.0))
        self.assertNotIn("PMH", B.day_map([], D, one)["levels"])            # the rules fall back to 09:30

    def test_a_quiet_open(self):
        rows = [(64.3, 64.4, 64.2, 64.35)] * 5
        late = bars_from(rows, start="09:33")
        s = M.session_bars(late, D, 1)
        self.assertEqual(len(s), 8)
        self.assertEqual([(b["o"], b["c"], b["v"]) for b in s[:3]], [(64.3, 64.3, 0)] * 3)   # flat at its open
        self.assertEqual(s[3], late[0])
        self.assertEqual(M.session_bars(bars_from(rows, start="09:45"), D, 1), [])          # too quiet to read
        self.assertEqual(len(M.session_bars(bars_from(rows), D, 1)), 5)                     # a normal open
        T = load("nasdaq-timemachine", "timemachine")
        self.assertEqual(T.sessions(late, E.et_to_utc(datetime.datetime.combine(D, datetime.time(17, 0)))), [D])

    def test_the_exchange_is_kept_and_found(self):
        E.LISTING.pop("SUN", None)
        self.assertEqual(E.norm_symbol("AMEX:SUN"), "SUN")
        self.assertEqual(E.tv_name("SUN"), "AMEX:SUN")
        E.LISTING.pop("SUN", None)
        asked = []

        def once(syms, names, interval, n, ext):
            asked.append(names["SUN"])
            if names["SUN"] == "AMEX:SUN":
                return {"SUN": {"bars": [], "delay_seconds": 0, "info": {}}}, {}
            return {}, {"SUN": "s1 resolve error for %s" % names["SUN"]}
        with mock.patch.object(E, "_chart_once", side_effect=once):
            r = E.chart(["SUN"], "1m", 5)
        self.assertEqual((list(r["ok"]), asked), (["SUN"], ["NASDAQ:SUN", "NYSE:SUN", "AMEX:SUN"]))
        self.assertEqual(E.LISTING.pop("SUN"), "AMEX")
