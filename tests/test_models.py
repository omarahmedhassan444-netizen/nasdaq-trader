"""The guide's models around the scan: the trade walk, early closes, the alert texts, the journal's ladder
and gate, the limit plan's alerts, the halts feed, the watchlist, the backtester and the playbook."""

import datetime
import json
import os
import unittest

from _load import DAY, PACK, load, run, workdir

E = load("nasdaq-data", "us_data")
M = load("nasdaq-data", "models")
JR = load("nasdaq-data", "journal")
P = load("nasdaq-data", "pool")
A = load("nasdaq-alerts", "alerts")

D = datetime.date(2026, 12, 11)            # a Friday, a full session
EARLY = datetime.date(2026, 12, 24)        # the 13:00 early close
FLAT = (10.05, 10.06, 10.04, 10.05)


def bars_from(rows, start="09:30", step=1, day=D):
    """[(o, h, l, c)] -> bars from `start` New York time, `step` minutes apart."""
    h, m = (int(x) for x in start.split(":"))
    t0 = datetime.datetime.combine(day, datetime.time(h, m))
    return [{"t": E.ts_of(E.et_to_utc(t0 + datetime.timedelta(minutes=step * k))), "o": o, "h": hi, "l": lo, "c": c,
             "v": 1000} for k, (o, hi, lo, c) in enumerate(rows)]


def setup(**kw):
    """A long limit at 10.00, stop 9.90 (1R = 0.10), TP1 10.10, target 10.30, confirmed at bar 0,
    live from bar 5 (the 5-minute heads-up on 1-minute bars), good until bar 30."""
    s = {"symbol": "TEST", "date": D.isoformat(), "model": "tjr", "name": "TJR", "variant": "model 3",
         "entry": 10.0, "stop": 9.9, "tp1": 10.1, "target": 10.3, "confirm_i": 0, "live_i": 5, "expire_i": 30,
         "step": 1, "live_hm": "09:35", "expire_hm": "10:00", "confirm_hm": "09:30", "rr": 3.0, "risk": 0.1}
    s.update(kw)
    return s


def kinds(ev):
    return [e["kind"] for e in ev]


FEE_R = 10.0 * 0.003 * 2 / 100 / 0.1                  # the fees both ways, in R (a limit pays no spread)
SLIP_R = 10.0 * 0.05 / 100 / 0.1                       # the slippage of a stop or market exit, in R
FLAT_I = 379                                           # the 1-minute bar that closes at 15:50


