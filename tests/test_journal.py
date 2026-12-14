"""Your own fills, the guide's way: nasdaq-journal's trade log (tradelog.py) and the guide's risk in the setup
journal (journal.py): the per-model cap, the drawdown ladder trade by trade, and your result kept over the
models' playback."""

import datetime
import json
import os
import shutil
import unittest
from decimal import Decimal

from _load import DAY, DAY1M, ROOT, load, run, workdir

TL = load("nasdaq-journal", "tradelog")
JR = load("nasdaq-data", "journal")
D = datetime.date(2026, 12, 7)

# the ICT 2022 setup on NET that morning (nasdaq-exit's plan.json, trimmed)
PLAN = {"symbol": "NET", "side": "buy", "date": "2026-12-07", "setup": "ICT 2022: liquidity raid", "model": "ict2022",
        "order_type": "limit", "entry": 373.36, "stop": 369.99, "target": 385.85, "tp1": 377.57, "tp2": None,
        "good_from": "09:58", "good_until": "10:28", "flat_by": "15:50", "max_hold_min": 120, "grade": "A",
        "confirm_hm": "09:53", "risk_per_share": 3.37, "reward_risk": 3.71,
        "confluences": ["liquidity raid: the 16:44 Cairo (09:44 ET) swing low",
                        "daily bias bullish (the last daily break of structure was UP; TJR D34, ICT Ep10)"],
        "bias_notes": []}


def write_json(path, doc):
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(doc, fh)


def ticket(day, r, model="tjr", sym="T", hm="10:00"):
    return {"date": day, "symbol": sym, "model": model, "confirm_hm": hm, "ticketed": True,
            "result": {"status": "win" if r > 0 else "loss", "R": r}}


class Numbers(unittest.TestCase):
    def test_exits_add_up(self):
        xs, n = TL.parse_exits(["100.50x4", "101.20x2", "99.00"], 9)
        self.assertEqual((xs, n), ([[Decimal("100.50"), 4], [Decimal("101.20"), 2], [Decimal("99.00"), 3]], 9))
        self.assertEqual(TL.parse_exits(["10x5", "$11 x 5"], None)[1], 10)       # the shares from the exits
        for items, shares, why in ((["10x5", "11"], 5, "nothing left"),
                                   (["10", "11x2"], 5, "only the last --exit"),
                                   (["10x3"], 5, "every share has to come out"),
                                   (["ten"], 5, "PRICExSHARES"),
                                   (["10"], None, "how many shares"),
                                   ([], 5, "give the exit")):
            with self.assertRaises(TL.LogError) as e:
                TL.parse_exits(items, shares)
            self.assertIn(why, str(e.exception))

    def test_the_trade_to_the_cent(self):
        t = TL.compute("100", "99", ["102x5", "103"], 10, fees=Decimal("1"))
        self.assertEqual((t["exit_price"], t["pnl_usd"], t["pnl_r"], t["gross_r"], t["risk_usd"]),
                         (Decimal("102.5"), Decimal("24.00"), Decimal("2.40"), Decimal("2.50"), Decimal("10.00")))
        t = TL.compute("100", "99", ["99"], 10, cfg={"fee_pct": 0.003})           # your config's fees both ways
        self.assertEqual((t["fees"], t["pnl_usd"], t["pnl_r"]), (Decimal("0.06"), Decimal("-10.06"), Decimal("-1.01")))
        self.assertEqual(TL.price("0.12345", "x"), Decimal("0.1235"))             # $0.0001 steps under $1
        for args, why in ((("100", "100", ["101"], 1), "no R without risk"),
                          (("100", "99", ["101"], 0), "whole number above 0"),
                          (("0", "-1", ["1"], 1), "above 0")):
            with self.assertRaises(TL.LogError) as e:
                TL.compute(*args)
            self.assertIn(why, str(e.exception))

    def test_the_rules_it_broke(self):
        row = {"pnl_r": "-1.21", "followed": "partly", "held_min": "135", "exit_time": "15:55", "fill_time": "09:56",
               "risk_pct": "3.5", "model": "", "note": "the market was against me", "risk_usd": "70", "account": "paper"}
        out = " | ".join(TL.checks(row, PLAN, {"budget": 2000}, os.path.join(workdir(), "none.json")))
        for why in ("worse than -1R", "did not follow the plan all the way", "held 135 minutes",
                    "after flat by 15:50", "before 09:58: the limit went in before the 5-minute heads-up",
                    "over TJR's 3% maximum", "no model", ):
            self.assertIn(why, out)
        self.assertNotIn("first person", out)                       # "me" is the first person
        row.update(fill_time="10:31", note="The market was bad")
        out = " | ".join(TL.checks(row, PLAN, {}, None))
        self.assertIn("after 10:28: the limit should have been cancelled then (never chase)", out)
        self.assertIn("first person", out)


