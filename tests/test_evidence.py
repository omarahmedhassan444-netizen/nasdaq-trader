"""The evidence tools: what each rule saved or cost, the gate's pace, the broker's fees, the size the budget
allows, the live spread on a ticket and the candle archive that lets the backtest grow past a dozen sessions."""

import contextlib
import datetime
import io
import json
import os
import unittest

from _load import DAY, load, run, workdir

E = load("nasdaq-data", "us_data")
M = load("nasdaq-data", "models")
JR = load("nasdaq-data", "journal")
MT = load("nasdaq-data", "modeltest")
DY = load("nasdaq-data", "day")
SZ = load("nasdaq-budget", "size")

COSTS = {"fee_pct": 0.003, "slippage_pct": 0.05}
SMALL = dict(COSTS, budget=2000, cash_buffer_pct=0, max_position_pct=100, max_order_usd=2000,
             max_loss_per_trade_usd=50)


BIAS = "the daily bias is bearish"
COST = "a stop too tight for a stock's costs: fees and the slippage of a stop exit would cost 0.48R"


def blocked(fails, status, r=None, k=0, why=BIAS):
    return {"date": "2026-12-%02d" % (1 + k % 5), "symbol": "S%d" % k, "model": "tjr", "confirm_hm": "10:%02d" % k,
            "why_not": why, "fails": fails, "result": {"status": status, "R": r}}


def minute_bars(day, n, start="09:30", price=10.0):
    h, m = (int(x) for x in start.split(":"))
    t0 = E.et_to_utc(datetime.datetime.combine(day, datetime.time(h, m)))
    return [{"t": E.ts_of(t0) + 60 * k, "o": price + k, "h": price + k + 0.5, "l": price + k - 0.5,
             "c": price + k + 0.25, "v": 100} for k in range(n)]


