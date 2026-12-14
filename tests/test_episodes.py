"""The rules from the direct inspection of every episode (sent 2026-12-12), as the tools enforce them: ICT Ep10's
opening range, Ep17's 10:45 last entry and blind eye to the numbers, Ep5's summer months, Ep18's three prior days,
Ep26's exhaustion, Ep4's hindsight range, the real-money gates (ICT Ep11, Ep13; TJR D27), Powell's October 2026
update (5-minute rejection blocks) and Werlein's SMT, CRT and draw-on-liquidity rules."""

import datetime
import unittest
from unittest import mock

from _load import DAY1M, load

E = load("nasdaq-data", "us_data")
M = load("nasdaq-data", "models")
I = load("nasdaq-data", "ict")
TR = load("tests", "test_reference")
TRU = load("tests", "test_rules")
B = load("nasdaq-data", "bias")
MT = load("nasdaq-data", "modeltest")

DRIVERS = {"drivers": ["hunt liquidity: the sweep of a low"]}


def st(**kw):
    return dict(M.settings(), chop_check=False, **kw)


class IctOpeningRange(unittest.TestCase):
    def test_the_range_is_measured_from_the_open_the_low_came_under(self):
        c = TR.ctx([TR.FLAT] * 60, levels={"O0830": 10.10, "PMO": 10.20})
        top, o, name, judas = M.opening_range(c, 10.00, 5)
        self.assertEqual((top, o, judas), (10.20, 10.10, 10.00))         # the 08:30 open frames the morning
        self.assertIn("08:30", name)
        high = [(10.35, 10.36, 10.34, 10.35)] * 60                       # the session never came under 10.34
        c = TR.ctx(high, levels={"O0830": 10.10, "PMO": 10.20})
        self.assertEqual(M.opening_range(c, 10.15, 5)[:2], (10.25, 10.20))   # under the midnight open only
        self.assertIsNone(M.opening_range(c, 10.30, 5))                  # under neither: no Judas swing
        c = TR.ctx([TR.FLAT] * 60)                                        # neither open known: the 09:30 open
        self.assertEqual(M.opening_range(c, 10.00, 5)[:2], (10.10, 10.05))

    def test_the_judas_low_is_the_sessions_low_so_far(self):
        # NET on 2026-12-07: the Judas swing went from 376.00 to 365.26 at 09:34; the raid at 09:49 took 370.01,
        # a higher low. The range is measured from the 365.26 low, not from the later raid's.
        rows = [TR.FLAT] * 5 + [(10.05, 10.05, 9.90, 9.95)] + [TR.FLAT] * 54
        c = TR.ctx(rows, levels={"O0830": 10.10})
        self.assertEqual(M.opening_range(c, 10.00, 20), (10.30, 10.10, "the 15:30 Cairo (08:30 ET) open", 9.90))
        self.assertEqual(M.opening_range(c, 10.00, 3)[3], 10.00)          # before the dip: the raid's own low

    def test_an_entry_above_the_range_is_chasing(self):
        c = TR.ctx([TR.FLAT] * 400, market={"dxy": {"state": "falling"}})
        why = ("the entry 10.30 sits above ICT's opening range (up to 10.20: the 08:30 open 10.10 plus its distance "
               "down to the Judas low 10.00): the move left the range without you, no chasing (ICT Ep10)")
        s = M.make(c, "ict2022", "liquidity raid", 10, 10.30, 10.20, {"target": 10.63}, ["sweep"], [("x", "one")],
                   st(), extra=dict(DRIVERS, more_why=[why, None]))
        self.assertEqual(s["why_not"], why)
        self.assertEqual(s["fails"], ["opening_range"])
        self.assertEqual(M.rule_of(why)[0], "opening_range")


