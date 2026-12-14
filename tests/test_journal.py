"""Your own fills, the guide's way: nasdaq-journal's trade log (tradelog.py) and the guide's risk in the setup
journal (journal.py): the per-model cap, the drawdown ladder trade by trade, and your result kept over the
models' playback."""

import datetime
import json
import os
import unittest
from decimal import Decimal

from _load import load, run, workdir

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


class FullPrecision(unittest.TestCase):
    """ASTRA-09, ASTRA-10 (your rule, 2026-12-14): the money is kept at full precision through the save and the
    reload, every counter reads it, and rounding is for the screen only. An older entry keeps the R it was saved
    with: never rewritten, never given a precision it did not keep."""

    def reload(self, doc):
        path = os.path.join(workdir(), "j.json")
        JR.store(doc, path)
        return JR.load(path)

    def walked(self, r_full):
        s = {"date": "2026-12-04", "symbol": "T", "model": "tjr", "confirm_hm": "10:00", "entry": 10.0, "stop": 9.9}
        res = {"status": "tp1 + be", "R": round(r_full, 3), "r_full": r_full, "outcome": JR_outcome(r_full)}
        return JR.row(s, res, ticketed=True)

    def test_astra_09_a_walk_result_survives_the_reload(self):
        for r, lost in ((-0.0004, True), (0.0, False), (0.0004, False), (-1e-9, True)):
            doc = self.reload({"setups": [self.walked(r)]})
            res = doc["setups"][0]["result"]
            self.assertEqual(res["R"], round(r, 3))                         # the screen's R, as before
            self.assertEqual((res["r_full"], JR.r_of(res)), (r, (r, True)))
            self.assertEqual(JR.lost(res), lost, r)
            self.assertEqual(JR.ladder(doc)["factor"], 0.5 if lost else 1.0, r)
        doc = self.reload({"setups": [self.walked(-0.0004)]})
        self.assertEqual(JR.ladder(doc)["why"],
                         "after a loss of -0.0004R: half risk until 0.0002R is won back (0.00R so far)")
        doc["setups"].append(dict(self.walked(0.0002), date="2026-12-05"))
        self.assertEqual(JR.ladder(self.reload(doc))["factor"], 1.0)        # exactly half is back

    def test_astra_10_a_real_trade_of_minus_8_cents(self):
        # $20 risk (20 shares, 10.00 to 9.00), out at 9.99 x8 and 10.00 x12, no fees: -$0.08 = -0.004R
        t = TL.compute("10.00", "9.00", ["9.99x8", "10.00x12"], 20, fees=Decimal("0"))
        self.assertEqual((t["pnl_usd"], t["pnl_r"], t["r_exact"]), (Decimal("-0.08"), Decimal("-0.00"),
                                                                     Decimal("-0.004")))
        res = {"status": "be", "R": float(t["pnl_r"]), "r_full": float(t["r_exact"]),
               "outcome": TL.outcome_of(t["pnl_usd"]), "pnl_usd": str(t["pnl_usd"]), "risk_usd": str(t["risk_exact"])}
        doc = self.reload({"setups": [dict(ticket("2026-12-04", 0.0), result=res, real=True)]})
        back = doc["setups"][0]["result"]
        self.assertEqual((back["outcome"], JR.r_of(back), JR.lost(back)), ("loss", (-0.004, True), True))
        self.assertEqual(JR.ladder(doc)["factor"], 0.5)
        # the trade log's own rows: the week's sums run on the dollars, the screen keeps 2 decimals
        row = {"date": "2026-12-04", "pnl_usd": "-0.08", "risk_usd": "20.00", "pnl_r": "-0.00"}
        self.assertEqual(TL.row_r(row), Decimal("-0.004"))
        self.assertEqual(TL.losing_weeks([row], datetime.date(2026, 12, 4)), 1)
        self.assertEqual([TL.outcome_of(Decimal(x)) for x in ("-0.01", "0", "0.01")], ["loss", "even", "gain"])

    def test_older_entries(self):
        # with reliable dollars and a risk above zero, the R comes back from them; otherwise the saved R stands
        self.assertEqual(JR.r_of({"status": "be", "R": -0.0, "pnl_usd": "-0.08", "risk_usd": "20.00"}), (-0.004, True))
        self.assertEqual(JR.r_of({"status": "be", "R": -0.0, "pnl_usd": -0.08}), (-0.0, False))   # no risk saved
        for risk in ("0", "0.00", -5, None, "", "abc", float("nan")):
            self.assertEqual(JR.r_of({"status": "loss", "R": -1.2, "pnl_usd": -12, "risk_usd": risk}), (-1.2, False))
        self.assertEqual(JR.r_of({"status": "be", "R": 0.0, "pnl_usd": float("inf"), "risk_usd": 10}), (0.0, False))
        self.assertEqual(JR.r_of({"status": "be"}), (None, False))
        self.assertEqual(JR.r_of(None), (None, False))
        self.assertFalse(JR.lost({"status": "be", "R": -0.0}))      # a rounded -0.00: unrecoverable, as saved
        self.assertTrue(JR.lost({"status": "be", "R": -0.004}))
        old = {"setups": [ticket("2026-12-04", -0.0)]}
        before = json.dumps(old["setups"], sort_keys=True)
        back = self.reload(old)
        self.assertEqual(json.dumps(back["setups"], sort_keys=True), before)   # the record comes back as it was
        self.assertEqual(JR.r_of(back["setups"][0]["result"]), (-0.0, False))
        rows = [TL_csv("-12.06", "10.00", "-1.21"), TL_csv("-12.06", "0", "-1.21"), TL_csv("-12.06", "", "-1.21")]
        self.assertEqual([TL.row_r(r) for r in rows], [Decimal("-1.206"), Decimal("-1.21"), Decimal("-1.21")])

    def test_every_counter_reads_the_full_r(self):
        # two real trades: -0.0004R twice is two losses in a row for back to paper, the ladder and the day
        rows = [dict(self.walked(-0.0004), date=d, real=True) for d in ("2026-12-03", "2026-12-04")]
        doc = self.reload({"setups": rows})
        self.assertIn("two real-money losses in a row", JR.back_to_paper(doc, D) or "")
        self.assertEqual(JR.ladder(doc)["factor"], 0.25)
        self.assertEqual(JR.day_state(doc, datetime.date(2026, 12, 4))["losses"], 1)
        self.assertEqual(JR.win_streak(doc), 0)


def JR_outcome(r):
    return "loss" if r < 0 else ("gain" if r > 0 else "even")


def TL_csv(pnl, risk, r):
    return {"date": "2026-12-04", "pnl_usd": pnl, "risk_usd": risk, "pnl_r": r}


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


if __name__ == "__main__":
    unittest.main()