class RuleReport(unittest.TestCase):
    def test_every_reason_the_models_give_has_its_rule(self):
        reasons = {
            "a stop too tight for a stock's costs: fees and the slippage of a stop exit would cost 0.48R": "costs",
            "outside the model's window": "window",
            "no daily bias (neutral): no trade (ICT Ep40; Werlein: I don't know = risk-off)": "bias",
            "the daily bias is bearish": "bias",
            "no manipulation: the raid did not come under the 11:00 Cairo (04:00 ET) pre-market open": "manipulation",
            "reward-to-risk 1:1.4 under 1:1.5": "rr",
            "a messy chart (efficiency 0.17, overlap 77%): the Rattlesnake Rule, back away (ICT Ep19)": "chop",
            "relative equal lows were swept, but the daily chart draws to the deeper daily bullish FVG": "deeper_draw",
            "no time: the limit would go live at 18:05 Cairo (11:05 ET)": "no_time",
            "a 15-minute FVG was disrespected and regained today: close the laptop (Powell)": "fvg_regained",
            "the rejection block swept no liquidity (Powell: an RB is valid only when it sweeps liquidity)":
                "rb_sweep",
            "the 4H's last break of structure was DOWN through 102.09: the 4H conflicts with the daily": "h4",
            "price rallied straight off the 11:00 Cairo (04:00 ET) pre-market open 33.30": "no_wick",
        }
        for why, key in reasons.items():
            self.assertEqual(M.rule_of(why)[0], key, why)
            self.assertIn(key, M.RULE_LABEL)
        self.assertEqual(M.rule_of("something new"), ("other", "something new"))

    def test_what_a_rule_saved_or_cost(self):
        rows = [blocked(["bias"], "loss", -1.0, 0), blocked(["bias"], "loss", -1.0, 1), blocked(["bias"], "win", 1.5, 2),
                blocked(["bias"], "missed", None, 3), blocked(["costs"], "win", 2.0, 4, why=COST),
                blocked(["bias", "costs"], "loss", -1.0, 5),
                {"date": "2026-12-01", "symbol": "OLD", "model": "tjr", "confirm_hm": "11:00",
                 "why_not": "outside the model's window", "result": {"status": "late", "R": None}},
                dict(blocked([], "win", 1.0, 6), why_not=None)]          # a setup that passed: not in the report
        text = "\n".join(JR.rule_report(rows))
        self.assertIn("first rule broken", text)
        self.assertRegex(text, r"no daily bias on its side.*alone +4: 3 would have filled \(1 won, 2 lost: -0\.5R\) "
                               r"\[missed 1\]  -> it saved 0\.5R \(3 trades: too few to tell\)")
        self.assertRegex(text, r"too tight for the costs.*alone +1: 1 would have filled \(1 won, 0 lost: \+2\.0R\)"
                               r"  -> it cost 2\.0R \(1 trade: too few to tell\)")
        self.assertIn("In all, the setups stopped by one rule alone would have made +1.5R (4 trades: too few to "
                      "tell): no verdict on the rules yet: keep them all.", text)
        self.assertRegex(text, r"no daily bias on its side[^\n]*first rule broken +5")
        self.assertIn("1 more broke two or more rules", text)
        self.assertIn("1 older setups recorded only the first rule they broke", text)
        self.assertIn("never on a day (TJR D41)", text)
        self.assertEqual(JR.rule_report([dict(blocked([], "win", 1.0), why_not=None)]), [])

    def test_a_rules_record_says_how_sure_it_is(self):
        self.assertEqual(JR.noise([]), ("", False))
        self.assertEqual(JR.noise([-1.0] * 9), (" (9 trades: too few to tell)", False))
        mixed = [1.5, -1.0] * 10                       # +0.25R a trade, give or take 0.29: luck could do that
        self.assertEqual(JR.noise(mixed), (" (+0.25R a trade, give or take 0.29: inside the noise)", False))
        steady = [-1.0] * 16 + [1.0] * 4               # -0.60R a trade, give or take 0.18: more than luck
        self.assertEqual(JR.noise(steady), (" (-0.60R a trade, give or take 0.18)", True))
        rows = [blocked(["bias"], "loss", -1.0, k) for k in range(16)] + [
            blocked(["bias"], "win", 1.0, 16 + k) for k in range(4)]
        text = "\n".join(JR.rule_report(rows))
        self.assertIn("-> it saved 12.0R (-0.60R a trade, give or take 0.18)", text)
        self.assertIn("would have made -12.0R (-0.60R a trade, give or take 0.18): the rules kept you out of losers",
                      text)
        rows = [blocked(["bias"], "win" if k % 2 else "loss", 1.5 if k % 2 else -1.0, k) for k in range(20)]
        self.assertIn("(+0.25R a trade, give or take 0.29: inside the noise): no verdict on the rules yet: keep them "
                      "all", "\n".join(JR.rule_report(rows)))

    def test_the_gates_pace(self):
        self.assertEqual(JR.pace(30, 40), "30 filled trades: enough to judge")
        self.assertEqual(JR.pace(0, 0), "no sessions journaled yet")
        self.assertIn("no filled trade in 2 sessions yet", JR.pace(0, 2))
        self.assertEqual(JR.pace(3, 13), "3 filled in 13 sessions: at that pace 27 more need about 117 more sessions "
                                         "(about 6 months)")
        self.assertIn("about 580 more sessions (about 2.3 years)", JR.pace(1, 20))

    def test_the_journal_rules_command(self):
        w = workdir()
        doc = {"setups": [blocked(["bias"], "loss", -1.0, 0, why="the daily bias is bearish")]}
        with open(os.path.join(w, "journal-models.json"), "w") as fh:
            json.dump(doc, fh)
        code, out = run("nasdaq-data", "journal", ["rules", "--journal", os.path.join(w, "journal-models.json")], w)
        self.assertEqual(code, 0, out)
        self.assertIn("no daily bias on its side (TJR D34, D44; ICT Ep40)", out)
        self.assertIn("it saved 1.0R", out)