class IctLastEntry(unittest.TestCase):
    def make(self, model, ci):
        c = TR.ctx([TR.FLAT] * 400, market={"dxy": {"state": "falling"}})
        return M.make(c, model, "liquidity raid", ci, 10.0, 9.9, {"target": 10.33}, ["sweep"], [("x", "one")], st(),
                      extra=DRIVERS)

    def test_no_new_ict_limit_after_1045(self):
        self.assertIsNone(self.make("ict2022", 69)["why_not"])           # confirmed 10:39, live 10:45
        s = self.make("ict2022", 70)                                     # live 10:46
        self.assertEqual(s["why_not"], "past ICT 2022's last entry at 17:45 Cairo (10:45 ET): the limit would go "
                                       "live at 17:46 Cairo (10:46 ET) (ICT Ep17: on the index a new trade goes on "
                                       "by 10:40-10:45; an unfilled limit is still cancelled by the window's end)")
        self.assertEqual(s["fails"], ["last_entry"])
        self.assertIsNone(self.make("tjr", 70)["why_not"])               # ICT's rule alone
        late = M.make(TR.ctx([TR.FLAT] * 400, market={"dxy": {"state": "falling"}}), "ict2022", "x", 70, 10.0, 9.9,
                      {"target": 10.33}, ["sweep"], [("x", "one")], st(last_entry={}), extra=DRIVERS)
        self.assertIsNone(late["why_not"])                               # models_settings can lift it


class IctIgnoresTheNumbers(unittest.TestCase):
    GOOD = [{"time": "08:30", "title": "CPI MoM", "impact": "high", "usd": "good", "actual": 0.4, "forecast": 0.3,
             "unit": "%"}]
    BAD = [{"time": "08:30", "title": "CPI MoM", "impact": "high", "usd": "bad", "actual": 0.1, "forecast": 0.3,
            "unit": "%"}]

    def make(self, model, readings, **kw):
        c = TR.ctx([TR.FLAT] * 400, market={"dxy": {"state": "falling"}}, news={"readings": readings})
        return M.make(c, model, "x", 20, 10.0, 9.9, {"target": 10.33}, ["sweep"], [("x", "one")], st(**kw),
                      extra=DRIVERS)

    def test_ict_reads_the_time_never_the_numbers(self):
        self.assertIn("news_usd", self.make("tjr", self.BAD)["extras"])
        s = self.make("ict2022", self.BAD)
        self.assertNotIn("news_usd", s["extras"])                         # no confluence from the numbers
        self.assertTrue(any("ICT ignores them" in x and "Ep17" in x for x in s["context"]))
        self.assertIn("news_fraction strict", self.make("tjr", self.GOOD, news_fraction="strict")["why_not"])
        self.assertIsNone(self.make("ict2022", self.GOOD, news_fraction="strict")["why_not"])   # no block either


class IctExhaustion(unittest.TestCase):
    PUSH = (10.05, 10.06, 9.97, 10.03)                   # under yesterday's low 10.00, closed back above it
    UP = (10.03, 10.10, 10.02, 10.08)

    def ctx(self, rows, bias="bearish"):
        return TR.ctx(rows, step=5, levels={"PDL": 10.00}, market={"dxy": {"state": "falling"}},
                      bias={"bias": bias, "why": ["the daily broke down"]})

    def test_three_failed_pushes_under_yesterdays_low(self):
        rows = [self.UP, self.PUSH, self.PUSH, self.UP, self.PUSH, self.UP, self.PUSH, self.UP]
        c = self.ctx(rows)
        self.assertIsNone(M.exhaustion(c, 4))                            # two pushes so far (one run of two)
        self.assertEqual(M.exhaustion(c, 7), "3 pushes under yesterday's low 10.00 today and no 5-minute close under "
                                             "it: the sell-side is exhausted (ICT Ep26)")
        rows[5] = (10.03, 10.04, 9.95, 9.98)                             # a close under it: follow-through
        self.assertIsNone(M.exhaustion(self.ctx(rows), 7))

    def test_it_allows_a_counter_trend_long_at_half_size(self):
        c = self.ctx([self.UP] * 80)
        args = (c, "ict2022", "liquidity raid", 6, 10.0, 9.9, {"target": 10.33}, ["sweep"], [("x", "one"), ("y", "two")],
                st())
        s = M.make(*args, extra=DRIVERS)
        self.assertIn("the daily bias is bearish", s["why_not"])
        s = M.make(*args, extra=dict(DRIVERS, exhaustion="3 pushes under yesterday's low 10.00 today (ICT Ep26)"))
        self.assertIsNone(s["why_not"])
        self.assertEqual(s["size"], 0.5)
        self.assertIn("ICT Ep26", s["notes"][0])


JR = load("nasdaq-data", "journal")


def trade(date, r, model="ict2022", real=False, ticketed=True, symbol="S"):
    return {"date": date, "symbol": symbol, "model": model, "confirm_hm": "10:00", "ticketed": ticketed,
            "real": real, "result": {"status": "win" if r > 0 else "loss", "R": r}}


