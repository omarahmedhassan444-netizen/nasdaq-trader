"""The candles: nasdaq-playbook/guide.pine draws the guide's rules on TradingView candles with the tools' own
settings, and every ticket, plan and alert links to the stock's chart (a tap on the phone opens it)."""

import datetime
import os
import re
import unittest

from _load import FIX, PACK, load, run, workdir

E = load("nasdaq-data", "us_data")
M = load("nasdaq-data", "models")
N = load("nasdaq-data", "newsday")
A = load("nasdaq-alerts", "alerts")
T = load("nasdaq-broker", "ticket")
TM = load("tests", "test_models")

PINE = os.path.join(PACK, "nasdaq-playbook", "guide.pine")


def pine():
    with open(PINE, encoding="utf-8") as fh:
        return fh.read()


def windows(src):
    """guide.pine's window inputs: {title: "HH:MM-HH:MM"}."""
    out = {}
    for a, b, title in re.findall(r'input\.session\("(\d{4})-(\d{4})", "([^"]+)"', src):
        out[title] = "%s:%s-%s:%s" % (a[:2], a[2:], b[:2], b[2:])
    return out


class FakeReply(object):
    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False

    def read(self):
        return b""


class Links(unittest.TestCase):
    def setUp(self):
        self.saved = [(d, dict(d)) for d in (E.LISTING, M.U.LISTING)]    # this file's copy and the tools' us_data

    def tearDown(self):
        for d, kept in self.saved:
            d.clear()
            d.update(kept)

    def test_the_chart_link_asks_for_the_stocks_us_exchange(self):
        E.LISTING.pop("AAPL", None)
        self.assertEqual(E.chart_url("AAPL"), "https://www.tradingview.com/chart/?symbol=NASDAQ%3AAAPL&interval=1")
        E.LISTING["IBM"] = "NYSE"                       # learned from the screener or a chart this run
        self.assertEqual(E.chart_url("ibm", "5"), "https://www.tradingview.com/chart/?symbol=NYSE%3AIBM&interval=5")
        self.assertEqual(E.chart_url("AMEX:SPY"), "https://www.tradingview.com/chart/?symbol=AMEX%3ASPY&interval=1")

    def test_a_tap_on_the_phone_alert_opens_the_chart(self):
        sent_reqs = []

        def fake_open(req, timeout=None):
            sent_reqs.append(req)
            return FakeReply()
        cfg = {"notify_mac": False, "notify_ntfy_topic": "us-abcdefghij0123456789"}
        url = E.chart_url("NET")
        self.assertEqual(E.notify("NASDAQ TICKET NET", "body", cfg, urgent=True, _open=fake_open, click=url),
                         (["phone"], []))
        self.assertEqual(sent_reqs[0].get_header("Click"), url)
        self.assertEqual(sent_reqs[0].get_header("Priority"), "urgent")
        E.notify("NASDAQ NET", "body", cfg, _open=fake_open)                                   # no link
        E.notify("NASDAQ NET", "body", cfg, _open=fake_open, click="javascript:alert(1)")     # not a web link
        E.notify("NASDAQ NET", "body", cfg, _open=fake_open, click="http://example.com/x")   # not https
        self.assertEqual([r.get_header("Click") for r in sent_reqs[1:]], [None, None, None])

    def test_the_plan_the_order_and_every_alert_carry_the_link(self):
        M.U.LISTING["TEST"] = "NYSE"
        plan = M.plan_of(TM.setup(), M.settings())
        self.assertEqual(plan["chart"], "https://www.tradingview.com/chart/?symbol=NYSE%3ATEST&interval=1")
        kept = M.plan_of(TM.setup(chart="https://www.tradingview.com/chart/?symbol=AMEX%3ATEST&interval=1"),
                         M.settings())
        self.assertIn("AMEX%3ATEST", kept["chart"])      # the link made where the exchange was known wins
        plan.update(order_type="limit", good_from="09:35", good_until="10:00")
        rules = A.rules_from_plan(plan)
        self.assertTrue(rules)
        self.assertEqual(set(r["chart"] for r in rules), {plan["chart"]})
        order = {"symbol": "TEST", "side": "buy", "qty": "10", "type": "limit", "limit_price": "10.00",
                 "stop_loss_stop_price": "9.90", "take_profit_limit_price": "10.30", "order_class": "bracket",
                 "plan": {"entry": 10.0, "tp1": 10.1, "chart": plan["chart"]}}
        self.assertEqual(T.chart_of(order), plan["chart"])
        self.assertEqual(T.pine_of(order), "; its Ticket box: 10.00/9.90/10.30/10.10")
        self.assertEqual(T.pine_of(dict(order, side="sell")), "")
        T.E.LISTING.pop("ABC", None)
        self.assertIn("NASDAQ%3AABC", T.chart_of({"symbol": "ABC"}))
        self.assertIsNone(T.chart_of({}))