class Walk(unittest.TestCase):
    st = M.settings()

    def test_a_touch_during_the_heads_up_is_late(self):
        bars = bars_from([FLAT] * 2 + [(10.05, 10.05, 9.99, 10.02)] + [FLAT] * 10)
        res, ev = M.walk(setup(), bars, self.st, FLAT_I)
        self.assertEqual(res["status"], "late")
        self.assertEqual(kinds(ev), ["late"])

    def test_a_run_to_the_target_before_the_fill_is_missed(self):
        bars = bars_from([FLAT] * 5 + [(10.05, 10.12, 10.04, 10.11)] + [FLAT] * 5)
        res, ev = M.walk(setup(), bars, self.st, FLAT_I)
        self.assertEqual(res["status"], "missed")
        self.assertEqual(kinds(ev), ["place", "missed"])

    def test_tp1_then_breakeven(self):
        bars = bars_from([FLAT] * 6 + [(10.02, 10.03, 9.99, 10.01), FLAT, (10.05, 10.12, 10.04, 10.1),
                                       (10.05, 10.06, 9.98, 10.0)] + [FLAT] * 3)
        res, ev = M.walk(setup(), bars, self.st, FLAT_I)
        self.assertEqual(res["status"], "tp1 + be")
        self.assertEqual(kinds(ev), ["place", "fill", "tp1", "be"])
        self.assertAlmostEqual(res["R"], 0.5 - FEE_R - 0.5 * SLIP_R, places=3)   # half off at +1R, the rest at the stop
        self.assertEqual((res["fill_hm"], res["wait_min"]), ("09:36", 6))
        self.assertEqual([e["at"] for e in ev], [5, 7, 9, 10])         # each known when its bar has closed

    def test_the_ladder_moves_the_stop_at_50_and_75_percent(self):
        bars = bars_from([FLAT] * 6 + [(10.02, 10.03, 9.99, 10.01), (10.1, 10.21, 10.05, 10.2),
                                       (10.2, 10.31, 10.15, 10.3), (10.1, 10.12, 9.99, 10.0)] + [FLAT] * 3)
        res, ev = M.walk(setup(model="ict2022", tp1=None, target=10.4), bars, self.st, FLAT_I)
        self.assertEqual(kinds(ev), ["place", "fill", "lad50", "lad75", "be"])
        self.assertAlmostEqual(ev[2]["stop"], 9.925)                   # 25% closer
        self.assertEqual(ev[3]["stop"], 10.0)                          # breakeven
        self.assertEqual(res["status"], "be")

    def test_the_ladder_is_icts_alone(self):
        # ICT Ep41's ladder is ICT's management: TJR keeps its stop where the model put it
        bars = bars_from([FLAT] * 6 + [(10.02, 10.03, 9.99, 10.01), (10.1, 10.21, 10.05, 10.2),
                                       (10.2, 10.31, 10.15, 10.3), (10.1, 10.12, 9.99, 10.0)] + [FLAT] * 3)
        res, ev = M.walk(setup(tp1=None, target=10.4), bars, self.st, FLAT_I)
        self.assertNotIn("lad50", kinds(ev))
        self.assertNotIn("be", kinds(ev))
        self.assertEqual(M.plan_of(setup(), self.st)["ladder"], {})
        self.assertEqual(sorted(M.plan_of(setup(model="ict2022"), self.st)["ladder"]), ["50", "75", "stop_at_50"])

    def test_the_two_hour_hold_limit(self):
        bars = bars_from([FLAT] * 6 + [(10.02, 10.03, 9.99, 10.01)] + [FLAT] * 140)
        res, ev = M.walk(setup(), bars, self.st, FLAT_I)
        self.assertEqual(res["status"], "time")
        self.assertEqual(kinds(ev), ["place", "fill", "hold-warn", "time"])
        self.assertEqual(res["held_min"], 120)
        self.assertEqual(ev[2]["at"] + 5, ev[3]["at"])                 # the warning 5 minutes before

    def test_a_stop_hit(self):
        bars = bars_from([FLAT] * 6 + [(10.02, 10.03, 9.99, 10.01), (10.0, 10.01, 9.85, 9.9)] + [FLAT] * 3)
        res, ev = M.walk(setup(), bars, self.st, FLAT_I)
        self.assertEqual(res["status"], "loss")
        self.assertAlmostEqual(res["R"], -1 - FEE_R - SLIP_R, places=3)
        self.assertEqual(kinds(ev)[-1], "stop")

    def test_a_gap_through_a_breakeven_stop_is_a_loss(self):
        # ASTRA-05: the ladder put the stop at breakeven, the next bar opens under the entry: a loss, the STOP alert
        up = [(10.02, 10.03, 9.99, 10.01), (10.1, 10.21, 10.05, 10.2), (10.2, 10.31, 10.15, 10.3)]
        s = setup(model="ict2022", tp1=None, target=10.4)
        res, ev = M.walk(s, bars_from([FLAT] * 6 + up + [(9.95, 9.96, 9.9, 9.92)] + [FLAT] * 3), self.st, FLAT_I)
        self.assertEqual((res["status"], res["exit"]), ("loss", 9.95))
        self.assertAlmostEqual(res["R"], -0.5 - FEE_R - SLIP_R, places=3)
        self.assertEqual(kinds(ev)[-1], "stop")
        # opening at the entry itself is still breakeven
        res, ev = M.walk(s, bars_from([FLAT] * 6 + up + [(10.0, 10.01, 9.95, 9.97)] + [FLAT] * 3), self.st, FLAT_I)
        self.assertEqual((res["status"], kinds(ev)[-1]), ("be", "be"))
        # the short, on its mirror: the stop at breakeven 10.00, the next bar opens at 10.05
        down = [(9.98, 10.01, 9.97, 9.99), (9.9, 9.95, 9.79, 9.8), (9.8, 9.85, 9.69, 9.7)]
        q = setup(model="ict2022", side="short", stop=10.1, tp1=None, target=9.6, pivot=20.0)
        dull = (9.95, 9.96, 9.94, 9.95)
        res, ev = M.walk(q, bars_from([dull] * 6 + down + [(10.05, 10.1, 10.04, 10.08)] + [dull] * 3), self.st, FLAT_I)
        self.assertEqual((res["status"], res["exit"], kinds(ev)[-1]), ("loss", 10.05, "stop"))
        self.assertAlmostEqual(res["R"], -0.5 - FEE_R - SLIP_R, places=3)

    def test_a_gap_after_tp1(self):
        # half off at +1R, the stop at breakeven, then a gap down: the label says how it left (TP1, then the stop at
        # breakeven), the outcome and the alert say what it cost (your rule, 2026-12-14)
        tp = [(10.02, 10.03, 9.99, 10.01), FLAT, (10.05, 10.12, 10.04, 10.1)]
        res, ev = M.walk(setup(), bars_from([FLAT] * 6 + tp + [(9.95, 9.96, 9.9, 9.92)] + [FLAT] * 3), self.st,
                         FLAT_I)
        self.assertEqual((res["status"], res["outcome"]), ("tp1 + be", "gain"))     # +0.5 - 0.25 - costs
        res, ev = M.walk(setup(), bars_from([FLAT] * 6 + tp + [(9.7, 9.72, 9.6, 9.65)] + [FLAT] * 3), self.st, FLAT_I)
        self.assertEqual((res["status"], res["outcome"], res["exit"]), ("tp1 + be", "loss", 9.7))   # +0.5 - 1.5
        self.assertAlmostEqual(res["R"], -1.0 - FEE_R - 0.5 * SLIP_R, places=3)
        title, body, _ = M.event_text(setup(), ev[-1], 10, D, self.st)
        self.assertEqual(title, "STOP TEST")
        self.assertIn("out at about $9.70, under your entry $10.00", body)
        self.assertIn("The whole trade: -1.03R after costs, a loss.", body)

    def test_a_breakeven_limit_pays_no_spread(self):
        # ASTRA-06: Powell's red flag under water: out by a sell limit at the entry, so fees only
        rows = [FLAT] * 6 + [(10.02, 10.03, 9.99, 10.01), (10.0, 10.0, 9.95, 9.97), (9.97, 10.01, 9.96, 10.0)]
        res, ev = M.walk(setup(model="ict2022", be_at_i=8), bars_from(rows + [FLAT] * 3), self.st, FLAT_I)
        self.assertEqual((res["status"], res["exit"]), ("be", 10.0))
        self.assertAlmostEqual(res["R"], -FEE_R, places=3)
        # the stop at breakeven (in profit at 10:00) is a stop: it pays the spread
        rows = [FLAT] * 6 + [(10.02, 10.03, 9.99, 10.01), (10.02, 10.06, 10.01, 10.05), FLAT,
                             (10.04, 10.05, 9.99, 10.0)]
        res, _ = M.walk(setup(model="ict2022", be_at_i=8), bars_from(rows + [FLAT] * 3), self.st, FLAT_I)
        self.assertEqual(res["status"], "be")
        self.assertAlmostEqual(res["R"], -FEE_R - SLIP_R, places=3)
        # the 0.25R admission check still prices a full exit at market (ICT Ep24)
        self.assertAlmostEqual(M.cost_r(10.0, 0.1, self.st, 1.0), FEE_R + SLIP_R)

    def test_astra_07_a_gap_after_tp1_that_costs_more_than_the_partial_made(self):
        # entry 100, stop 99, half at 101, the rest gaps to 99.05: +0.025R before costs, -0.006R after
        s = setup(entry=100.0, stop=99.0, tp1=101.0, target=103.0, risk=1.0)
        f = (100.5, 100.6, 100.4, 100.5)
        rows = [f] * 6 + [(100.2, 100.3, 99.99, 100.1), f, (100.5, 101.2, 100.4, 101.0), (99.05, 99.1, 98.9, 99.0)]
        res, ev = M.walk(s, bars_from(rows + [f] * 3), self.st, FLAT_I)
        q = setup(side="short", entry=100.0, stop=101.0, tp1=99.0, target=97.0, risk=1.0, pivot=200.0)
        g = (99.5, 99.6, 99.4, 99.5)
        rows = [g] * 6 + [(99.8, 100.01, 99.7, 99.9), g, (99.5, 99.6, 98.8, 99.0), (100.95, 101.1, 100.9, 101.0)]
        qres, qev = M.walk(q, bars_from(rows + [g] * 3), self.st, FLAT_I)
        for x, r, e, px, side in ((s, res, ev, "$99.05", "under"), (q, qres, qev, "$100.95", "above")):
            self.assertEqual((r["status"], r["outcome"], r["R"]), ("tp1 + be", "loss", -0.006))
            self.assertEqual((kinds(e)[-1], e[-1]["r"]), ("be", -0.006))
            title, body, _ = M.event_text(x, e[-1], 10, D, self.st)
            self.assertEqual(title, "STOP TEST")                       # never "out at breakeven"
            self.assertIn("out at about %s, %s your entry $100.00" % (px, side), body)
            self.assertIn("The whole trade: -0.006R after costs, a loss.", body)
            self.assertTrue(JR.lost(r))
            doc = {"setups": [dict(x, ticketed=True, result=r)]}
            self.assertEqual(JR.day_state(doc, D)["losses"], 1)        # the two-losses rule counts it
            self.assertEqual(JR.ladder(doc)["factor"], 0.5)            # and the drawdown ladder

    def test_the_full_r_survives_the_journal(self):
        # ASTRA-09: a walk's unrounded R and outcome, long and mirrored short, through journal.row, a save and a load
        st = dict(self.st, fee_pct=0.0, slippage_pct=0.0, commission_per_share=0.00002)   # -0.0004R of costs
        up = [(10.02, 10.03, 9.99, 10.01), (10.1, 10.21, 10.05, 10.2), (10.2, 10.31, 10.15, 10.3)]
        down = [(9.98, 10.01, 9.97, 9.99), (9.9, 9.95, 9.79, 9.8), (9.8, 9.85, 9.69, 9.7)]
        dull = (9.95, 9.96, 9.94, 9.95)
        cases = [(setup(model="ict2022", tp1=None, target=10.4), [FLAT] * 6 + up + [(10.1, 10.12, 9.99, 10.0)]),
                 (setup(model="ict2022", side="short", stop=10.1, tp1=None, target=9.6, pivot=20.0),
                  [dull] * 6 + down + [(9.9, 10.01, 9.88, 10.0)])]
        for s, rows in cases:
            res, _ = M.walk(s, bars_from(rows + [FLAT] * 3), st, FLAT_I)
            self.assertEqual((res["status"], res["R"], res["outcome"]), ("be", -0.0, "loss"), s.get("side"))
            self.assertAlmostEqual(res["r_full"], -0.0004, places=9)
            path = os.path.join(workdir(), "j.json")
            JR.store({"setups": [JR.row(s, res, ticketed=True)]}, path)
            back = JR.load(path)["setups"][0]["result"]
            self.assertEqual((back["r_full"], back["outcome"]), (res["r_full"], "loss"))
            self.assertTrue(JR.lost(back))
            self.assertEqual(JR.ladder({"setups": [dict(JR.row(s, res, ticketed=True))]})["factor"], 0.5)

    def test_every_breakeven_that_paid_its_costs_is_a_loss(self):
        # your rule (2026-12-14): no tolerance band; the label stays "be", the money is a loss
        up = [(10.02, 10.03, 9.99, 10.01), (10.1, 10.21, 10.05, 10.2), (10.2, 10.31, 10.15, 10.3)]
        s = setup(model="ict2022", tp1=None, target=10.4)
        res, ev = M.walk(s, bars_from([FLAT] * 6 + up + [(10.1, 10.12, 9.99, 10.0)] + [FLAT] * 3), self.st, FLAT_I)
        self.assertEqual((res["status"], res["exit"], res["outcome"]), ("be", 10.0, "loss"))
        self.assertAlmostEqual(res["R"], -FEE_R - SLIP_R, places=3)    # a stop at breakeven: fees and the spread
        title, body, _ = M.event_text(s, ev[-1], 10, D, self.st)
        self.assertEqual(title, "TEST out at breakeven")
        self.assertIn("out at about $10.00, breakeven or better on the price. The whole trade: -0.056R after costs, "
                      "a loss.", body)
        self.assertTrue(JR.lost(res))
        # a commission per share is a cost too
        st = dict(self.st, commission_per_share=0.01)
        res, _ = M.walk(s, bars_from([FLAT] * 6 + up + [(10.1, 10.12, 9.99, 10.0)] + [FLAT] * 3), st, FLAT_I)
        self.assertAlmostEqual(res["R"], -FEE_R - SLIP_R - 0.2, places=3)
        # the breakeven limit (Powell's red flag): fees only, still a loss
        rows = [FLAT] * 6 + [(10.02, 10.03, 9.99, 10.01), (10.0, 10.0, 9.95, 9.97), (9.97, 10.01, 9.96, 10.0)]
        res, _ = M.walk(setup(model="ict2022", be_at_i=8), bars_from(rows + [FLAT] * 3), self.st, FLAT_I)
        self.assertEqual((res["status"], res["outcome"]), ("be", "loss"))
        res, _ = M.walk(setup(model="ict2022", be_at_i=8), bars_from(rows + [FLAT] * 3),
                        dict(self.st, fee_pct=0, slippage_pct=0), FLAT_I)
        self.assertEqual((res["R"], res["outcome"], JR.lost(res)), (0.0, "even", False))   # nothing paid: not one
        self.assertEqual(M.outcome_of(-1e-9), "loss")                  # the unrounded R decides

    def test_the_exit_alerts_give_the_whole_trade(self):
        bars = bars_from([FLAT] * 6 + [(10.02, 10.03, 9.99, 10.01), (10.05, 10.12, 10.04, 10.1),
                                       (10.1, 10.22, 10.08, 10.2), (10.2, 10.31, 10.18, 10.3)] + [FLAT] * 3)
        res, ev = M.walk(setup(), bars, self.st, FLAT_I)
        self.assertEqual((res["status"], res["outcome"], JR.lost(res)), ("win", "gain", False))
        self.assertIn("The whole trade: +1.99R after costs.", M.event_text(setup(), ev[-1], 10, D, self.st)[1])
        bars = bars_from([FLAT] * 6 + [(10.02, 10.03, 9.99, 10.01), (10.0, 10.01, 9.85, 9.9)] + [FLAT] * 3)
        res, ev = M.walk(setup(), bars, self.st, FLAT_I)
        self.assertIn("TEST hit the stop: you are out at about $9.90 (the bracket's stop sells it). The whole trade: "
                      "-1.06R after costs, a loss.", M.event_text(setup(), ev[-1], 10, D, self.st)[1])
        self.assertNotIn("r", ev[1])                                   # only the exit carries the result

    def test_tp1_tp2_and_the_target_pay_fees_only(self):
        bars = bars_from([FLAT] * 6 + [(10.02, 10.03, 9.99, 10.01), (10.05, 10.12, 10.04, 10.1),
                                       (10.1, 10.22, 10.08, 10.2), (10.2, 10.31, 10.18, 10.3)] + [FLAT] * 3)
        res, ev = M.walk(setup(tp2=10.2), bars, self.st, FLAT_I)
        self.assertEqual(res["status"], "win")
        self.assertEqual(kinds(ev), ["place", "fill", "tp1", "tp2", "target"])
        self.assertAlmostEqual(res["R"], 0.5 * 1 + 0.25 * 2 + 0.25 * 3 - FEE_R, places=3)
        self.assertTrue(res["tp2_hit"])

    def test_a_close_under_a_rebalanced_intermediate_low_ends_the_trade(self):
        rows = [FLAT] * 6 + [(10.02, 10.03, 9.99, 10.01), (10.01, 10.08, 10.01, 10.07), (10.07, 10.12, 10.06, 10.11),
                             (10.11, 10.12, 10.04, 10.05), (10.05, 10.1, 10.05, 10.09), (10.09, 10.09, 10.02, 10.03)]
        res, ev = M.walk(setup(tp1=None, target=10.5), bars_from(rows + [FLAT] * 3), self.st, FLAT_I)
        self.assertEqual(res["status"], "invalid")                     # ICT Ep12: the premise broke
        self.assertEqual(kinds(ev), ["place", "fill", "invalid"])
        self.assertEqual((ev[-1]["price"], ev[-1]["stop"]), (10.03, 10.04))
        self.assertAlmostEqual(res["R"], 0.3 - FEE_R - SLIP_R, places=3)
        _, msg, urgent = M.event_text(setup(), ev[-1], 100, D, self.st)
        self.assertIn("intermediate low $10.04", msg)
        self.assertTrue(urgent)

    def test_powells_limit_dies_past_079(self):
        bars = bars_from([FLAT] * 5 + [(10.05, 10.09, 10.04, 10.08)] + [FLAT] * 5)
        res, ev = M.walk(setup(cancel_above=10.08), bars, self.st, FLAT_I)
        self.assertEqual(res["status"], "missed")
        self.assertIn("0.79", res["reason"])

    def test_no_fill_by_the_cancel_time(self):
        bars = bars_from([FLAT] * 40)
        res, ev = M.walk(setup(), bars, self.st, FLAT_I)
        self.assertEqual(res["status"], "no fill")
        self.assertEqual(kinds(ev), ["place", "cancel-warn", "no fill"])

    def test_a_live_day_only_gets_the_events_it_can_know(self):
        bars = bars_from([FLAT] * 6 + [(10.02, 10.03, 9.99, 10.01)])
        res, ev = M.walk(setup(), bars, self.st, FLAT_I)
        self.assertEqual(res["status"], "open")
        self.assertEqual(kinds(ev), ["place", "fill"])