class RealMoneyGates(unittest.TestCase):
    def test_ict_needs_six_profitable_paper_months_in_a_row(self):
        months = ["2026-%02d-15" % m for m in range(6, 12)]               # June to November
        doc = {"setups": [trade(d, 2.0) for d in months] + [trade("2026-12-01", -1.0)]}
        mr = JR.month_rule(doc, "ict2022", datetime.date(2026, 12, 14))
        self.assertTrue(mr["ok"], mr["why"])
        self.assertEqual((mr["streak"], mr["avg"]), (6, 2.0))
        doc["setups"][2]["result"]["R"] = -1.0                            # August lost
        mr = JR.month_rule(doc, "ict2022", datetime.date(2026, 12, 14))
        self.assertEqual((mr["ok"], mr["streak"]), (False, 3))
        self.assertEqual(mr["why"], "ICT Ep13: 6 profitable paper months in a row before real money: 3 of 6 so far")
        self.assertIsNone(JR.month_rule(doc, "werlein"))                  # Werlein and Powell set no months

    def test_tjr_needs_three_months_over_10r(self):
        doc = {"setups": [trade("2026-%02d-%02d" % (m, d), 1.0, "tjr") for m in (9, 10, 11) for d in range(1, 13)]}
        mr = JR.month_rule(doc, "tjr", datetime.date(2026, 12, 2))
        self.assertTrue(mr["ok"], mr["why"])                              # +12R a month
        mr = JR.month_rule({"setups": doc["setups"][::2]}, "tjr", datetime.date(2026, 12, 2))
        self.assertFalse(mr["ok"])                                        # +6R a month: profitable, not enough
        self.assertIn("+6.0R a month on average, not over +10R", mr["why"])

    def test_dont_push_your_edge(self):
        thu = datetime.date(2026, 12, 10)
        doc = {"setups": [trade("2026-12-09", 4.5, real=True, symbol="AAA")]}
        why, kind = JR.edge_rest(doc, thu, {"ict2022": 2.0})
        self.assertEqual(kind, "am")                                      # 4.5R >= twice ICT's 1:2
        self.assertIn("this morning is paper (ICT Ep11", why)
        self.assertEqual(JR.edge_rest(doc, datetime.date(2026, 12, 11), {"ict2022": 2.0}), (None, None))
        self.assertEqual(JR.edge_rest({"setups": [trade("2026-12-09", 4.5)]}, thu, {"ict2022": 2.0}),
                         (None, None))                                    # a paper win: nothing to protect
        doc["setups"].append(trade("2026-12-08", 1.0, real=True))         # +5.5R this week
        why, kind = JR.edge_rest(doc, thu, {"ict2022": 2.0})
        self.assertEqual(kind, "week")
        self.assertIn("past the weekly objective (+5R", why)
        self.assertEqual(JR.edge_rest(doc, thu, {"ict2022": 2.0}, big_x=0, goal=0), (None, None))
        cfg = {"paper": False, "require_paper_edge": False}
        self.assertFalse(JR.real_money(cfg, doc, "ict2022", thu))         # the week rests
        self.assertTrue(JR.real_money(dict(cfg, weekly_goal_r=0), doc, "ict2022", thu))


