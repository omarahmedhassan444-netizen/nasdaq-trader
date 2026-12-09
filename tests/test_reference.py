"""The consolidated reference's rules (ICT 2022, TJR, Werlein, Powell) as the models enforce them: the
buying conditions (the dollar, manipulation under the opens, Powell's no-wick rule, Werlein's four reasons,
Seek & Destroy, violent wicks, the pre-7 AM run, the deeper draw, the bias flip), the targets (internal and
external liquidity, the untouched opens, the opposing FVG, wick-to-wick on FOMC/NFP), each model's own trade
management (ICT's ladder, Powell's breakeven and trail, TJR's 15-minute exit, ICT Ep39, the 10 AM red flag)
and the daily map's PD arrays."""

import datetime
import unittest

from _load import load

E = load("nasdaq-data", "us_data")
M = load("nasdaq-data", "models")
I = load("nasdaq-data", "ict")
B = load("nasdaq-data", "bias")
N = load("nasdaq-data", "newsday")

D = datetime.date(2026, 12, 11)            # a Friday, a full session
FLAT = (10.05, 10.06, 10.04, 10.05)


def bars_from(rows, start="09:30", step=1, day=D):
    """[(o, h, l, c)] -> bars from `start` New York time, `step` minutes apart."""
    h, m = (int(x) for x in start.split(":"))
    t0 = datetime.datetime.combine(day, datetime.time(h, m))
    return [{"t": E.ts_of(E.et_to_utc(t0 + datetime.timedelta(minutes=step * k))), "o": o, "h": hi, "l": lo, "c": c,
             "v": 1000} for k, (o, hi, lo, c) in enumerate(rows)]


def daily_from(rows, first=datetime.date(2026, 11, 2)):
    """[(o, h, l, c)] -> daily bars on business days from `first`."""
    out, d = [], first
    for o, h, lo, c in rows:
        while d.weekday() >= 5:
            d += datetime.timedelta(days=1)
        t = E.ts_of(E.et_to_utc(datetime.datetime.combine(d, datetime.time(9, 30))))
        out.append({"t": t, "o": o, "h": h, "l": lo, "c": c, "v": 1e6})
        d += datetime.timedelta(days=1)
    return out


def expand15(rows):
    """15-minute candles -> 1-minute bars that aggregate back to them (the move in the first minute)."""
    out = []
    for o, h, lo, c in rows:
        out.append((o, h, lo, c))
        out += [(c, c, c, c)] * 14
    return out


def ctx(rows, levels=None, market=None, news=None, step=1, atr_d=None, bias=None, zones_below=None,
        zones_above=None, index=None):
    bars = bars_from(rows, step=step)
    c = {"symbol": "TEST", "day": D, "bars": bars, "step": step, "daily": [],
         "bias": bias if bias is not None else {"bias": "bullish", "why": ["the daily broke up"]},
         "map": {"levels": dict(levels or {}), "gaps": {},
                 "draws": {"above": [], "below": [], "zones_below": list(zones_below or []),
                           "zones_above": list(zones_above or [])},
                 "three_day": {"levels": {}, "flags": []}},
         "atr_d": atr_d, "index": {}, "index_sym": None, "news": news or {}, "market": market or {},
         "catalyst": None}
    if index:
        c["index"], c["index_sym"] = {"QQQ": bars_from(index, step=step)}, "QQQ"
    c["swings"] = I.swings(bars)
    return c


def setup(**kw):
    """A long limit at 10.00, stop 9.90 (1R = 0.10), target 10.30, confirmed at bar 0, live from bar 5."""
    s = {"symbol": "TEST", "date": D.isoformat(), "model": "tjr", "name": "TJR", "variant": "model 3",
         "entry": 10.0, "stop": 9.9, "tp1": None, "target": 10.3, "confirm_i": 0, "live_i": 5, "expire_i": 30,
         "step": 1, "live_hm": "09:35", "expire_hm": "10:00", "confirm_hm": "09:30", "rr": 3.0, "risk": 0.1}
    s.update(kw)
    return s


def kinds(ev):
    return [e["kind"] for e in ev]


FILL = (10.02, 10.03, 9.99, 10.01)                      # bar 6: the limit at 10.00 fills
ST = M.settings()


