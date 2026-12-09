"""The price-action library on the guide's own worked examples (ict.py)."""

import datetime
import unittest

from _load import load

E = load("nasdaq-data", "us_data")
I = load("nasdaq-data", "ict")
D = datetime.date(2026, 12, 7)


def bars_from(rows, start="09:30", step=5, day=D):
    """[(o, h, l, c)] -> bars starting at `start` New York time, `step` minutes apart."""
    h, m = (int(x) for x in start.split(":"))
    t0 = datetime.datetime.combine(day, datetime.time(h, m))
    out = []
    for k, (o, hi, lo, c) in enumerate(rows):
        t = E.ts_of(E.et_to_utc(t0 + datetime.timedelta(minutes=step * k)))
        out.append({"t": t, "o": o, "h": hi, "l": lo, "c": c, "v": 1000})
    return out


# The guide's core diagram (5-minute candles): the 09:45 sweep of the 5,998.00 low, the 09:50
# displacement close above the 6,000.75 high, the 09:45-09:55 fair value gap 5,999.75-6,001.00 and
# the 10:00 retrace into it.
CORE = bars_from([
    (6000.00, 6000.50, 5999.00, 5999.25),   # 09:30
    (5999.25, 5999.50, 5998.00, 5999.00),   # 09:35 the swing low 5,998.00
    (5999.00, 6000.75, 5998.50, 6000.25),   # 09:40 the swing high 6,000.75
    (5999.50, 5999.75, 5997.25, 5999.00),   # 09:45 the sweep: under 5,998.00, closes back inside
    (5999.00, 6003.00, 5998.75, 6002.50),   # 09:50 displacement, closes above 6,000.75
    (6002.50, 6004.00, 6001.00, 6003.50),   # 09:55 its low leaves the gap
    (6003.50, 6003.75, 6000.25, 6001.50),   # 10:00 back into the gap
])


class CoreDiagram(unittest.TestCase):
    def test_swings(self):
        sw = I.swings(CORE)
        self.assertIn({"i": 1, "side": "low", "price": 5998.00, "t": CORE[1]["t"]}, sw)
        self.assertIn({"i": 2, "side": "high", "price": 6000.75, "t": CORE[2]["t"]}, sw)

    def test_sweep_not_run(self):
        r = I.sweep_or_run(CORE, 3, 5998.00, "low")
        self.assertEqual((r["kind"], r["back_i"], r["extreme"]), ("sweep", 3, 5997.25))
        self.assertIsNone(I.sweep_or_run(CORE, 2, 5998.00, "low"))      # 09:40 never went under

    def test_structure_shift_on_a_close(self):
        b = [x for x in I.breaks(CORE) if x["dir"] == "up"]
        self.assertEqual((b[0]["i"], b[0]["level"]), (4, 6000.75))
        self.assertTrue(I.displaced(CORE, 4))
        self.assertFalse(I.displaced(CORE, 3))

    def test_the_gap(self):
        g = [f for f in I.fvgs(CORE) if f["side"] == "bull"]
        self.assertEqual(len(g), 1)
        self.assertEqual((g[0]["i"], g[0]["bottom"], g[0]["top"]), (5, 5999.75, 6001.00))
        self.assertAlmostEqual(g[0]["ce"], 6000.375)
        life = I.fvg_life(g[0], CORE)
        self.assertEqual((life["tapped"], life["ce"], life["filled"], life["inverted"]), (6, 6, None, None))

    def test_order_block_and_cisd(self):
        ob = I.order_block(CORE, 4, "bull")         # the down candles before the 09:50 displacement
        self.assertEqual((ob["first"], ob["last"]), (3, 3))
        self.assertEqual((ob["high"], ob["open"], ob["low"]), (5999.75, 5999.50, 5997.25))
        c = I.cisd(CORE, 3, "bull")
        self.assertEqual(c["level"], 5999.50)
        self.assertTrue(CORE[4]["c"] > c["level"])


# Powell's walkthrough A (bullish, NQ 5m): the leg anchors 21,040 -> 21,140 after the 50% reset.
POWELL_A = bars_from([
    (21010, 21020, 21000, 21015), (21015, 21050, 21012, 21048), (21048, 21080, 21045, 21078),
    (21078, 21079, 21060, 21062), (21062, 21064, 21055, 21058), (21058, 21100, 21057, 21098),
    (21098, 21099, 21070, 21072), (21072, 21075, 21040, 21045), (21045, 21140, 21044, 21135),
    (21135, 21136, 21110, 21112)], start="10:00")

# Walkthrough B (bearish): two dead legs, then 21,450 -> 21,350 anchors with 50% = 21,400.
POWELL_B = bars_from([
    (21490, 21500, 21480, 21485), (21485, 21486, 21440, 21445), (21445, 21475, 21444, 21470),
    (21470, 21471, 21415, 21420), (21420, 21450, 21418, 21447), (21447, 21448, 21350, 21355),
    (21355, 21380, 21352, 21375)], start="10:00")