class PowellOctober2026(unittest.TestCase):
    """Powell's October 2026 update: developing traders take no entries off the 1-minute chart (5-minute rejection
    blocks); a 15-minute and a 5-minute block at the same low, and engineered (relative equal) lows, grade it up."""
    ROWS = ([(10.60, 10.61, 10.59, 10.60)] * 30 +                        # 09:30-09:59
            [(10.50, 10.50, 10.40, 10.41), (10.41, 10.41, 10.30, 10.31), (10.31, 10.31, 10.20, 10.21),
             (10.21, 10.21, 10.10, 10.11),
             (10.11, 10.20, 10.00, 10.18),                                # 10:04 a 1-minute rejection block
             (10.18, 10.19, 9.95, 10.05), (10.05, 10.10, 10.04, 10.09), (10.09, 10.12, 10.08, 10.11),
             (10.11, 10.14, 10.10, 10.13), (10.13, 10.21, 10.12, 10.20)] +   # 10:05-10:09 a 5-minute one
            [(10.20, 10.22, 10.19, 10.21)] * 20)

    def fades(self, **kw):
        c = TR.ctx(self.ROWS, market={"dxy": {"state": "falling"}})
        return [x for x in M.powell10(c, st(**kw), 45) if x["variant"] == "no-wick 10 AM open"]

    def test_the_no_wick_fade_waits_for_the_5_minute_block(self):
        f = self.fades()
        self.assertEqual(len(f), 1)
        self.assertEqual((f[0]["confirm_hm"], f[0]["entry"]), ("10:10", 10.18))
        self.assertIn("a 5-minute bullish rejection block at the low 9.95", " ".join(f[0]["setup"]))
        f = self.fades(powell_1m_entries=True)                           # the old way: the 10:04 1-minute block
        self.assertEqual((f[0]["confirm_hm"], f[0]["entry"]), ("10:05", 10.11))
        self.assertIn("a 1-minute bullish rejection block", " ".join(f[0]["setup"]))

    def test_a_15_minute_block_at_the_same_low(self):
        c = TR.ctx(TR.expand15([(10.10, 10.12, 9.90, 10.11), (10.11, 10.15, 10.10, 10.14)]))
        self.assertIsNone(M.rb15_extra(c, 0, 13))                         # the 15-minute candle has not closed
        self.assertEqual(M.rb15_extra(c, 0, 14)[0], "rb15")
        self.assertIsNone(M.rb15_extra(c, 15, 29))                        # no wick: no block

    def test_engineered_lows(self):
        rows = [(10.20, 10.25, 10.15, 10.20), (10.20, 10.22, 10.00, 10.10), (10.10, 10.20, 10.08, 10.15),
                (10.15, 10.20, 10.10, 10.18), (10.18, 10.20, 10.001, 10.10), (10.10, 10.20, 10.08, 10.15),
                (10.15, 10.20, 10.10, 10.18), (10.18, 10.20, 9.95, 10.05)]
        c = TR.ctx(rows)
        key, text = M.equal_taken(c, 7, 9.95)
        self.assertEqual(key, "equal")
        self.assertIn("relative equal lows near 10.00: engineered liquidity", text)
        self.assertIsNone(M.equal_taken(c, 7, 10.05))                     # the push did not take them

    def test_a_minute_without_trades_is_not_a_close(self):
        """NET 2026-12-07: a minute with no trade is filled flat at the last close (session_bars): it is not a
        second close. Powell's two 1-minute closes back above the 10 AM open must both be printed ones."""
        d = datetime.date(2026, 12, 7)
        five, daily, fine, ext, index = MT.read_saved(DAY1M, "1m")
        raw = []
        for b in fine["NET"]:
            hm = I.et(b).strftime("%H:%M") if I.et(b).date() == d else None
            if hm == "10:02":
                continue                                # no trade at 10:02: session_bars fills it at 10:01's close
            if hm == "10:03":
                b = dict(b, l=373.80, c=373.90)         # 10:03 closes back under the 10:00 open 374.02
            raw.append(b)
        bars = M.session_bars(raw, d, 1)
        self.assertTrue(bars[32].get("filled"))
        idx = dict((s_, M.session_bars(b, d, 1)) for s_, b in index.items())
        c = M.context("NET", d, bars, daily["NET"], 1, ext=ext.get("NET"), index=idx, index_sym="QQQ")
        got = [x for x in M.powell10(c, st(), len(bars) - 1) if x["variant"] == "10 AM open"]
        self.assertEqual(len(got), 1)
        # the two printed 1-minute closes over 10:00 are 10:04 and 10:05 (bars 34, 35), not 10:01 and the empty 10:02
        self.assertEqual(got[0]["mss_i"], 35)