class BuyingConditions(unittest.TestCase):
    def test_the_dollar_gate(self):
        c = ctx([FLAT] * 5, market={"dxy": {"state": "rising", "change_5d_pct": 0.8}})
        self.assertIn("the dollar index is rising (+0.80% in 5 days): risk-off, no long", M.dxy_check(c, ST))
        c["market"] = {"dxy": {"state": "flat", "change_5d_pct": 0.1}, "risk": "off"}
        self.assertIn("the dollar index is flat (+0.10% in 5 days) and the indexes are not risk-on",
                      M.dxy_check(c, ST))
        c["market"]["risk"] = "on"
        self.assertIsNone(M.dxy_check(c, ST))                               # flat and risk-on: allowed
        c["market"] = {"dxy": {"state": "flat"}}
        self.assertIsNone(M.dxy_check(c, dict(ST, dxy_filter="skip")))      # skip: only a rising dollar blocks
        c["market"] = {"dxy": {"state": "rising"}}
        self.assertIsNone(M.dxy_check(c, dict(ST, dxy_filter="off")))
        c["market"] = {"dxy": {"state": "falling"}}
        self.assertIsNone(M.dxy_check(c, ST))
        self.assertIn(("riskon", "the dollar index is falling: risk-on for stocks (ICT Ep20, Ep21)"),
                      M.common_extras(c, 10.0))
        c["market"] = {}
        self.assertIsNone(M.dxy_check(c, ST))                               # no dollar data: nothing to check
        self.assertEqual(M.dxy_state(ctx([FLAT] * 3, market={"dxy": {"change_5d_pct": 0.7}})), "rising")
        self.assertEqual(M.dxy_state(ctx([FLAT] * 3, market={"dxy": {"bias": "bearish"}})), "falling")

    def test_the_dollar_gate_sits_in_the_rule_chain(self):
        st = dict(ST, chop_check=False)                                        # flat test bars are a messy chart
        c = ctx([FLAT] * 400, market={"dxy": {"state": "rising", "change_5d_pct": 0.8}})
        s = M.make(c, "tjr", "model 3", 10, 10.0, 9.9, {"target": 10.33}, ["sweep"], [("x", "one")], st,
                   extra={"drivers": ["hunt liquidity: the sweep of a low"]})
        self.assertIn("the dollar index is rising", s["why_not"])
        self.assertIn("a messy chart", M.make(c, "tjr", "model 3", 10, 10.0, 9.9, {"target": 10.33}, ["sweep"],
                                               [("x", "one")], ST)["why_not"])     # the Rattlesnake Rule first
        c["market"] = {"dxy": {"state": "falling"}}
        s = M.make(c, "tjr", "model 3", 10, 10.0, 9.9, {"target": 10.33}, ["sweep"], [("x", "one")], st)
        self.assertIn("none of Werlein's four reasons a market moves", s["why_not"])     # every trade needs one
        s = M.make(c, "tjr", "model 3", 10, 10.0, 9.9, {"target": 10.33}, ["sweep"], [("x", "one")], st,
                   extra={"drivers": ["hunt liquidity: the sweep of a low"]})
        self.assertIsNone(s["why_not"])
        self.assertEqual(s["drivers"], ["hunt liquidity: the sweep of a low"])
        self.assertTrue(s["context"][0].startswith("the confirming candle: long-legged doji (TJR D2"))

    def test_manipulation_under_the_opens(self):
        rows = [FLAT] * 30 + [(10.20, 10.22, 10.18, 10.21)] + [FLAT] * 10
        c = ctx(rows, levels={"PMO": 10.10, "O0830": 10.06})
        names = M.manipulation(c, 10.00, 5)
        self.assertEqual(len(names), 2)
        self.assertIn("pre-market open (the midnight open of a stock)", names[0])
        self.assertIn("15:30 Cairo (08:30 ET) open", names[1])
        self.assertEqual(len(M.manipulation(c, 10.08, 5)), 1)                 # under the 04:00 open only
        self.assertEqual(M.manipulation(c, 10.12, 5), [])                     # over both: no manipulation
        # from 10:00 the 10:00 open counts too (Powell's 10 AM)
        self.assertEqual(M.manipulation(c, 10.12, 31), ["the 17:00 Cairo (10:00 ET) open"])
        self.assertEqual(M.manipulation(c, 10.12, 29), [])
        # neither the 04:00 nor the 08:30 open known: the 09:30 open stands in
        self.assertEqual(M.manipulation(ctx(rows), 10.00, 5), ["the 16:30 Cairo (09:30 ET) open"])
        self.assertIn("no manipulation", M.no_manipulation(c))

    def test_powells_no_wick_rule(self):
        c = ctx([(10.05, 10.08, 10.03, 10.06)] * 10, levels={"PMO": 10.00})
        self.assertIn("rallied straight off the 11:00 Cairo (04:00 ET) pre-market open 10.00",
                      M.no_wick(c, 9, 10.05))
        self.assertIsNone(M.no_wick(c, 9, 9.99))                              # the long is under the open
        c["map"]["levels"]["PML"] = 9.95                                      # the pre-market wicked under it
        self.assertIsNone(M.no_wick(c, 9, 10.05))
        c = ctx([(10.05, 10.08, 10.03, 10.06)] * 10 + [(10.06, 10.07, 9.96, 10.05)], levels={"PMO": 10.00})
        self.assertIsNone(M.no_wick(c, 10, 10.05))                            # a lower wick under it: tapped
        # the 10:00 open, until the 14:00 4-hour candle
        rows = [FLAT] * 30 + [(10.20, 10.30, 10.19, 10.28)] + [(10.28, 10.32, 10.24, 10.30)] * 10
        c = ctx(rows)
        self.assertIn("rallied straight off the 17:00 Cairo (10:00 ET) open 10.20", M.no_wick(c, 40, 10.25))
        rows[35] = (10.28, 10.29, 10.15, 10.27)
        self.assertIsNone(M.no_wick(ctx(rows), 40, 10.25))
        self.assertFalse(ST["no_wick_rule"] is False)

    def test_seek_and_destroy(self):
        lv = {"PMH": 10.10, "PML": 9.95}
        c = ctx([FLAT, (10.05, 10.12, 10.04, 10.06), FLAT, (10.0, 10.02, 9.93, 9.99), FLAT, FLAT], levels=lv)
        self.assertIn("Seek & Destroy: before this raid the session had already run both the pre-market high 10.10 "
                      "and low 9.95", M.seek_destroy(c, 4, ST))
        self.assertIsNone(M.seek_destroy(c, 3, ST))                           # only the high was run before it
        self.assertIsNone(M.seek_destroy(c, 4, dict(ST, seek_destroy="off")))
        self.assertIsNone(M.seek_destroy(c, None, ST))

    def test_the_pre_7_am_run(self):
        c = ctx([FLAT] * 5, market={"pre7": {"sym": "QQQ", "run_pct": 1.2}})
        c["index_sym"] = "QQQ"
        s = {"model": "ict2022", "confirm_hm": "09:50", "extras": [], "entry": 10.5, "leg": (10.0, 11.0)}
        self.assertIn("QQQ ran +1.2% before 07:00 New York: an AM long needs SMT with QQQ (ICT Ep35",
                      M.pre7_check(c, s))
        s["extras"] = ["smt"]
        self.assertIn("the entry must sit in the OTE (62% or deeper; it is at 50%)", M.pre7_check(c, s))
        s["entry"] = 10.3                                                     # 70% of the leg: in the OTE
        self.assertIsNone(M.pre7_check(c, s))
        self.assertIsNone(M.pre7_check(c, dict(s, extras=[], confirm_hm="13:40")))     # the PM is not affected
        self.assertIsNone(M.pre7_check(c, dict(s, model="werlein", extras=[])))       # Werlein's SMT is built in
        self.assertIsNone(M.pre7_check(ctx([FLAT] * 5), s))

    def test_violent_wicks_after_a_release_end_the_session(self):
        news = {"events": [{"time": "10:00", "title": "ISM Services PMI"}]}
        rows = [FLAT] * 31 + [(10.05, 10.06, 9.85, 10.05)] + [FLAT] * 250
        c = ctx(rows, news=news)
        self.assertIn("violent wicks after ISM Services PMI at 17:00 Cairo (10:00 ET): the rest of this session is "
                      "skipped", M.violent_check(c, 40, ST))
        self.assertIsNone(M.violent_check(c, 29, ST))                         # before the release
        self.assertIsNone(M.violent_check(c, 245, ST))                        # the PM is another session
        self.assertIsNone(M.violent_check(ctx([FLAT] * 60, news=news), 40, ST))
        self.assertIsNone(M.violent_check(c, 40, dict(ST, violent_wick_x=0)))

    def test_a_fast_market_works_through_lunch(self):
        rows = [(10.0, 10.0, 10.0, 10.0)] * 5 + [(10.0, 10.6, 9.9, 10.5)] + [(10.5, 10.5, 10.5, 10.5)] * 200
        fast = ctx(rows, atr_d=0.5)
        self.assertTrue(M.fast_market(fast, 125, ST))
        self.assertEqual(M.window_for(fast, "ict2022", 125, ST), "11:00-13:30")      # 11:36
        self.assertIsNone(M.window_for(fast, "tjr", 125, ST))
        slow = ctx(rows, atr_d=2.0)
        self.assertFalse(M.fast_market(slow, 125, ST))
        self.assertIsNone(M.window_for(slow, "ict2022", 125, ST))
        self.assertIsNone(M.confirm_ok(fast, "ict2022", 175, ST))                   # 12:26: lunch, but fast
        self.assertEqual(M.confirm_ok(slow, "ict2022", 175, ST), "outside the model's window")

    def test_overnight_exhaustion_skips_powells_10_am_too(self):
        c = ctx([FLAT] * 60, market={"skip_am": True})
        self.assertEqual(M.confirm_ok(c, "powell10", 35, ST), "overnight exhaustion: the AM is skipped (ICT Ep9)")
        self.assertEqual(M.confirm_ok(c, "tjr", 20, ST), "overnight exhaustion: the AM is skipped (ICT Ep9)")

    def test_the_deeper_draw_under_relative_equal_lows(self):
        z = {"top": 9.80, "bottom": 9.60, "name": "daily bullish FVG 9.60-9.80", "kind": "fvg"}
        c = ctx([FLAT] * 5, atr_d=0.5, zones_below=[z])
        r = {"kind": "sweep", "equal": True, "htf": False, "extreme": 10.0}
        self.assertIn("draws to the deeper daily bullish FVG 9.60-9.80 below (ICT Ep39", M.deeper_draw(c, r))
        self.assertIsNone(M.deeper_draw(c, dict(r, equal=False)))
        self.assertIsNone(M.deeper_draw(c, dict(r, htf=True)))
        self.assertIsNone(M.deeper_draw(ctx([FLAT] * 5, atr_d=0.1, zones_below=[z]), r))   # too far below

    def test_the_bias_check(self):
        c = ctx([FLAT] * 5, bias={"bias": "bullish", "weekly": "down", "why": []})
        self.assertEqual(M.bias_check(c, ST, "ict2022")[0], False)                # a falling weekly
        c["bias"] = {"bias": "bullish", "weekly": "up", "daily_bos": {"dir": "down"}, "why": []}
        ok, _, note = M.bias_check(c, ST, "tjr")
        self.assertFalse(ok)
        self.assertIn("no TJR long until the daily breaks up (D34)", note)
        self.assertTrue(M.bias_check(c, ST, "ict2022")[0])
        c["bias"] = {"bias": "bearish", "why": []}
        half = dict(ST, counter_trend="half")
        self.assertEqual(M.bias_check(c, half, "tjr")[:2], (True, 0.1))           # TJR: 1/10th counter-bias
        self.assertEqual(M.bias_check(c, half, "ict2022")[:2], (True, 0.5))       # ICT Ep7: half
        self.assertFalse(M.bias_check(c, ST, "tjr")[0])                           # the default: skip it

    def test_tjrs_pure_50_percent_entry(self):
        rows = [(10.10, 10.12, 10.03, 10.04), (10.04, 10.08, 10.02, 10.07), (10.07, 10.09, 10.05, 10.06),
                (10.06, 10.12, 10.06, 10.11)]
        self.assertEqual(M.pure_eq(ctx(rows), 0, 3, 10.05, 9.90), 3)          # under 50%, a body back, a 1m BOS
        self.assertIsNone(M.pure_eq(ctx(rows[:3]), 0, 2, 10.05, 9.90))          # no BOS yet
        rows[1] = (10.04, 10.08, 9.85, 10.07)
        self.assertIsNone(M.pure_eq(ctx(rows), 0, 3, 10.05, 9.90))            # under the sweep: it failed

    def test_the_bias_flip(self):
        stock = expand15([(10.10, 10.22, 10.05, 10.12), (10.12, 10.14, 10.00, 10.02), (10.02, 10.06, 9.95, 10.04),
                          (10.04, 10.08, 9.99, 10.00), (10.00, 10.01, 9.90, 9.92), (9.92, 9.94, 9.85, 9.88)])
        index = [(100.0, 100.5, 99.8, 100.2)] + [(100.2,) * 4] * 7 + [(100.2, 100.8, 100.1, 100.3)] + \
            [(100.3,) * 4] * 81
        zone = {"top": 10.30, "bottom": 10.20, "name": "the daily bearish FVG 10.20-10.30", "kind": "fvg"}
        c = ctx(stock, zones_above=[zone], index=index)
        fl = M.bias_flip(c, 89)
        self.assertEqual(fl[0], 89)
        self.assertIn("the bias flipped (ICT Ep38): price respected the daily bearish FVG 10.20-10.30, a bearish SMT "
                      "at the 9:30 open", fl[1])
        self.assertIsNone(M.bias_flip(c, 88))                                 # the 15-minute FVG is not there yet
        self.assertIsNone(M.bias_flip(ctx(stock, index=index), 89))          # nothing respected above
        same = ctx(stock, zones_above=[zone], index=[(10.10, 10.22, 10.05, 10.12)] + [(10.12,) * 4] * 89)
        self.assertIsNone(M.bias_flip(same, 89))                              # no SMT: the index held too
        c["bias"]["dol"] = (10.15, "a high")
        self.assertIsNone(M.bias_flip(c, 89))                                 # the draw was reached first