class Costs(unittest.TestCase):
    def test_the_models_read_the_configs_fees(self):
        st = M.settings(dict(COSTS, fee_pct=0.01, commission_per_share=0.005, commission_per_order=1.0))
        self.assertEqual((st["fee_pct"], st["commission_per_share"], st["commission_per_order"]), (0.01, 0.005, 1.0))
        base = M.cost_r(100.0, 0.5, M.settings(COSTS))
        self.assertAlmostEqual(M.cost_r(100.0, 0.5, st), base + (2 * 0.01 - 2 * 0.003) / 100 * 100 / 0.5
                               + 2 * 0.005 / 0.5)
        self.assertEqual(M.order_fee_r(M.settings(COSTS), 20, 0.42), 0.0)
        self.assertAlmostEqual(M.order_fee_r(st, 20, 0.42), 2.0 / 8.4)        # $2 on an $8.40 risk: 0.24R

    def test_a_filled_r_pays_the_fee_per_order_once(self):
        st = M.settings(dict(COSTS, commission_per_order=1.0))
        walked = {"status": "loss", "R": -1.05, "fill_i": 3, "fill_hm": "10:05"}         # walk's own result
        net = M.with_order_fee(walked, st, 20, 0.42)
        self.assertEqual((net["R"], net["fee_r"], net["qty"]), (-1.288, 0.238, 20))     # $2 on $8.40 at risk
        self.assertEqual(walked["R"], -1.05)                                              # the walk's copy stays
        self.assertIs(M.with_order_fee(net, st, 20, 0.42), net)                          # never twice
        row = {"status": "win", "R": 2.0, "fill_hm": "10:05", "exit_hm": "10:40"}       # a journal row's result
        self.assertEqual(M.with_order_fee(row, st, 20, 0.42)["R"], 1.762)
        unfilled = {"status": "no fill", "R": 0.0, "fill_i": None, "fill_hm": None}
        self.assertIs(M.with_order_fee(unfilled, st, 20, 0.42), unfilled)
        self.assertIs(M.with_order_fee(walked, M.settings(COSTS), 20, 0.42), walked)    # no fee per order
        self.assertIs(M.with_order_fee(walked, st, 0, 0.42), walked)                     # no whole share

    def mrow(self, hm, status, r, exit_hm, side="long"):
        """A journal row the backtest replays (journal.row): a TJR A setup risking $0.50 a share at $20."""
        return {"date": "2026-12-07", "symbol": "S" + hm.replace(":", ""), "model": "tjr", "confirm_hm": hm,
                "expire_hm": exit_hm, "grade": "A", "rr": 2.0, "why_not": None, "study": False, "focus": True,
                "entry": 20.0, "stop": 19.5 if side == "long" else 20.5, "risk": 0.5, "side": side, "notes": [],
                "result": {"status": status, "R": r, "fill_hm": hm, "exit_hm": exit_hm}}

    def test_the_backtests_tickets_count_r_after_the_fee_per_order(self):
        cfg = dict(SMALL, trades_per_day=3, max_trades_per_day=3)
        for side in ("long", "short"):
            rows = [self.mrow("09:50", "time", 0.03, "10:00", side), self.mrow("10:10", "loss", -1.0, "10:20", side),
                    self.mrow("10:30", "win", 2.0, "10:50", side)]
            tk, skipped = MT.tickets(rows, cfg)                          # no fee per order: nothing changes
            self.assertEqual([(t["qty"], t["R"], t["fee_r"], t["wanted"], t["usd"]) for t in tk],
                             [(97, 0.03, 0.0, 50.0, 1.45), (97, -1.0, 0.0, 50.0, -48.5), (48, 2.0, 0.0, 25.0, 48.0)],
                             side)
            self.assertEqual(skipped, [], side)
            fee = dict(cfg, commission_per_order=1.0)
            tk, skipped = MT.tickets(rows, fee)
            # 93 shares risk $46.50: $2 of fees is 0.043R, so the +0.03R time exit is a -0.013R loss: the ladder
            # halves the next ticket (ICT Ep41) and two losses end the day
            self.assertEqual([(t["qty"], t["R"], t["fee_r"], t["wanted"], t["usd"]) for t in tk],
                             [(93, -0.013, 0.043, 50.0, -0.6), (45, -1.089, 0.089, 25.0, -24.5)], side)
            self.assertEqual([why for _, why in skipped], ["two losses today"], side)
            with contextlib.redirect_stdout(io.StringIO()) as said:
                out = MT.report(rows, [], 5, fee)
            self.assertEqual((out["tickets"]["n"], out["tickets"]["total_r"], out["tickets"]["usd"]), (2, -1.1, -25.1))
            self.assertIn("time      -0.01R  93 shares", said.getvalue())

    def test_the_size_your_budget_allows(self):
        p = JR.position(SMALL, 100.0, 0.42, 50)          # a 0.42% stop: the budget binds
        self.assertEqual(p, {"qty": 20, "risk_usd": 8.4, "loss_usd": 9.52, "budget_binds": True})
        p = JR.position(SMALL, 20.0, 1.5, 50)            # a wide stop: the max loss binds
        self.assertEqual(p, {"qty": 33, "risk_usd": 49.5, "loss_usd": 49.84, "budget_binds": False})
        p = JR.position(dict(SMALL, commission_per_order=1.0), 20.0, 1.5, 50)
        self.assertEqual(p, {"qty": 31, "risk_usd": 46.5, "loss_usd": 48.82, "budget_binds": False})
        self.assertEqual(JR.position(SMALL, 20.0, 0, 50)["qty"], 0)

    def plan(self, entry, stop, target):
        return {"symbol": "TEST", "order_type": "limit", "entry": entry, "stop": stop, "target": target}

    def test_the_sizer_takes_the_fee_per_order_off_the_max_loss(self):
        cfg = dict(SMALL, min_order_usd=0)
        s = SZ.size_trade(self.plan(20.0, 18.5, 25.0), cfg)
        self.assertEqual((s["qty"], s["max_loss"], s["commission_per_order"]), (33, 49.84, 0.0))
        s = SZ.size_trade(self.plan(20.0, 18.5, 25.0), dict(cfg, commission_per_order=1.0))
        self.assertEqual((s["qty"], s["max_loss"], s["costs_at_stop"]), (31, 48.82, 2.32))
        self.assertIn("$50 max loss - $2 order fees", s["limits"][0]["how"])
        text = SZ.plan_report(s, SZ.bracket_order(s))
        self.assertIn("Your broker's $1 an order is in it: $2 for the buy and the sell, whatever the shares.", text)
        s = SZ.size_trade(self.plan(20.0, 18.5, 25.0), dict(cfg, commission_per_order=30.0))
        self.assertEqual(s["qty"], 0)
        self.assertIn("uses up the $50 this ticket may lose before a single share", s["refusal"])
        with self.assertRaises(SZ.SizeError):
            SZ.size_trade(self.plan(20.0, 18.5, 25.0), dict(cfg, commission_per_order=-1))

    def test_the_sizer_says_when_the_budget_binds(self):
        cfg = dict(SMALL, max_position_pct=0, max_order_usd=0, min_order_usd=0)
        s = SZ.size_trade(self.plan(100.0, 99.58, 102.0), cfg)
        self.assertEqual((s["qty"], s["bound_by"], s["max_loss"]), (20, "cash", 9.52))
        text = SZ.plan_report(s, SZ.bracket_order(s))
        self.assertIn("Your budget binds, not the max loss: 20 shares risk $9.52 at the stop, not the $50 allowed. "
                      "That is the right size for this stop: never widen the stop to use the rest (ICT checklist 16).",
                      text)
        s = SZ.size_trade(self.plan(20.0, 18.5, 25.0), dict(cfg))
        self.assertNotIn("binds, not the max loss", SZ.plan_report(s, SZ.bracket_order(s)))