class Grades(unittest.TestCase):
    def test_only_the_extras_make_the_grade(self):
        self.assertEqual([M.grade_of(n) for n in (0, 1, 2, 3, 5)], ["C", "B", "A", "A+", "A+"])
        self.assertTrue(M.grade_ok("A+", "A+"))
        self.assertTrue(M.grade_ok("A+", "A"))
        self.assertFalse(M.grade_ok("A", "A+"))
        self.assertTrue(M.grade_ok("C", None))
        st = M.settings({"models_settings": {"grade_extras": {"A+": 4}, "min_grade": "A"}})
        self.assertEqual((M.grade_of(3, st), st["min_grade"]), ("A", "A"))
        self.assertEqual(M.settings()["grade_extras"]["A+"], 3)         # the defaults stay as they were


class EarlyClose(unittest.TestCase):
    def test_flat_by_moves_up_once(self):
        st = M.settings()
        c = {"day": EARLY, "bars": bars_from([FLAT] * 210, day=EARLY), "step": 1}
        self.assertEqual(M.flat_index(c, st), 199)                    # the bar that closes at 12:50
        day_st = M.day_settings(st, EARLY)
        self.assertEqual((day_st["flat_by"], day_st["no_entries_after"]), ("12:50", "12:30"))
        self.assertEqual(M.flat_index(c, day_st), 199)                # day.py passes the day's settings: no double move
        self.assertEqual(M.day_settings(day_st, EARLY), day_st)
        full = {"day": D, "bars": bars_from([FLAT] * 390), "step": 1}
        self.assertEqual(M.flat_index(full, st), 379)                 # 15:50 on a full day
        self.assertEqual(M.day_settings(st, D)["flat_by"], "15:50")

    def test_the_alerts_say_the_days_flat_by(self):
        st = M.day_settings(M.settings(), EARLY)
        s = setup(date=EARLY.isoformat())
        _, msg, urgent = M.event_text(s, {"kind": "flat-warn", "at": 0, "i": 0, "price": None, "stop": None}, 100,
                                      EARLY, st)
        self.assertIn("19:50 Cairo (12:50 ET)", msg)
        _, msg, urgent = M.event_text(s, {"kind": "flat", "at": 0, "i": 0, "price": 10.2, "stop": None}, 100,
                                      EARLY, st)
        self.assertIn("flat by 19:50 Cairo (12:50 ET)", msg)
        self.assertTrue(urgent)

    def test_the_place_alert(self):
        title, msg, urgent = M.event_text(setup(), {"kind": "place", "at": 5, "i": 5, "price": 10.0, "stop": 9.9},
                                          464, D, M.settings())
        self.assertEqual(title, "PLACE NOW TEST")
        self.assertIn("BUY LIMIT 464 TEST at $10.00", msg)