class PasteLines(unittest.TestCase):
    """The lines day.py prints for guide.pine's two boxes are what the indicator parses."""

    def test_the_ticket_box(self):
        self.assertEqual(E.pine_ticket(373.36, 369.99, 385.85, 377.57), "373.36/369.99/385.85/377.57")
        self.assertEqual(E.pine_ticket(373.36, 369.99, 385.85, 377.57, 380.1), "373.36/369.99/385.85/377.57/380.10")
        self.assertEqual(E.pine_ticket(0.4567, 0.41, 0.55), "0.4567/0.4100/0.5500")      # sub-dollar ticks
        self.assertEqual(E.pine_ticket(10, 9.9, 10.3, None, 10.2), "10.00/9.90/10.30")   # no TP2 without TP1
        self.assertRegex(E.pine_ticket(10, 9.9, 10.3, 10.1, 10.2), r"^\d+\.\d+(/\d+\.\d+){2,4}$")

    def test_the_news_times_box(self):
        v = {"blackouts": [("09:55", "10:30", "ISM"), ("13:55", "14:30", "FOMC"), ("14:25", "15:00", "presser")],
             "events": [{"time": "08:30"}, {"time": "10:00"}, {"time": "14:00"}, {"time": "14:30"}, {"time": ""}],
             "readings": [{"time": "08:30"}]}
        self.assertEqual(N.pine_times(v), "08:30,10:00/30,14:00/30,14:30/30")
        v["blackouts"][0] = ("09:55", "10:15", "a 15-minute wait")
        self.assertEqual(N.pine_times(v).split(",")[1], "10:00/15")
        self.assertEqual(N.pine_times({"blackouts": [], "events": []}), "")
        self.assertRegex(N.pine_times(v), r"^\d\d:\d\d(/\d+)?(,\d\d:\d\d(/\d+)?)*$")

    def test_the_early_close_box(self):
        self.assertEqual(N.pine_early_close(datetime.date(2026, 11, 27)), "13:00")     # the day after Thanksgiving
        self.assertEqual(N.pine_early_close(datetime.date(2026, 12, 11)), "")          # a normal day
        self.assertEqual(N.pine_early_close(datetime.date(2026, 12, 12)), "")          # a Saturday

    def test_news_prints_the_line_for_the_chart(self):
        code, out = run("nasdaq-news", "news", ["--tickers", "MGNI", "--offline", os.path.join(FIX, "news"),
                                                "--now", "2026-12-09 09:00", "--dry-run", "--no-moves"], workdir())
        self.assertIn("On the chart: paste 14:00/30,14:30/30 into nasdaq-playbook/guide.pine's News times box", out)