class Tickets(unittest.TestCase):
    """day.py's tickets: the broker's fee per order, the size the budget allows, the live spread."""

    def test_a_fee_per_order_can_cost_a_small_ticket_too_much(self):
        s = {"entry": 20.0, "stop": 19.9, "cost_r": 0.1}
        st = {"commission_per_order": 1.0, "max_cost_r": 0.25}
        why = DY.fee_check(s, st, 100)
        self.assertIn("your broker's $1.00 an order, on the buy and the sell, is 0.20R on 100 shares", why)
        self.assertIn("the trade starts 0.30R underwater, over the 0.25R allowed (ICT Ep24). No ticket", why)
        self.assertIsNone(DY.fee_check(s, st, 1000))
        self.assertIsNone(DY.fee_check(s, dict(st, commission_per_order=0.0), 100))

    def test_a_paper_short_pays_the_fee_too(self):
        ok, _, o = DY.short_ticket({"entry": 101.66, "stop": 102.40}, {"budget": 25000, "commission_per_order": 1.0},
                                   50.0, {"max_cost_r": 0.25, "commission_per_order": 1.0})
        self.assertTrue(ok)
        self.assertEqual((o["qty"], o["plan"]["max_loss"]), (64, 49.36))
        ok, why, _ = DY.short_ticket({"entry": 101.66, "stop": 102.40}, {"commission_per_order": 25.0}, 50.0)
        self.assertFalse(ok)
        self.assertIn("after $50.00 of order fees", why)

    def test_the_journals_r_pays_the_fee_per_order_on_its_shares(self):
        cfg = dict(SMALL, commission_per_order=1.0)
        st, day, v, blank = M.settings(cfg), datetime.date(2026, 12, 7), {"trade": True, "size": 1.0}, {"setups": []}
        res = {"status": "loss", "R": -1.05, "fill_i": 5, "fill_hm": "10:05", "exit_hm": "10:20"}
        long_ = {"model": "tjr", "entry": 20.0, "stop": 19.5, "size": 1.0, "notes": []}
        short = dict(long_, stop=20.5, side="short")             # its paper short, played on the mirror
        for s, mine in ((long_, 93), (short, 96)):
            side = s.get("side", "long")
            # a ticket: its own shares; $2 on 10 shares risking $0.50 is 0.40R
            net = DY.sized_result(s, res, st, cfg, blank, v, day, qty=10)
            self.assertEqual((net["R"], net["fee_r"], net["qty"]), (-1.45, 0.4, 10), side)
            row = JR.row(dict(s, date="2026-12-07", symbol="X", confirm_hm="10:00"), net, ticketed=True)
            self.assertEqual((row["result"]["R"], row["result"]["fee_r"], row["result"]["qty"]), (-1.45, 0.4, 10))
            # no ticket: the shares its ticket would have had ($50 at TJR's risk: 93 long as nasdaq-budget sizes it,
            # 96 short as short_ticket sizes it), then half after a loss today (the ladder, ICT Ep41)
            net = DY.sized_result(s, res, st, cfg, blank, v, day)
            self.assertEqual((net["qty"], net["R"]), (mine, round(-1.05 - 2.0 / (mine * 0.5), 3)), side)
            self.assertEqual(DY.sized_result(s, res, st, cfg, blank, v, day, today=[-1.0])["qty"], 46 if
                             side == "short" else 45, side)
            self.assertIs(DY.sized_result(s, net, st, cfg, blank, v, day), net)                  # never twice
        self.assertNotIn("fee_r", JR.row(dict(long_, date="2026-12-07", symbol="X"), res)["result"])
        # no fee per order, no fill, no whole share: the walk's R as it is
        self.assertIs(DY.sized_result(long_, res, M.settings(SMALL), SMALL, blank, v, day), res)
        unfilled = dict(res, status="no fill", R=0.0, fill_i=None, fill_hm=None)
        self.assertIs(DY.sized_result(long_, unfilled, st, cfg, blank, v, day), unfilled)
        self.assertIs(DY.sized_result(dict(long_, entry=100.0, stop=40.0), res, st, cfg, blank, v, day), res)

    def test_the_ticket_says_what_the_budget_really_risks(self):
        o = {"qty": "20", "plan": {"max_loss": 9.52}}
        note = DY.budget_note({"entry": 100.0, "stop": 99.58}, o, SMALL, 50.0)
        self.assertEqual(note, "; your budget binds, not the risk: 20 shares at $100.00 is all your $2,000.00 buys, "
                               "so you risk $9.52, not the $50.00 allowed. That is the right size for this stop: never "
                               "widen it to use the rest (ICT checklist 16)")
        o = {"qty": "1", "plan": {"max_loss": 30.0}}
        self.assertEqual(DY.budget_note({"entry": 50.0, "stop": 20.0}, o, SMALL, 50.0),
                         "; whole shares: 1 share risk $30.00 of the $50.00 allowed")
        self.assertEqual(DY.budget_note({"entry": 20.0, "stop": 18.5}, {"qty": "33", "plan": {"max_loss": 49.84}},
                                        SMALL, 50.0), "")

    def test_the_live_spread(self):
        s = {"symbol": "TEST", "entry": 20.0, "stop": 19.9}
        real = DY.E.quote
        try:
            DY.E.quote = lambda syms: {"ok": {"TEST": {"bid": 19.98, "ask": 20.02}}, "errors": {}}
            self.assertEqual(DY.spread_note(s, {"slippage_pct": 0.05}),
                             " The spread now: bid $19.98, ask $20.02, $0.04 wide (0.40R of this stop). Half of it is "
                             "more than the $0.0099 slippage the costs assume: the stop-loss can cost more than the "
                             "ticket says.")
            self.assertEqual(DY.spread_note(s, {"slippage_pct": 0.2}),
                             " The spread now: bid $19.98, ask $20.02, $0.04 wide (0.40R of this stop).")
            DY.E.quote = lambda syms: {"ok": {"TEST": {"bid": None, "ask": 20.02}}, "errors": {}}
            self.assertEqual(DY.spread_note(s, {"slippage_pct": 0.05}), "")

            def fail(syms):
                raise DY.E.USDataError("no quote")
            DY.E.quote = fail
            self.assertEqual(DY.spread_note(s, {"slippage_pct": 0.05}), "")
        finally:
            DY.E.quote = real