class Targets(unittest.TestCase):
    def test_the_untouched_opens_are_magnets(self):
        rows = [(10.30, 10.30, 10.04, 10.05)] + [FLAT] * 28 + [(10.05, 10.21, 10.04, 10.19),
                                                               (10.20, 10.20, 10.10, 10.12)] + \
            [(10.12, 10.15, 10.10, 10.12)] * 10
        c = ctx(rows)
        lv = M.targets_above(c, 40, 10.0)
        self.assertIn((10.20, "the untouched 17:00 Cairo (10:00 ET) open (Powell: an un-wicked 10:00 open is a "
                              "magnet)"), lv)
        self.assertIn((10.30, "the untouched 16:30 Cairo (09:30 ET) open"), lv)
        self.assertEqual([n for p, n in M.targets_above(c, 29, 10.0) if "10:00" in n], [])     # not open yet
        rows[35] = (10.12, 10.20, 10.10, 10.12)                               # traded back up to it: no magnet
        self.assertEqual([n for p, n in M.targets_above(ctx(rows), 40, 10.0) if "10:00" in n], [])
        rows[30] = (10.20, 10.26, 10.10, 10.12)                               # its own candle wicked over it
        self.assertFalse(M.open_untouched(10.20, 10.26, None, []))
        self.assertTrue(M.open_untouched(10.20, 10.21, None, []))             # under Powell's minimum wick
        self.assertFalse(M.open_untouched(10.20, 10.20, 10.20, []))           # the pre-market came back to it
        # the pre-market opens: the 04:00 open untouched since its candle
        c = ctx([FLAT] * 5, levels={"PMO": 10.40, "PMO_BAR_H": 10.40, "PM_HI_AFTER_O": 10.35})
        self.assertIn((10.40, "the untouched 11:00 Cairo (04:00 ET) pre-market open (a stock's midnight open)"),
                      M.targets_above(c, 4, 10.0))
        c["map"]["levels"]["PM_HI_AFTER_O"] = 10.45
        self.assertEqual([n for p, n in M.targets_above(c, 4, 10.0) if "04:00" in n], [])

    def test_the_opposing_fvg_is_internal_liquidity(self):
        rows = [FLAT, (10.30, 10.32, 10.25, 10.26), (10.26, 10.27, 10.20, 10.21), (10.21, 10.22, 10.12, 10.13),
                (10.13, 10.15, 10.10, 10.14)] + [(10.14, 10.16, 10.12, 10.15)] * 5
        c = ctx(rows)
        lv = M.targets_above(c, 9, 10.0, "ict2022")
        fv = [p for p, n in lv if "bearish FVG" in n]
        self.assertEqual(fv, [10.22])                                         # candle 3's high, the gap's bottom
        self.assertEqual([p for p, n in M.targets_above(c, 9, 10.0, "ict2022", erl=True) if "FVG" in n], [])

    def test_one_full_target_and_tp1_over_the_legs_50(self):
        rows = [(10.0, 10.05, 9.98, 10.02), (10.02, 10.12, 10.0, 10.1), (10.1, 10.11, 10.0, 10.02),
                (10.02, 10.15, 10.01, 10.14), (10.14, 10.14, 10.05, 10.1), (10.1, 10.12, 10.04, 10.06)]
        c = ctx(rows, levels={"PDH": 10.6})
        t = M.pick_targets(c, "ict2022", 5, 10.0, 9.9, ST)
        self.assertEqual((t["tp1"], t["tp1_label"], t["target"], t["target_label"]),
                         (10.15, "the 16:33 Cairo (09:33 ET) swing high", 10.6, "yesterday's high"))
        t = M.pick_targets(c, "ict2022", 5, 10.0, 9.9, ST, tp1_floor=10.16)   # TP1 over the leg's 50%
        self.assertEqual((t["tp1"], t["target"]), (None, 10.6))
        t = M.pick_targets(c, "powell10", 5, 10.0, 9.9, ST, partials=False)
        self.assertEqual((t["tp1"], t["tp2"], t["target"]), (None, None, 10.6))
        self.assertIsNone(M.pick_targets(ctx(rows, levels={"PDH": 10.3}), "powell10", 5, 10.0, 9.9, ST,
                                         partials=False))                     # 1:3 does not pay Powell's 1:4
        self.assertEqual(ST["min_rr"]["powell10"], 4.0)                       # Powell: 1:4 to 1:6

    def test_the_projection_is_wick_to_wick_on_fomc_and_nfp(self):
        rows = [(10.0, 10.3, 9.8, 10.2), (10.2, 10.5, 10.1, 10.4)]
        self.assertEqual(M.proj_leg(ctx(rows), 0, 1), (10.0, 10.4))                    # bodies
        fomc = ctx(rows, news={"events": [{"kind": "FOMC", "time": "14:00"}]})
        self.assertEqual(M.proj_leg(fomc, 0, 1), (9.8, 10.5))                         # wicks

    def test_the_0830_data_candle_on_a_news_day(self):
        lv = {"DH0830": 10.40, "DL0830": 9.70}
        c = ctx([FLAT] * 3, levels=lv, news={"events": [{"time": "08:30", "title": "CPI"}]})
        self.assertIn((10.40, "the high of the 08:30 data candle (Powell: on an 8:30 news day)"), M.static_above(c))
        self.assertIn((9.70, "the low of the 08:30 data candle (Powell: on an 8:30 news day)"), M.static_below(c))
        quiet = ctx([FLAT] * 3, levels=lv)
        self.assertEqual([p for p, _ in M.static_above(quiet)], [])