class PowellFib(unittest.TestCase):
    def test_walkthrough_a(self):
        leg = I.unbalanced_leg(POWELL_A, 0, "bull")
        self.assertEqual((leg["origin"], leg["end"]), (21040, 21140))
        self.assertTrue(leg["anchored"] and leg["valid"])
        lv = leg["levels"]
        self.assertEqual((round(lv["0.5"]), round(lv["0.62"]), round(lv["0.79"])), (21090, 21078, 21061))

    def test_walkthrough_a_before_the_reset(self):
        leg = I.unbalanced_leg(POWELL_A, 0, "bull", end_i=6)       # 21,000 -> 21,100: the dip was 31.25%
        self.assertEqual((leg["origin"], leg["end"]), (21000, 21100))
        lv = leg["levels"]
        self.assertEqual((round(lv["0.5"]), round(lv["0.62"]), round(lv["0.79"])), (21050, 21038, 21021))

    def test_walkthrough_b(self):
        leg = I.unbalanced_leg(POWELL_B, 0, "bear")
        self.assertEqual((leg["origin"], leg["end"]), (21450, 21350))
        lv = leg["levels"]
        self.assertEqual((round(lv["0.5"]), round(lv["0.62"]), round(lv["0.79"])), (21400, 21412, 21429))
        self.assertTrue(leg["anchored"])

    def test_wrong_macro_anchor_is_not_used(self):
        self.assertEqual(round(I.fib(21500, 21350, 0.5)), 21425)       # the guide's wrong anchor
        self.assertEqual(round(I.unbalanced_leg(POWELL_B, 0, "bear")["levels"]["0.5"]), 21400)

    def test_origin_broken_is_invalid(self):
        bars = POWELL_A[:3] + bars_from([(21078, 21079, 20990, 20995)], start="10:15")
        self.assertFalse(I.unbalanced_leg(bars, 0, "bull")["valid"])

    def test_risk_reward_of_the_walkthroughs(self):
        self.assertEqual((21198 - 21078) / (21078 - 21063), 8.0)        # A: 120 / 15 = 1:8
        self.assertEqual((21400 - 21250) / (21425 - 21400), 6.0)        # B: 150 / 25 = 1:6