class Story(unittest.TestCase):
    """The day's story: before the setups for each FOCUS stock, and after the close for all of them."""

    def test_a_focus_stocks_story(self):
        daily = [{"t": 1795000000 + 86400 * k, "o": 100, "h": h, "l": lo, "c": 100, "v": 1}
                 for k, (h, lo) in enumerate([(101, 97), (100, 95), (102, 96), (104, 98), (105, 99)])]
        inf = {"daily": daily, "bias": {"bias": "bullish", "daily_bos": {"dir": "up", "level": 102.5,
                                                                         "date": "2026-12-01"},
                                        "dol": (110.0, "daily swing high 11-20")},
               "map": {"levels": {"PDL": 99.0, "PML": 99.5, "PDH": 105.0}}}
        self.assertEqual(DY.focus_story("TEST", inf),
                         "TEST: daily bias bullish (the last daily break of structure was UP through $102.50 on "
                         "2026-12-01); the draw: daily swing high 11-20 at $110.00, where a long aims (ICT Ep2); first, "
                         "the sell stops a raid takes under the opens (ICT PO3: no raid, no trade): yesterday's low "
                         "$99.00, the pre-market low $99.50; wrong if a daily close goes under $95.00, the last daily "
                         "swing low: the structure breaks DOWN and the bias is gone (TJR D34).")
        self.assertEqual(DY.focus_story("TEST", {"bias": {"bias": "neutral"}}),
                         "TEST: no daily bias, so no story to trade (ICT Ep40; TJR D44).")

    def test_the_days_story(self):
        rows = [blocked(["manipulation"], "late", None, k, why="no manipulation: the raid did not come") for k in
                range(3)] + [blocked(["window"], "missed", None, 9, why="outside the model's window"),
                             dict(blocked([], "missed", None, 10), why_not=None),
                             dict(blocked([], "late", None, 11), why_not=None),
                             dict(blocked([], "missed", None, 12), why_not=None)]
        self.assertEqual(JR.day_story(rows),
                         "The day's story: 7 setups; the chapters most often missing: no manipulation under the opens "
                         "(ICT PO3) 3, outside the model's window 1. 3 had all of it: missed (ran to the target before "
                         "the 5-minute heads-up ended: costs nothing) 2, late (back at the limit inside the heads-up: "
                         "skipped, never chased) 1.")
        self.assertEqual(JR.day_story(rows[:1]), "The day's story: 1 setup; the chapters most often missing: no "
                                                 "manipulation under the opens (ICT PO3) 1. None had the whole story, "
                                                 "so no ticket: the rules waited.")
        self.assertEqual(JR.day_story([]), "")


