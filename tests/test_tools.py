"""Every tool end to end, offline, on 2026-12-07 (real bars, real filings, real headlines).

The trade is the one the study guide's models found that morning: NET's ICT 2022 liquidity raid, confirmed at
09:53 New York, a BUY LIMIT at $373.36 that goes live at 09:58 after the 5-minute heads-up. The price came back
to the limit at 09:57, inside the heads-up, so the trade is LATE: skipped, never chased."""

import calendar
import datetime
import io
import json
import os
import re
import shutil
import unittest
import zipfile

from _load import DAY, DAY1M, FIX, ROOT, load, run, workdir

NOW = "2026-12-07 09:54"         # the setup confirmed at 09:53; the limit goes live at 09:58


def read_json(path):
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)


def write_json(path, doc):
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(doc, fh)


def example_config():
    return {k: v for k, v in read_json(os.path.join(ROOT, "nasdaq-budget", "config.example.json")).items()
            if not k.startswith("_")}


class OneTrade(unittest.TestCase):
    """The path you walk by hand for one ticket: entry, exit, size, risk, ticket, yes, alerts, manage."""

    @classmethod
    def setUpClass(cls):
        cls.w = w = workdir()
        code, cls.setup = run("nasdaq-data", "us_data", ["setup"], w)
        assert code == 0, cls.setup
        cls.entry_code, cls.entry = run("nasdaq-entry", "entry",
                                        ["check", "NET", "--offline", DAY1M, "--now", NOW, "--write"], w)
        cls.exit_code, cls.exit = run("nasdaq-exit", "exit", ["plan", "--write"], w)
        cls.size_code, cls.size = run("nasdaq-budget", "size", ["--write", "--now", NOW], w)
        cls.risk_code, cls.risk = run("nasdaq-risk", "check", ["--now", NOW, "--today", "2026-12-07"], w)
        _, cls.ticket = run("nasdaq-broker", "ticket", ["show", "--now", NOW, "--today", "2026-12-07"], w)

    def copy(self, *names):
        """A fresh folder with this trade's files, for a check that changes them."""
        w = workdir()
        for name in names or ("config.json", "orders.json"):
            shutil.copy(os.path.join(self.w, name), os.path.join(w, name))
        os.makedirs(os.path.join(w, "state"), exist_ok=True)
        return w

    def check(self, w, now="2026-12-07 09:58", *more):
        return run("nasdaq-risk", "check", ["--now", now, "--today", "2026-12-07", "--no-write"] + list(more), w)

    def test_setup_makes_a_paper_config_once(self):
        self.assertIn("Made", self.setup)
        cfg = read_json(os.path.join(self.w, "config.json"))
        self.assertIs(cfg["paper"], True)
        _, again = run("nasdaq-data", "us_data", ["setup"], self.w)
        self.assertIn("Kept your", again)

    def test_entry_is_the_models_limit(self):
        self.assertEqual(self.entry_code, 0, self.entry)
        self.assertIn("Today: a trade day, size x0.5.", self.entry)
        self.assertIn("Daily bias bullish: the last daily break of structure was UP through 338.07", self.entry)
        self.assertIn("1. ICT 2022: liquidity raid (grade A+), confirmed 16:53 Cairo (09:53 ET):", self.entry)
        self.assertIn("BUY LIMIT NET $373.36, bracket stop $369.99, take-profit $385.85 (yesterday's high), 1:3.7.",
                      self.entry)
        self.assertIn("TP1 $377.57 (the 16:41 Cairo (09:41 ET) swing high): sell half, the stop to breakeven.",
                      self.entry)
        self.assertIn("Place at 16:58 Cairo (09:58 ET), cancel at 17:28 Cairo (10:28 ET).", self.entry)
        self.assertIn("Now: the heads-up: place the limit at 16:58 Cairo (09:58 ET), not before", self.entry)
        self.assertIn("Prices are real-time (Cboe One)", self.entry)
        doc = read_json(os.path.join(self.w, "entry.json"))
        self.assertEqual(doc["symbol"], "NET")

    def test_exit_plan(self):
        self.assertEqual(self.exit_code, 0, self.exit)
        plan = read_json(os.path.join(self.w, "plan.json"))
        self.assertEqual((plan["model"], plan["order_type"], plan["entry"], plan["stop"], plan["tp1"], plan["target"]),
                         ("ict2022", "limit", 373.36, 369.99, 377.57, 385.85))      # TP1 on the cent grid, under
        self.assertEqual((plan["good_from"], plan["good_until"], plan["max_hold_min"]), ("09:58", "10:28", 120))
        self.assertEqual(plan["ladder"], {"50": 379.6, "75": 382.73, "stop_at_50": 370.83})
        self.assertIn("Entry: BUY LIMIT at $373.36. Place it at 16:58 Cairo (09:58 ET), not before", self.exit)
        self.assertIn("TP1: $377.57 (the 16:41 Cairo (09:41 ET) swing high), 1:1.2: sell 50% and move the stop to "
                      "breakeven $373.36 (ICT Ep14).", self.exit)
        self.assertIn("The ladder: at $379.60 (halfway) move the stop up to $370.83; at $382.73 (75%) to breakeven "
                      "(ICT Ep41).", self.exit)
        self.assertIn("Premise broken: a close under an intermediate low", self.exit)
        self.assertIn("sell the rest after 120 minutes in the trade (ICT Ep21) and by 22:50 Cairo (15:50 ET)", self.exit)

    def test_every_step_links_the_stocks_chart(self):
        url = "https://www.tradingview.com/chart/?symbol=NYSE%3ANET&interval=1"     # NET is listed on the NYSE
        self.assertEqual(read_json(os.path.join(self.w, "entry.json"))["setup"]["chart"], url)
        self.assertEqual(read_json(os.path.join(self.w, "plan.json"))["chart"], url)
        self.assertEqual(read_json(os.path.join(self.w, "orders.json"))["orders"][0]["plan"]["chart"], url)
        self.assertIn("Chart: %s (1-minute candles; with nasdaq-playbook/guide.pine on it" % url, self.exit)
        self.assertIn("its Ticket box: 373.36/369.99/385.85/377.57).", self.exit)
        self.assertIn("  chart: %s (1-minute candles" % url, self.ticket)
        self.assertIn("its Ticket box: 373.36/369.99/385.85/377.57)\n  To enter it yourself:", self.ticket)

    def test_size_is_the_guides_risk(self):
        self.assertEqual(self.size_code, 0, self.size)
        # your $100 under the guide's 1% for ICT, halved for an unchecked news calendar
        self.assertIn("This ticket may lose $50 = $100.00 (yours; the guide allows $250.00) x0.5 (the news size "
                      "x0.5): the guide's risk, as day.py sets it for its own tickets.", self.size)
        self.assertIn("13 shares  <- binds", self.size)
        self.assertIn("Max loss at the stop, with costs: $46.50", self.size)
        self.assertIn("TP1 377.57: sell 6 of 13 and move the stop to breakeven 373.36 (ICT Ep14).", self.size)
        self.assertIn("Cancel it at 17:28 Cairo (10:28 ET) if it has not filled.", self.size)
        o = read_json(os.path.join(self.w, "orders.json"))["orders"][0]
        self.assertEqual((o["symbol"], o["qty"], o["type"], o["limit_price"]), ("NET", "13", "limit", "373.36"))
        self.assertEqual((o["stop_loss_stop_price"], o["take_profit_limit_price"]), ("369.99", "385.85"))

    def test_a_study_day_gets_no_size(self):
        w = self.copy("config.json", "plan.json")
        write_json(os.path.join(w, "econ.json"), {"events": [], "covered": [["2026-12-07", "2026-12-13"]]})
        code, out = run("nasdaq-budget", "size", ["--now", NOW], w)
        self.assertEqual(code, 1, out)
        self.assertIn("2026-12-07 is a study day: No-News Monday", out)
        cfg = read_json(os.path.join(w, "config.json"))
        cfg["guide_risk"] = False                # your own max loss only: still no ticket on a study day
        write_json(os.path.join(w, "config.json"), cfg)
        self.assertEqual(run("nasdaq-budget", "size", ["--now", NOW], w)[0], 1)

    def test_risk_passes_it(self):
        self.assertEqual(self.risk_code, 0, self.risk)
        self.assertIn("PASS  #1 buy NET 13 shares", self.risk)
        self.assertIn("place it at 16:58 Cairo (09:58 ET), not before (the 5-minute heads-up); skip it if NET is "
                      "back at 373.36 by then", self.risk)
        self.assertIn("max loss $46.50 (limit $50), reward:risk 3.71 (min 1)", self.risk)
        self.assertIn("no focus list for today", self.risk)

    def test_the_ticket_is_paper_and_asks_for_a_yes(self):
        t = self.ticket
        self.assertIn("ORDER 1 of 1, PAPER: practice only, do NOT enter it in your broker app", t)
        self.assertIn("BUY 13 NET, LIMIT 373.36, good for today", t)
        self.assertIn("bound by the guide's $50 max loss for this ticket (13 x 3.37 = $46.50 at the stop)", t)
        self.assertIn("1. Wait for 16:58 Cairo (09:58 ET): place it then, not before (the 5-minute heads-up).", t)
        self.assertIn("on your computer (not your phone: ICT Ep27): BUY 13 shares of NET, a LIMIT order at 373.36", t)
        self.assertIn("A hard stop, never a mental one (ICT checklist 16).", t)
        self.assertIn("5. If it has not filled by 17:28 Cairo (10:28 ET), CANCEL it", t)
        self.assertIn("6. TP1 377.57 (the 16:41 Cairo (09:41 ET) swing high): sell 6 of 13 and move the stop-loss of "
                      "the 7 left up to breakeven 373.36 (ICT Ep14)", t)
        self.assertIn("7. Halfway to the target (379.60): move the stop-loss up to 370.83, 25% closer; at 75% (382.73) "
                      "to breakeven 373.36 (ICT Ep41).", t)
        self.assertIn("8. This model's management: still open at the 19:00 Cairo (12:00 ET) lunch start, in profit and "
                      "short of TP1: sell half there and move the stop to breakeven (ICT Ep16, Ep31).", t)
        self.assertIn("9. This model's management: out if lows keep being swept with no expansion and a close "
                      "pierces the order block 370.87-373.45 (ICT Ep39).", t)
        self.assertIn("10. Sell what is left 120 minutes after the fill", t)
        self.assertIn("11. Flat by 22:50 Cairo (15:50 ET): sell whatever is still open", t)
        self.assertIn('Reply "yes" to take this one trade', t)
        self.assertIn("not financial advice", t)

    def test_only_an_explicit_yes_for_this_order_is_recorded(self):
        w = self.copy()
        run("nasdaq-risk", "check", ["--now", NOW, "--today", "2026-12-07"], w)
        args = ["approve", "--index", "1", "--now", "2026-12-07 09:58", "--today", "2026-12-07", "--reply"]
        for reply in ("ok", "sure", "yes to all", "yes TSLA", "yes 100", "yes but wait", "yes?"):
            code, out = run("nasdaq-broker", "ticket", args + [reply], w)
            self.assertNotEqual(code, 0, reply)
            self.assertIn("Not recorded", out, reply)
        code, out = run("nasdaq-broker", "ticket", args + ["yes"], w)
        self.assertEqual(code, 0, out)
        self.assertIn("Recorded your yes for order 1: BUY 13 NET, LIMIT 373.36", out)
        self.assertIn("Paper trade: do NOT enter it", out)

    def test_a_cancelled_entry_frees_the_day(self):
        # placed, then cancelled before it filled: not a trade, so the next check passes the one-a-day rule
        w = self.copy()
        st = os.path.join(w, "state", "broker.json")
        common = ["--index", "1", "--now", "2026-12-07 09:58", "--today", "2026-12-07", "--state", st]
        run("nasdaq-risk", "check", ["--now", NOW, "--today", "2026-12-07", "--state", st], w)
        code, out = run("nasdaq-broker", "ticket", ["cancel"] + common, w)
        self.assertNotEqual(code, 0)                                   # nothing placed yet: nothing to cancel
        self.assertIn("only a placed order can be cancelled", out)
        run("nasdaq-broker", "ticket", ["approve"] + common + ["--reply", "yes"], w)
        code, out = run("nasdaq-broker", "ticket", ["result", "--status", "entered"] + common, w)
        self.assertEqual(code, 0, out)
        code, out = self.check(w, "2026-12-07 09:58", "--state", st)
        self.assertIn("one trade a day: today already has NET live", out)
        code, out = run("nasdaq-broker", "ticket", ["cancel"] + common, w)
        self.assertEqual(code, 0, out)
        self.assertIn("Recorded order 1 as cancelled", out)
        self.assertEqual(read_json(st)["orders"][-1]["status"], "cancelled")
        code, out = self.check(w, "2026-12-07 09:58", "--state", st)
        self.assertNotIn("one trade a day", out)

    def test_risk_blocks(self):
        w = self.copy()
        write_json(os.path.join(w, "earnings.json"), {"earnings": {"NET": "2026-12-07"}})
        code, out = self.check(w, "2026-12-07 09:58", "--earnings", os.path.join(w, "earnings.json"))
        self.assertEqual(code, 1)
        self.assertIn("BLOCK #1", out)
        self.assertIn("NET reports earnings Mon 2026-12-07", out)
        code, out = self.check(w, "2026-12-07 15:35")
        self.assertEqual(code, 1)
        self.assertIn("no new entries after 22:30 Cairo (15:30 ET) (it is 22:35 Cairo (15:35 ET))", out)
        code, out = self.check(w, "2026-12-07 09:32")
        self.assertEqual(code, 1)
        self.assertIn("no new entries before 16:35 Cairo (09:35 ET)", out)

    def test_the_guides_blocks(self):
        # a stop buy chases; the limit's time runs out at 10:28
        w = self.copy()
        doc = read_json(os.path.join(w, "orders.json"))
        o = doc["orders"][0]
        o["type"], o["stop_price"] = "stop", o.pop("limit_price")
        write_json(os.path.join(w, "orders.json"), doc)
        code, out = self.check(w)
        self.assertEqual(code, 1)
        self.assertIn("chase: a stop buy chases the move; the guide's setups enter with a BUY LIMIT", out)
        code, out = self.check(self.copy(), "2026-12-07 10:30")
        self.assertIn("expired: the limit was good until 17:28 Cairo (10:28 ET); cancel it, never chase", out)
        # the news: a blank calendar day is a study day; a release blacks out the minutes around it
        w = self.copy()
        write_json(os.path.join(w, "econ.json"), {"events": [], "covered": [["2026-12-07", "2026-12-13"]]})
        code, out = self.check(w)
        self.assertIn("news: a study day (No-News Monday", out)
        w = self.copy()
        write_json(os.path.join(w, "econ.json"), {"events": [{"title": "ISM Services PMI", "kind": "other",
                                                              "date": "2026-12-07", "time": "10:00", "impact": "high"}],
                                                  "covered": [["2026-12-07", "2026-12-13"]]})
        code, out = self.check(w)
        self.assertIn("news: ISM Services PMI (high) at 17:00 Cairo (10:00 ET): wait 30 minutes (TJR D19); no new "
                      "entry inside the blackout", out)
        # today's focus from scan.py inplay: one or two charts
        w = self.copy()
        write_json(os.path.join(w, "watchlist.json"), {"mode": "inplay", "date": "2026-12-07", "focus": ["TSLA"]})
        code, out = self.check(w)
        self.assertIn("focus: NET is not one of today's focus stocks (TSLA; TJR D29: one chart", out)
        write_json(os.path.join(w, "watchlist.json"), {"mode": "inplay", "date": "2026-12-07", "focus": ["NET"]})
        code, out = self.check(w)
        self.assertEqual(code, 0, out)
        self.assertNotIn("no focus list", out)

    def test_one_filled_trade_a_day(self):
        # your rule (2026-12-14): by hand or from day.py, the Double-Tap included; nasdaq-risk counts what you
        # recorded today (state/broker.json) and the setup journal's filled tickets
        order = read_json(os.path.join(self.w, "orders.json"))["orders"][0]
        rule = "one trade a day: today already has "

        def with_state(recs, journal=None, orders=None):
            w = self.copy()
            write_json(os.path.join(w, "state", "broker.json"), {"orders": recs})
            j = os.path.join(w, "j.json")
            write_json(j, {"setups": journal or []})
            if orders is not None:
                write_json(os.path.join(w, "orders.json"), {"orders": orders})
            return self.check(w, "2026-12-07 09:58", "--state", os.path.join(w, "state", "broker.json"),
                              "--journal", j)

        def rec(status, sym="NET", side="buy", day="2026-12-07", f=None, kind="entry"):
            r = {"at": day + "T09:40:00-05:00", "date": day, "status": status, "symbol": sym, "side": side}
            if f:
                r["fingerprint"] = f
            if kind and status != "filled":
                r["kind"] = kind
            return r
        code, out = with_state([])
        self.assertNotIn(rule, out)
        # partial fills of one trade are one trade
        code, out = with_state([rec("placed", "SNOW", f="x"), rec("filled", "SNOW"), rec("filled", "SNOW")])
        self.assertEqual(code, 1, out)
        self.assertIn(rule + "SNOW filled (your rule, 2026-12-14", out)
        # a cancelled entry that never filled is not a trade; one cancelled after a partial fill is
        code, out = with_state([rec("placed", "SNOW", f="x"), rec("cancelled", "SNOW", f="x")])
        self.assertNotIn(rule, out)
        code, out = with_state([rec("placed", "SNOW", f="x"), rec("filled", "SNOW"), rec("cancelled", "SNOW", f="x")])
        self.assertIn(rule + "SNOW filled", out)
        # a live entry beside it could fill too: overlapping tickets cannot make two trades
        code, out = with_state([rec("placed", "SNOW", f="x")])
        self.assertEqual(code, 1, out)
        self.assertIn(rule + "SNOW live", out)
        # an exit, a sell fill and yesterday's trade are not today's entries
        code, out = with_state([rec("filled", "SNOW", day="2026-12-04"), rec("placed", "SNOW", day="2026-12-04"),
                                rec("filled", "SNOW", side="sell")])
        self.assertNotIn(rule, out)
        # day.py's ticket that filled (the setup journal) shares the cap with the tickets you type
        # paper or real (your choice, 2026-12-14): a paper ticket that filled uses up the day too
        jt = {"date": "2026-12-07", "symbol": "GDDY", "model": "powell10", "confirm_hm": "09:40", "ticketed": True,
              "real": False, "result": {"status": "loss", "R": -1.0, "r_full": -1.0, "outcome": "loss"}}
        for real in (False, True):
            code, out = with_state([], [dict(jt, real=real)])
            self.assertEqual(code, 1, out)
            self.assertIn(rule + "1 filled ticket in the setup journal", out)
        code, out = with_state([], [dict(jt, result={"status": "no fill"})])     # a paper limit that never filled
        self.assertNotIn(rule, out)
        # the Double-Tap after a stopped first tap: no exemption
        tap = json.loads(json.dumps(order))
        tap.setdefault("plan", {}).update(model="powell10", double_tap=True)
        code, out = with_state([rec("placed", "NET", f="y"), rec("filled", "NET")], orders=[tap])
        self.assertEqual(code, 1, out)
        self.assertIn(rule + "NET filled", out)
        # two entries in one batch: the second waits
        other = json.loads(json.dumps(order))
        other["symbol"] = "SNOW"
        code, out = with_state([], orders=[order, other])
        self.assertIn(rule + "1 entry passed earlier in this batch", out)
        # the other limits still run on their own
        self.assertNotIn("daily limit:", with_state([])[1])

    def test_one_trade_a_day_is_new_york_s_day(self):
        # the day is New York's date, across the daylight-saving change (2026-03-08) and midnight
        C = load("nasdaq-risk", "check")
        state = {"orders": [{"date": "2026-03-08", "status": "filled", "symbol": "NET", "side": "buy"}]}
        for utc, day, n in ((datetime.datetime(2026, 3, 9, 3, 30), "2026-03-08", 1),   # 23:30 EDT, the 8th
                            (datetime.datetime(2026, 3, 9, 4, 30), "2026-03-09", 0),   # 00:30 EDT, the 9th
                            (datetime.datetime(2026, 3, 8, 4, 30), "2026-03-07", 0)):  # 23:30 EST, the 7th
            self.assertEqual(C.to_local(utc).date().isoformat(), day)
            self.assertEqual(len(C.trades_today(state, day)), n)
        self.assertEqual(C.ONE_TRADE_A_DAY, 1)
        state = {"orders": [{"date": "2026-03-09", "status": "placed", "symbol": "NET", "side": "buy",
                             "kind": "exit"}]}
        self.assertEqual(C.trades_today(state, "2026-03-09"), [])          # an exit is never a trade to cap

    def test_the_guides_caps_from_the_journal(self):
        def journal(w, model, statuses):
            write_json(os.path.join(w, "journal-models.json"), {"setups": [
                {"date": "2026-12-07", "symbol": "X%d" % k, "model": model, "confirm_hm": "09:4%d" % k,
                 "ticketed": True, "result": {"status": st, "R": 1.0 if st == "win" else -1.0}}
                for k, st in enumerate(statuses)]})
        w = self.copy()
        journal(w, "tjr", ["win", "win", "win"])
        self.assertIn("week: 3 trades this week already, max_trades_per_week 3", self.check(w)[1])
        journal(w, "ict2022", ["win"])
        self.assertIn("week: ICT 2022 has had its 1 trade this week: ICT's one a week while a model is learning",
                      self.check(w)[1])
        journal(w, "tjr", ["loss", "loss"])
        self.assertIn("day: two losses today: done for the day (Werlein, Powell)", self.check(w)[1])

    def test_the_guides_cap_on_the_loss(self):
        # your $1,000 max loss is over the guide's 1% for ICT ($250), halved for the news: $125
        w = self.copy()
        cfg = read_json(os.path.join(w, "config.json"))
        cfg["max_loss_per_trade_usd"] = 1000
        write_json(os.path.join(w, "config.json"), cfg)
        doc = read_json(os.path.join(w, "orders.json"))
        doc["orders"][0]["qty"] = "40"
        write_json(os.path.join(w, "orders.json"), doc)
        code, out = self.check(w)
        self.assertEqual(code, 1)
        self.assertIn("= $143.09 at the stop, over the guide's $125 for this ticket: $250.00 (1% of $25,000.00: ICT: "
                      "0.25-0.5% while developing, 1% max (Ep7, Ep41)) x0.5 (the news size x0.5)", out)

    def test_the_brokers_fee_per_order_counts_in_the_loss(self):
        # 13 shares sized for a $50 loss, then a $5 fee on the buy and on the sell: $56.50 at the stop, over $50
        w = self.copy()
        cfg = read_json(os.path.join(w, "config.json"))
        cfg["commission_per_order"] = 5
        write_json(os.path.join(w, "config.json"), cfg)
        code, out = self.check(w)
        self.assertEqual(code, 1, out)
        self.assertIn("loss: 13 shares x (3.37 risk + 0.2073 costs) a share + $10 order fees = $56.50 at the stop, "
                      "over the guide's $50 for this ticket", out)
        w = self.copy("config.json", "plan.json")
        cfg = read_json(os.path.join(w, "config.json"))
        cfg["commission_per_order"] = 5
        write_json(os.path.join(w, "config.json"), cfg)
        code, out = run("nasdaq-budget", "size", ["--now", NOW], w)
        self.assertEqual(code, 0, out)
        self.assertIn("$50 max loss - $10 order fees", out)
        self.assertIn("Max loss at the stop, with costs: $49.35", out)        # 11 shares x 3.5773 + $10

    def test_plan_alerts(self):
        w = self.copy("config.json", "plan.json")
        _, out = run("nasdaq-alerts", "alerts", ["add", "--from-plan", "--date", "2026-12-07"], w)
        self.assertEqual(out.count("Added"), 13)
        rules = read_json(os.path.join(w, "alerts.json"))
        rules = rules.get("rules", rules) if isinstance(rules, dict) else rules
        by = {r["id"]: r for r in rules}
        self.assertEqual([by[k]["at"] for k in ("net-place", "net-cancel-warning", "net-cancel", "net-flat-by-warning",
                                                "net-flat-by")], ["09:58", "10:23", "10:28", "15:45", "15:50"])
        self.assertEqual((by["net-plan-tp1"]["price"], by["net-plan-ladder-50"]["price"],
                          by["net-plan-ladder-75"]["price"]), (377.57, 379.6, 382.73))
        self.assertEqual(by["net-plan-ladder-50"]["unless"], "net-plan-tp1")      # TP1 already put it at breakeven
        self.assertEqual((by["net-hold-warning"]["after_min"], by["net-hold"]["after_min"]), (115, 120))
        self.assertEqual(by["net-cancel"]["unless"], "net-plan-fill")
        self.assertEqual(by["net-flat-by-warning"]["label"], "5-minute warning: sell by 22:50 Cairo (15:50 ET)")

    def test_manage_says_late(self):
        code, out = run("nasdaq-exit", "exit", ["manage", "--offline", DAY1M, "--now", "2026-12-07 10:30"], self.w)
        self.assertEqual(code, 1, out)
        self.assertIn("16:57 Cairo (09:57 ET)  NET came back to $373.36 during the 5-minute heads-up, before you could "
                      "place the limit. Skip it: never chase.", out)
        self.assertIn("Now: LATE", out)

    def test_the_time_machine_replays_the_models(self):
        code, out = run("nasdaq-timemachine", "timemachine",
                        ["run", "NET", "--offline", DAY1M, "--interval", "1m", "--now", "2026-12-07 16:00",
                         "--no-write"], self.w)
        self.assertEqual(code, 0, out)
        self.assertIn("in play, RVOL 1.6x; daily bias bullish, pre-open grade B: FOCUS for day.py.", out)
        self.assertIn("16:53 Cairo (09:53 ET) ICT 2022  LATE", out)
        self.assertIn("17:05 Cairo (10:05 ET) Powell 10 AM  LOSS", out)
        # Powell: two 1-minute closes and a 5-minute close above the 10:00 open, then one full target, no partials
        self.assertIn("It reached my stop at 17:17 Cairo (10:17 ET): a planned loss (-1.12R after costs).", out)
        self.assertIn("I never chase", out)
        self.assertIn("ICT 2022         1 passed the rules (late 1); none filled.", out)

    def test_an_early_close_moves_the_plan_once(self):
        # 2026-11-27 closes at 13:00: nasdaq-exit already moved the plan's flat_by to 12:50, so the alerts ring
        # at 12:45 and 12:50 New York (19:45, 19:50 Cairo), never 3 hours earlier again
        al = load("nasdaq-alerts", "alerts")
        plan = {"symbol": "NET", "date": "2026-11-27", "order_type": "limit", "entry": 373.36, "stop": 369.99,
                "target": 385.85, "tp1": 377.57, "tp2": 380.0, "partial_pct": 50, "partial2_pct": 50,
                "good_from": "09:58", "good_until": "10:28", "flat_by": "12:50", "max_hold_min": 120,
                "ladder": {"50": 379.6, "75": 382.73, "stop_at_50": 370.83}}
        rules = {r["id"]: r for r in al.rules_from_plan(plan, "15:50", "15:30")}
        status = al.market_status(datetime.datetime(2026, 11, 27, 16, 0))
        rings = {k: al.ring_time(r, status).strftime("%H:%M") for k, r in rules.items()
                 if r["type"] == "time" and r.get("at")}
        self.assertEqual(rings, {"net-place": "09:58", "net-cancel-warning": "10:23", "net-cancel": "10:28",
                                 "net-flat-by-warning": "12:45", "net-flat-by": "12:50"})
        self.assertEqual(rules["net-flat-by-warning"]["label"], "5-minute warning: sell by 19:50 Cairo (12:50 ET)")
        self.assertIn("TP2 (the next liquidity): sell 50% of what you still hold", rules["net-plan-tp2"]["note"])
        with self.assertRaises(al.AlertError):            # the guide's setups enter with a limit only
            al.rules_from_plan(dict(plan, order_type="buy stop"))

    def test_a_ticket_in_the_six_hour_weeks(self):
        # 2026-03-20: New York is on summer time, Cairo not yet, so 09:58 New York is 15:58 Cairo
        tk = load("nasdaq-broker", "ticket")
        order = {"symbol": "NET", "side": "buy", "qty": "13", "type": "limit", "limit_price": "373.36",
                 "stop_loss_stop_price": "369.99", "take_profit_limit_price": "385.85", "order_class": "bracket",
                 "plan": {"date": "2026-03-20", "entry": 373.36, "stop": 369.99, "target": 385.85, "tp1": 377.57,
                          "partial_pct": 50, "good_from": "09:58", "good_until": "10:28", "flat_by": "15:50",
                          "max_hold_min": 120, "ladder": {"50": 379.6, "75": 382.73, "stop_at_50": 370.83}}}
        text = " ".join(tk.entry_steps(order, {"no_entries_after": "15:30"}))
        self.assertIn("Wait for 15:58 Cairo (09:58 ET): place it then, not before", text)
        self.assertIn("If it has not filled by 16:28 Cairo (10:28 ET), CANCEL it", text)
        self.assertIn("Flat by 21:50 Cairo (15:50 ET)", text)