class Management(unittest.TestCase):
    def test_powells_breakeven_when_the_legs_high_breaks(self):
        bars = bars_from([FLAT] * 6 + [FILL, (10.01, 10.10, 10.0, 10.09), (10.09, 10.1, 9.99, 10.0)] + [FLAT] * 3)
        s = setup(model="powell10", target=10.5, be_at_price=10.08)
        res, ev = M.walk(s, bars, ST, 379)
        self.assertEqual(kinds(ev), ["place", "fill", "be-move", "be"])
        self.assertEqual(ev[2]["stop"], 10.0)
        self.assertEqual(res["status"], "be")
        self.assertIn("stop to breakeven once TEST breaks $10.08 (Powell: the first internal high)",
                      M.management(s))
        self.assertIn("no partials: one full target (Powell: 1:4 to 1:6, 1:5 for consistency)", M.management(s))

    def test_the_trail_behind_fresh_displacement(self):
        rows = [FLAT] * 6 + [FILL, (10.01, 10.10, 10.0, 10.09), (10.09, 10.25, 10.08, 10.24),
                             (10.24, 10.40, 10.23, 10.39), (10.39, 10.40, 10.05, 10.10)] + [FLAT] * 3
        s = setup(model="powell10", target=10.5, be_at_price=10.08, trail=True)
        res, ev = M.walk(s, bars_from(rows), ST, 379)
        self.assertEqual(kinds(ev), ["place", "fill", "be-move", "trail", "be"])
        self.assertEqual(ev[3]["stop"], 10.07)                                # under the displacement's origin
        self.assertEqual((res["status"], res["exit"]), ("be", 10.07))
        self.assertGreater(res["R"], 0.6)
        self.assertIn("at breakeven, trail the stop only behind fresh displacement (under its origin)",
                      M.management(s))

    def test_tjr_exits_on_an_opposing_15_minute_break(self):
        rows = [(10.10, 10.15, 10.05, 10.12), (10.08, 10.09, 9.98, 10.02), (10.02, 10.10, 10.00, 10.08),
                (10.08, 10.09, 9.95, 9.96), (9.96, 10.0, 9.95, 9.99)]
        s = setup(step=15, stop=9.8, target=10.6, live_i=1, expire_i=3, live_hm="09:45", expire_hm="10:30",
                  exit_15m_bos=True)
        res, ev = M.walk(s, bars_from(rows, step=15), ST, 25)
        self.assertEqual(res["status"], "invalid")
        self.assertEqual(res["reason"], "an opposing 15-minute break of structure: a 15-minute body close under the "
                                        "15-minute low $9.98 (TJR: exit)")
        self.assertEqual(kinds(ev)[-1], "invalid")
        res, _ = M.walk(dict(s, exit_15m_bos=False), bars_from(rows, step=15), ST, 25)
        self.assertEqual(res["status"], "open")

    def test_ict_ep39_lows_swept_with_no_expansion(self):
        rows = [FLAT] * 6 + [FILL, (10.0, 10.01, 9.97, 9.99), (9.99, 10.0, 9.95, 9.96)] + [FLAT] * 3
        s = setup(model="ict2022", support=(9.98, "the order block 9.95-10.01"))
        res, ev = M.walk(s, bars_from(rows), ST, 379)
        self.assertEqual(res["status"], "invalid")
        self.assertEqual(res["reason"], "lows kept being swept with no expansion and the close pierced the order "
                                        "block 9.95-10.01: the premise is broken (ICT Ep39)")
        self.assertEqual(ev[-1]["note"], res["reason"])
        res, _ = M.walk(dict(s, support=None), bars_from(rows), ST, 379)
        self.assertNotEqual(res["status"], "invalid")

    def test_powells_10_am_red_flag(self):
        # filled and in profit at 10:00: the stop goes to breakeven
        rows = [FLAT] * 6 + [FILL, (10.02, 10.06, 10.01, 10.05), FLAT, (10.04, 10.05, 9.99, 10.0)] + [FLAT] * 3
        res, ev = M.walk(setup(model="ict2022", be_at_i=8), bars_from(rows), ST, 379)
        self.assertEqual(kinds(ev), ["place", "fill", "be-corr", "be"])
        self.assertEqual(ev[2]["stop"], 10.0)
        # filled and under water: out at the entry when it comes back
        rows = [FLAT] * 6 + [FILL, (10.0, 10.0, 9.95, 9.97), (9.97, 10.01, 9.96, 10.0)] + [FLAT] * 3
        res, ev = M.walk(setup(model="ict2022", be_at_i=8), bars_from(rows), ST, 379)
        self.assertEqual(kinds(ev), ["place", "fill", "be-corr", "be"])
        self.assertEqual((res["status"], res["exit"]), ("be", 10.0))
        # not filled by 10:00: the limit is cancelled
        res, ev = M.walk(setup(model="ict2022", be_at_i=5), bars_from([FLAT] * 12), ST, 379)
        self.assertEqual((res["status"], kinds(ev)), ("no fill", ["place", "cancel-corr"]))
        self.assertIn("QQQ and SPY moved apart into 10:00", M.management(setup(be_at_i=5))[0])

    def test_each_model_manages_its_own_way(self):
        self.assertEqual(ST["ladder_models"], ["ict2022"])
        p = M.plan_of(setup(model="powell10", be_at_price=10.08, trail=True), ST)
        self.assertEqual(p["ladder"], {})
        self.assertEqual((p["be_at_price"], p["trail"]), (10.08, True))
        self.assertTrue(p["management"])
        self.assertTrue(M.plan_of(setup(model="ict2022"), ST)["ladder"])