def ticket(day, r, status=None, hm="10:00", model="tjr", sym="T"):
    return {"date": day, "symbol": sym, "model": model, "confirm_hm": hm, "ticketed": True,
            "result": {"status": status or ("win" if r > 0 else "loss"), "R": r}}


class Journal(unittest.TestCase):
    def test_the_drawdown_ladder(self):
        doc = {"setups": []}
        self.assertEqual(JR.ladder(doc)["factor"], 1.0)
        doc["setups"].append(ticket("2026-12-01", -1.0))
        self.assertEqual(JR.ladder(doc)["factor"], 0.5)                # half after a loss
        doc["setups"].append(ticket("2026-12-02", 0.3))
        self.assertEqual(JR.ladder(doc)["factor"], 0.5)                # until half of it is won back
        doc["setups"].append(ticket("2026-12-03", 0.3))
        self.assertEqual(JR.ladder(doc)["factor"], 1.0)
        doc["setups"] += [ticket("2026-12-04", -1.0), ticket("2026-12-07", -0.5)]
        lad = JR.ladder(doc)
        self.assertEqual((lad["factor"], lad["streak"]), (0.25, 2))     # a quarter after two in a row
        doc["setups"].append(ticket("2026-12-08", 0.0, status="be"))
        self.assertEqual(JR.ladder(doc)["factor"], 0.5)                # a scratch ends the streak

    def test_the_ladder_recovers_to_the_thousandth(self):
        # ASTRA-08: a -0.006R loss needs +0.003R back; -0.020R needs +0.010R even when it comes as +0.001 and +0.009
        doc = {"setups": [ticket("2026-12-01", -0.006, status="be"), ticket("2026-12-02", 0.002)]}
        lad = JR.ladder(doc)
        self.assertEqual(lad["factor"], 0.5)
        self.assertEqual(lad["why"], "after a loss of -0.0060R: half risk until 0.0030R is won back (0.0020R so far)")
        doc["setups"].append(ticket("2026-12-03", 0.001))
        self.assertEqual(JR.ladder(doc)["factor"], 1.0)
        doc = {"setups": [ticket("2026-12-01", -0.02), ticket("2026-12-02", 0.001), ticket("2026-12-03", 0.009)]}
        self.assertLess(0.001 + 0.009, 0.5 * 0.02)                      # the float sum misses by 1e-18
        self.assertEqual(JR.ladder(doc)["factor"], 1.0)

    def test_a_loss_is_the_r_after_costs(self):
        self.assertTrue(JR.lost({"status": "be", "R": -0.006}))          # older entries: no outcome, the R
        self.assertTrue(JR.lost({"status": "tp1 + be", "R": -0.001}))
        self.assertFalse(JR.lost({"status": "loss", "R": 0.0}))
        self.assertFalse(JR.lost({"status": "open", "R": -0.9}))         # an open trade is not finished
        self.assertFalse(JR.lost({"status": "no fill"}))
        self.assertTrue(JR.lost({"status": "win", "R": 0.1, "outcome": "loss"}))   # the unrounded outcome first
        self.assertFalse(JR.lost(None))

    def test_unticketed_setups_do_not_move_the_ladder(self):
        doc = {"setups": [dict(ticket("2026-12-01", -1.0), ticketed=False)]}
        self.assertEqual(JR.ladder(doc)["factor"], 1.0)

    def test_the_days_caps(self):
        doc = {"setups": [ticket("2026-12-11", 1.2, hm="09:50", sym="A"), ticket("2026-12-11", -1.0, hm="13:40",
                                                                                 sym="B")]}
        st = JR.day_state(doc, D)
        self.assertEqual((st["tickets"], st["losses"], st["am_won"]), (2, 1, True))

    def test_the_edge_gate(self):
        def rows(days):
            return [{"date": "2026-11-%02d" % (1 + k % days), "symbol": "S%d" % k, "model": "tjr",
                     "confirm_hm": "10:%02d" % k, "result": {"status": "win" if k % 3 else "loss",
                                                             "R": 1.5 if k % 3 else -1.0}} for k in range(30)]
        g = JR.gate({"setups": rows(10)}, "tjr")
        self.assertTrue(g["edge"], g["why"])
        self.assertFalse(g["open"])                     # TJR D27: 3 profitable paper months in a row first
        self.assertIn("TJR D27: 3 profitable paper months in a row averaging over +10R a month", g["why"])
        self.assertEqual((g["n"], g["days"]), (30, 10))
        g = JR.gate({"setups": rows(9)}, "tjr")
        self.assertFalse(g["open"])
        self.assertIn("needs 30 over 10", g["why"])
        g = JR.gate({"setups": rows(10)[:29]}, "tjr")
        self.assertFalse(g["open"])
        losing = rows(10)
        for r in losing:
            r["result"]["R"] = -0.2 if r["result"]["status"] == "loss" else 0.05
        self.assertFalse(JR.gate({"setups": losing}, "tjr")["open"])
        self.assertEqual(JR.gate({"setups": rows(10)}, "ict2022")["n"], 0)

    def test_add_updates_by_key(self):
        doc = {"setups": []}
        s = {"date": "2026-12-11", "symbol": "JD", "model": "tjr", "confirm_hm": "10:40", "entry": 26.14}
        self.assertEqual(JR.add(doc, [s]), 1)
        self.assertEqual(JR.add(doc, [dict(s, entry=26.15)]), 0)
        self.assertEqual(doc["setups"][0]["entry"], 26.15)