class Tools(unittest.TestCase):
    def test_scanner_stocks_in_play_and_focus(self):
        code, out = run("nasdaq-scanner", "scan", ["inplay", "--offline", DAY1M, "--now", "2026-12-07 09:36",
                                                   "--no-write"], workdir())
        self.assertEqual(code, 0, out)
        self.assertIn("4 of 4 stocks had a complete opening range; 4 in play for the models (opening-range RVOL >= "
                      "1.5x", out)
        rows = re.findall(r"(?m)^  ([A-Z]+) +RVOL +[\d.]+x  (?:green|red) ", out)
        self.assertEqual(rows, ["MOD", "TSLA", "GDDY", "NET"])          # highest RVOL first, red ranges too
        self.assertIn("NET    RVOL   1.61x  red   range  FOCUS  daily bias bullish  B", out)
        self.assertIn("GDDY   RVOL   1.97x  green range  watch  daily bias bearish  B    SHORT (paper): daily bias bearish, "
                      "the weekly in a range", out)                     # a bearish daily grades the paper short
        self.assertIn("Focus: NET: the only stock that can get a ticket today (TJR D29: one chart", out)
        self.assertIn("only a setup of the four models makes a ticket", out)

    def test_scanner_refuses_before_the_range_closes(self):
        code, out = run("nasdaq-scanner", "scan", ["inplay", "--offline", DAY1M, "--now", "2026-12-07 09:33",
                                                   "--no-write"], workdir())
        self.assertEqual(code, 1)
        self.assertIn("the 5-minute opening range closes at 16:35 Cairo (09:35 ET). Run inplay after that.", out)

    def test_scanner_premarket_grades_the_movers(self):
        w = workdir()
        mod_reports = calendar.timegm((2026, 12, 8, 11, 0, 0))          # 06:00 New York, before the next open
        write_json(os.path.join(w, "rows.json"), [
            {"symbol": "NET", "exchange": "NYSE", "type": "stock", "description": "Cloudflare, Inc.", "close": 384.01,
             "average_volume_10d_calc": 2500000, "Value.Traded": 900000000, "premarket_gap": 0.65,
             "premarket_volume": 60000, "premarket_close": 386.51},
            {"symbol": "TSLA", "exchange": "NASDAQ", "type": "stock", "description": "Tesla, Inc.", "close": 455.0,
             "average_volume_10d_calc": 90000000, "Value.Traded": 40000000000, "premarket_gap": -2.4,
             "premarket_volume": 1500000, "premarket_close": 444.1},
            {"symbol": "MOD", "exchange": "NYSE", "type": "stock", "description": "Modine Manufacturing", "close": 150.0,
             "average_volume_10d_calc": 1200000, "Value.Traded": 180000000, "premarket_gap": 8.1,
             "premarket_volume": 210000, "premarket_close": 162.2, "earnings_release_next_date": mod_reports},
            {"symbol": "GDDY", "exchange": "NYSE", "type": "stock", "description": "GoDaddy Inc.", "close": 130.0,
             "average_volume_10d_calc": 2000000, "Value.Traded": 260000000, "premarket_gap": 3.2,
             "premarket_volume": 80000, "premarket_close": 134.2},
            {"symbol": "PFF", "exchange": "NASDAQ", "type": "fund", "description": "a fund", "close": 31.0,
             "average_volume_10d_calc": 5000000, "Value.Traded": 150000000, "premarket_gap": 4.0,
             "premarket_volume": 90000, "premarket_close": 32.2}])
        code, out = run("nasdaq-scanner", "scan", ["premarket", "--offline", os.path.join(w, "rows.json"), "--daily",
                                                   DAY1M, "--now", "2026-12-07 09:00", "--no-write"], w)
        self.assertEqual(code, 0, out)
        self.assertIn("The day: TRADE (size x0.5)", out)
        self.assertIn("The pool: 4 stocks you can day trade", out)                   # the fund is left out
        self.assertIn("3 moving before the open (a gap of 2%+ either way on 50,000+ shares)", out)
        self.assertNotIn("PFF", out)
        self.assertIn("GDDY     +3.20%     $134.20     80,000 shares  skip daily bias bearish: a long is counter-daily "
                      "(TJR D44)", out)
        self.assertIn("Earnings today or before the next open", out)
        self.assertIn("EARNINGS reports Tue 2026-12-08", out)
        self.assertIn("These are candidates, not picks", out)

    def test_scanner_bias(self):
        code, out = run("nasdaq-scanner", "scan", ["bias", "NET", "--offline", DAY1M, "--now", "2026-12-07 09:36"],
                        workdir())
        self.assertEqual(code, 0, out)
        self.assertIn("Daily bias: BULLISH (score +1.5; the weekly range).", out)
        self.assertIn("Pre-open grade (TJR D44): B: daily bias bullish, the weekly in a range.", out)
        self.assertIn("The map: PDH $385.85, PDL $362.87, PDC $384.01", out)
        self.assertIn("Purge and Revert (ICT Ep19)", out)

    def test_news_flags_the_deal_and_the_index_add(self):
        w = workdir()
        code, out = run("nasdaq-news", "news", ["--tickers", "MGNI", "CDNA", "--offline", os.path.join(FIX, "news"),
                                                "--now", "2026-12-08 08:50", "--all", "--hours", "168", "--dry-run"], w)
        self.assertIn("MGNI   $30.25 +4.82%", out)
        self.assertIn("MOVING", out)
        flagged = [ln for ln in out.splitlines() if ln.startswith("! ")]
        self.assertTrue(any("Yospace" in ln for ln in flagged))
        self.assertTrue(any("Magnite to buy Yospace" in ln for ln in flagged))
        self.assertTrue(any("CareDX" in ln and "S&P SmallCap 600" in ln for ln in flagged))
        self.assertFalse(any("Here's Why You Should Add" in ln for ln in flagged))
        self.assertIn("Not financial advice", out)

    def test_news_shows_an_item_once(self):
        w = workdir()
        args = ["--tickers", "MGNI", "--offline", os.path.join(FIX, "news"), "--now", "2026-12-08 08:50",
                "--hours", "168", "--no-moves"]
        _, first = run("nasdaq-news", "news", args, w)
        _, second = run("nasdaq-news", "news", args, w)
        self.assertIn("Yospace", first)
        self.assertNotIn("Yospace", second)

    def test_analyst_reads_the_quarters(self):
        code, out = run("nasdaq-analyst", "facts", ["CDNA", "--offline", os.path.join(FIX, "analyst")], workdir())
        self.assertIn("CDNA  CareDx, Inc.", out)
        self.assertIn("2026-Q3  2026-09-30       139.4m   +39.3%", out)
        self.assertIn("adj EPS", out)
        self.assertIn("Beat the EPS estimate in 4 of the last 4 quarters.", out)
        self.assertIn("next 2027-03-03", out)
        self.assertNotRegex(out.lower(), r"\b(strong buy|undervalued|overvalued)\b")

    def test_insiders_from_form_4_and_144(self):
        code, out = run("nasdaq-insiders", "insiders",
                        ["--tickers", "MGNI", "--offline", os.path.join(FIX, "sec"), "--days", "30", "--max-docs", "8",
                         "--dry-run", "--now", "2026-12-08 08:00"], workdir())
        self.assertIn("PLANS TO SELL SEAN BUCKLEY (Officer) 28,703 sh ~$828K", out)
        self.assertIn("Buonasera David (Chief Technology Officer) 1,148 sh @ $27.80  $32K  10b5-1 plan", out)
        self.assertIn("Form 4 comes up to two business days after the trade", out)

    def test_insider_parsers(self):
        ins = load("nasdaq-insiders", "insiders")
        with open(os.path.join(FIX, "sec", "0001966857-26-000023.xml"), encoding="utf-8") as fh:
            f4 = ins.parse_form4(fh.read())
        self.assertEqual(f4["ticker"], "MGNI")
        self.assertIs(f4["plan"], True)
        t = f4["trades"][0]
        self.assertEqual((t["code"], t["kind"], t["shares"], t["price"]), ("S", "sale", 1148.0, 27.8))
        with open(os.path.join(FIX, "sec", "0001950047-26-011975.xml"), encoding="utf-8") as fh:
            f144 = ins.parse_form144(fh.read())
        self.assertEqual((f144["who"], f144["shares"], f144["around"]), ("SEAN BUCKLEY", 28703.0, "2026-12-07"))
        with open(os.path.join(FIX, "sec", "latest4.atom"), encoding="utf-8") as fh:
            latest = ins.parse_latest(fh.read())
        self.assertTrue(latest)
        self.assertTrue(all(x["form"] in ("4", "4/A") for x in latest))
        self.assertTrue(all(len(x["accession"]) == 20 for x in latest))

    def test_insider_flags(self):
        ins = load("nasdaq-insiders", "insiders")
        rows = [{"ticker": "X", "who": "A", "kind": "purchase", "value": 50000.0, "plan_10b5_1": None, "code": "P"},
                {"ticker": "X", "who": "B", "kind": "purchase", "value": 80000.0, "plan_10b5_1": None, "code": "P"},
                {"ticker": "Y", "who": "C", "kind": "sale", "value": 2500000.0, "plan_10b5_1": False, "code": "S"},
                {"ticker": "Y", "who": "D", "kind": "sale", "value": 2500000.0, "plan_10b5_1": True, "code": "S"}]
        ins.flag(rows)
        self.assertIn("cluster: 2 insiders buying", rows[0]["why"])
        self.assertTrue(rows[2]["important"])
        self.assertFalse(rows[3]["important"])          # a planned 10b5-1 sale is routine

    def test_alerts_clock_and_the_gate(self):
        code, out = run("nasdaq-alerts", "alerts", ["clock", "--now", "2026-11-27 10:00"], workdir())
        self.assertIn("early close at 20:00 Cairo (13:00 ET)", out)
        self.assertIn("Fri 2026-11-27 17:00 Cairo (10:00 ET)", out)
        code, out = run("nasdaq-alerts", "alerts", ["clock", "--now", "2026-12-07 16:40 Cairo"], workdir())
        self.assertIn("OPEN", out)
        self.assertIn("Today's session: 16:30 Cairo (09:30 ET) to 23:00 Cairo (16:00 ET)", out)
        code, out = run("nasdaq-alerts", "alerts", ["clock", "--now", "2026-12-25 10:00"], workdir())
        self.assertIn("closed", out)
        self.assertEqual(code, 0)        # closed is an answer: Claude Code must not show it as failed
        code, out = run("nasdaq-data", "journal", ["gate"], workdir())
        self.assertIn("ICT 2022         SHUT (paper): 0 filled trades over 0 sessions (needs 30 over 10)", out)
        self.assertEqual(code, 0)        # so is a shut gate