class Log(unittest.TestCase):
    """log, week and show on the files, as you run them."""

    @classmethod
    def setUpClass(cls):
        cls.w = w = workdir()
        cfg = {"budget": 2000, "max_loss_per_trade_usd": 50, "fee_pct": 0.003, "paper": True}
        write_json(os.path.join(w, "config.json"), cfg)
        write_json(os.path.join(w, "plan.json"), PLAN)
        write_json(os.path.join(w, "orders.json"), {"orders": [{"symbol": "NET", "side": "buy", "qty": "13"}]})
        cls.common = ["--config", os.path.join(w, "config.json"), "--journal", os.path.join(w, "journal.csv"),
                      "--models-journal", os.path.join(w, "journal-models.json")]
        cls.code1, cls.out1 = run("nasdaq-journal", "tradelog", [
            "log", "--from-plan", "--plan", os.path.join(w, "plan.json"), "--orders", os.path.join(w, "orders.json"),
            "--exit", "377.57x6", "--exit", "373.36", "--fill-time", "09:59", "--exit-time", "17:41 Cairo",
            "--low", "372.10", "--reason", "be", "--followed", "yes", "--compliance",
            "I placed the limit at 09:58 and moved the stop to breakeven at TP1", "--emotion", "calm",
            "--improve", "I keep the runner", "--note", "I waited for my price and it came to me"] + cls.common, w)
        cls.code2, cls.out2 = run("nasdaq-journal", "tradelog", [
            "log", "--ticker", "net", "--model", "tjr", "--entry", "100", "--stop", "99", "--shares", "10",
            "--exit", "98.80", "--date", "2026-12-08", "--fill-time", "10:05", "--exit-time", "10:20",
            "--reason", "stop", "--followed", "no", "--emotion", "fear"] + cls.common, w)

    def test_a_win_from_the_plan(self):
        out = self.out1
        self.assertEqual(self.code1, 0, out)
        self.assertIn("Logged 2026-12-07 NET ICT 2022: liquidity raid: 13 shares, entry 373.36, stop 369.99, exits "
                      "377.57x6 373.36x7 (average 375.3031)", out)
        self.assertIn("P&L $24.97 after $0.29 fees (+0.57R; +0.58R before costs), WIN, paper", out)
        self.assertIn("3 the risk     $43.81 at the stop, 2.19% of your budget", out)
        self.assertIn("filled 16:59 Cairo (09:59 ET); 6 min after the setup; held 42 min; 0.37R against you before it "
                      "paid; TP1 (internal liquidity) reached; the target (external) not reached", out)
        # your $50 is over the guide's 1% of a $2,000 budget for ICT
        self.assertIn("Rule: $43.81 at the stop, over the guide's $20.00 for ICT 2022", out)
        self.assertIn("Setup journal: added to the setup journal as a ticket of ICT 2022", out)
        self.assertIn("Werlein's 2x2  good process + profit: sustainable success", out)
        self.assertIn("TJR D21's win audit (answer each in writing; a win is audited as strictly as a loss):", out)
        self.assertIn("5 the stop moved to breakeven properly?               TP1 reached; you said: I placed the "
                      "limit at 09:58 and moved the stop to breakeven at TP1", out)

    def test_a_loss_by_hand_moves_the_ladder(self):
        out = self.out2
        self.assertEqual(self.code2, 0, out)
        self.assertIn("P&L -$12.06 after $0.06 fees (-1.21R; -1.20R before costs), LOSS, paper", out)
        self.assertIn("Rule: -1.21R: worse than -1R", out)
        self.assertIn("Rule: you did not follow the plan", out)
        self.assertIn("Your next ticket: x0.5 of the guide's risk: after a loss of -1.21R: half risk", out)
        self.assertIn("Werlein's 2x2  bad process + loss: the expected consequence", out)
        self.assertNotIn("win audit", out)

    def test_the_same_trade_twice_is_refused(self):
        code, out = run("nasdaq-journal", "tradelog", [
            "log", "--ticker", "NET", "--model", "tjr", "--entry", "100", "--stop", "99", "--shares", "10",
            "--exit", "98.80", "--date", "2026-12-08", "--fill-time", "10:05"] + self.common, self.w)
        self.assertEqual(code, 1)
        self.assertIn("already in", out)
        code, out = run("nasdaq-journal", "tradelog", ["log", "--ticker", "NET", "--entry", "100", "--stop", "101",
                                                       "--exit", "102", "--shares", "1"] + self.common, self.w)
        self.assertEqual(code, 1)
        self.assertIn("there is no R without risk", out)

    def test_the_setup_journal_has_your_results(self):
        doc = JR.load(os.path.join(self.w, "journal-models.json"))
        mine = dict((s["model"], s) for s in doc["setups"])
        self.assertEqual((mine["ict2022"]["confirm_hm"], mine["ict2022"]["result"]["status"],
                          mine["ict2022"]["result"]["R"]), ("09:53", "win", 0.57))
        self.assertTrue(mine["ict2022"]["ticketed"] and mine["ict2022"]["manual"])
        self.assertEqual(mine["ict2022"]["yours"]["shares"], 13)
        self.assertEqual(mine["tjr"]["result"]["R"], -1.21)
        # day.py journals the same setup that evening: its playback goes beside your fills, never over them
        played = dict(mine["ict2022"], result={"status": "late", "R": None}, ticketed=False)
        played.pop("yours")
        self.assertEqual(JR.add(doc, [played]), 0)
        s = [x for x in doc["setups"] if x["model"] == "ict2022"][0]
        self.assertEqual((s["result"]["status"], s["played"]["status"], s["ticketed"]), ("win", "late", True))

    def test_the_week(self):
        code, out = run("nasdaq-journal", "tradelog", ["week", "--date", "2026-12-08", "--journal",
                                                       os.path.join(self.w, "journal.csv"), "--json"], self.w)
        self.assertEqual(code, 0, out)
        s = json.loads(out)
        self.assertEqual((s["trades"], s["wins"], s["win_rate_pct"], s["average_r"], s["total_usd"]),
                         (2, 1, 50.0, -0.32, "12.91"))
        self.assertEqual(s["largest_loss"], {"pnl_usd": "-12.06", "pnl_r": "-1.21", "ticker": "NET",
                                             "date": "2026-12-08"})
        self.assertEqual(sorted(s["models"]), ["ict2022", "tjr"])
        self.assertEqual(s["broken"], [{"date": "2026-12-08", "ticker": "NET",
                                        "why": ["worse than -1R", "plan not followed"]}])
        self.assertEqual((s["followed"], s["losing_weeks"]), ({"yes": 1, "of": 2}, 1))
        self.assertEqual(s["ict_ep4"]["irl"], {"yes": 1, "of": 1})
        self.assertEqual(s["matrix"], {"good+profit": 1, "bad+loss": 1})
        code, out = run("nasdaq-journal", "tradelog", ["week", "--date", "2026-12-08", "--journal",
                                                       os.path.join(self.w, "journal.csv")], self.w)
        self.assertIn("Win rate      50.0% (1 of 2; breakeven is not a win)", out)
        self.assertIn("A losing week. One is not a streak (TJR D41", out)
        self.assertIn("Process       good + profit 1, bad + loss 1 (Werlein's 2x2: process against outcome)", out)
        code, out = run("nasdaq-journal", "tradelog", ["show", "--journal", os.path.join(self.w, "journal.csv")],
                        self.w)
        self.assertEqual(len(out.strip().splitlines()), 2)

    def test_werleins_process_and_outcome(self):
        self.assertEqual(TL.matrix("no", "win")[0], "bad+profit")
        self.assertIn("the most dangerous trap", TL.matrix("partly", "win")[1])
        self.assertEqual(TL.matrix("yes", "loss")[1], "good process + loss: normal variance, another day at the office")
        self.assertEqual(TL.matrix("", "win"), (None, None))                     # you did not say
        lines = TL.describe_week(dict(TL.summarize([], D), trades=1, wins=1, win_rate_pct=100.0, average_r=1.0,
                                      total_r=1.0, total_usd="10", matrix={"bad+profit": 1}))
        self.assertIn("  1 profit from a broken plan: the most dangerous trap (Werlein). They build false conviction; "
                      "log them as rule breaks, not as wins.", lines)

    def test_losing_weeks(self):
        rows = [{"date": d, "pnl_r": r} for d, r in (("2026-11-23", "-1"), ("2026-11-30", "-0.5"), ("2026-12-07", "-1"),
                                                     ("2026-11-16", "2"))]
        self.assertEqual(TL.losing_weeks(rows, D), 3)
        self.assertEqual(TL.losing_weeks(rows + [{"date": "2026-12-08", "pnl_r": "3"}], D), 0)