class LimitAlerts(unittest.TestCase):
    """A limit plan's rules: place after the heads-up, the fill, the cancel, the hold limit, flat by."""

    def plan(self):
        s = setup(symbol="JD", entry=26.14, stop=26.06, tp1=26.22, target=26.32, live_hm="10:45",
                  expire_hm="11:00", rr=2.25, risk=0.08)
        return M.plan_of(s, M.settings())

    def rules(self):
        return A.rules_from_plan(self.plan())

    def test_the_rules(self):
        r = dict((x["id"], x) for x in self.rules())
        self.assertEqual(r["jd-place"]["at"], "10:45")
        self.assertEqual((r["jd-plan-fill"]["type"], r["jd-plan-fill"]["price"], r["jd-plan-fill"]["after"]),
                         ("fill_below", 26.14, "jd-place"))
        self.assertEqual((r["jd-cancel-warning"]["at"], r["jd-cancel-warning"]["unless"]), ("10:55", "jd-plan-fill"))
        self.assertEqual((r["jd-cancel"]["at"], r["jd-cancel"]["order"]), ("11:00", "buy limit"))
        self.assertEqual(r["jd-hold-warning"]["after_min"], 115)
        self.assertEqual(r["jd-hold"]["after_min"], 120)
        self.assertEqual(r["jd-flat-by-warning"]["at"], "15:45")
        self.assertNotIn("jd-plan-ladder-50", r)                       # TJR: no ICT ladder
        for x in r.values():
            self.assertEqual(x["date"], D.isoformat())
        s = setup(symbol="JD", model="ict2022", entry=26.14, stop=26.06, tp1=26.22, target=26.32, live_hm="10:45",
                  expire_hm="11:00", rr=2.25, risk=0.08)
        ict = dict((x["id"], x) for x in A.rules_from_plan(M.plan_of(s, M.settings())))
        self.assertEqual(ict["jd-plan-ladder-50"]["price"], 26.23)

    def test_they_ring_in_order(self):
        rules = self.rules()
        state = {}

        def at(hhmm, price):
            nonlocal state
            now = E.et_to_utc(datetime.datetime.combine(D, datetime.datetime.strptime(hhmm, "%H:%M").time()))
            rings, state = A.evaluate(rules, {"JD": {"price": price}}, A.market_status(now), state, now)
            return [x["id"] for x in rings]

        self.assertEqual(at("10:44", 26.10), [])                       # under the limit, but not placed yet
        self.assertEqual(at("10:45", 26.20), ["jd-place"])
        self.assertEqual(at("10:47", 26.13), ["jd-plan-fill"])
        self.assertEqual(at("10:55", 26.18), [])                       # filled: no cancel warning
        self.assertEqual(at("11:00", 26.18), [])
        self.assertEqual(at("12:41", 26.20), [])
        self.assertEqual(at("12:42", 26.20), ["jd-hold-warning"])      # 115 minutes after the fill
        self.assertEqual(at("12:47", 26.20), ["jd-hold"])

    def test_an_unfilled_limit_is_cancelled(self):
        rules = self.rules()
        state = {}
        out = []
        for hhmm in ("10:45", "10:55", "11:00"):
            now = E.et_to_utc(datetime.datetime.combine(D, datetime.datetime.strptime(hhmm, "%H:%M").time()))
            rings, state = A.evaluate(rules, {"JD": {"price": 26.25}}, A.market_status(now), state, now)
            out += [(x["id"], x["message"]) for x in rings]
        self.assertEqual([x[0] for x in out], ["jd-place", "jd-cancel-warning", "jd-cancel"])
        self.assertIn("CANCEL it now", out[2][1])
        self.assertIn("buy limit", out[2][1])