class Hindsight(unittest.TestCase):
    def test_ict_ep4s_range_in_hindsight(self):
        tm = load("tests", "test_models")
        rows = [tm.FLAT] * 6 + [(10.02, 10.03, 9.99, 10.01), (10.01, 10.12, 10.00, 10.10),
                                (10.10, 10.35, 10.10, 10.32), (10.32, 10.50, 10.30, 10.45)]
        res, _ = M.walk(tm.setup(), tm.bars_from(rows), M.settings(), tm.FLAT_I)
        self.assertEqual((res["status"], res["hindsight_r"]), ("win", 5.0))      # out at 10.30, it ran to 10.50
        lines = JR.ict_measures([{"result": res}])
        self.assertTrue(any(x.startswith("the range in hindsight (fill to flat by, Ep4): median 5.00R") for x in lines))

    def test_a_fill_at_flat_by_has_its_own_bar_as_the_range(self):
        # the backtest plays every setup, the ones a rule stopped too: a limit can fill at or after flat by
        tm = load("tests", "test_models")
        rows = [tm.FLAT] * 6 + [(10.02, 10.03, 9.99, 10.01), (10.01, 10.12, 10.00, 10.10)]
        s = tm.setup()
        res, _ = M.walk(s, tm.bars_from(rows), M.settings(), 2)
        self.assertEqual(res["status"], "flat")
        self.assertEqual(res["hindsight_r"], round((10.03 - s["entry"]) / (s["entry"] - s["stop"]), 2))

    def test_powells_mechanical_10am_needs_two_clean_weeks(self):
        def p(date, r):
            return dict(trade(date, r, model="powell10", ticketed=False), variant="10 AM open")
        mon = datetime.date(2026, 12, 14)
        ok, why = JR.mechanism_ok({"setups": [p("2026-12-02", 4.0), p("2026-12-09", 5.0)]}, mon)
        self.assertTrue(ok, why)
        ok, why = JR.mechanism_ok({"setups": [p("2026-12-02", 4.0), p("2026-12-09", -1.0)]}, mon)
        self.assertFalse(ok)
        self.assertIn("the week of 2026-12-07: 1 played, -1.0R", why)
        ok, why = JR.mechanism_ok({"setups": [p("2026-12-09", 5.0)]}, mon)
        self.assertFalse(ok)
        self.assertIn("the week of 2026-11-30: none played", why)


