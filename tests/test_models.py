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
CK = load("nasdaq-risk", "check")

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
        self.assertEqual(ev[2]["stop"], 9.92)            # 25% closer (9.925), on the grid as the ticket says it
        self.assertEqual(ev[3]["stop"], 10.0)                          # breakeven
        self.assertEqual(res["status"], "be")

    def test_the_ladder_walks_at_the_tickets_prices(self):
        # ICT 100.00 / 99.69 / 101.01: the ticket says halfway at 100.50, the stop to 99.76, breakeven at 100.76
        # (ASTRA-08). A high of exactly 100.50 moves the stop to 99.76 in the walk and its alert (the raw ladder
        # waited for 100.505 and said 99.7675); the paper short is its mirror around 200
        flat = (100.05, 100.06, 100.04, 100.05)
        rows = [flat] * 6 + [(100.02, 100.03, 99.99, 100.01), (100.1, 100.5, 100.05, 100.4), flat,
                             (100.4, 100.76, 100.35, 100.7), flat]
        for side in ("long", "short"):
            s = setup(model="ict2022", entry=100.0, stop=99.69, tp1=None, target=101.01, risk=0.31, rr=3.25)
            bars = bars_from(rows)
            if side == "short":
                s = dict(s, side="short", pivot=200.0, stop=100.31, target=98.99)
                bars = M.mirror_bars(bars, 200.0)
            lad = M.plan_of(s, self.st)["ladder"]
            res, ev = M.walk(s, bars, self.st, FLAT_I)
            self.assertEqual(kinds(ev), ["place", "fill", "lad50", "lad75"], side)
            want = (99.5, 100.24, 99.24) if side == "short" else (100.5, 99.76, 100.76)
            self.assertEqual((lad["50"], lad["stop_at_50"], lad["75"]), want, side)
            self.assertEqual(ev[2]["i"], 7, side)                     # the bar whose high (low) touched 100.50 (99.50)
            self.assertEqual(ev[2]["stop"], lad["stop_at_50"], side)
            self.assertEqual(ev[3]["stop"], 100.0, side)              # breakeven at the "75" price
            _, msg, _ = M.event_text(s, ev[2], 10, D, self.st)
            self.assertIn("move the stop %s to $%.2f" % ("down" if side == "short" else "up", want[1]), msg)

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

    def mk(self, c, model, entry, stop, target):
        """make() on the chart (c has no "mirror") or on its mirror (then unmirrored): the ticket the user sees."""
        s = M.make(c, model, "t", 10, entry, stop, {"target": target}, ["sweep"], [("x", "one")], M.settings())
        return M.unmirror(s, c) if c.get("mirror") else s

    def test_the_rr_gate_reads_the_ticket_prices(self):
        # 100.00 / 97.49 / 105.01 pays 1.996R: the 2-decimal display (2.0) must not pass a 1:2 minimum
        for c in (self.ctx(), dict(self.ctx(), mirror=200.0)):
            s = self.mk(c, "ict2022", 100.0, 97.494, 105.012)
            if c.get("mirror"):
                self.assertEqual((s["entry"], s["stop"], s["target"]), (100.0, 102.51, 94.99))
            else:
                self.assertEqual((s["entry"], s["stop"], s["target"]), (100.0, 97.49, 105.01))
            self.assertIn("rr", s["fails"])
            self.assertIn("reward-to-risk 1:1.99 under 1:2", s["why_not"])
        s = self.mk(self.ctx(), "ict2022", 100.0, 97.5, 105.0)               # exactly 1:2 passes
        self.assertNotIn("rr", s["fails"])
        s = self.mk(self.ctx(), "tjr", 100.0, 97.994, 103.012)               # 1.4975R under TJR's 1:1.5
        self.assertIn("rr", s["fails"])

    def test_the_risk_check_compares_the_exact_ratio(self):
        # nasdaq-risk: 100.00 / 97.50 / 104.99 pays 499 / 250 = 1.996R: refused under a 1:2 minimum, said as 1.99
        # (a rounded 2.00 used to pass); exactly 1:2 still passes
        order = {"symbol": "TEST", "side": "buy", "qty": "1", "type": "limit", "time_in_force": "day",
                 "limit_price": "100.00", "order_class": "bracket", "take_profit_limit_price": "104.99",
                 "stop_loss_stop_price": "97.50"}
        cfg = {"budget": 25000, "min_reward_risk": 2, "earnings_blackout": False}
        now = E.et_to_utc(datetime.datetime(2026, 12, 7, 10, 0))
        r = CK.check([order], cfg, now=now, today="2026-12-07")["results"][0]
        self.assertEqual(r["verdict"], "BLOCK")
        self.assertEqual(r["reasons"], ["reward:risk: 1.99 (target 104.99, entry 100.00, stop 97.50) is under your "
                                        "minimum 2"])
        r = CK.check([dict(order, take_profit_limit_price="105.00")], cfg, now=now, today="2026-12-07")["results"][0]
        self.assertEqual((r["verdict"], r["reasons"]), ("PASS", []))

    def test_the_ict_limit_keeps_a_half_tick_tolerance(self):
        # ASTRA-06, kept on purpose (PLAYBOOK Ep25): the limit at the leg's 50% is rounded to the nearest cent, so it
        # can sit up to half a tick past it (above for a long, below for a paper short), never more
        TM = load("nasdaq-timemachine", "timemachine")
        now = datetime.datetime(2026, 12, 12)
        past = {"long": [], "short": []}
        for sym in ("CDNA", "MGNI"):
            h = TM.load(sym, "5m", DAY)
            for dy in TM.replay(sym, h, {}, ["ict2022"], TM.sessions(h["fine"], now), now):
                for x in dy["setups"]:
                    s = x["setup"]
                    if any("two-stage" in t for t in s["setup"]):
                        continue                    # its 50% is the second stage's, not the whole leg's
                    eq = sum(s["leg"]) / 2.0
                    side = s.get("side") or "long"
                    gap = (s["entry"] - eq) if side == "long" else (eq - s["entry"])
                    past[side].append(gap / M.I.tick(s["entry"]))
        for side in ("long", "short"):
            self.assertTrue(past[side], side)
            self.assertLessEqual(max(past[side]), 0.5 + 1e-6, side)
            self.assertGreater(max(past[side]), 0, side)          # the tolerance is in use, within half a tick
        with open(os.path.join(PACK, "nasdaq-playbook", "PLAYBOOK.md"), encoding="utf-8") as fh:
            text = fh.read()
        ep25 = [ln for ln in text.splitlines() if "shorts fill at or above 50%, longs at or below" in ln]
        self.assertEqual(len(ep25), 1)
        self.assertIn("[TOOL] the limit is rounded to the nearest cent (the price grid), so it can sit up to half a "
                      "tick past the 50%", ep25[0])

    def test_the_playbooks_tjr_stop_is_the_tools(self):
        # D38: a spread buffer of about 4 ticks under the sweep (tjr_buffer_ticks), as models.tjr places it
        with open(os.path.join(PACK, "nasdaq-playbook", "PLAYBOOK.md"), encoding="utf-8") as fh:
            rows = [ln for ln in fh.read().splitlines() if ln.startswith("| Stop |") and "(D38)" in ln]
        self.assertEqual(len(rows), 1)
        self.assertIn("| Stop | under the sweep less a %d-tick spread buffer (D38);" % M.DEFAULTS["tjr_buffer_ticks"],
                      rows[0])

    def test_tp1_pays_its_minimum_on_the_ticket_prices(self):
        # TJR 5.395 / 5.3525: the ticket is 5.40 / 5.35, so a TP1 floored to 5.43 pays 0.6R, not the 1R minimum
        st = M.settings()
        for side in ("long", "short"):
            bars = bars_from([(5.38, 5.385, 5.375, 5.38)] * 60)
            c = {"step": 1, "bars": bars, "swings": M.I.swings(bars), "symbol": "TEST", "day": D, "market": {},
                 "news": {}, "map": {"levels": {"PDH": 5.4375, "PWH": 5.48},
                                     "draws": {"above": [(5.60, "a daily draw")], "below": [], "zones_below": [],
                                               "zones_above": []}},
                 "bias": {"bias": "bullish", "why": ["the daily broke up"]}}
            if side == "short":
                c["mirror"] = 10.76
            tps = M.pick_targets(c, "tjr", 50, 5.395, 5.3525, st)
            s = M.make(c, "tjr", "t", 50, 5.395, 5.3525, tps, ["sweep"], [("x", "one")], st)
            if side == "short":
                s = M.unmirror(s, c)
            if s["tp1"] is not None:
                got = abs(s["tp1"] - s["entry"]) / abs(s["entry"] - s["stop"])
                self.assertGreaterEqual(got, float(st["tp1_min_r"]["tjr"]) - 1e-9, side)

    def test_tp1_is_not_lost_to_a_level_a_cent_away(self):
        # ICT 10.00 / 9.96: yesterday's high 10.039 floors to 10.03 on the ticket (0.75R, under 0.8R); the pre-market
        # high 10.04 beside it pays 1R and is TP1, though the cent dedup of the levels keeps 10.039 only (the short:
        # the same on its mirror)
        st = M.settings()
        for mirror in (None, 20.0):
            bars = bars_from([(9.99, 9.995, 9.985, 9.99)] * 60)
            c = {"step": 1, "bars": bars, "swings": M.I.swings(bars), "symbol": "TEST", "day": D, "market": {},
                 "news": {}, "map": {"levels": {"PDH": 10.039, "PMH": 10.04},
                                     "draws": {"above": [(10.12, "a daily draw")], "below": [], "zones_below": [],
                                               "zones_above": []}},
                 "bias": {"bias": "bullish", "why": ["the daily broke up"]}}
            if mirror:
                c["mirror"] = mirror
            tps = M.pick_targets(c, "ict2022", 50, 10.0, 9.96, st)
            self.assertEqual((tps["tp1"], tps["tp1_label"], tps["target"]), (10.04, "the pre-market high", 10.12))
            s = M.make(c, "ict2022", "t", 50, 10.0, 9.96, tps, ["sweep"], [("x", "one")], st)
            s = M.unmirror(s, c) if mirror else s
            self.assertEqual((s["entry"], s["stop"], s["tp1"]), (10.0, 10.04, 9.96) if mirror else (10.0, 9.96, 10.04))

    def test_the_rr_text_reads_the_ticket_ratio(self):
        # 100.00 / 99.00 / 101.99 pays exactly 1:1.99 (1.98999... in binary): rejected under 1:2, and it reads 1:1.99
        for c in (self.ctx(), dict(self.ctx(), mirror=200.0)):
            s = self.mk(c, "ict2022", 100.0, 99.004, 101.994)
            self.assertEqual(s["rr"], 1.99)
            self.assertIn("rr", s["fails"])
            self.assertIn("reward-to-risk 1:1.99 under 1:2", s["why_not"])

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