class Pieces(unittest.TestCase):
    def test_tiers(self):
        rows, p = [], 9.0
        for hi in (10, 12, 11, 15, 14):
            rows += [(p, p + 0.1, p - 0.2, p), (hi - 0.5, hi, hi - 1, hi - 0.6), (hi - 1, hi - 0.9, hi - 1.5, hi - 1.2)]
            p = hi - 1.5
        sw = I.tiers(I.swings(bars_from(rows, step=1)))
        tier = dict((s["price"], s["tier"]) for s in sw if s["side"] == "high")
        self.assertEqual(tier, {10: "ST", 12: "IT", 11: "ST", 15: "IT", 14: "ST"})
        # ICT Ep12 on a list of swing highs: 12, 15 and 14 are intermediate; 15 (lower ITHs each side) is long-term
        sw = [{"i": k, "side": "high", "price": p} for k, p in enumerate((10, 12, 11, 15, 13, 14, 12.5))]
        tier = dict((s["price"], s["tier"]) for s in I.tiers(sw))
        self.assertEqual(tier, {10: "ST", 12: "IT", 11: "ST", 15: "LT", 13: "ST", 14: "IT", 12.5: "ST"})

    def test_equal_highs(self):
        sw = [{"i": 1, "side": "high", "price": 50.00}, {"i": 5, "side": "high", "price": 50.02},
              {"i": 9, "side": "high", "price": 51.00}]
        eq = I.equal_levels(sw, "high", 0.05)
        self.assertEqual(eq, [{"price": 50.02, "count": 2, "i": [1, 5]}])

    def test_run_is_not_a_sweep(self):
        bars = bars_from([(10, 10.2, 9.9, 10.1), (10.1, 10.15, 9.5, 9.55), (9.55, 9.6, 9.3, 9.35),
                          (9.35, 9.4, 9.2, 9.25)], step=1)
        self.assertEqual(I.sweep_or_run(bars, 1, 9.9, "low")["kind"], "run")

    def test_wick_is_a_sweep_not_a_break(self):
        bars = bars_from([(10, 10.5, 9.9, 10.2), (10.2, 10.8, 10.1, 10.3), (10.3, 10.4, 10.0, 10.1),
                          (10.1, 10.9, 10.05, 10.6)], step=1)
        self.assertEqual([b for b in I.breaks(bars) if b["dir"] == "up"], [])      # 10.9 wick, close 10.6 < 10.8
        self.assertEqual(I.sweep_or_run(bars, 3, 10.8, "high")["kind"], "sweep")

    def test_inverse_fvg(self):
        bars = bars_from([(10, 10.1, 9.8, 9.85), (9.85, 9.86, 9.4, 9.45), (9.45, 9.6, 9.3, 9.5),
                          (9.5, 9.95, 9.45, 9.9)], step=1)
        f = [x for x in I.fvgs(bars) if x["side"] == "bear"][0]
        self.assertEqual((f["top"], f["bottom"]), (9.8, 9.6))
        inv = I.inversions(bars, "bull")
        self.assertEqual((inv[0]["i"], inv[0]["level"]), (3, 9.8))

    def test_rejection_blocks(self):
        rb = I.rejection_block({"o": 10.0, "h": 10.3, "l": 9.2, "c": 10.2}, "bull")
        self.assertEqual((rb["entry"], rb["stop_at"]), (10.0, 9.2))
        self.assertIsNone(I.rejection_block({"o": 10.0, "h": 10.3, "l": 9.9, "c": 10.25}, "bull"))
        rb = I.rejection_block({"o": 10.0, "h": 10.9, "l": 9.8, "c": 9.85}, "bear")
        self.assertEqual((rb["entry"], rb["stop_at"]), (10.0, 10.9))

    def test_smt_buys_the_stronger(self):
        a = bars_from([(10, 10.2, 9.9, 10.0), (10, 10.1, 9.8, 9.9), (9.9, 10.0, 9.7, 9.95), (9.95, 10.1, 9.6, 10.05)], step=1)
        b = bars_from([(20, 20.4, 19.8, 20.0), (20, 20.2, 19.6, 19.8), (19.8, 20.0, 19.7, 19.9), (19.9, 20.3, 19.7, 20.2)], step=1)
        r = I.smt(a, b, 0, 1, 3, "low")
        self.assertEqual((r["diverged"], r["stronger"], r["a_took"], r["b_took"]), (True, "b", True, False))

    def test_opening_gaps(self):
        days = [datetime.date(2026, 12, d) for d in (3, 4, 7, 8)]
        daily = []
        for d, (o, c) in zip(days, ((10, 10.5), (10.5, 11.0), (11.4, 11.2), (11.0, 11.1))):
            t = E.ts_of(E.et_to_utc(datetime.datetime.combine(d, datetime.time(9, 30))))
            daily.append({"t": t, "o": o, "h": max(o, c) + 0.1, "l": min(o, c) - 0.1, "c": c, "v": 1})
        g = I.opening_gaps(daily)
        self.assertEqual(g["nwog"], [{"date": "2026-12-07", "top": 11.4, "bottom": 11.0, "ce": 11.2}])
        self.assertEqual((g["ndog"]["top"], g["ndog"]["bottom"]), (11.2, 11.0))

    def test_aggregate_on_the_clock(self):
        one = bars_from([(10 + k * 0.01, 10.1 + k * 0.01, 9.9, 10 + k * 0.01) for k in range(30)], step=1)
        five = I.aggregate(one, 5)
        self.assertEqual(len(five), 6)
        self.assertEqual(I.et(five[1]).strftime("%H:%M"), "09:35")
        self.assertEqual((five[0]["o"], five[0]["c"], five[0]["v"]), (10.0, 10.04, 5000))
        fifteen = I.aggregate(one, 15)
        self.assertEqual([I.et(b).strftime("%H:%M") for b in fifteen], ["09:30", "09:45"])
        hour = I.aggregate(bars_from([(1, 1, 1, 1)] * 40, step=1, start="09:50"), 60)
        self.assertEqual([I.et(b).strftime("%H:%M") for b in hour], ["09:00", "10:00"])

    def test_candle_kinds(self):
        self.assertEqual(I.candle_kind({"o": 10, "h": 10.5, "l": 9.5, "c": 10.02}), "long-legged doji")
        self.assertEqual(I.candle_kind({"o": 10.2, "h": 10.5, "l": 9.0, "c": 10.5}), "hammer")
        self.assertEqual(I.candle_kind({"o": 10.4, "h": 10.5, "l": 9.0, "c": 10.5}), "dragonfly doji")
        self.assertEqual(I.candle_kind({"o": 9.0, "h": 10.0, "l": 8.98, "c": 9.97}), "full-body up")

    def test_premium_discount(self):
        pd = I.premium_discount(100, 110, 103)
        self.assertEqual((pd["eq"], pd["zone"]), (105, "discount"))
        self.assertEqual(I.premium_discount(100, 110, 108)["zone"], "premium")

    def test_choppy(self):
        rows = [(10, 10.2, 9.8, 10.05 if k % 2 else 9.95) for k in range(12)]
        flag, info = I.choppy(bars_from(rows, step=1), 0, 11)
        self.assertTrue(flag)


if __name__ == "__main__":
    unittest.main()
