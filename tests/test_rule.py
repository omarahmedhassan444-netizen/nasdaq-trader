"""The stocks in play (rule.py) and the pool (pool.py) on 2026-12-07 (real bars): who the guide's four models
watch, graded on the daily bias, and today's focus."""

import calendar
import datetime
import unittest

from _load import DAY, load

E = load("nasdaq-data", "us_data")
R = load("nasdaq-data", "rule")
P = load("nasdaq-data", "pool")
D = datetime.date(2026, 12, 7)
SYMS = ["AAL", "CDNA", "JD", "MGNI", "TLN"]


class InPlay(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.intra, cls.daily, failed = P.history(SYMS, offline=DAY)
        assert not failed, failed
        cls.st = R.settings()
        cls.now = E.et_to_utc(datetime.datetime(2026, 12, 7, 9, 36))
        cls.cands, cls.top, cls.skipped = P.rank(cls.intra, cls.daily, D, cls.st, None, cls.now)

    def test_defaults(self):
        st = self.st
        self.assertEqual((st["range_minutes"], st["min_rvol"], st["top_n"], st["rvol_days"]), (5, 1.0, 20, 14))
        self.assertEqual((st["min_price"], st["min_dollar_volume"], st["min_atr"]), (5.0, 20000000.0, 0.5))
        self.assertEqual(R.settings({"min_price": 10, "top_n": ""}, min_rvol=2)["min_price"], 10)
        self.assertEqual(R.settings({"top_n": ""})["top_n"], 20)                # a blank key keeps the default
        with self.assertRaises(R.RuleError):
            R.settings(range_minutes=7)

    def test_the_opening_range_and_its_relative_volume(self):
        self.assertEqual(self.skipped, {})
        by = {c["symbol"]: c for c in self.cands}
        self.assertEqual([c["symbol"] for c in self.top], ["MGNI", "CDNA", "TLN", "JD"])     # highest RVOL first
        m = by["MGNI"]
        self.assertAlmostEqual(m["rvol"], 24.84, places=2)
        self.assertEqual((m["range"]["open"], m["range"]["high"], m["range"]["low"], m["green"]),
                         (29.645, 30.65, 29.62, True))
        self.assertEqual(m["gap_pct"], 2.72)
        self.assertEqual(by["AAL"]["why_not"], "moves too little (ATR under $0.50)")
        self.assertNotIn("levels", m)              # no buy stop: the models make every entry

    def test_the_watchlist_is_the_stocks_in_play(self):
        watch = [c["symbol"] for c in P.watchlist(self.cands, 20, 1.5)]
        self.assertEqual(watch, ["MGNI", "CDNA", "TLN", "JD"])
        self.assertEqual([c["symbol"] for c in P.watchlist(self.cands, 2, 1.5)], ["MGNI", "CDNA"])
        self.assertEqual([c["symbol"] for c in P.watchlist(self.cands, 20, 9.5)], ["MGNI", "CDNA"])
        self.assertEqual([c["symbol"] for c in P.watchlist(self.cands, 20, 1.5, halted={"MGNI"})],
                         ["CDNA", "TLN", "JD"])

    def test_graded_on_the_daily_bias_and_the_focus(self):
        watch = P.watchlist(self.cands, 20, 1.5)
        info = dict((c["symbol"], P.in_play_info(c, self.daily.get(c["symbol"]), D)) for c in watch)
        self.assertEqual(info["CDNA"]["bias"]["bias"], "bullish")
        self.assertEqual(info["CDNA"]["grade"], ("A", "daily bias bullish, the weekly rising with it"))
        self.assertEqual(info["MGNI"]["grade"], ("skip", "no daily bias: chop (TJR D44; ICT Ep40)"))
        self.assertEqual(info["MGNI"]["catalyst"], "opening-range RVOL 24.8x")
        mgni = [c for c in watch if c["symbol"] == "MGNI"][0]
        self.assertEqual(P.in_play_info(mgni, self.daily["MGNI"], D, gap=2.72)["catalyst"],
                         "opening-range RVOL 24.8x, a +2.7% pre-market gap")
        self.assertTrue(all(b["t"] < E.ts_of(E.et_to_utc(datetime.datetime(2026, 12, 7, 0, 0)))
                            for b in info["CDNA"]["daily"]))          # today's daily bar is not a closed day yet
        syms = [c["symbol"] for c in watch]
        self.assertEqual(P.focus(syms, info, 2), ["CDNA"])           # a skip grade never makes the focus
        self.assertEqual(P.focus(syms, info, 0), syms)                # 0: every stock in play

    def test_earnings_day_is_left_out(self):
        cands, top, _ = P.rank(self.intra, self.daily, D, self.st, {"MGNI": "2026-12-07"}, self.now)
        self.assertEqual([c["symbol"] for c in top], ["CDNA", "TLN", "JD"])
        self.assertEqual({c["symbol"]: c.get("why_not") for c in cands}["MGNI"], "earnings 2026-12-07")
        self.assertEqual([c["symbol"] for c in P.watchlist(self.cands, 20, 1.5, earnings={"MGNI": "x"})],
                         ["CDNA", "TLN", "JD"])

    def test_no_peeking_before_the_range_closes(self):
        early = E.et_to_utc(datetime.datetime(2026, 12, 7, 9, 34))
        cands, top, skipped = P.rank(self.intra, self.daily, D, self.st, None, early)
        self.assertEqual(top, [])
        self.assertEqual(sorted(skipped), SYMS)
        self.assertEqual(skipped["MGNI"], "no complete 5-minute range on 2026-12-07")

    def test_the_daily_context_is_from_the_days_before(self):
        ctx = R.daily_context(P.before(self.daily["CDNA"], D))
        dc = R.context_on(ctx, D)
        self.assertEqual((dc["prev_close"], dc["after"]), (83.24, datetime.date(2026, 12, 4)))
        self.assertAlmostEqual(dc["atr"], 4.7045, places=3)

    def test_ticks_and_the_early_close(self):
        self.assertEqual((R.tick(0.5), R.tick(30)), (0.0001, 0.01))
        self.assertEqual(R.shift_for_close(datetime.date(2026, 11, 27), datetime.time(15, 50)), datetime.time(12, 50))
        self.assertEqual(R.shift_for_close(D, datetime.time(15, 50)), datetime.time(15, 50))


class Premarket(unittest.TestCase):
    ROWS = [
        {"symbol": "BIG", "exchange": "NASDAQ", "type": "stock", "close": 50.0, "average_volume_10d_calc": 4000000,
         "Value.Traded": 200000000, "premarket_gap": 4.0, "premarket_volume": 300000, "premarket_close": 52.0,
         "earnings_release_next_date": calendar.timegm((2026, 12, 7, 21, 5, 0))},      # 16:05 New York, today
        {"symbol": "DOWN", "exchange": "NYSE", "type": "stock", "close": 20.0, "average_volume_10d_calc": 3000000,
         "Value.Traded": 60000000, "premarket_gap": -3.0, "premarket_volume": 90000, "premarket_close": 19.4},
        {"symbol": "QUIET", "exchange": "NYSE", "type": "stock", "close": 80.0, "average_volume_10d_calc": 900000,
         "Value.Traded": 72000000, "premarket_gap": 0.5, "premarket_volume": 70000, "premarket_close": 80.4},
        {"symbol": "THIN", "exchange": "NASDAQ", "type": "stock", "close": 9.0, "average_volume_10d_calc": 100000,
         "Value.Traded": 900000, "premarket_gap": 9.0, "premarket_volume": 500000, "premarket_close": 9.8},
        {"symbol": "ETFX", "exchange": "NASDAQ", "type": "fund", "close": 40.0, "average_volume_10d_calc": 9000000,
         "Value.Traded": 360000000, "premarket_gap": 3.0, "premarket_volume": 100000, "premarket_close": 41.2},
        {"symbol": "PENNY", "exchange": "NASDAQ", "type": "stock", "close": 2.0, "average_volume_10d_calc": 90000000,
         "Value.Traded": 180000000, "premarket_gap": 20.0, "premarket_volume": 9000000, "premarket_close": 2.4},
    ]

    def test_the_pool_is_day_tradable_stocks(self):
        rows = P.pool_rows({}, rows=self.ROWS)
        self.assertEqual([r["symbol"] for r in rows], ["BIG", "QUIET", "DOWN"])     # most traded first
        self.assertEqual([r["symbol"] for r in P.pool_rows({"blocked": ["big"]}, rows=self.ROWS)], ["QUIET", "DOWN"])

    def test_the_movers_and_their_earnings(self):
        movers = P.premarket(P.pool_rows({}, rows=self.ROWS))
        self.assertEqual([m["symbol"] for m in movers], ["BIG", "DOWN"])             # a 2% gap either way
        self.assertEqual((movers[0]["premarket_dollars"], movers[1]["premarket_gap"]), (15600000, -3.0))
        emap = P.earnings_map(P.pool_rows({}, rows=self.ROWS))
        self.assertEqual(emap, {"BIG": "2026-12-07 16:05"})
        self.assertIn("BIG", P.earnings_today(emap, D))
        self.assertEqual(P.earnings_today(emap, datetime.date(2026, 12, 8)), {})

    def test_a_mover_is_graded_on_its_daily_bias(self):
        _, daily, _ = P.history(["CDNA", "MGNI"], offline=DAY)
        g = P.premarket_grade({"symbol": "CDNA", "premarket_price": 85.7}, daily["CDNA"], D)
        self.assertEqual(g[:2], ("A", "daily bias bullish, the weekly rising with it"))
        self.assertEqual(P.premarket_grade({"symbol": "MGNI", "premarket_price": 30.5}, daily["MGNI"], D)[0], "skip")
        self.assertIsNone(P.premarket_grade({"symbol": "X", "premarket_price": 10}, daily["CDNA"][:5], D))


if __name__ == "__main__":
    unittest.main()