class Context(unittest.TestCase):
    def test_tjrs_candles(self):
        self.assertEqual(I.candle_kind({"o": 10.0, "h": 10.1, "l": 9.8, "c": 10.0}), "cross doji")
        self.assertEqual(I.candle_kind({"o": 10.0, "h": 10.2, "l": 9.9, "c": 10.0}), "inverse cross doji")
        self.assertEqual(I.candle_kind({"o": 10.0, "h": 10.2, "l": 9.8, "c": 10.0}), "long-legged doji")
        self.assertEqual(I.candle_kind({"o": 10.0, "h": 10.01, "l": 9.7, "c": 10.0}), "dragonfly doji")
        self.assertEqual(I.candle_kind({"o": 10.0, "h": 10.3, "l": 9.99, "c": 10.0}), "gravestone doji")

    def test_an_ultra_heavy_trend_day(self):
        c = ctx([(10.3, 10.4, 10.25, 10.35)] * 5, levels={"PMO": 10.1, "O0830": 10.2})
        self.assertIn("an ultra-heavy bullish trend day (ICT Ep21)", M.ultra_heavy(c, 4))
        c = ctx([(10.3, 10.4, 10.15, 10.35)] * 5, levels={"PMO": 10.1, "O0830": 10.2})
        self.assertIsNone(M.ultra_heavy(c, 4))

    def test_fomc_days_come_from_the_calendar(self):
        doc = {"events": [{"date": "2026-12-16", "kind": "FOMC"}, {"date": "2026-12-11", "kind": "CPI"},
                          {"date": "2026-10-28", "kind": "FOMC"}]}
        self.assertEqual(N.fomc_days(doc), ["2026-10-28", "2026-12-16"])

    def test_the_fomc_whipsaw_wicks_are_left_out(self):
        daily = daily_from([(10, 11, 9, 10.5), (10.5, 12, 8, 10.6)])
        cut = B.bodies_on(daily, ["2026-11-03"])
        self.assertEqual((cut[1]["h"], cut[1]["l"]), (10.6, 10.5))
        self.assertEqual((cut[0]["h"], cut[0]["l"]), (11, 9))
        self.assertIs(B.bodies_on(daily, []), daily)

    def test_the_daily_pd_arrays_under_the_price(self):
        # a down-close candle, then the displacement that leaves a daily bullish FVG, then price above both
        rows = [(20, 20.5, 19.5, 20)] * 4 + [(20, 20.2, 19, 19.2), (19.2, 21, 19.1, 20.9), (20.9, 22, 20.6, 21.8),
                                             (21.8, 22.5, 21.5, 22.2), (22.2, 22.8, 21.9, 22.5)]
        d = B.draws(daily_from(rows), 22.4)
        kinds_ = sorted(set(z["kind"] for z in d["zones_below"]))
        self.assertIn("fvg", kinds_)
        self.assertIn("ob", kinds_)
        self.assertEqual(sorted((z["bottom"], z["top"]) for z in d["zones_below"] if z["kind"] == "fvg"),
                         [(20.2, 20.6), (21, 21.5)])
        self.assertIn((19, 20.2), [(z["bottom"], z["top"]) for z in d["zones_below"] if z["kind"] == "ob"])

    def test_an_unfilled_new_week_gap(self):
        # Friday 2026-11-06 closes 20; Monday opens 21 and never comes back: the gap draws from above... below
        rows = [(19.5, 20.2, 19.4, 20)] * 5 + [(21, 21.5, 20.8, 21.3)] + [(21.3, 21.8, 21.1, 21.6)] * 4
        d = B.draws(daily_from(rows), 21.7)
        self.assertTrue(any("new-week opening gap 20.00-21.00" in n for _, n in d["below"]), d["below"])
        rows[7] = (21.3, 21.4, 19.9, 21.2)                                    # a low back to Friday's close fills it
        d = B.draws(daily_from(rows), 21.7)
        self.assertFalse(any("new-week opening gap" in n for _, n in d["below"]))


if __name__ == "__main__":
    unittest.main()