class Archive(unittest.TestCase):
    """The backtest's candles kept week after week: TradingView keeps the 1-minute bars for about 12 sessions."""

    def test_two_readings_merge_by_time(self):
        a = [{"t": 1, "c": 1}, {"t": 2, "c": 2}]
        b = [{"t": 2, "c": 20}, {"t": 3, "c": 3}]
        self.assertEqual(MT.merge_bars(a, b), [{"t": 1, "c": 1}, {"t": 2, "c": 20}, {"t": 3, "c": 3}])
        self.assertEqual(MT.merge_bars(None, b), b)

    def test_one_minute_bars_as_five_minute_bars(self):
        d = datetime.date(2026, 12, 11)
        five = MT.resample(minute_bars(d, 10), 300)
        self.assertEqual(len(five), 2)
        self.assertEqual((five[0]["o"], five[0]["h"], five[0]["l"], five[0]["c"], five[0]["v"]),
                         (10.0, 14.5, 9.5, 14.25, 500))
        self.assertEqual(I_et(five[1]), "09:35")
        self.assertEqual(MT.resample(five, 300), five)             # 5-minute bars stay as they are

    def test_the_days_a_stock_has_bars(self):
        bars = minute_bars(datetime.date(2026, 12, 10), 390) + minute_bars(datetime.date(2026, 12, 11), 5)
        self.assertEqual(MT.days_with_bars(bars), {datetime.date(2026, 12, 10), datetime.date(2026, 12, 11)})

    def test_the_archive_keeps_every_reading(self):
        w = workdir()
        arc = os.path.join(w, "bars")
        d1, d2, d3 = datetime.date(2026, 12, 9), datetime.date(2026, 12, 10), datetime.date(2026, 12, 11)
        first = {"AAA": minute_bars(d1, 5) + minute_bars(d2, 5)}
        self.assertEqual(MT.archive(arc, {}, {}, first, {}, {"QQQ": minute_bars(d1, 5) + minute_bars(d2, 5)}),
                         [d1, d2])
        later = {"AAA": minute_bars(d2, 5, price=20.0) + minute_bars(d3, 5)}
        self.assertEqual(MT.archive(arc, {}, {}, later, {}, {"QQQ": minute_bars(d2, 5) + minute_bars(d3, 5)}),
                         [d1, d2, d3])
        self.assertTrue(os.path.exists(os.path.join(arc, "1m", "AAA.json.gz")))
        five, daily, fine, ext, index = MT.read_saved(arc, "1m")
        self.assertEqual(len(fine["AAA"]), 15)
        self.assertEqual(MT.days_with_bars(fine["AAA"]), {d1, d2, d3})
        self.assertEqual(fine["AAA"][5]["o"], 20.0)               # a bar read twice: the later reading wins
        # a second folder, merged the same way
        other = os.path.join(w, "other")
        MT.archive(other, {}, {}, {"BBB": minute_bars(d3, 5)}, {}, {})
        fine = MT.read_saved(arc + "," + other, "1m")[2]
        self.assertEqual(sorted(fine), ["AAA", "BBB"])
        # a 5-minute test of a 1-minute archive gets 5-minute index bars
        index = MT.read_saved(arc, "5m")[4]
        self.assertEqual(len(index["QQQ"]), 3)

    def test_when_day_py_keeps_the_candles(self):
        arc = os.path.join(workdir(), "bars")
        friday, wednesday, sunday = datetime.date(2026, 12, 11), datetime.date(2026, 12, 9), datetime.date(2026, 12, 6)
        self.assertTrue(DY.archive_due(friday, arc))                # the week's last session
        self.assertTrue(DY.archive_due(wednesday, arc))             # an empty archive: start it
        self.assertFalse(DY.archive_due(sunday, arc))               # no session
        MT.archive(arc, {}, {}, {}, {}, {"QQQ": minute_bars(datetime.date(2026, 12, 8), 5)})
        self.assertFalse(DY.archive_due(wednesday, arc))            # kept yesterday: Friday's turn
        self.assertTrue(DY.archive_due(datetime.date(2026, 12, 16), arc))   # 8 days behind: a Friday was missed

    def test_the_backtest_on_several_folders_and_from_a_day(self):
        w = workdir()
        code, out = run("nasdaq-data", "modeltest", ["--offline", DAY + "," + DAY, "--interval", "5m", "--write",
                                                     os.path.join(w, "mt.json"), "--config",
                                                     os.path.join(w, "none.json")], w)
        self.assertEqual(code, 0, out)
        self.assertIn("5 stocks, 24 sessions of 5m bars (2026-11-03 to 2026-12-07)", out)
        self.assertIn("What each rule saved or cost", out)
        with open(os.path.join(w, "mt.json")) as fh:
            rows = json.load(fh)["rows"]
        self.assertTrue(all(isinstance(r.get("fails"), list) for r in rows if r["why_not"]))
        self.assertTrue(all(r["fails"] == [] for r in rows if not r["why_not"]))
        code, out = run("nasdaq-data", "modeltest", ["--offline", DAY, "--interval", "5m", "--since", "2026-12-01",
                                                     "--write", os.path.join(w, "mt2.json"), "--config",
                                                     os.path.join(w, "none.json")], w)
        self.assertEqual(code, 0, out)
        self.assertIn("5 stocks, 5 sessions of 5m bars (2026-12-01 to 2026-12-07)", out)
        code, out = run("nasdaq-data", "modeltest", ["--offline", DAY, "--archive", os.path.join(w, "a")], w,
                        check=False)
        self.assertEqual(code, 2)
        self.assertIn("--archive keeps a fresh 1-minute reading", out)


def I_et(bar):
    return E.to_et(E.utc_of(bar["t"])).strftime("%H:%M")


if __name__ == "__main__":
    unittest.main()