class Day(unittest.TestCase):
    """day.py replays 2026-12-07 minute by minute (the slow one: about a minute), once for all its tests."""

    @classmethod
    def setUpClass(cls):
        cls.w = w = workdir()
        cls.journal = os.path.join(w, "journal-models.json")
        write_json(os.path.join(w, "config.json"), example_config())
        cls.code, cls.out = run("nasdaq-data", "day", ["--offline", DAY1M, "--now", "2026-12-07 09:20",
                                                       "--models-journal", cls.journal], w)

    def test_the_day_header(self):
        out = self.out
        self.assertEqual(self.code, 0, out)
        self.assertIn("PAPER", out.splitlines()[0])
        self.assertIn("Models: ICT 2022, TJR, Werlein Forever, Powell 10 AM", out)
        self.assertIn("News: Mon 2026-12-07: TRADE (size x0.5)", out)
        self.assertIn("Risk a ticket: ICT 2022 $100.00 (yours; the guide allows $250.00); TJR $100.00 (yours; the "
                      "guide allows $750.00)", out)
        self.assertIn("A day risks at most $300.00 (your max_daily_loss_usd); two tickets share it (TJR D29).", out)
        self.assertIn("This week: 0 filled tickets before today of 3 (max_trades_per_week", out)
        self.assertIn("Focus: NET: the only stock that can get a ticket today", out)
        self.assertTrue(out.rstrip().endswith("Paper mode."))
        self.assertNotIn("the computer stayed awake", out)       # a replay never slept or stayed awake

    def test_the_tickets(self):
        out = self.out
        # day.py's max loss ($100 x0.5 for the news) is sized as it is: size.py does not halve it again
        self.assertIn("This ticket may lose $50, as day.py set it", out)
        self.assertIn("TICKET  ICT 2022: liquidity raid: BUY LIMIT 13 NET at $373.36, bracket stop $369.99, "
                      "take-profit $385.85 (yesterday's high), 1:3.7.", out)
        self.assertIn("Place it at 16:58 Cairo (09:58 ET), not before (the 5-minute heads-up)", out)
        self.assertIn("Cancel it at 17:28 Cairo (10:28 ET) if it has not filled.", out)
        self.assertIn("risk $50.00 = $100.00 (yours; the guide allows $250.00) x0.5 (the news size x0.5)", out)
        self.assertIn("Werlein's 4 questions before you place it", out)
        self.assertIn("16:57 Cairo  ALERT  NET came back to $373.36 during the 5-minute heads-up", out)
        self.assertIn("TICKET  Powell 10 AM: 10 AM open: BUY LIMIT 26 NET at $374.03", out)
        self.assertIn("17:10 Cairo  ALERT  Place the BUY LIMIT 26 NET at $374.03 now", out)
        self.assertIn("17:15 Cairo  ALERT  NET traded at your limit $374.03", out)
        self.assertIn("17:17 Cairo  ALERT  NET hit the stop: you are out at about $372.36 (the bracket's stop sells "
                      "it). The whole trade: -1.12R after costs, a loss. Log it calmly", out)
        # each model manages its own way: ICT's ladder only on ICT's ticket, Powell's own rules on his
        self.assertIn("Halfway ($379.60) move the stop up to $370.83; at 75% ($382.73) to breakeven.", out)
        self.assertIn("1:7.1. No partials: one full target (Powell: 1:4 to 1:6, 1:5 for consistency). Stop to "
                      "breakeven once NET breaks $376.76 (Powell: the first internal high).", out)
        self.assertIn("This model's management: stop to breakeven once NET breaks $376.76", out)
        powell = out[out.index("TICKET  Powell 10 AM"):]
        self.assertNotIn("Halfway (", powell.splitlines()[0])
        self.assertIn("Why it moves (Werlein's four reasons): hunt liquidity: the sweep of the 16:44 Cairo", out)
        self.assertIn("GDDY   TJR: model 4: sweep + BOS + OB in discount: the daily bias is bearish: a long is "
                      "counter-trend (TJR D44: skip it)", out)
        self.assertIn("Your tickets: NET ICT 2022 late, NET Powell 10 AM loss -1.12R.", out)

    def test_the_journal(self):
        doc = read_json(self.journal)
        valid = [(s["symbol"], s["model"], s["ticketed"], s["result"]["status"]) for s in doc["setups"]
                 if not s.get("why_not")]
        # GDDY's bearish day: two paper shorts passed the rules (not the focus: NET's B long wins the tie)
        self.assertEqual(valid, [("GDDY", "ict2022", False, "missed"), ("GDDY", "tjr", False, "invalid"),
                                 ("NET", "ict2022", True, "late"), ("NET", "powell10", True, "loss")])
        # 42 longs (MOD's 13:0x lunch-low raid is before the PM raid); MOD's Powell short at 10:02 was a 1-minute
        # rejection block: Powell's confirmations read the 5-minute candle now (October 2026), so it never forms
        self.assertEqual(len(doc["setups"]), 99)
        self.assertEqual(sum(1 for s in doc["setups"] if s.get("side") == "short"), 57)
        w = workdir()
        shutil.copy(self.journal, os.path.join(w, "journal-models.json"))
        code, out = run("nasdaq-timemachine", "timemachine", ["review", "--week", "2026-12-07", "--now",
                                                              "2026-12-12 10:00"], w)
        self.assertEqual(code, 0, out)
        self.assertIn("99 setups seen, 4 passed the rules, 2 ticketed.", out)
        self.assertIn("**NET ICT 2022 16:53 Cairo (09:53 ET)** (YOUR TICKET, late)", out)
        self.assertIn("## TJR D46: the seven-part journal (write it in sentences)", out)

    def test_a_study_day_has_no_tickets(self):
        w = workdir()
        code, out = run("nasdaq-data", "day", ["--offline", DAY, "--now", "2026-12-07 09:20", "--study",
                                               "--models-journal", os.path.join(w, "j.json")], w)
        self.assertEqual(code, 0, out)
        self.assertIn("STUDY DAY: no tickets", out.splitlines()[0])
        self.assertIn("Focus: CDNA", out)
        self.assertNotIn("TICKET", out)
        doc = read_json(os.path.join(w, "j.json"))
        self.assertTrue(doc["setups"])
        self.assertTrue(all(s["study"] and not s["ticketed"] for s in doc["setups"]))

    def test_no_config_no_live_day(self):
        w = workdir()
        code, out = run("nasdaq-data", "day", ["--now", "2026-12-07 09:20"], w)
        self.assertEqual(code, 1)
        self.assertIn("us_data.py setup", out)