class GuidePine(unittest.TestCase):
    """guide.pine is the tool's rules on the candles: the same windows, waits and thresholds."""

    @classmethod
    def setUpClass(cls):
        cls.src = pine()
        cls.win = windows(cls.src)

    def test_a_pine_v6_indicator_on_the_chart(self):
        self.assertTrue(self.src.startswith("//@version=6\n"))
        self.assertIn('indicator("nasdaq-trader guide", shorttitle = "guide", overlay = true', self.src)
        self.assertIn("calc_bars_count = 5000)", self.src)     # the last 5,000 candles only: it loads in seconds
        self.assertIn('tkSide = tkShort ? "SELL SHORT LIMIT (paper) " : "BUY LIMIT "', self.src)   # a paper short
        self.assertIn('NY = "America/New_York"', self.src)
        self.assertIn('CAIRO = "Africa/Cairo"', self.src)
        self.assertIn('" Cairo (" + str.format_time(t, "HH:mm", NY) + " NY)"', self.src)      # Cairo (New York)
        self.assertIn("Not financial advice.", self.src)

    def test_the_windows_are_the_models_windows(self):
        d = M.DEFAULTS
        w = self.win
        self.assertEqual(w["AM kill zone: ICT, TJR, Werlein"], d["am_window"])
        self.assertEqual(w["Powell's 10 AM hour"], d["powell_window"])
        self.assertEqual(w["Lunch: no new entries (ICT Ep16)"], d["lunch"])
        self.assertEqual(w["PM kill zone: ICT"], d["pm_window"])
        self.assertEqual(w["No new entries"], "%s-%s" % (d["no_entries_after"], d["flat_by"]))
        self.assertEqual(w["Flat: sell what is left"], "%s-%s" % (d["flat_by"], E.REG_CLOSE.strftime("%H:%M")))
        self.assertEqual(w["Werlein's first macro"], "09:45-09:50")
        self.assertIn("the first macro 09:45-09:50", M.macro_extra.__doc__)

    def test_the_news_wait_and_the_thresholds_are_the_tools(self):
        wait = re.search(r'newsWait = input\.int\((\d+), ', self.src).group(1)
        self.assertEqual(int(wait), N.DEFAULTS["news_wait_min"])
        self.assertIn("nyMin >= t - 5 and nyMin < t + w", self.src)            # 5 minutes before the release
        self.assertIn("math.max(3 * tickOf(p), p * 0.001)", self.src)          # models.min_wick
        self.assertAlmostEqual(M.min_wick(5.0), 0.03)                           # 3 ticks
        self.assertAlmostEqual(M.min_wick(200.0), 0.2)                          # 0.1% of the price
        self.assertIn("math.max(2 * tickOf(close), 0.0005 * close)", self.src)  # the equal-levels tolerance
        self.assertIn("dxy5 > 0.5", self.src)                                   # bias.market: rising over +0.5%
        self.assertIn("close[1] / close[6] - 1", self.src)                      # the 5-day change of the dollar
        self.assertIn("nyMin <= 840", self.src)                                 # the 10:00 open until 14:00

    def test_an_early_close_day_moves_the_windows(self):
        """On a 13:00 close the tool moves the last entry and the flat time up and drops the PM window; the
        indicator takes the close in its Early close box and does the same."""
        src = self.src
        self.assertIn('closeIn = input.string("", "Early close (New York)"', src)
        self.assertIn("shift = closeMin > 570 and closeMin < 960 ? 960 - closeMin : 0", src)   # 960 = 16:00; empty or a typo moves nothing
        self.assertIn("inPm = not early and ", src)                               # no PM window on a short day
        self.assertIn("time(timeframe.period, lateSh, NY)", src)
        self.assertIn("time(timeframe.period, flatSh, NY)", src)
        self.assertIn("winStart(lateWin) - shift", src)
        self.assertIn("winStart(flatWin) - shift", src)
        self.assertIn("nyMin >= winEnd(flatWin) - shift", src)                    # the session is over from the close
        text = src[src.index("windowText() =>"):src.index("newsText() =>")]
        self.assertLess(text.index("else if inFlat"), text.index("else if inLun"))   # 12:30-13:00 reads as flat
        self.assertLess(text.index("else if inLate"), text.index("else if inLun"))
        for name in ("PM kill zone", "No new entries", "Flat by"):
            line = [l for l in src.splitlines() if l.startswith("bgcolor(") and 'title = "%s"' % name in l][0]
            self.assertIn("showWin and isReg and", line, name)                    # shaded in the regular session only

    def test_the_early_close_box_moves_the_last_day_only(self):
        """The Early close box is the chart's last day's, as the News times and Ticket boxes: the earlier, normal days
        on the chart keep 15:30, 15:50 and their PM kill zone."""
        src = self.src
        self.assertIn("early = shift > 0 and isLastDay", src)
        self.assertIn("inPm = not early and not na(time(timeframe.period, pmWin, NY))", src)
        self.assertIn("inLateN = not na(time(timeframe.period, lateWin, NY))", src)
        self.assertIn("inFlatN = not na(time(timeframe.period, flatWin, NY))", src)
        self.assertIn("inLate = early ? inLateE : inLateN", src)
        self.assertIn("inFlat = early ? inFlatE : inFlatN", src)

    def test_a_180_minute_shift_gives_the_tools_early_close_numbers(self):
        w = self.win

        def moved(win, shift):
            a, b = win.split("-")
            f = lambda t, d: "%02d:%02d" % divmod(int(t[:2]) * 60 + int(t[3:]) - d, 60)
            return f(a, shift), f(b, shift)
        day = datetime.date(2026, 11, 27)
        ds = M.day_settings(M.settings(), day)
        close = E.session(day)[1]
        shift = (E.REG_CLOSE.hour * 60 + E.REG_CLOSE.minute) - (close.hour * 60 + close.minute)
        self.assertEqual(shift, 180)
        self.assertEqual(moved(w["No new entries"], shift)[0], ds["no_entries_after"])     # 12:30
        self.assertEqual(moved(w["Flat: sell what is left"], shift)[0], ds["flat_by"])     # 12:50
        self.assertEqual(moved(w["Flat: sell what is left"], shift)[1], close.strftime("%H:%M"))
        self.assertEqual(ds["pm_window"], "00:00-00:00")                                    # no PM window
        self.assertEqual((ds["no_entries_after"], ds["flat_by"]), ("12:30", "12:50"))

    def test_the_lunch_text_keeps_the_fast_market_exception(self):
        line = [l for l in self.src.splitlines() if 's := "lunch: no new entries (ICT Ep16)' in l][0]
        self.assertIn("fast market", line)
        self.assertIn("discount FVG", line)
        self.assertIn("Ep38", line)

    def test_the_lunch_exception_reads_for_both_sides(self):
        # every rule the same on a paper short (its mirror): a long's discount FVG is a short's premium one
        line = [l for l in self.src.splitlines() if 's := "lunch: no new entries (ICT Ep16)' in l][0]
        self.assertIn("discount FVG, a premium one for a paper short", line)

    def test_every_line_closes_its_brackets(self):
        """A cheap guard against a broken edit: Pine statements here are one line each."""
        for n, line in enumerate(self.src.splitlines(), 1):
            if line.lstrip().startswith("//"):
                continue
            code = re.sub(r'"[^"]*"', '""', line)
            self.assertEqual(code.count('"') % 2, 0, "line %d: %s" % (n, line))
            for a, b in ("()", "[]"):
                self.assertEqual(code.count(a), code.count(b), "line %d: %s" % (n, line))
            self.assertFalse(code.rstrip().endswith((",", "+", "(", " and", " or", "?", ":")),
                             "line %d continues on the next line: %s" % (n, line))
            self.assertNotIn("\t", line, "line %d has a tab" % n)
            indent = len(line) - len(line.lstrip(" "))
            self.assertEqual(indent % 4, 0, "line %d is not indented in fours: %s" % (n, line))


if __name__ == "__main__":
    unittest.main()