HALTS = """<?xml version="1.0" encoding="utf-8"?>
<rss xmlns:ndaq="http://www.nasdaqtrader.com/" version="2.0"><channel><title>NASDAQTrader.com</title>
<item><title>ABCD</title><ndaq:HaltDate>12/11/2026</ndaq:HaltDate><ndaq:HaltTime>10:02:11.512</ndaq:HaltTime>
<ndaq:IssueSymbol>ABCD</ndaq:IssueSymbol><ndaq:ReasonCode>LUDP</ndaq:ReasonCode>
<ndaq:ResumptionTradeTime>10:07:11</ndaq:ResumptionTradeTime></item>
<item><title>WXYZ</title><ndaq:HaltDate>12/11/2026</ndaq:HaltDate><ndaq:HaltTime>11:30:00</ndaq:HaltTime>
<ndaq:IssueSymbol>WXYZ</ndaq:IssueSymbol><ndaq:ReasonCode>T1</ndaq:ReasonCode>
<ndaq:ResumptionTradeTime></ndaq:ResumptionTradeTime></item>
<item><title>BRK/B</title><ndaq:HaltDate>12/10/2026</ndaq:HaltDate><ndaq:HaltTime>09:45:00</ndaq:HaltTime>
<ndaq:IssueSymbol>BRK/B</ndaq:IssueSymbol><ndaq:ReasonCode>M1</ndaq:ReasonCode>
<ndaq:ResumptionTradeTime>09:50:00</ndaq:ResumptionTradeTime></item>
</channel></rss>"""