class WerleinRules(unittest.TestCase):
    """Werlein: SMT on the 5- or 15-minute chart, no setup that draws past the all-time high, the daily Candle Range
    Theory, relative equal highs as the strongest draw, the trim at a conflicting SMT, out on a disrespected FVG."""

    def scenario(self, tf="wicks", levels=None, label="relative equal highs near 10.40 (the obvious buy stops)"):
        rows = [TR.FLAT] * 20 + [(10.04, 10.05, 9.95, 10.00), (10.00, 10.20, 10.00, 10.18)] + [TR.FLAT] * 40
        c = TR.ctx(rows, levels=dict({"PMO": 10.10}, **(levels or {})), market={"dxy": {"state": "falling"}},
                   index=[(100, 100.1, 99.9, 100)] * len(rows))
        r0 = {"i": 20, "back_i": 20, "kind": "sweep", "levels": [(9.96, "yesterday's low")], "htf": True,
              "extreme": 9.95, "equal": False}
        tps = {"tp1": None, "tp1_label": None, "tp2": None, "tp2_label": None, "target": 10.40, "target_label": label}
        with mock.patch.object(M, "smt_with_index", return_value={"diverged": True, "stronger": "stock"}), \
                mock.patch.object(M.I, "cisd", return_value={"level": 10.06, "first": 18}), \
                mock.patch.object(M.I, "displaced", return_value=True), \
                mock.patch.object(M, "raids", return_value=[r0]), \
                mock.patch.object(M, "pick_targets", return_value=tps), \
                mock.patch.object(M, "tf_smt", return_value=tf):
            out = M.werlein(c, st(), 40)
        self.assertEqual(len(out), 1)
        return out[0]

    def test_smt_on_the_5_minute_chart(self):
        s = self.scenario()
        self.assertIsNone(s["why_not"], s["why_not"])
        self.assertTrue(any(x.startswith("SMT on the 5-minute chart: the stock held its low while QQQ took its own")
                            for x in s["setup"]))
        s = self.scenario(tf=None)
        self.assertIn("the SMT shows only on the 1-minute chart: on the 5-minute and 15-minute chart the stock and "
                      "QQQ did not split (Werlein: 1-minute SMTs fake traders out", s["why_not"])
        self.assertEqual(s["fails"], ["smt_tf"])

    def test_nothing_past_the_all_time_high(self):
        s = self.scenario(levels={"ATH": 10.30})
        self.assertEqual(s["why_not"], "the target 10.40 is past the all-time high 10.30: no left-side reference to "
                                       "draw on (Werlein avoids setups at all-time highs)")
        self.assertEqual(s["fails"], ["ath"])
        self.assertIsNone(self.scenario(levels={"ATH": 10.40})["why_not"])      # the all-time high itself is the draw

    def test_relative_equal_highs_are_the_strongest_draw(self):
        self.assertIn("dol", self.scenario()["extras"])
        self.assertNotIn("dol", self.scenario(label="yesterday's high")["extras"])

    def test_the_all_time_high_is_a_target_above(self):
        c = TR.ctx([TR.FLAT] * 20, levels={"ATH": 10.50})
        self.assertIn((10.50, "the all-time high (the last buy stops to the left; Powell: a target)"),
                      M.targets_above(c, 10, 10.10, "ict2022"))
        mo = TRU.daily_from([(9, 12, 8, 11)] * 3, last=datetime.date(2026, 11, 2))     # stamped on their first session
        daily = TRU.daily_from([(11, 13, 10.5, 12), (12, 14, 11, 13), (13, 15, 12, 14)])  # 2026-12-08 to 12-10
        self.assertEqual(B.all_time(mo, daily, datetime.date(2026, 12, 10)), (14, 8))   # 12-10's own bar left out
        self.assertEqual(B.all_time(mo, daily, datetime.date(2026, 11, 3)), (12, 8))    # November's bar left out
        self.assertEqual(B.all_time([], [], datetime.date(2026, 12, 10)), (None, None))

    def test_the_5_minute_smt(self):
        stock = [(10.10, 10.12, 10.00, 10.05)] + [(10.05, 10.10, 10.03, 10.06)] * 14 + \
                [(10.06, 10.07, 10.02, 10.04)] * 5
        index = [(100.1, 100.2, 100.0, 100.1)] + [(100.1, 100.2, 100.05, 100.1)] * 14 + \
                [(100.1, 100.15, 99.90, 99.95)] * 5
        c = TR.ctx(stock, index=index)
        self.assertEqual(M.tf_smt(c, 17, 19, 5), "wicks")       # the stock's 5-minute low held, QQQ's did not
        c = TR.ctx(stock[:15] + [(10.06, 10.07, 9.98, 10.04)] * 5, index=index)
        self.assertIsNone(M.tf_smt(c, 17, 19, 5))                # both took it on the 5-minute chart: no split
        self.assertIsNone(M.tf_smt(c, 17, 19, 1))                # never on the chart's own step

    def werlein_upto(self, stock, index, upto):
        c = TR.ctx(stock[:upto + 1], levels={"PMO": 10.10}, market={"dxy": {"state": "falling"}},
                   index=index[:upto + 1])
        r0 = {"i": 20, "back_i": 20, "kind": "sweep", "levels": [(10.041, "yesterday's low")], "htf": True,
              "extreme": 10.04, "equal": False}
        tps = {"tp1": None, "tp1_label": None, "tp2": None, "tp2_label": None, "target": 10.40,
               "target_label": "yesterday's high"}
        with mock.patch.object(M.I, "cisd", return_value={"level": 10.06, "first": 18}), \
                mock.patch.object(M.I, "displaced", return_value=True), \
                mock.patch.object(M, "raids", return_value=[r0]), \
                mock.patch.object(M, "pick_targets", return_value=tps), \
                mock.patch.object(M, "tf_smt", return_value="wicks"):
            return c, M.werlein(c, st(), upto)

    def test_the_limit_never_goes_live_before_the_smt_shows(self):
        IF = (100.0, 100.1, 99.9, 100.0)
        stock = [TR.FLAT] * 20 + [(10.05, 10.05, 10.04, 10.045),            # 09:50 the protected low
                                  (10.05, 10.10, 10.05, 10.09)] + \
            [(10.09, 10.10, 10.08, 10.09)] * 5 + [(10.09, 10.09, 10.07, 10.08)] + [(10.08, 10.12, 10.08, 10.11)] * 15
        index = [IF] * 20 + [(100.0, 100.1, 99.95, 100.0), (100.0, 100.1, 99.95, 100.05),
                             (100.0, 100.0, 99.80, 99.85)]                   # QQQ takes its low at 09:52, after the CISD
        index += [(99.85, 99.95, 99.82, 99.90)] * (len(stock) - len(index))
        n = len(stock) - 1
        self.assertEqual(self.werlein_upto(stock, index, 21)[1], [])       # 09:51's close: no split yet
        live = self.werlein_upto(stock, index, 22)[1][0]                    # 09:52's close: the split shows
        c, full = self.werlein_upto(stock, index, n)
        s = full[0]
        self.assertEqual((s["confirm_i"], live["confirm_i"]), (21, 21))
        self.assertEqual(s["live_i"], 22 + 1 + s["lead_bars"])              # the heads-up runs from 09:53
        self.assertEqual(live["live_i"], s["live_i"])
        r = M.simulate(s, c["bars"], st(), n, M.index_bars(c))
        self.assertEqual(r["status"], "late")                               # 10.07 traded at 09:57, in the heads-up

    def test_the_5_minute_smt_reads_closed_candles_only(self):
        stock = [TR.FLAT] * 20 + [(10.05, 10.05, 10.04, 10.045), (10.05, 10.10, 10.05, 10.09),
                                  (10.09, 10.10, 10.08, 10.09), (10.09, 10.09, 10.03, 10.035),
                                  (10.035, 10.04, 10.03, 10.035)]
        index = [(100.0, 100.1, 99.9, 100.0)] * 20 + [(100.0, 100.1, 99.80, 99.85)] + \
            [(99.85, 99.95, 99.85, 99.90)] * 4
        c = TR.ctx(stock[:22], index=index[:22])
        self.assertIsNone(M.tf_smt(c, 20, 21, 5))      # 09:50-09:54 is still forming at 09:52 (the closed-candle law)
        c = TR.ctx(stock, index=index)
        self.assertIsNone(M.tf_smt(c, 20, 24, 5))      # once it closed: the stock took its low too, no split

    def test_the_5_minute_smt_needs_every_index_minute(self):
        # QQQ read a minute behind the stock (day.py keeps the last QQQ series when only its read fails): its
        # 09:50-09:54 candle has not closed, so nothing is read from it (the closed-candle law), never a split on 4 of
        # its 5 minutes
        s0 = (10.10, 10.12, 10.05, 10.10)
        stock = [s0] * 15 + [(10.10, 10.11, 10.06, 10.10)] * 2 + [(10.10, 10.11, 10.055, 10.10)] + \
            [(10.10, 10.11, 10.06, 10.10)] * 2 + [(10.10, 10.12, 10.08, 10.11)] * 4 + [(10.11, 10.20, 10.10, 10.19)]
        index = [(100.0, 100.1, 99.5, 100.0)] * 20 + [(100.0, 100.05, 99.6, 100.0)] * 3 + \
            [(100.0, 100.0, 99.6, 99.90), (99.90, 100.1, 99.9, 100.05)]
        self.assertIsNone(M.tf_smt(TR.ctx(stock, index=index), 17, 24, 5))         # closed: no split on the bodies
        self.assertIsNone(M.tf_smt(TR.ctx(stock, index=index[:24]), 17, 24, 5))    # 09:54 missing on QQQ: no reading

    def test_candle_range_theory(self):
        c = TR.ctx([(10.20, 10.25, 10.15, 10.20)] * 10)
        c["daily"] = TRU.daily_from([(10.5, 10.6, 10.0, 10.1), (10.1, 10.3, 9.9, 10.2)])
        crt = M.crt_daily(c, 9)
        self.assertEqual((crt["high"], round(crt["mid"], 2), round(crt["ce"], 2), crt["color"]),
                         (10.6, 10.3, 10.0, True))
        self.assertIn("yesterday swept the low 10.00 of the day before and closed back inside its range with the "
                      "color flipped", crt["text"])
        c = TR.ctx([(10.20, 10.25, 9.85, 10.20)] * 10)
        c["daily"] = TRU.daily_from([(10.5, 10.6, 10.0, 10.1), (10.1, 10.3, 9.9, 10.2)])
        self.assertIsNone(M.crt_daily(c, 9))                     # today went under the sweep
        c = TR.ctx([(10.20, 10.25, 10.15, 10.20)] * 10)
        c["daily"] = TRU.daily_from([(10.5, 10.6, 10.0, 10.1), (10.1, 10.7, 9.9, 10.65)])
        self.assertIsNone(M.crt_daily(c, 9))                     # yesterday closed outside the range

    def test_the_trim_at_a_conflicting_smt(self):
        o = TRU.OpposingSmt
        s = TRU.setup(model="werlein", tp1=10.20, target=10.5, index_sym="QQQ")
        res, ev = M.walk(s, TRU.bars_from(o.ROWS), M.settings(), TRU.FLAT_I, index=o.index(None, 100.3))
        tr = [e for e in ev if e["kind"] == "smt-trim"]
        self.assertEqual(len(tr), 1)
        self.assertEqual((tr[0]["at"], tr[0]["price"], tr[0]["stop"], tr[0]["note"]), (12, 10.10, 10.02, "stock"))
        self.assertEqual((res["status"], res["smt_trim"], res["exit"]), ("be", 10.10, 10.02))
        self.assertGreater(res["R"], 0.5)                        # half at +1R, the rest out at +0.2R, less costs
        title, body, _ = M.event_text(s, tr[0], qty=10)
        self.assertEqual(title, "TEST conflicting SMT: sell half")
        self.assertIn("TEST made a higher high that QQQ did not confirm before TP1 (a conflicting SMT): sell half (5 "
                      "of 10 shares) now at about $10.10 and move the stop to $10.02, breakeven or better (Werlein",
                      body)

    ROWS_B = [TRU.FLAT] * 6 + [(10.02, 10.03, 9.99, 10.01), (10.01, 10.05, 10.00, 10.04), (10.04, 10.10, 10.03, 10.08),
                               (10.08, 10.08, 10.04, 10.05), (10.05, 10.09, 10.05, 10.07), (10.07, 10.08, 10.04, 10.06),
                               (10.06, 10.07, 9.95, 9.96)]
    INDEX_B = [(100, 100.1, 99.9, 100)] * 7 + [(100, 100.2, 99.9, 100.1), (100.1, 100.5, 100, 100.3),
                                               (100.3, 100.35, 100.1, 100.2), (100.2, 100.8, 100.1, 100.6),
                                               (100.6, 100.7, 100.3, 100.4), (100.4, 100.5, 100.0, 100.1)]

    def test_the_index_taking_its_high_first(self):
        s = TRU.setup(model="powell10", tp1=None, target=10.5, index_sym="QQQ")
        res, ev = M.walk(s, TRU.bars_from(self.ROWS_B), M.settings(), TRU.FLAT_I, index=TRU.bars_from(self.INDEX_B))
        sm = [e for e in ev if e["kind"] == "smt"]
        self.assertEqual((sm[0]["price"], sm[0]["stop"], sm[0]["note"]), (10.09, 10.0, "index"))
        self.assertEqual(res["status"], "be")
        self.assertIn("QQQ took its high while TEST made a lower high $10.09 (an opposing SMT): move the stop to "
                      "breakeven $10.00 (Powell)", M.event_text(s, sm[0])[1])

    def test_powell_closes_when_the_index_takes_its_high_near_the_target(self):
        # Powell: QQQ sweeps its high ahead of the stock. The SMT's high $10.10 came 77% of the way to $10.13 (the
        # stock's later, lower high $10.09 only 69%): close on the spot at the confirming close
        s = TRU.setup(model="powell10", tp1=None, target=10.13, index_sym="QQQ")
        res, ev = M.walk(s, TRU.bars_from(self.ROWS_B), M.settings(), TRU.FLAT_I, index=TRU.bars_from(self.INDEX_B))
        self.assertEqual((res["status"], res["exit"]), ("invalid", 10.06))
        self.assertIn("near the take-profit: closed on the spot (Powell", res["reason"])

    def test_powell_closes_an_opposing_smt_near_the_target(self):
        o = TRU.OpposingSmt
        s = TRU.setup(model="powell10", tp1=None, target=10.15, index_sym="QQQ")
        res, ev = M.walk(s, TRU.bars_from(o.ROWS), M.settings(), TRU.FLAT_I, index=o.index(None, 100.3))
        self.assertEqual((res["status"], res["exit"]), ("invalid", 10.10))      # 93% of the way: out on the spot
        self.assertIn("near the take-profit: closed on the spot (Powell", res["reason"])

    def test_out_when_an_fvg_is_disrespected(self):
        rows = [TRU.FLAT] * 6 + [(10.02, 10.03, 9.99, 10.01), (10.01, 10.08, 10.00, 10.07),
                                 (10.07, 10.20, 10.06, 10.18), (10.18, 10.22, 10.12, 10.20),
                                 (10.20, 10.21, 10.10, 10.11), (10.11, 10.12, 10.05, 10.06),
                                 (10.06, 10.30, 10.06, 10.28)]
        s = TRU.setup(model="werlein", tp1=None, target=10.5, step=5)
        res, ev = M.walk(s, TRU.bars_from(rows, step=5), M.settings(), TRU.FLAT_I)
        self.assertEqual((res["status"], res["exit"], res["exit_i"]), ("invalid", 10.06, 11))
        self.assertIn("closed under the bullish FVG $10.08-$10.12 that formed after the fill", res["reason"])
        res, _ = M.walk(dict(s, model="tjr"), TRU.bars_from(rows, step=5), M.settings(), TRU.FLAT_I)
        self.assertNotEqual(res["status"], "invalid")            # Werlein's rule alone


if __name__ == "__main__":
    unittest.main()