class GuideRisk(unittest.TestCase):
    CFG = {"budget": 25000, "max_loss_per_trade_usd": 100, "paper": True}

    def test_your_max_loss_under_the_guides_cap(self):
        r = JR.ticket_risk(self.CFG, "ict2022", {"setups": []}, {"trade": True, "size": 0.5}, D)
        self.assertEqual((r["max_loss"], r["base"], r["factor"], r["real"]), (50.0, 100.0, 0.5, False))
        self.assertEqual(JR.risk_text(r), "risk $50.00 = $100.00 (yours; the guide allows $250.00) x0.5 (the news "
                                          "size x0.5)")

    def test_the_guides_cap_on_a_bigger_max_loss(self):
        cfg = dict(self.CFG, budget=2000, max_loss_per_trade_usd=50)
        caps = dict((m, JR.ticket_risk(cfg, m, {"setups": []}, {"trade": True, "size": 1.0}, D)["max_loss"])
                    for m in JR.GUIDE_RISK)
        self.assertEqual(caps, {"ict2022": 20.0, "tjr": 50.0, "werlein": 40.0, "powell10": 20.0})
        r = JR.ticket_risk(dict(cfg, guide_risk=False), "ict2022", {"setups": []}, {"trade": True, "size": 1.0}, D)
        self.assertEqual((r["max_loss"], r["how"]), (50.0, "your max_loss_per_trade_usd"))
        self.assertEqual(JR.daily_cap(cfg), (60.0, "TJR D13: 3% of your $2,000.00 budget"))
        self.assertEqual(JR.daily_cap(dict(cfg, max_daily_loss_usd=150))[0], 60.0)        # 3% of $2,000
        self.assertEqual(JR.daily_cap(dict(cfg, max_daily_loss_usd=40))[0], 40.0)         # yours when smaller

    def test_real_money_starts_at_the_learning_size(self):
        # TJR D27: three profitable paper months in a row (September to November), over +10R a month on average
        gate_open = [dict(ticket("2026-%02d-%02d" % (9 + k // 10, 1 + k % 10), 2.5 if k % 3 else -1.0, model="tjr",
                                 sym="S%d" % k), ticketed=False) for k in range(30)]
        doc = {"setups": gate_open}
        cfg = dict(self.CFG, paper=False, max_loss_per_trade_usd=1000)
        self.assertTrue(JR.real_money(cfg, doc, "tjr", D))
        short = {"setups": [x for x in gate_open if x["date"] >= "2026-11"] * 3}     # one month only: still paper
        self.assertFalse(JR.real_money(cfg, short, "tjr", D))
        r = JR.ticket_risk(cfg, "tjr", doc, {"trade": True, "size": 1.0}, D)
        self.assertEqual((r["max_loss"], r["real"]), (250.0, True))               # TJR's 1% for the first 30
        self.assertIn("a model's first 30 real trades", r["how"])
        self.assertFalse(JR.real_money(cfg, doc, "ict2022", D))                   # its own gate is still shut

    def test_the_ladder_counts_todays_tickets(self):
        doc = {"setups": [ticket("2026-12-04", 1.0)]}
        self.assertEqual(JR.ladder(doc, D)["factor"], 1.0)
        self.assertEqual(JR.ladder(doc, D, today=[-1.0])["factor"], 0.5)          # this morning's loss
        self.assertEqual(JR.ladder(doc, D, today=[-1.0, -0.4])["factor"], 0.25)   # two in a row
        doc["setups"].append(ticket(D.isoformat(), -1.0))
        self.assertEqual(JR.ladder(doc, D)["factor"], 1.0)        # today's rows come in through `today` only
        r = JR.ticket_risk(self.CFG, "tjr", doc, {"trade": True, "size": 0.5}, D, today=[-1.0])
        self.assertEqual((r["max_loss"], r["factor"]), (25.0, 0.25))
        self.assertIn("x0.25 (after a loss of -1.00R: half risk until 0.50R is won back (0.00R so far); the news size "
                      "x0.5)", JR.risk_text(r))


def real(day, r, pnl=None, sym="R", side=None, **res):
    """A real-money ticket: your logged dollars ("yours", tradelog.py) or, with pnl None, its playback only."""
    s = {"date": day, "symbol": sym, "model": "tjr", "confirm_hm": "10:00", "ticketed": True, "real": True,
         "why_not": None, "entry": 20.0, "stop": 19.5, "result": dict({"status": "win" if r > 0 else "loss", "R": r},
                                                                      **res)}
    if side:
        s.update(side=side, stop=20.5)
    if pnl is not None:
        s["yours"] = {"pnl_usd": pnl, "account": "real"}
    return s


def drawdown_cfg(w, **kw):
    """The example config on real money (the edge gate skipped), with kw, in w/config.json."""
    with open(os.path.join(ROOT, "nasdaq-budget", "config.example.json"), encoding="utf-8") as fh:
        cfg = {k: v for k, v in json.load(fh).items() if not k.startswith("_")}
    cfg.update(paper=False, require_paper_edge=False, **kw)
    write_json(os.path.join(w, "config.json"), cfg)
    return cfg


class TotalDrawdown(unittest.TestCase):
    """Your own total-drawdown stop on real money (max_drawdown_usd, restarted by drawdown_from): stricter than the
    guide, which sets none; your setting, never the tool's."""
    CFG = {"budget": 25000, "max_loss_per_trade_usd": 100, "paper": False, "require_paper_edge": False}
    # +$100 logged, -$150 logged, +$40 logged, an unlogged loss of -1.2R on 100 shares risking $0.50 (-$60) and an
    # unlogged win (not counted until you log it); a paper ticket, a paper short and today's ticket are not counted
    DOC = {"setups": [real("2026-11-20", 1.0, 100.0), real("2026-11-23", -1.5, -150.0), real("2026-11-24", 0.4, 40.0),
                      real("2026-11-25", -1.2, qty=100), real("2026-11-26", 2.0),
                      dict(real("2026-11-27", -5.0, -500.0), real=False), real("2026-11-27", -5.0, -500.0, side="short"),
                      real(D.isoformat(), -5.0, -500.0)]}

    def test_off_when_not_set(self):
        for cfg in (self.CFG, dict(self.CFG, max_drawdown_usd=0), dict(self.CFG, max_drawdown_usd=None)):
            self.assertIsNone(JR.drawdown(self.DOC, cfg, D))
        doc = {"setups": [real("2026-11-20", 1.0, 100.0), real("2026-11-23", -2.5, -205.0)]}
        self.assertTrue(JR.real_money(self.CFG, doc, "tjr", D))

    def test_the_drawdown_from_the_peak(self):
        dd = JR.drawdown(self.DOC, dict(self.CFG, max_drawdown_usd=200), D)
        # $100 is the peak; -$50, -$10, -$70 after it: $170 under the peak, $30 left
        self.assertEqual(dd, {"limit": 200.0, "since": None, "trades": 5, "unlogged": 2, "pnl": -70.0, "peak": 100.0,
                              "drawdown": 170.0, "room": 30.0, "hit": False, "note": None})
        self.assertEqual(JR.drawdown_text(dd), (
            "Total drawdown (your max_drawdown_usd, real money only; the guide sets none): $170.00 lost from your peak "
            "of $100.00 (5 real-money trades), $30.00 of your $200.00 left: a real-money day risks no more than that; "
            "2 real tickets have no logged result: a loss in its playback is counted, a gain waits for your log "
            "(nasdaq-journal: tradelog.py log)"))
        # an unlogged loss without its shares counts at the most a ticket of its model may lose ($100 for TJR here)
        doc = {"setups": self.DOC["setups"][:3] + [real("2026-11-25", -1.2)]}
        self.assertEqual(JR.drawdown(doc, dict(self.CFG, max_drawdown_usd=200), D)["drawdown"], 230.0)
        # the user's example: $205 lost from the peak past a $200 limit stops real money
        doc = {"setups": [real("2026-11-20", 1.0, 100.0), real("2026-11-23", -2.5, -205.0)]}
        cfg = dict(self.CFG, max_drawdown_usd=200)
        self.assertTrue(JR.real_money(cfg, {"setups": doc["setups"][:1]}, "tjr", D))
        dd = JR.drawdown(doc, cfg, D)
        self.assertEqual((dd["drawdown"], dd["room"], dd["hit"]), (205.0, 0.0, True))
        self.assertEqual(JR.drawdown_stop(dd), "TOTAL DRAWDOWN STOP: $205.00 lost from your peak, your limit is "
                                               "$200.00: real money stays off until you review your trades and set "
                                               "drawdown_from in your config to start again")
        self.assertFalse(JR.real_money(cfg, doc, "tjr", D))
        self.assertTrue(JR.real_money(dict(cfg, max_drawdown_usd=0), doc, "tjr", D))
        self.assertEqual(JR.ticket_risk(cfg, "tjr", doc, {"trade": True}, D)["real"], False)    # sized as paper

    def test_drawdown_from_starts_the_count_again(self):
        cfg = dict(self.CFG, max_drawdown_usd=200, drawdown_from="2026-11-24")
        dd = JR.drawdown(self.DOC, cfg, D)          # +$40, then -$60: $60 under the new peak of $40
        self.assertEqual((dd["since"], dd["trades"], dd["peak"], dd["drawdown"], dd["room"]),
                         ("2026-11-24", 3, 40.0, 60.0, 140.0))
        self.assertIn("(3 real-money trades since 2026-11-24)", JR.drawdown_text(dd))
        doc = {"setups": [real("2026-11-20", 1.0, 100.0), real("2026-11-23", -2.5, -205.0)]}
        self.assertTrue(JR.drawdown(doc, dict(cfg, drawdown_from="2026-11-23"), D)["hit"])   # the loss is in it
        dd = JR.drawdown(doc, dict(cfg, drawdown_from="2026-11-24"), D)                       # after your review
        self.assertEqual((dd["trades"], dd["drawdown"], dd["room"], dd["hit"]), (0, 0.0, 200.0, False))
        self.assertTrue(JR.real_money(dict(cfg, drawdown_from="2026-11-24"), doc, "tjr", D))
        bad = JR.drawdown(doc, dict(cfg, drawdown_from="1 December"), D)      # never a fresh start by mistake
        self.assertEqual((bad["since"], bad["hit"]), (None, True))
        self.assertIn("drawdown_from '1 December' is not a YYYY-MM-DD date", bad["note"])

    def test_the_risk_check_refuses_real_money_past_it(self):
        CK = load("nasdaq-risk", "check")
        order = {"symbol": "TEST", "side": "buy", "qty": "10", "type": "limit", "time_in_force": "day",
                 "limit_price": "100.00", "order_class": "bracket", "take_profit_limit_price": "106.00",
                 "stop_loss_stop_price": "98.00"}                # 10 shares risking $2 and costs: $20.55 at the stop
        cfg = {"budget": 25000, "earnings_blackout": False, "paper": False}
        now = CK.E.et_to_utc(datetime.datetime(2026, 12, 7, 10, 0))
        w = workdir()
        write_json(os.path.join(w, "j.json"), self.DOC)

        def verdict(c):
            guide = CK.guide_rules([order], c, D, journal=os.path.join(w, "j.json"))
            return CK.check([order], c, now=now, today=D.isoformat(), guide=guide)["results"][0]
        self.assertEqual(verdict(cfg)["verdict"], "PASS")                                     # off
        r = verdict(dict(cfg, max_drawdown_usd=200))                                          # $30 left: it fits
        self.assertEqual(r["verdict"], "PASS", r["reasons"])
        self.assertIn("total drawdown: $170 lost from your peak, $30 of your $200 max_drawdown_usd left", r["info"])
        r = verdict(dict(cfg, max_drawdown_usd=185))                                          # $15 left
        self.assertEqual(r["reasons"], ["total drawdown: $0 already at risk today plus $20.55 for this one = $20.55, "
                                        "over the $15 left under your max_drawdown_usd $185 ($170 lost from your "
                                        "peak)"])
        r = verdict(dict(cfg, max_drawdown_usd=150))                                          # past it
        self.assertEqual(r["reasons"], ["total drawdown: TOTAL DRAWDOWN STOP: $170.00 lost from your peak, your limit "
                                        "is $150.00: real money stays off until you review your trades and set "
                                        "drawdown_from in your config to start again"])
        self.assertEqual(verdict(dict(cfg, max_drawdown_usd=150, drawdown_from="2026-11-24"))["verdict"], "PASS")
        r = verdict(dict(cfg, max_drawdown_usd=150, paper=True))                              # paper is never blocked
        self.assertEqual((r["verdict"], r["reasons"]), ("PASS", []))

    def test_day_py_turns_real_money_off_past_it(self):
        w = workdir()
        write_json(os.path.join(w, "j.json"), {"setups": [real("2026-11-20", 1.0, 100.0),
                                                          real("2026-11-23", -2.5, -205.0)]})

        def day(**kw):
            drawdown_cfg(w, **kw)
            code, out = run("nasdaq-data", "day", ["--offline", DAY, "--now", "2026-12-07 09:20", "--no-journal",
                                                   "--models-journal", os.path.join(w, "j.json")], w)
            self.assertEqual(code, 0, out)
            return out
        out = day(max_drawdown_usd=200)
        self.assertIn("PAPER", out.splitlines()[0])
        stop = ("TOTAL DRAWDOWN STOP: $205.00 lost from your peak, your limit is $200.00: real money stays off until "
                "you review your trades and set drawdown_from in your config to start again.")
        self.assertIn(stop, out)
        self.assertLess(out.index(stop), out.index("GET READY"))                      # said before the open
        out = day(max_drawdown_usd=200, drawdown_from="2026-12-01")                    # after your review
        self.assertIn("REAL MONEY", out.splitlines()[0])
        self.assertIn("Total drawdown (your max_drawdown_usd, real money only; the guide sets none): $0.00 lost from "
                      "your peak of $0.00 (0 real-money trades since 2026-12-01), $200.00 of your $200.00 left: a "
                      "real-money day risks no more than that.", out)
        self.assertNotIn("DRAWDOWN STOP", out)
        for off in (day(), day(max_drawdown_usd=0)):
            self.assertIn("REAL MONEY", off.splitlines()[0])
            self.assertNotIn("drawdown (your", off)

    def test_whats_left_caps_a_real_money_day(self):
        # NET's day alone: ICT 2022's ticket at $25 (the ladder after the -2.5R loss, the news size), cut to the $15
        # left under a $200 drawdown limit; Powell's mechanical 10 AM ticket is paper, so nothing cuts it
        w = workdir()
        for sub in ("1m", "5m", "1d", "ext"):
            os.makedirs(os.path.join(w, "net", sub))
            shutil.copy(os.path.join(DAY1M, sub, "NET.json.gz"), os.path.join(w, "net", sub))
        shutil.copytree(os.path.join(DAY1M, "index"), os.path.join(w, "net", "index"))
        write_json(os.path.join(w, "j.json"), {"setups": [real("2026-11-20", 1.0, 100.0),
                                                          real("2026-11-23", -2.5, -185.0)]})
        drawdown_cfg(w, max_drawdown_usd=200)
        code, out = run("nasdaq-data", "day", ["--offline", os.path.join(w, "net"), "--now", "2026-12-07 09:20",
                                               "--models", "ict2022,powell10", "--no-journal",
                                               "--models-journal", os.path.join(w, "j.json")], w)
        self.assertEqual(code, 0, out)
        self.assertIn("$185.00 lost from your peak of $100.00 (2 real-money trades), $15.00 of your $200.00 left", out)
        ict = next(ln for ln in out.splitlines() if ln.startswith("TICKET  ICT 2022"))
        self.assertIn("BUY LIMIT 4 NET at $373.36", ict)
        self.assertIn("risk $25.00 = $100.00 (yours; the guide allows $125.00) x0.25 (", ict)
        self.assertIn(", cut to $15.00: what is left under your max_drawdown_usd $200.00 ($185.00 lost from your "
                      "peak; today's real tickets share it).", ict)
        self.assertNotIn("PAPER: do not place it", ict)
        powell = next(ln for ln in out.splitlines() if ln.startswith("TICKET  Powell 10 AM"))
        self.assertIn("PAPER: do not place it", powell)
        self.assertNotIn("max_drawdown_usd", powell)

    def test_todays_real_tickets_share_whats_left(self):
        DY = load("nasdaq-data", "day")
        dd = JR.drawdown({"setups": [real("2026-11-20", 1.0, 100.0), real("2026-11-23", -2.5, -185.0)]},
                         dict(self.CFG, max_drawdown_usd=250), D)                   # $65 left
        live = DY.Ticket({}, 10, {}, True, 1.0, 40.0)
        self.assertEqual(DY.drawdown_left(dd, [live]), (25.0, ""))
        self.assertEqual(DY.drawdown_left(dd, [live, DY.Ticket({}, 10, {}, False, 1.0, 40.0)]), (25.0, ""))  # paper
        left, why = DY.drawdown_left(dd, [live, DY.Ticket({}, 10, {}, True, 1.0, 25.0)])
        self.assertEqual((left, why), (None, "; PAPER: today's real tickets already risk $65.00, all that is left "
                                             "under your max_drawdown_usd $250.00 ($185.00 lost from your peak)"))
        late = DY.Ticket({}, 10, {}, True, 1.0, 25.0)
        late.res = {"status": "late"}                                               # never placed: risks nothing
        self.assertEqual(DY.drawdown_left(dd, [live, late]), (25.0, ""))
        self.assertEqual(DY.drawdown_left(None, [live]), (None, ""))


class RealMoneyModels(unittest.TestCase):
    """day.py on real money with any model list."""

    def test_day_py_runs_real_money_without_powell(self):
        # with "paper": false and a model list that leaves out Powell's 10 AM model, the check of its mechanical
        # 10 AM limit before the open used to stop day.py with KeyError: 'powell10'
        w = workdir()
        drawdown_cfg(w)
        write_json(os.path.join(w, "j.json"), {"setups": []})
        code, out = run("nasdaq-data", "day", ["--offline", DAY, "--now", "2026-12-07 09:20", "--models", "ict2022",
                                               "--no-journal", "--models-journal", os.path.join(w, "j.json")], w)
        self.assertEqual(code, 0, out)
        self.assertNotIn("KeyError", out)
        self.assertIn("REAL MONEY", out.splitlines()[0])


if __name__ == "__main__":
    unittest.main()