class LimitPrices(unittest.TestCase):
    """A ticket's prices on the US price grid, and a resting limit cancelled before a news blackout (TJR D19)."""

    def ctx(self, blackouts=()):
        return {"step": 1, "bars": bars_from([FLAT] * 400), "symbol": "TEST", "day": D, "market": {},
                "news": {"blackouts": list(blackouts)} if blackouts else {}, "map": {"levels": {}},
                "bias": {"bias": "bullish", "why": ["the daily broke up"]}}

    def test_targets_are_floored_to_the_tick(self):
        # a sell limit at or under the level, so it fills when the level trades: 10.1075 -> 10.10, not 10.11
        s = M.make(self.ctx(), "tjr", "model 3", 10, 10.0, 9.9, {"tp1": 10.1075, "target": 10.3349}, ["sweep"],
                   [("x", "one")], M.settings())
        self.assertEqual((s["tp1"], s["target"], s["rr"]), (10.1, 10.33, 3.3))

    def test_the_ladder_is_on_the_grid(self):
        self.assertEqual(M.on_grid(379.6049, 373.36), 379.6)
        self.assertEqual(M.on_grid(370.8325, 373.36, down=True), 370.83)          # a stop rounds down
        self.assertEqual(M.on_grid(370.83, 373.36, down=True), 370.83)
        self.assertEqual((M.on_grid(0.12346, 0.5), M.on_grid(0.12346, 0.5, down=True)), (0.1235, 0.1234))

    def test_a_limit_is_cancelled_before_a_news_blackout(self):
        st = M.settings()
        self.assertEqual(M.expire_index(self.ctx(), "tjr", 10, st), 45)          # live 09:46, 30 minutes
        c = self.ctx([("10:00", "10:30", "ISM Services PMI at 10:00")])
        self.assertEqual(M.expire_index(c, "tjr", 10, st), 29)                     # gone at 10:00, not 10:16
        self.assertEqual(M.expire_index(c, "tjr", 70, st), 89)                     # after it: to 11:00 as usual
        s = M.make(c, "tjr", "model 3", 10, 10.0, 9.9, {"target": 10.33}, ["sweep"], [("x", "one")], st)
        self.assertEqual((s["live_hm"], s["expire_hm"]), ("09:46", "10:00"))
        s = M.make(c, "tjr", "model 3", 25, 10.0, 9.9, {"target": 10.33}, ["sweep"], [("x", "one")], st)
        self.assertEqual(s["why_not"], "no time: the limit would go live at 17:01 Cairo (10:01 ET), when its window "
                                       "or the last entry time has passed or a news blackout has started")


class Universe(unittest.TestCase):
    def test_halts(self):
        rows = E.parse_halts(HALTS)
        self.assertEqual([r["symbol"] for r in rows], ["ABCD", "WXYZ", "BRK.B"])
        self.assertEqual((rows[0]["time"], rows[0]["why"]), ("10:02:11", "a volatility pause (limit up-limit down)"))
        self.assertEqual(rows[2]["why"], "reason code M1")
        now = E.et_to_utc(datetime.datetime(2026, 12, 11, 12, 0))
        today = E.halts_today(now, HALTS)
        self.assertEqual(sorted(today), ["ABCD", "WXYZ"])
        self.assertFalse(E.halted_now(today["ABCD"]))
        self.assertTrue(E.halted_now(today["WXYZ"]))

    def test_day_tradable(self):
        def row(**kw):
            r = {"type": "stock", "typespecs": ["common"], "close": 20.0, "average_volume_10d_calc": 2e6}
            r.update(kw)
            return P.day_tradable(r, 5.0, 20e6)
        self.assertIsNone(row())
        self.assertIsNone(row(type="dr"))
        self.assertEqual(row(typespecs=["preferred"]), "a preferred, not a common stock")
        self.assertEqual(row(type="fund"), "not a stock (fund)")
        self.assertEqual(row(close=4.0), "under $5")
        self.assertIn("under $20 million", row(average_volume_10d_calc=5e5))

    def test_the_watchlist_takes_red_ranges_too(self):
        cands = [{"symbol": "A", "rvol": 3.0, "why_not": "the opening range is red (long only)"},
                 {"symbol": "B", "rvol": 5.0, "why_not": None},
                 {"symbol": "C", "rvol": 9.0, "why_not": "thin (under $20M a day)"},
                 {"symbol": "D", "rvol": 1.2, "why_not": None},
                 {"symbol": "E", "rvol": 4.0, "why_not": None},
                 {"symbol": "F", "rvol": 2.5, "why_not": None},
                 {"symbol": "G", "rvol": None, "why_not": "not enough history for its relative volume"},
                 {"symbol": "H", "rvol": 1.6, "why_not": "relative volume 1.60x under 2.00x"}]
        wl = P.watchlist(cands, 10, 1.5, halted={"F"}, earnings={"E": "today"})
        self.assertEqual([c["symbol"] for c in wl], ["B", "A", "H"])
        self.assertEqual([c["symbol"] for c in P.watchlist(cands, 1, 1.5)], ["B"])