class Update(unittest.TestCase):
    def test_the_updater_writes_only_the_nasdaq_pack(self):
        up = load("nasdaq-data", "update")
        root = workdir()
        os.makedirs(os.path.join(root, "trader-us"))
        with open(os.path.join(root, "trader-us", "config.json"), "w") as fh:
            fh.write('{"budget": 1}')
        with open(os.path.join(root, "notes.txt"), "w") as fh:
            fh.write("mine")
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w") as z:
            z.writestr("nasdaq-trader-main/nasdaq-data/new.py", "x = 1\n")
            z.writestr("nasdaq-trader-main/README.md", "readme\n")
            z.writestr("nasdaq-trader-main/trader-us/config.json", "{}")
            z.writestr("nasdaq-trader-main/notes.txt", "theirs\n")
            z.writestr("nasdaq-trader-main/README.md.sh", "no\n")
            z.writestr("nasdaq-trader-main/other-tool/x.py", "no\n")
            z.writestr("nasdaq-trader-main/nasdaq-data/../../evil.py", "no\n")
            z.writestr("nasdaq-trader-main/tests/../../evil2.py", "no\n")
        changed, added = up.install(buf.getvalue(), root)
        self.assertEqual((changed, sorted(added)), ([], ["README.md", "nasdaq-data/new.py"]))
        for gone in ("other-tool", "README.md.sh", "evil.py", "evil2.py"):
            self.assertFalse(os.path.exists(os.path.join(root, gone)), gone)
        self.assertFalse(os.path.exists(os.path.join(os.path.dirname(root), "evil.py")))
        with open(os.path.join(root, "notes.txt")) as fh:
            self.assertEqual(fh.read(), "mine")
        with open(os.path.join(root, "trader-us", "config.json")) as fh:
            self.assertEqual(fh.read(), '{"budget": 1}')


if __name__ == "__main__":
    unittest.main()