class Backtester(unittest.TestCase):
    def test_the_models_on_the_saved_day(self):
        w = workdir()
        out_json = os.path.join(w, "mt.json")
        code, out = run("nasdaq-data", "modeltest", ["--offline", DAY, "--interval", "5m", "--write", out_json,
                                                     "--config", os.path.join(w, "none.json")], w)
        self.assertEqual(code, 0, out)
        self.assertIn("5 stocks, 24 sessions of 5m bars (2026-11-03 to 2026-12-07)", out)
        self.assertIn("Setups found:", out)
        self.assertIn("day.py's tickets", out)
        with open(out_json) as fh:
            doc = json.load(fh)
        self.assertEqual((doc["created_by"], doc["interval"], doc["stocks"]), ("nasdaq-data modeltest.py", "5m", 5))
        self.assertEqual(sorted(doc["models"]), sorted(M.MODELS))
        self.assertTrue(doc["rows"])


class Playbook(unittest.TestCase):
    def pb(self, *args):
        code, out = run("nasdaq-playbook", "playbook", list(args), workdir())
        self.assertEqual(code, 0, out)
        return out

    def test_an_fomc_day_is_for_study(self):
        out = self.pb("today", "--date", "2026-12-09")
        self.assertIn("Wed 2026-12-09: NO TRADING: study only", out)
        self.assertIn("21:00 Cairo (14:00 ET)", out)
        self.assertRegex(out, r"ICT PM +20:30 Cairo \(13:30 ET\) to 22:30 Cairo \(15:30 ET\)")

    def test_an_early_close(self):
        out = self.pb("today", "--date", "2026-12-24")
        self.assertIn("none today (early close)", out)
        self.assertRegex(out, r"flat by +19:50 Cairo \(12:50 ET\)")

    def test_a_weekend(self):
        self.assertIn("the US market is closed", self.pb("today", "--date", "2026-12-12"))

    def test_the_checklist_and_the_gate(self):
        out = self.pb("checklist", "--date", "2026-12-09")
        self.assertEqual(sum(1 for ln in out.splitlines() if "[ ]" in ln), 20)
        self.assertIn("tool: STUDY day", out)
        out = self.pb("gate")
        self.assertEqual(sum(1 for ln in out.splitlines() if ln.strip()[:2] in ("1.", "2.", "3.", "4.")), 4)

    def test_rules_by_word(self):
        out = self.pb("rules", "rattlesnake")
        self.assertIn("== ", out)
        self.assertIn("Rattlesnake", out)
        self.assertIn("Nothing in the playbook mentions", self.pb("rules", "zzzqqq"))

    def test_why_by_word(self):
        # UNDERSTANDING.md: the paragraphs about one idea under their headings, a lead-in with its list
        out = self.pb("why", "adverse")
        self.assertIn("== 8. Why the risk rules are what they are", out)
        self.assertIn("lost 3.7R", out)
        out = self.pb("why", "smt")                  # a heading that matches brings its whole section
        self.assertIn("=== SMT", out)
        self.assertIn("the stronger one is being accumulated", out)
        self.assertNotIn("= Understanding the guide", out)
        self.assertIn("Nothing in UNDERSTANDING.md mentions", self.pb("why", "zzzqqq"))
        self.assertIn("## 13. Lessons from this tool's own days", self.pb("why"))


class Understanding(unittest.TestCase):
    """UNDERSTANDING.md quotes the code's own numbers and the backtest: it must not drift from them."""

    def setUp(self):
        with open(os.path.join(PACK, "nasdaq-playbook", "UNDERSTANDING.md"), encoding="utf-8") as fh:
            self.text = " ".join(fh.read().split())

    def test_the_numbers_are_the_codes(self):
        B = load("nasdaq-data", "bias")
        st = M.DEFAULTS
        self.assertEqual((B.PM_MIN_BARS, B.PM_MIN_VOLUME), (5, 1000))
        self.assertIn("needs at least 5 pre-market bars and 1,000 shares", self.text)
        self.assertEqual(M.OPEN_LATE_MIN, 15)
        self.assertIn("first 15 minutes", self.text)
        self.assertEqual(st.get("max_cost_r"), 0.25)
        self.assertIn("costs may eat at most 0.25R", self.text)
        self.assertEqual(st.get("min_rr"), {"ict2022": 2.0, "tjr": 1.5, "werlein": 2.0, "powell10": 4.0})
        self.assertIn("2 for ICT and Werlein, 1.5 for TJR, 4 for Powell", self.text)

    def test_the_backtest_is_the_readmes(self):
        with open(os.path.join(PACK, "README.md"), encoding="utf-8") as fh:
            readme = " ".join(fh.read().split())
        for fact in ("3,236", "1,045", "lost 3.7R", "8 sent", "-7.1R"):
            self.assertIn(fact, readme)
        for fact in ("3,236 setups", "1,045 of 3,236", "lost 3.7R", "8 tickets", "no evidence of an edge", "-7.1R"):
            self.assertIn(fact, self.text)

    def test_understanding_only_adds_care(self):
        line = "understanding may only make a decision more careful, never less"
        self.assertIn(line, self.text.lower())
        for rel in (("nasdaq-playbook", "SKILL.md"), ("nasdaq-data", "app-skill.md")):
            with open(os.path.join(PACK, *rel), encoding="utf-8") as fh:
                doc = " ".join(fh.read().split()).lower()
            self.assertIn("understanding.md", doc, rel)
            self.assertIn("more careful, never less", doc, rel)


if __name__ == "__main__":
    unittest.main()
