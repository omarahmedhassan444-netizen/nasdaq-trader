#!/usr/bin/env python3
"""The guide's four setups, on US stocks. Written long (this pack sizes long trades for a cash account); a
short is the same models on the chart's mirror, on paper only (context_short, scan_short, "shorts": "paper"
or "off"). They are the ONLY way this pack trades.

    ict2022   ICT 2022 Mentorship. Its two triggers (Ep24): (1) a liquidity raid: a sweep of sell
              stops (a wick under an old low and a close back above it; a run does not count, Ep23)
              or (2) a tap into an older higher-time-frame bullish FVG (piercing its edge is enough).
              Then a displacement that closes above the nearest short-term high (the MSS, Ep3, Ep5)
              leaving an FVG inside the leg, found on the highest time frame that shows one
              (Ep6, Ep25: 5m, 4m, 3m, 2m, 1m); a limit at that FVG at or under the leg's 50% (Ep25);
              stop under the swept low (Ep2); first partial at internal liquidity, runner to external
              (Ep6). AM 09:30-11:00, PM 13:30-15:30 (the lunch low joins the pools at 13:00, Ep30,
              Ep41); from 15:00 on a Consolidation Day the MOC profile: a stop run under the day's
              low back to the day's 50% (Ep32).
    tjr       TJR Boot Camp model 4 (D30, the safest, for beginners): a sweep, a 5-minute break of
              structure (a BODY close over the last high by his 2-candle rule, D6) or a 5-minute
              iFVG, then the retracement into the order block (first, D20) or the FVG, strictly in
              discount (D26, D28); never a blind limit into an FVG: a 1-minute reaction or BOS in it
              first (D16); stop beyond the sweep plus a buffer (D38); TP1 at least 1:1 (D37);
              targets on the 5-minute chart, never 1-minute micro levels (D37). 09:30-11:00 (D29).
    werlein   Justin Werlein's Forever Model: SMT (the stock held its low while its index took its
              own = the stronger asset), then a CISD close with displacement (or an iFVG); a limit
              on the retest of the CISD; stop at the protected swing; target the opposing liquidity
              or the -2.0 standard deviation of the manipulation leg; at least 1:2. NY AM.
    powell10  Powell's 10 AM model: the 10:00 open, a first push under it into a PD array with no
              opposing wick, two 1-minute closes back above it, then a limit on the retest of 10:00
              only once 10:00 sits at 0.50-0.79 of the unbalanced leg (his anchor matrix: under 0.50
              is premium, past 0.79 too extended); stop under the manipulation wick; 1:3 or better.
              Also the no-wick rule: a fall straight from 10:00 with no upper wick returns to the
              untouched open. 10:00-11:00.

Every setup needs at least 3 stacked confluences (Powell), the model's minimum reward-to-risk, a
stop wide enough that the costs stay under max_cost_r (0.25R; ICT Ep24: every trade starts
underwater), the daily bias bullish (TJR D29, D34, D44: no counter-daily trades; ICT Ep40 and
Werlein: no bias = no trade) inside a weekly that is not falling, a clean chart (ICT Ep19's
Rattlesnake Rule; Powell's disrespected 15-minute FVGs) and the time windows. And the buying
conditions of the consolidated reference: the dollar index not rising (DXY bearish / risk-on),
price manipulated UNDER the midnight open (a stock's 04:00 pre-market open), the 08:30 open or,
from 10:00, the 10:00 open (TJR and Werlein too); never a long above a midnight or 10:00 open that
price rallied straight off with no lower wick (Powell's no-wick rule); at least one of Werlein's
four reasons a market moves (hunt liquidity, generate liquidity, rebalance an inefficiency,
rebalance to equilibrium); no Seek & Destroy (both sides of the pre-market range already run); no
violent wicks after a release in the session; TJR D19's fraction rule on the numbers released by the
confirming candle (official.py: worse than forecast = bad for USD = stocks up, a confluence; better =
good for USD = stocks down, context against the long, a block with "news_fraction": "strict"; price
action overrides the headline); after a strong index-futures run before 07:00 an AM
long needs SMT (and the OTE after a run up, ICT Ep35); relative equal lows are no automatic buy
when the daily draws to a deeper FVG just below (Ep39); the bias is abandoned when ICT Ep38's
four signs show. Targets: TP1 and TP2 at internal liquidity above the leg's 50% (untraded swing
highs, the opposing bearish FVGs, Werlein's propulsion block), the final target at external
liquidity (the map's highs, relative equal highs, today's high, the un-wicked midnight, 08:30,
09:30 and 10:00 opens, unfilled gaps; the -1 standard deviation with nothing to the left).

The grade counts only the EXTRA confluences, the ones a setup can have or not (an HTF level swept,
the daily bias, SMT, OTE, the order block, PO3 discount, risk-on, three drives, the macro times...):
A+ = 3 or more, A = 2, B = 1, C = none. The grade ranks setups (the best goes first); it is not a
gate unless "min_grade" says so, because the one teacher who trades "A+ only", Werlein, means all four
of his pillars, and his model here requires all four.

The heads-up rule: a limit is only counted as filled lead_min (5) minutes after the setup is
confirmed; a touch sooner is LATE (skipped, never chased). walk() then manages it the guide's way:
half off at the first target with the stop to breakeven (ICT Ep14; Werlein), half of the rest at a
second target (TJR D37: 3-4 targets; ICT Ep14's three), the stop 25% closer at 50% of the way and to
breakeven at 75% (ICT Ep41's ladder), out at the close of a candle under an intermediate low that
formed by rebalancing a bullish FVG (ICT Ep12, Ep39: the premise is broken), out after max_hold_min
(120: ICT Ep21) or at flat_by. Per model: Powell takes no partials (one full target at 1:4 or
better) and moves the stop to breakeven once the leg's high breaks; Werlein and Powell trail the
stop behind fresh displacement once at breakeven; TJR leaves on an opposing 15-minute break of
structure; a trade with no expansion that keeps sweeping lows into its supporting order block is
cut (ICT Ep39); a position open into Powell's 10 AM red flag (QQQ and SPY apart) goes to breakeven.
Costs: the entry and the targets are limit orders (fees only); a stop or a market exit also pays
slippage. Not financial advice.
"""

import datetime
import math
import re

import ict as I
import official as O
import us_data as U

MODELS = ("ict2022", "tjr", "werlein", "powell10")
NAMES = {"ict2022": "ICT 2022", "tjr": "TJR", "werlein": "Werlein Forever", "powell10": "Powell 10 AM"}
GRADES = ("A+", "A", "B", "C")
DEFAULTS = {"am_window": "09:30-11:00", "pm_window": "13:30-15:30", "lunch": "12:00-13:00",
            "pm_raid": "13:30-14:30", "powell_window": "10:00-11:00", "moc_from": "15:00",
            "no_entries_after": "15:30", "flat_by": "15:50", "fast_lunch": "11:00-13:30",
            "lead_min": 5, "expire_min": 30, "max_hold_min": 120, "partial_pct": 50, "partial2_pct": 50,
            "min_confluences": 3, "buffer_ticks": 2, "tjr_buffer_ticks": 4, "displacement_k": 1.5,
            "counter_trend": "skip", "neutral_bias": "skip", "chop_check": True, "max_poke_atr": 0.1,
            "mss_within_min": 45, "fvg_cascade": [5, 4, 3, 2, 1], "invalid_exit": True, "min_index_corr": 0.5,
            "fee_pct": 0.003, "slippage_pct": 0.05, "max_cost_r": 0.25, "commission_per_share": 0.0,
            "commission_per_order": 0.0,
            "min_grade": "", "focus": 1, "ladder_models": ["ict2022"], "lunch_partial_models": ["ict2022"],
            "ob_trail_models": ["ict2022"], "numbers_blind_models": ["ict2022"], "shorts": "paper", "dxy_filter": "strict", "no_wick_rule": True,
            "seek_destroy": "skip", "fast_market_atr": 1.0, "powell_1m_entries": False,
            "werlein_smt_tf": 5, "fvg_exit_models": ["werlein"],
            "violent_wick_x": 3.0, "post_news_min": 30, "tjr_counter_size": 0.1, "news_fraction": "confluence",
            "grade_extras": {"A+": 3, "A": 2, "B": 1},
            "min_rr": {"ict2022": 2.0, "tjr": 1.5, "werlein": 2.0, "powell10": 4.0},
            "tp1_min_r": {"ict2022": 0.8, "tjr": 1.0, "werlein": 2.0, "powell10": 1.0},
            "last_entry": {"ict2022": "10:45"}}
DICTS = ("min_rr", "tp1_min_r", "grade_extras", "last_entry")


COST_KEYS = ("fee_pct", "slippage_pct", "commission_per_share", "commission_per_order")


def settings(cfg=None):
    """DEFAULTS, then your broker's costs from the top of the config (the same keys nasdaq-budget and nasdaq-risk
    read: fee_pct, slippage_pct, commission_per_share, commission_per_order), then "models_settings"."""
    s = dict(DEFAULTS)
    for k in COST_KEYS:
        v = (cfg or {}).get(k)
        if v not in (None, ""):
            s[k] = float(v)
    for k in DICTS:
        s[k] = dict(DEFAULTS[k])
    s["fvg_cascade"] = list(DEFAULTS["fvg_cascade"])
    s["ladder_models"] = list(DEFAULTS["ladder_models"])
    s["lunch_partial_models"] = list(DEFAULTS["lunch_partial_models"])
    s["ob_trail_models"] = list(DEFAULTS["ob_trail_models"])
    s["numbers_blind_models"] = list(DEFAULTS["numbers_blind_models"])
    s["fvg_exit_models"] = list(DEFAULTS["fvg_exit_models"])
    for k, v in ((cfg or {}).get("models_settings") or {}).items():
        if k in DICTS and isinstance(v, dict):
            s[k].update(v)
        elif k in DEFAULTS and v not in (None, ""):
            s[k] = v
    return s


def minus_hm(hhmm, minutes):
    t = datetime.datetime.strptime(hhmm, "%H:%M") - datetime.timedelta(minutes=minutes)
    return t.strftime("%H:%M")


def day_settings(st, day):
    """The settings for one day: on an early-close day (13:00) no_entries_after and flat_by move up with the
    close (15:50 -> 12:50) and there is no PM session. Calling it twice changes nothing."""
    sess = U.session(day)
    if not sess or sess[1] >= U.REG_CLOSE or st.get("early_close") == str(day):
        return st
    shift = (U.REG_CLOSE.hour * 60 + U.REG_CLOSE.minute) - (sess[1].hour * 60 + sess[1].minute)
    st = dict(st)
    for k in ("no_entries_after", "flat_by"):
        st[k] = minus_hm(st[k], shift)
    st["pm_window"] = "00:00-00:00"
    st["early_close"] = str(day)
    return st


def grade_of(n_extras, st=None):
    ge = (st or DEFAULTS)["grade_extras"]
    for g in ("A+", "A", "B"):
        if n_extras >= int(ge[g]):
            return g
    return "C"


def grade_ok(grade, minimum):
    """Is `grade` at least `minimum` ("A+" > "A" > "B" > "C")?"""
    if not minimum:
        return True
    return GRADES.index(grade) <= GRADES.index(minimum) if grade in GRADES and minimum in GRADES else False


# ---------------------------------------------------------------- time helpers

def hm(c, i):
    """New York "HH:MM" when bar i CLOSES."""
    return (I.et(c["bars"][i]) + datetime.timedelta(minutes=c["step"])).strftime("%H:%M")


def start_hm(c, i):
    return I.et(c["bars"][i]).strftime("%H:%M")


def cl(c, hhmm):
    """A New York "HH:MM" of the setup's day as you read it: "17:00 Cairo (10:00 ET)"."""
    return "%s Cairo (%s ET)" % (U.cairo_hm(hhmm, c["day"]), hhmm)


def _win(text):
    a, b = text.split("-")
    return a.strip(), b.strip()


def in_window(t, text):
    a, b = _win(text)
    return a <= t <= b


def window_of(model, t, st):
    """The window a setup confirmed at New York `t` belongs to, or None."""
    if model == "powell10":
        return st["powell_window"] if in_window(t, st["powell_window"]) else None
    if in_window(t, st["am_window"]):
        return st["am_window"]
    if model == "ict2022" and in_window(t, st["pm_window"]):
        return st["pm_window"]
    return None


def index_at(c, hhmm):
    """The index of the bar that starts at or after New York hh:mm, also for bars still to come (bar k
    starts at the first bar's time + k * step: session_bars fills the gaps)."""
    t0 = I.et(c["bars"][0])
    mins = int(hhmm[:2]) * 60 + int(hhmm[3:5]) - (t0.hour * 60 + t0.minute)
    return max(0, -(-mins // c["step"]))


def open_10(c):
    """The 10:00 open (the 4-hour candle's open, Powell) and its bar once that bar is there. -> (price, i)
    or (None, None)."""
    i10 = index_at(c, "10:00")
    if i10 < len(c["bars"]) and start_hm(c, i10) == "10:00":
        return c["bars"][i10]["o"], i10
    return None, None


def min_wick(price):
    """Powell: a 2-point wick on NQ is no manipulation. The smallest wick that counts on a stock: 3 ticks or
    0.1% of the price."""
    return max(3 * I.tick(price), price * 0.001)


def fast_market(c, ci, st):
    """ICT Ep38's fast market: today's range through bar ci is at least fast_market_atr daily ATRs."""
    atr_d = c.get("atr_d")
    if not atr_d or not st.get("fast_market_atr"):
        return False
    seg = c["bars"][:ci + 1]
    return max(b["h"] for b in seg) - min(b["l"] for b in seg) >= float(st["fast_market_atr"]) * atr_d


def window_for(c, model, ci, st):
    """window_of() for a setup confirmed at bar ci, with ICT Ep38's exception: in a fast market ICT works
    through lunch (fast_lunch, 11:00-13:30) when price retraces straight into a discount FVG."""
    t = hm(c, ci)
    w = window_of(model, t, st)
    if w is None and model == "ict2022" and in_window(t, st["fast_lunch"]) and fast_market(c, ci, st):
        return st["fast_lunch"]
    return w


def releases(c):
    """Today's Red/Orange releases inside the session (from the news verdict): [("HH:MM", title)]."""
    out = []
    for e in (c.get("news") or {}).get("events") or []:
        t = e.get("time") or ""
        if "09:30" <= t < "16:00":
            out.append((t, e.get("title") or e.get("kind") or "a release"))
    return out


def violent_check(c, ci, st):
    """TJR: price action overrides the headline; violent wicks after a release = skip the session. A wick of
    violent_wick_x (3) times the median candle range of the 30 minutes before a release inside the session, in
    the 30 minutes after it, ends that session (AM before 12:00, PM after). -> reason or None"""
    x = float(st.get("violent_wick_x") or 0)
    if not x:
        return None
    bars = c["bars"]
    t_ci = hm(c, ci)
    look = max(6, int(30 / c["step"]))
    for t, title in releases(c):
        ri = index_at(c, t)
        if ri > ci or (t < "12:00") != (t_ci < "12:00"):
            continue
        before = sorted(I.span(b) for b in bars[max(0, ri - look):ri])
        if len(before) < 3 or before[len(before) // 2] <= 0:
            continue
        med = before[len(before) // 2]
        for k in range(ri, min(ci, ri + look - 1) + 1):
            if max(I.upper_wick(bars[k]), I.lower_wick(bars[k])) >= x * med:
                return ("violent wicks after %s at %s: the rest of this session is skipped (TJR: price action overrides "
                        "the headline)" % (title, cl(c, t)))
    return None


# ---------------------------------------------------------------- the day's pools

MAP_BELOW = (("PDL", "yesterday's low"), ("PML", "the pre-market low"), ("PWL", "last week's low"),
             ("3DL", "the 3-day low"), ("D2L", "the low 2 sessions back (ICT Ep18)"),
             ("D3L", "the low 3 sessions back (ICT Ep18)"))
MAP_ABOVE = (("PDH", "yesterday's high"), ("PMH", "the pre-market high"), ("PWH", "last week's high"),
             ("3DH", "the 3-day high"), ("D2H", "the high 2 sessions back (ICT Ep18)"),
             ("D3H", "the high 3 sessions back (ICT Ep18)"),
             ("ATH", "the all-time high (the last buy stops to the left; Powell: a target)"))
PRIOR_DAYS = ("D2L", "D3L", "D2H", "D3H")


def map_levels(lv, names):
    """The day map's levels of MAP_BELOW or MAP_ABOVE that are there: (price, name). ICT Ep18's prior days count
    once: one that is yesterday's level or the 3-day extreme already is left out."""
    out = []
    for k, n in names:
        if k in lv and not (k in PRIOR_DAYS and any(p == lv[k] for p, _ in out)):
            out.append((lv[k], n))
    return out


def news_0830(c):
    """An 8:30 release today (Powell reads the data candle's high and low only on those days)."""
    return any((e.get("time") or "") == "08:30" for e in (c.get("news") or {}).get("events") or [])


def htf_frames(c):
    """The day map's 1H and 4H charts (bias.htf), those that were read: [(tf, frame)]."""
    h = (c.get("map") or {}).get("htf") or {}
    return [(tf, h[tf]) for tf in ("1H", "4H") if tf in h]


def static_below(c):
    """Sell-side liquidity from the day map, every one a higher-time-frame level: (price, name). The 1H and
    4H swing lows and equal lows count too (ICT Ep2: the 1H/15m pools; Werlein: the W/D/4H/1H/15m liquidity)."""
    lv = c["map"]["levels"]
    out = map_levels(lv, MAP_BELOW)
    for p, name in c["map"]["draws"]["below"][:3]:
        out.append((p, name))
    for tf, fr in htf_frames(c):
        for p, name in [x for x in fr["draws"]["below"] if "FVG" not in x[1]][:2]:
            out.append((p, name))
    if news_0830(c) and lv.get("DL0830") is not None:
        out.append((lv["DL0830"], "the low of the 08:30 data candle (Powell: on an 8:30 news day)"))
    return out


def static_above(c, surgical=False):
    """Buy-side liquidity and imbalances above from the day map: (price, name); the 1H and 4H swing highs,
    equal highs and bearish FVGs included. surgical=True (ICT Ep7, a mid-range day): only the nearby session
    pools (yesterday's and the pre-market high, the 08:30 data high, the 1H chart's), not the multi-day draws."""
    lv = c["map"]["levels"]
    out = [(p, n) for p, n in map_levels(lv, MAP_ABOVE)
           if not surgical or n in ("yesterday's high", "the pre-market high")]
    for tf, fr in htf_frames(c):
        if surgical and tf != "1H":
            continue
        for p, name in fr["draws"]["above"][:2]:
            out.append((p, name))
    if news_0830(c) and lv.get("DH0830") is not None:
        out.append((lv["DH0830"], "the high of the 08:30 data candle (Powell: on an 8:30 news day)"))
    if surgical:
        return out
    for p, name in c["map"]["draws"]["above"][:4]:
        out.append((p, name))
    for k in sorted(lv):
        if k.startswith("NWOG") and k.endswith("_CE"):
            out.append((lv[k], "the 50%% of the new-week opening gap %s (Powell, ICT Ep34)" % k[4:-3]))
    return out


def bars5(c, upto):
    """The day's 5-minute candles that have closed by bar `upto`, and the 1-minute bars a 5-minute candle
    holds (1 when the bars already are 5 minutes)."""
    step = c["step"]
    if step >= 5:
        return c["bars"][:upto + 1], 1
    k5 = 5 // step
    n = (upto + 1) // k5
    return I.aggregate(c["bars"][:n * k5], 5), k5


def intraday_highs(c, model, i):
    """Today's swing highs a model targets, each with the bar it became known: TJR reads 5-minute highs by his
    2-candle rule (D6; D37: the execution time frame or one higher, never 1-minute micro levels); the others the
    1-minute 3-candle swings (ICT Ep3: internal range liquidity). -> [{"known", "price", "name"}]"""
    if model == "tjr":
        b5, k5 = bars5(c, i)
        return [{"known": (s["i"] + 1) * k5 - 1, "price": s["price"],
                 "name": "the %s 5-minute high" % cl(c, start_hm(c, s["i"] * k5))}
                for s in I.two_candle_swings(b5) if s["side"] == "high"]
    return [{"known": s["i"] + 1, "price": s["price"], "name": "the %s swing high" % cl(c, start_hm(c, s["i"]))}
            for s in c["swings"] if s["side"] == "high"]


def opposing_fvgs(c, model, i):
    """Today's bearish FVGs above, known at bar i and not traded into since: the opposing FVG is internal range
    liquidity (the reference's TP1). TJR reads the 5-minute chart (D37). -> [(bottom, name)]"""
    bars = c["bars"]
    if model == "tjr":
        b5, k5 = bars5(c, i)
        gaps = [(f, (f["i"] + 1) * k5 - 1, f["c1"] * k5, 5) for f in I.fvgs(b5) if f["side"] == "bear"]
    else:
        gaps = [(f, f["i"], f["c1"], c["step"]) for f in I.fvgs(bars, 2, i) if f["side"] == "bear"]
    out = []
    for f, known, first, tf in gaps:
        if known <= i and all(b["h"] < f["bottom"] for b in bars[known + 1:i + 1]):
            out.append((f["bottom"], "the %s %d-minute bearish FVG %.2f-%.2f (internal liquidity: the opposing FVG)"
                        % (cl(c, start_hm(c, first)), tf, f["bottom"], f["top"])))
    return out


def open_untouched(p, own_high, after_high, later):
    """An open over the price that nothing has traded back up to since it opened (Powell: an un-wicked open is a
    magnet): its own candle left no wick over it (one under min_wick does not count: Powell's 2 points on NQ), no
    pre-market candle after it reached it (after_high) and no later session candle did."""
    if own_high is not None and own_high - p >= min_wick(p):
        return False
    if after_high is not None and after_high >= p:
        return False
    return all(b["h"] < p for b in later)


def targets_above(c, i, entry, model=None, erl=False, surgical=False, every=False):
    """Everything above `entry` that price is drawn to, known at bar i. External range liquidity (the runners'
    targets: the map's highs and draws, unfilled gaps, today's high so far, today's relative equal highs, the
    un-wicked midnight (04:00), 08:30, 09:30 and 10:00 opens: Powell, an untouched open is a magnet) and, unless
    erl=True, internal range liquidity too (today's swing highs no one has traded through, the opposing bearish
    FVGs: TP1 and TP2). Nearest first; levels within a cent of a nearer one are left out unless every=True.
    -> [(price, name)]"""
    bars = c["bars"]
    out = [(p, n) for p, n in static_above(c, surgical) if p > entry]
    if not erl:
        for s in intraday_highs(c, model, i):
            if s["known"] <= i and s["price"] > entry and all(b["h"] <= s["price"] for b in
                                                              bars[s["known"] + 1:i + 1]):
                out.append((s["price"], s["name"]))
    tol = max(2 * I.tick(entry), 0.0005 * entry)
    known = [s for s in c["swings"] if s["side"] == "high" and s["i"] + 1 <= i]
    for e in I.equal_levels(known, "high", tol):
        last = max(e["i"])
        if e["price"] > entry and all(b["h"] <= e["price"] for b in bars[last + 2:i + 1]):
            out.append((e["price"], "relative equal highs near %.2f (the obvious buy stops, ICT Ep2)" % e["price"]))
    lv = c["map"]["levels"]
    o10, i10 = open_10(c)
    # (the open, its own candle's high, the highest price after that candle before the session, the session bars
    # after it, name)
    opens = [(lv.get("PMO"), lv.get("PMO_BAR_H"), lv.get("PM_HI_AFTER_O"), bars[:i + 1],
              "the untouched %s pre-market open (a stock's midnight open)" % cl(c, "04:00")),
             (bars[0]["o"], bars[0]["h"], None, bars[1:i + 1], "the untouched %s open" % cl(c, "09:30")),
             (lv.get("O0830"), lv.get("DH0830"), lv.get("PM_HI_AFTER_0830"), bars[:i + 1],
              "the untouched %s open" % cl(c, "08:30"))]
    if o10 is not None and i10 <= i:
        opens.append((o10, bars[i10]["h"], None, bars[i10 + 1:i + 1],
                      "the untouched %s open (Powell: an un-wicked 10:00 open is a magnet)" % cl(c, "10:00")))
    for p, own_h, after_h, later, name in opens:
        if p and p > entry and open_untouched(p, own_h, after_h, later):
            out.append((p, name))
    hi_so_far = max(b["h"] for b in bars[:i + 1])       # after the opens: an untouched open names its price better
    if hi_so_far > entry:
        out.append((hi_so_far, "today's high so far"))
    if not erl:
        out += [(p, n) for p, n in opposing_fvgs(c, model, i) if p > entry]
    seen, res = set(), []
    for p, n in sorted(out, key=lambda x: x[0]):
        k = round(p, 2)
        if every or k not in seen:
            seen.add(k)
            res.append((p, n))
    return res


def body_leg(bars, i0, i1):
    """The leg from bar i0 to bar i1 measured body to body (ICT Ep16, Ep23: projections are anchored on the
    bodies in normal volatility). -> (low, high)"""
    seg = bars[i0:i1 + 1]
    return min(I.body_bot(b) for b in seg), max(I.body_top(b) for b in seg)


def proj_leg(c, i0, i1):
    """The leg a projection is anchored on: body to body, but wick to wick on an FOMC or NFP day (ICT Ep16,
    Ep23, Ep40; those days are study days here). -> (low, high)"""
    kinds = set(e.get("kind") for e in (c.get("news") or {}).get("events") or [])
    if kinds & {"FOMC", "NFP"}:
        seg = c["bars"][i0:i1 + 1]
        return min(b["l"] for b in seg), max(b["h"] for b in seg)
    return body_leg(c["bars"], i0, i1)


def pick_targets(c, model, i, entry, stop, st, leg=None, extra=None, final=None, partials=True, tp1_floor=None,
                 tp2_force=None):
    """The targets of a long: TP1 (internal liquidity, half off), TP2 (the next level, half of the rest;
    TJR D37: scale across 3-4 targets) and the final target. The final target is EXTERNAL range liquidity
    (ICT Ep6; Werlein: runners to ERL or the standard deviation; Powell: the HTF draw), except for TJR, who
    targets the 5-minute levels (D37). leg = (low, high) for the -1 standard deviation projection when
    nothing to the left pays (ICT Ep8); extra = more internal candidates (Werlein's propulsion block);
    final = (price, name) forced as the final target (the MOC's 50%, Werlein's standard deviation);
    partials=False: one full target (Powell); tp1_floor: TP1 must be over it (the reference: TP1 at the
    closest internal liquidity ABOVE the leg's 50%); tp2_force = (price, name): TP2 when it sits between TP1 and
    the final target (Werlein's -2.0 standard deviation before the -2.5).
    -> {"tp1", "tp1_label", "tp2", "tp2_label", "target", "target_label"} or None when nothing pays the
    model's minimum."""
    risk = entry - stop
    if risk <= 0:
        return None
    lv = sorted(targets_above(c, i, entry, model) + [(p, n) for p, n in (extra or []) if p > entry],
                key=lambda x: x[0])
    ext = lv if model == "tjr" else targets_above(c, i, entry, model, erl=True, surgical=mid_range(c))
    tp1_min = entry + float(st["tp1_min_r"].get(model, 1.0)) * risk
    tk = I.tick(entry)                               # the ticket's prices, as make() puts them on the grid
    e_x, s_x = round(round(entry / tk) * tk, 4), round(round(stop / tk) * tk, 4)
    tp1_min_x = e_x + float(st["tp1_min_r"].get(model, 1.0)) * (e_x - s_x)
    fin_min = entry + float(st["min_rr"].get(model, 2.0)) * risk
    fin = final if final and final[0] >= fin_min else None
    if fin is None and final is None:
        fin = next(((p, n) for p, n in ext if p >= fin_min), None)
        if fin is None and leg:
            proj = I.fib(leg[0], leg[1], -1.0)          # ICT Ep8: no liquidity to the left: -1 standard deviation
            if proj >= fin_min:
                fin = (proj, "the -1 standard deviation of the leg (ICT Ep8)")
    if fin is None:
        return None
    if not partials:
        return {"tp1": None, "tp1_label": None, "tp2": None, "tp2_label": None, "target": fin[0],
                "target_label": fin[1]}
    tp1 = next(((p, n) for p, n in lv if tp1_min <= p < fin[0] - I.tick(p) and
                (tp1_floor is None or p > tp1_floor)), None)
    if tp1 and math.floor(tp1[0] / tk + 1e-6) * tk < tp1_min_x - 1e-9:
        # under the minimum on the ticket, after make() floors it: the next level that pays there, a level the cent
        # dedup above merged into this one included (10.039 floors to 10.03; 10.04 beside it pays)
        every = sorted(targets_above(c, i, entry, model, every=True) + [(p, n) for p, n in (extra or []) if p > entry],
                       key=lambda x: x[0])
        tp1 = next(((p, n) for p, n in every if tp1[0] < p < fin[0] - I.tick(p) and
                    math.floor(p / tk + 1e-6) * tk >= tp1_min_x - 1e-9), None)
    tp2 = None
    if tp1 and tp2_force and tp1[0] < tp2_force[0] < fin[0]:
        tp2 = tp2_force
    elif tp1:
        tp2 = next(((p, n) for p, n in lv if p - tp1[0] >= 0.5 * risk and fin[0] - p >= 0.5 * risk), None)
    return {"tp1": tp1[0] if tp1 else None, "tp1_label": tp1[1] if tp1 else None,
            "tp2": tp2[0] if tp2 else None, "tp2_label": tp2[1] if tp2 else None,
            "target": fin[0], "target_label": fin[1]}


# ---------------------------------------------------------------- shared checks

def confirm_ok(c, model, ci, st):
    """Time rules for a setup confirmed at bar ci: the model's window, never at lunch (ICT Ep16), never
    inside a news blackout (TJR D19), no AM after an exhausted overnight (ICT Ep9) or when QQQ and SPY
    do not move together at 10 AM (Powell). -> reason or None."""
    t = hm(c, ci)
    w = window_for(c, model, ci, st)
    if not w:
        return "outside the model's window"
    if in_window(t, st["lunch"]) and t != _win(st["lunch"])[1] and w != st["fast_lunch"]:
        return "lunch: no new entries (ICT Ep16)"
    news = c.get("news") or {}
    for a, b, why in news.get("blackouts") or []:
        if a <= t < b:
            return "news: %s" % why
    mkt = c.get("market") or {}
    if w != st["pm_window"] and mkt.get("skip_am"):
        return "overnight exhaustion: the AM is skipped (ICT Ep9)"
    corr = mkt.get("index_corr_10")
    if (w != st["pm_window"] and corr is not None and t >= "10:00" and
            float(corr) < float(st["min_index_corr"])):
        return ("QQQ and SPY moved apart into 10 AM (correlation %.2f): Powell's red flag, no AM trade" % float(corr))
    if news and not news.get("am", True) and w != st["pm_window"]:
        return "no AM session today"
    if news and not news.get("pm", True) and w == st["pm_window"]:
        return "no PM session today"
    return violent_check(c, ci, st)


def expire_index(c, model, ci, st):
    """The last bar an unfilled limit stays live: expire_min after it goes live, never past the end of its
    window (the PM limit also stops at no_entries_after), and cancelled before a news blackout starts: a
    resting limit must not fill on the release (TJR D19). A limit that would go live inside one has no time."""
    step = c["step"]
    live = ci + 1 + max(1, int(round(float(st["lead_min"]) / step)))
    end = live + max(1, int(round(float(st["expire_min"]) / step))) - 1
    w = window_for(c, model, ci, st) or st["am_window"]
    stop_t = min(_win(w)[1], st["no_entries_after"])
    last = index_at(c, stop_t) - 1
    for a, b, _why in (c.get("news") or {}).get("blackouts") or []:
        ai, bi = index_at(c, a), index_at(c, b)
        if ai <= live < bi:
            return live - 1
        if live < ai:
            last = min(last, ai - 1)
    return min(end, max(live, last)) if last >= live else live - 1


def po3_anchors(c):
    """The day's Power of 3 opens (ICT Ep9, Ep19): the midnight open, which for a stock is the 04:00 pre-market
    open (its trading day starts there), and the 08:30 open; the 09:30 open when neither is known.
    -> [(price, name)]"""
    lv = c["map"]["levels"]
    out = [(lv[k], n) for k, n in (("PMO", "the %s pre-market open (the midnight open of a stock)" % cl(c, "04:00")),
                                   ("O0830", "the %s open" % cl(c, "08:30"))) if lv.get(k)]
    return out or [(c["bars"][0]["o"], "the %s open" % cl(c, "09:30"))]


def manipulation(c, extreme, i):
    """The reference's buying condition: price manipulated BELOW the midnight open (a stock's 04:00 pre-market
    open) and/or the 08:30 open (the 09:30 open when neither is known), or from 10:00 on below the 10:00 open
    (ICT Ep9, Ep19: the Judas swing; Powell's 10 AM). -> the names of the opens the extreme came under."""
    out = [n for p, n in po3_anchors(c) if extreme < p]
    o10, i10 = open_10(c)
    if o10 is not None and i >= i10 and extreme < o10:
        out.append("the %s open" % cl(c, "10:00"))
    return out


def opening_range(c, low, i):
    """ICT Ep10's opening range on a bullish day: the distance from the open down to the Judas swing low, added
    above the open. Every valid entry forms inside it; once price leaves it without you, chasing is forbidden. The
    Judas swing low is the session's lowest price so far (the raid's own low when it is the lowest; a later raid
    of a higher low keeps the earlier Judas low). The open: the 08:30 open when the low came under it (ICT Ep11:
    the 08:30 open frames the morning session), else the midnight open (a stock's 04:00 pre-market open; the 09:30
    open when neither is known), else from 10:00 the 10:00 open.
    -> (top, open, name, judas low), or None when the low came under none of them"""
    lv = c["map"]["levels"]
    judas = min([low] + [b["l"] for b in c["bars"][:i + 1]])
    o10, i10 = open_10(c)
    opens = [(lv.get("O0830"), "the %s open" % cl(c, "08:30"))] + \
        [x for x in po3_anchors(c) if x[0] != lv.get("O0830")] + \
        ([(o10, "the %s open" % cl(c, "10:00"))] if o10 is not None and i >= i10 else [])
    for p, name in opens:
        if p and judas < p:
            return round(p + (p - judas), 4), p, name, judas
    return None


def no_manipulation(c):
    return ("no manipulation: the raid did not come under the %s pre-market open (a stock's midnight open), the %s "
            "open or, from 10:00, the 10:00 open (the reference: price manipulates below them before a long)" % (
                cl(c, "04:00"), cl(c, "08:30")))


def no_wick(c, ci, entry):
    """Powell's no-wick rule on the long side: price that rallied straight off the midnight open (a stock's 04:00
    pre-market open) or the 10:00 open with no lower wick under it has left that open untouched below, a
    magnet: no long above it (the 10:00 open counts until the 14:00 4-hour candle). -> reason or None"""
    bars = c["bars"]
    lv = c["map"]["levels"]
    pmo = lv.get("PMO")
    if pmo and entry > pmo:
        lows = [b["l"] for b in bars[:ci + 1]] + ([lv["PML"]] if lv.get("PML") is not None else [])
        if min(lows) > pmo - min_wick(pmo):
            return ("price rallied straight off the %s pre-market open %.2f (a stock's midnight open) with no lower "
                    "wick under it: that untouched open is a magnet below, no long (Powell's no-wick rule)" % (
                        cl(c, "04:00"), pmo))
    o10, i10 = open_10(c)
    if o10 is not None and i10 <= ci and hm(c, ci) <= "14:00" and entry > o10:
        if min(b["l"] for b in bars[i10:ci + 1]) > o10 - min_wick(o10):
            return ("price rallied straight off the %s open %.2f with no lower wick under it: that untouched open is a "
                    "magnet below, no long (Powell's no-wick rule)" % (cl(c, "10:00"), o10))
    return None


def ultra_heavy(c, ci):
    """ICT Ep21: price that refuses to trade under both the midnight open and the 08:30 open = an ultra-heavy
    trend day. -> note or None"""
    lv = c["map"]["levels"]
    pmo, o830 = lv.get("PMO"), lv.get("O0830")
    if not (pmo and o830):
        return None
    low = min(b["l"] for b in c["bars"][:ci + 1])
    if low > max(pmo, o830):
        return ("price has not traded under the midnight (04:00) or the 08:30 open: an ultra-heavy bullish trend day "
                "(ICT Ep21)")
    return None


def dxy_state(c):
    dxy = (c.get("market") or {}).get("dxy") or {}
    if not dxy:
        return None
    if dxy.get("state"):
        return dxy["state"]
    ch = float(dxy.get("change_5d_pct") or 0)
    if dxy.get("bias") == "bullish" or ch > 0.5:
        return "rising"
    if dxy.get("bias") == "bearish" or ch < -0.5:
        return "falling"
    return "flat"


def dxy_check(c, st):
    """The buying condition "DXY bearish / risk-on" (ICT Ep20, Ep21: a rising dollar is risk-off for stocks).
    dxy_filter "strict" (default): no long while the dollar index rises, and with a flat dollar only when the
    indexes are risk-on; "skip": no long while it rises; "off". No dollar data: nothing to check. -> reason"""
    mode = st.get("dxy_filter", "strict")
    state = dxy_state(c)
    if mode == "off" or state is None:
        return None
    mkt = c.get("market") or {}
    ch = float((mkt.get("dxy") or {}).get("change_5d_pct") or 0)
    if state == "rising":
        return ("the dollar index is rising (%+.2f%% in 5 days): risk-off, no long (ICT Ep20, Ep21; the buying "
                "condition is DXY bearish / risk-on)" % ch)
    if mode == "strict" and state != "falling" and mkt.get("risk") != "on":
        return ("the dollar index is flat (%+.2f%% in 5 days) and the indexes are not risk-on: the buying condition "
                "(DXY bearish / risk-on) is not met" % ch)
    return None


def pre7_check(c, s):
    """ICT Ep35: when NQ/ES ran hard before 07:00 New York, a deeper pullback comes: an AM long needs SMT, and
    after a run UP its entry in the OTE (62% or deeper) of its leg. -> reason or None"""
    p7 = (c.get("market") or {}).get("pre7")
    if not p7 or s["confirm_hm"] >= "12:00":
        return None
    if s["model"] != "werlein" and "smt" not in s["extras"]:
        return ("%s ran %+.1f%% before 07:00 New York: an AM long needs SMT with %s (ICT Ep35: look for the 9:30 SMT)"
                % (p7["sym"], p7["run_pct"], c.get("index_sym") or "its index"))
    leg = s.get("leg")
    if p7["run_pct"] > 0 and leg and leg[1] > leg[0] and I.retrace(leg[0], leg[1], s["entry"]) < 0.62:
        return ("%s ran %+.1f%% before 07:00 New York: expect a deeper pullback, the entry must sit in the OTE (62%% or "
                "deeper; it is at %.0f%%) (ICT Ep35)" % (p7["sym"], p7["run_pct"],
                                                       I.retrace(leg[0], leg[1], s["entry"]) * 100))
    return None


def seek_destroy(c, r_i, st):
    """ICT's Seek & Destroy profile: before this raid the session had already run BOTH sides of the pre-market
    range (over its high and under its low): stops hunted both ways, no clean delivery. -> reason or None"""
    if st.get("seek_destroy", "skip") == "off" or not r_i:
        return None
    lv = c["map"]["levels"]
    pmh, pml = lv.get("PMH"), lv.get("PML")
    if pmh is None or pml is None:
        return None
    seg = c["bars"][:r_i]
    if seg and max(b["h"] for b in seg) > pmh and min(b["l"] for b in seg) < pml:
        return ("Seek & Destroy: before this raid the session had already run both the pre-market high %.2f and low "
                "%.2f: stops hunted both ways, stand aside (ICT's daily profiles)" % (pmh, pml))
    return None


def deeper_draw(c, r):
    """ICT Ep39: sweeping relative equal lows is not an automatic buy when the daily chart draws to a deeper,
    unfilled daily bullish FVG just below (within one daily ATR). -> reason or None"""
    if not r or r.get("kind") != "sweep" or not r.get("equal") or r.get("htf"):
        return None
    atr_d = c.get("atr_d")
    if not atr_d:
        return None
    for z in c["map"]["draws"].get("zones_below") or []:
        if z.get("kind", "fvg").startswith("fvg") and z["top"] < r["extreme"] and r["extreme"] - z["top"] <= atr_d:
            return ("relative equal lows were swept, but the daily chart draws to the deeper %s below (ICT Ep39: not "
                    "an automatic buy)" % z["name"])
    return None


def common_extras(c, entry):
    """The extra confluences any model can have: the entry under BOTH PO3 opens (ICT Ep19: below both on a
    bullish day = deep intraday discount), risk-on (ICT Ep20, Ep21: a falling dollar). -> [(key, text)]"""
    out = []
    anchors = po3_anchors(c)
    if all(entry < p for p, _ in anchors):
        out.append(("po3", "entry under %s: deep discount in the day's PO3 (ICT Ep19)" % " and ".join(
            n for _, n in anchors)))
    if dxy_state(c) == "falling":
        out.append(("riskon", "the dollar index is falling: risk-on for stocks (ICT Ep20, Ep21)"))
    for tf, fr in htf_frames(c):
        z = next((z for z in fr["draws"]["zones_below"] if z["bottom"] <= entry <= z["top"]), None)
        if z:
            out.append(("chain", "the limit sits inside the %s: ICT Ep12's chain (the daily draw, the %s array, the "
                                 "entry inside it)" % (z["name"], tf)))
            break
    return out


def news_reading(c, ci):
    """TJR D19's fraction rule on the Red/Orange numbers released by the close of the confirming candle ci (the
    news verdict's readings: actual against forecast, official.py). -> official.fraction's dict"""
    fr = O.fraction((c.get("news") or {}).get("readings"), hm(c, ci))
    if c.get("mirror") and fr.get("usd") in ("good", "bad"):
        fr = dict(fr, usd="bad" if fr["usd"] == "good" else "good", real=fr["usd"])   # for a short: flipped
    return fr


def news_extra(c, ci, st):
    """The numbers came in bad for USD: the SPX500 is the quote side, so stocks up (TJR D19) = a confluence for a
    long. -> [(key, text)]"""
    if st.get("news_fraction", "confluence") == "off":
        return []
    fr = news_reading(c, ci)
    if fr["usd"] != "bad":
        return []
    if c.get("mirror"):
        return [("news_usd", fact(c, "the released numbers were good for USD (%s): stocks down by TJR D19's fraction "
                                     "rule" % fr["short"]))]
    return [("news_usd", "the released numbers were bad for USD (%s): stocks up by TJR D19's fraction rule"
             % fr["short"])]


def bellwether_extra(c, ci, extreme):
    """ICT: the 08:30 open is the 15-minute bellwether line: a 15-minute candle closing back above it after the
    raid came under it."""
    o830 = c["map"]["levels"].get("O0830")
    if not o830 or extreme >= o830:
        return None
    k15 = max(1, 15 // c["step"])
    n = (ci + 1) // k15
    if n < 1:
        return None
    b15 = I.aggregate(c["bars"][:n * k15], 15) if k15 > 1 else c["bars"][:n]
    if b15[-1]["c"] > o830:
        return ("bellwether", "a 15-minute candle closed back above the %s open %.2f after the raid under it (ICT: "
                              "the 8:30 bellwether line)" % (cl(c, "08:30"), o830))
    return None


def purge_extra(c, r):
    """ICT Ep19's Purge and Revert: a sweep of a short-term (intraday) low at or under 50% of the daily dealing
    range points back to the highest high of the last 3 days."""
    if not r or r.get("kind") != "sweep":
        return None
    dr = (c.get("bias") or {}).get("dealing_range")
    eq = dr[2] if dr else c["map"]["three_day"]["levels"].get("yesterday_mid")
    hi3 = c["map"]["levels"].get("3DH")
    intraday = any(("swing low" in n or "equal lows" in n or "opening-range" in n or "lunch low" in n)
                   for _, n in r["levels"])
    if eq and hi3 and intraday and r["extreme"] <= eq:
        return ("purge", "Purge and Revert: a short-term low swept at or under 50%% (%.2f) of the daily range points "
                         "back to the 3-day high %.2f (ICT Ep19)" % (eq, hi3))
    return None


def tgif_extra(c, ci):
    """ICT's TGIF: on a Friday after the week took last week's low, price retraces into the week's range."""
    if c["day"].weekday() != 4 or hm(c, ci) < "10:00":
        return None
    pwl = c["map"]["levels"].get("PWL")
    if pwl is None:
        return None
    mon = c["day"] - datetime.timedelta(days=4)
    lows = [b["l"] for b in c.get("daily") or [] if I.et(b).date() >= mon] + [b["l"] for b in c["bars"][:ci + 1]]
    if lows and min(lows) < pwl:
        return ("tgif", "TGIF: a Friday after the week took last week's low %.2f: the retracement into the week's range "
                        "(ICT)" % pwl)
    return None


def index_smt_extra(c, r_i, upto):
    """ICT and Powell read the index futures against each other (ES, NQ, YM): here QQQ against SPY. The stock's
    own index held its low while the other index took its own."""
    idx = c.get("index") or {}
    me = c.get("index_sym")
    other = "SPY" if me == "QQQ" else "QQQ"
    a, b = idx.get(me), idx.get(other)
    i0, i1, i2 = max(0, r_i - int(15 / c["step"])), r_i - 1, min(upto, r_i + 2)
    if not a or not b or i1 < i0 or len(a) <= i2 or len(b) <= i2:
        return None
    r = I.smt(a, b, i0, i1, i2, "low")
    if r["diverged"] and r["stronger"] == "a":
        return ("ismt", "index SMT: %s held its low while %s took its own (ICT, Powell: ES/NQ/YM SMT)" % (me, other))
    return None


def macro_extra(c, i):
    """Werlein's key times: the first macro 09:45-09:50 and the 10:00 4-hour open's manipulation wick."""
    t = start_hm(c, i)
    if "09:45" <= t < "09:50":
        return ("macro", "the raid came in the 9:45-9:50 macro (%s; Werlein)" % cl(c, t))
    if "10:00" <= t < "10:05":
        return ("macro", "the raid came at the 10:00 4-hour open (%s; Werlein)" % cl(c, t))
    return None


def h4_down(c):
    """TJR D34: the 4H's last break of structure was DOWN (bias.htf), against a bullish daily. -> reason or None"""
    bos = (((c.get("map") or {}).get("htf") or {}).get("4H") or {}).get("bos")
    if bos and bos["dir"] == "down":
        return ("the 4H's last break of structure was DOWN through %.2f (%s): the 4H conflicts with the daily "
                "(TJR D34: skip it)" % (bos["level"], bos["at"]))
    return None


def mid_range(c):
    """ICT Ep7: price near 50% of a large daily range (bias.three_day's "mid-range")."""
    return any(f.get("kind") == "mid-range" for f in ((c.get("map") or {}).get("three_day") or {}).get("flags") or [])


def bias_check(c, st, model=None):
    """-> (allowed, size factor, note). TJR D29/D34/D44 trade with the daily bias only (a counter-daily long
    is skipped; with counter_trend "half" ICT Ep7 allows half size and TJR one tenth); with no bias there is no
    trade (ICT Ep40: no every-day bias; Werlein: "I don't know" means risk-off) unless neutral_bias is "allow".
    A bullish daily inside a falling weekly is a conflict of time frames (TJR D44; the reference: the weekly
    expanding up), and TJR needs the last daily break of structure up (D34)."""
    bb = c.get("bias") or {}
    b = bb.get("bias")
    if b == "bullish":
        if bb.get("weekly") == "down":
            return False, 0.0, "conflicting time frames: a bullish daily inside a falling weekly (TJR D44)"
        if model == "tjr" and (bb.get("daily_bos") or {}).get("dir") == "down":
            return False, 0.0, "the last daily break of structure was DOWN: no TJR long until the daily breaks up (D34)"
        h4 = h4_down(c)
        if model == "tjr" and h4:
            return False, 0.0, h4
        return True, 1.0, None
    if b == "bearish":
        if st["counter_trend"] == "half":
            if model == "tjr":
                f = float(st.get("tjr_counter_size") or 0.1)
                return True, f, "counter-trend: the daily bias is bearish, %g size (TJR: cut to 1/10th counter-bias)" % f
            return True, 0.5, "counter-trend: the daily bias is bearish, half size (ICT Ep7)"
        return False, 0.0, "the daily bias is bearish: a long is counter-trend (TJR D44: skip it)"
    if st.get("neutral_bias", "skip") == "allow":
        return True, 1.0, "no daily bias today (neutral)"
    return False, 0.0, "no daily bias (neutral): no trade (ICT Ep40; Werlein: I don't know = risk-off)"


def exhaustion(c, ci, n=3):
    """ICT Ep26: price went under yesterday's low n (3) separate times today and no 5-minute candle closed under it
    (no downward follow-through): sell-side is exhausted, and a counter-trend long toward intraday buy-side liquidity
    is justified even against a bearish daily (once retail sells every bearish FVG, institutions run through them).
    A push is a run of 5-minute candles trading under the low; one closing under it ends the pattern. -> text or None"""
    pdl = (c.get("map") or {}).get("levels", {}).get("PDL")
    if pdl is None:
        return None
    b5, _ = bars5(c, ci)
    pushes, under = 0, False
    for b in b5:
        if b["l"] < pdl:
            if b["c"] < pdl:
                return None                              # a close under it: the sell-side followed through
            if not under:
                pushes += 1
            under = True
        else:
            under = False
    if pushes < n:
        return None
    return ("%d pushes under yesterday's low %.2f today and no 5-minute close under it: the sell-side is exhausted "
            "(ICT Ep26)" % (pushes, pdl))


def chop_check(c, ci, st):
    """ICT Ep19's Rattlesnake Rule on the last 30 minutes; Powell: 15-minute FVGs disrespected and regained
    today = close the laptop."""
    if not st["chop_check"]:
        return None
    look = max(6, int(30 / c["step"]))
    flag, info = I.choppy(c["bars"], ci - look, ci)
    if flag:
        return "a messy chart (efficiency %.2f, overlap %.0f%%): the Rattlesnake Rule, back away (ICT Ep19)" % (
            info["efficiency"], info["overlap"] * 100)
    k15 = max(1, 15 // c["step"])
    n = (ci + 1) // k15
    if n >= 4:
        b15 = I.aggregate(c["bars"][:n * k15], 15) if k15 > 1 else c["bars"][:n]
        if I.disrespected(b15, 0, len(b15) - 1) >= 1:
            return "a 15-minute FVG was disrespected and regained today: close the laptop (Powell)"
    return None


def smt_with_index(c, i0, i1, i2, use="wick", side="low"):
    """SMT of the stock against its index over the same minutes: reference i0..i1, test i1+1..i2 (side "low":
    bullish SMT; "high": bearish). -> {"diverged", "stronger": "stock"|"index"|None, "stock_took",
    "index_took"} or None without index bars."""
    idx = (c.get("index") or {}).get(c.get("index_sym"))
    if not idx:
        return None
    a, b = I.align(c["bars"], idx)
    if len(a) != len(c["bars"]):
        pos = dict((x["t"], k) for k, x in enumerate(a))
        try:
            j0, j1, j2 = pos[c["bars"][i0]["t"]], pos[c["bars"][i1]["t"]], pos[c["bars"][i2]["t"]]
        except KeyError:
            return None
    else:
        j0, j1, j2 = i0, i1, i2
    r = I.smt(a, b, j0, j1, j2, side, use)
    r["stronger"] = {"a": "stock", "b": "index"}.get(r["stronger"])
    r["stock_took"], r["index_took"] = r["a_took"], r["b_took"]
    return r


def tf_smt(c, li, upto, minutes):
    """Werlein: SMT read on the 5- or 15-minute chart (1-minute SMTs fake traders out). The stock's and the index's
    bars through `upto` are cut into `minutes` candles; the candle holding the stock's low at bar li (and the next
    one, as far as it is known) is tested against the three candles before it. -> "wicks", "bodies" (a hidden SMT)
    or None (no split on that chart, the stock stronger)."""
    idx = (c.get("index") or {}).get(c.get("index_sym"))
    if not idx or minutes <= c["step"]:
        return None
    k = max(1, minutes // c["step"])
    n = (upto + 1) // k * k                           # complete candles only, as bars5 (TJR's closed-candle law)
    if li >= n:
        return None                                   # the low's candle has not closed yet
    a, b = I.align(c["bars"][:n], idx)
    if len(a) < n:
        return None                                   # the index lacks some of these minutes (a late or failed read)
    ta, tb = I.aggregate(a, minutes), I.aggregate(b, minutes)
    t_li = c["bars"][li]["t"]
    q = max([j for j, x in enumerate(ta) if x["t"] <= t_li] or [-1])
    if q < 3 or len(ta) != len(tb):
        return None
    end = min(q + 1, len(ta) - 1)
    for use in ("wick", "body"):
        r = I.smt(ta, tb, q - 3, q - 1, end, "low", use)
        if r["diverged"] and r["stronger"] == "a":
            return "wicks" if use == "wick" else "bodies"
    return None


def crt_daily(c, upto):
    """Werlein's Candle Range Theory on the daily chart: candle 1, then candle 2 (yesterday) swept candle 1's low and
    closed back inside its range; today is candle 3+, the distribution to candle 1's 50% and then its high. Today may
    dip into candle 2's wick (its 50%, the CE, is a PD array of its own) but not under its low. -> {"high", "mid",
    "ce", "color", "text"} or None"""
    d = c.get("daily") or []
    if len(d) < 2:
        return None
    c1, c2 = d[-2], d[-1]
    if not (c2["l"] < c1["l"] and c1["l"] < c2["c"] < c1["h"]):
        return None
    if min(b["l"] for b in c["bars"][:upto + 1]) < c2["l"]:
        return None                                       # today went under the sweep: the range failed
    mid = (c1["h"] + c1["l"]) / 2.0
    ce = (c2["l"] + I.body_bot(c2)) / 2.0
    flip = I.up(c2) and not I.up(c1)
    return {"high": c1["h"], "mid": mid, "ce": ce, "color": flip,
            "text": "a daily Candle Range Theory: yesterday swept the low %.2f of the day before and closed back inside "
                    "its range%s; today draws to its 50%% %.2f, then its high %.2f (Werlein; yesterday's wick CE %.2f)"
                    % (c1["l"], " with the color flipped (the higher-probability one)" if flip else "", mid, c1["h"],
                       ce)}


def smt_extra(c, r_i, upto):
    sm = smt_with_index(c, max(0, r_i - int(15 / c["step"])), r_i - 1, min(upto, r_i + 2))
    if sm and sm["diverged"] and sm["stronger"] == "stock":
        return ("smt", "SMT with %s: the stock held its low while %s took its own (ICT Ep7; buy the stronger)" % (
            c.get("index_sym"), c.get("index_sym")))
    return None


def cost_r(entry, risk, st, market_frac=1.0):
    """What a trade costs in R: the fees on both sides, the slippage on the part that leaves at a stop or at
    market (a limit entry and limit targets pay no spread), and a commission per share on both sides."""
    return (entry * (2 * float(st["fee_pct"]) + float(st["slippage_pct"]) * market_frac) / 100.0
            + 2 * float(st.get("commission_per_share") or 0)) / risk


def order_fee_r(st, qty, risk):
    """A fixed commission per order (commission_per_order, in dollars: the buy and the sell) in R for qty shares
    risking `risk` each: what a small position pays most for. 0 when there is none."""
    fee = float(st.get("commission_per_order") or 0)
    if not fee or not qty or not risk or risk <= 0:
        return 0.0
    return 2 * fee / (qty * float(risk))


def with_order_fee(res, st, qty, risk):
    """A played-out result (walk's, or a journal row's) of a position of qty shares risking `risk` a share: its R less
    the fixed commission per order (order_fee_r), once the limit filled, with "fee_r" and "qty" kept so it reads back.
    Unchanged with no fill, no share or no fee, and a result that already has "fee_r" is never charged twice.
    -> the result"""
    fee_r = order_fee_r(st, qty, risk)
    filled = res.get("fill_i") is not None or bool(res.get("fill_hm"))     # a journal row keeps only the fill's time
    if not fee_r or "fee_r" in res or not filled or res.get("R") is None:
        return res
    return dict(res, R=round(res["R"] - fee_r, 3), fee_r=round(fee_r, 3), qty=int(qty))


# Every rule that can stop a setup, in plain words with its source: (key, label, a pattern of its reason's text).
# The patterns avoid the words a short's mirror swaps (high/low, bullish/bearish, under/over).
RULES = [
    ("costs", "a stop too tight for the costs (ICT Ep24)", r"too tight for a stock's costs"),
    ("window", "outside the model's window", r"outside the model's window"),
    ("lunch", "lunch (ICT Ep16)", r"^lunch"),
    ("news", "a news blackout (TJR D19)", r"^news: "),
    ("overnight", "an exhausted overnight (ICT Ep9)", r"overnight exhaustion"),
    ("correlation", "QQQ and SPY apart at 10:00 (Powell)", r"moved apart into 10"),
    ("session", "no AM or PM session today", r"^no (AM|PM) session today"),
    ("violent", "violent wicks after a release (TJR)", r"violent wicks"),
    ("no_time", "no time for the 5-minute heads-up", r"^no time"),
    ("rr", "the reward-to-risk too small", r"^reward-to-risk"),
    ("confluences", "under 3 confluences (Powell)", r"confluences, under"),
    ("bias", "no daily bias on its side (TJR D34, D44; ICT Ep40)",
     r"daily bias is (bearish|bullish)|no daily bias|conflicting time frames|last daily break of structure"),
    ("h4", "the 4H against the daily (TJR D34)", r"4H's last break of structure"),
    ("chop", "a messy chart (ICT Ep19's Rattlesnake rule)", r"messy chart"),
    ("fvg_regained", "a 15-minute FVG disrespected and regained (Powell)", r"disrespected and regained"),
    ("dollar", "the dollar not risk-on (ICT Ep20, Ep21)", r"dollar index is"),
    ("fraction", "the release good for the dollar (TJR D19)", r"fraction rule"),
    ("no_wick", "a run straight off an open with no wick (Powell)", r"straight off the"),
    ("reasons", "none of Werlein's four reasons a market moves", r"Werlein's four reasons"),
    ("manipulation", "no manipulation under the opens (ICT PO3)", r"^no manipulation"),
    ("deeper_draw", "the daily draws deeper (ICT Ep39)", r"daily chart draws to the"),
    ("seek_destroy", "Seek & Destroy: both sides run first", r"Seek & Destroy"),
    ("pre7", "a big run before 07:00 New York (ICT Ep35)", r"before 07:00 New York"),
    ("rb_sweep", "a rejection block that swept nothing (Powell)", r"rejection block swept no liquidity"),
    ("bias_flip", "the bias flipped (ICT Ep38)", r"bias flipped"),
    ("last_entry", "after ICT's last entry time (Ep17)", r"'s last entry at"),
    ("opening_range", "above ICT's opening range: chasing (Ep10)", r"ICT's opening range"),
    ("smt_tf", "an SMT on the 1-minute chart only (Werlein)", r"SMTs fake traders out"),
    ("ath", "a draw past the all-time extreme, nothing to the left (Werlein)", r"no left-side reference"),
]
_RULES_RE = [(k, lab, re.compile(pat, re.I)) for k, lab, pat in RULES]
RULE_LABEL = dict((k, lab) for k, lab, _ in RULES)


def rule_of(why):
    """The rule a reason (a setup's why_not) names: (key, label); ("other", the reason) when none matches."""
    for k, lab, rx in _RULES_RE:
        if why and rx.search(why):
            return k, lab
    return "other", (why or "")[:60]


def make(c, model, variant, ci, entry, stop, tps, setup, extras, st, extra=None):
    """A setup dict (entry, stop, targets, times, confluences, grade), or None when the prices make no sense.
    setup = the model's required parts (texts); extras = [(key, text)] the optional confluences that make
    the grade. A setup that breaks a rule keeps "why_not" (it is journaled, never ticketed)."""
    tick = I.tick(entry)
    entry = round(round(entry / tick) * tick, 4)
    stop = round(round(stop / tick) * tick, 4)
    if stop >= entry:
        return None
    risk = entry - stop
    step = c["step"]
    lead = max(1, int(round(float(st["lead_min"]) / step)))
    ex = expire_index(c, model, ci, st)
    seen, xs = set(), []
    blind = model in (st.get("numbers_blind_models") or ())      # ICT Ep17: the release's time, never its numbers
    for x in list(extras) + ([] if blind else news_extra(c, ci, st)):
        if x and x[0] not in seen:
            seen.add(x[0])
            xs.append(x)
    b = c.get("bias") or {}
    setup = list(setup)
    if b.get("bias") == "bullish":                     # required, so it is a part of the setup, not a grade point
        setup.append("daily bias bullish (%s; TJR D34, ICT Ep10)" % "; ".join(b.get("why", [])[:1]))
    conf = setup + [t for _, t in xs]
    s = {"model": model, "name": NAMES[model], "variant": variant, "symbol": c["symbol"],
         "index_sym": c.get("index_sym"),
         "date": c["day"].isoformat(), "side": "long", "order": "limit", "confirm_i": ci,
         "confirm_t": c["bars"][ci]["t"] + 60 * step, "confirm_hm": hm(c, ci), "lead_bars": lead,
         "live_i": ci + 1 + lead, "expire_i": ex, "entry": entry, "stop": stop, "risk": round(risk, 4),
         "setup": setup, "extras": [k for k, _ in xs], "confluences": conf,
         "size": 1.0, "notes": [], "step": step, "catalyst": c.get("catalyst")}
    for k in ("tp1", "tp2", "target"):
        p = tps.get(k)
        if p:       # a sell limit on the price grid, at or under the level, so it fills when the level trades
            p = round(math.floor(p / tick + 1e-6) * tick, 4)
        s[k] = round(p, 4) if p else None
        s[k + "_label"] = tps.get(k + "_label")
        s["rr" if k == "target" else "rr_" + k] = round((p - entry) / risk, 2) if p else None
    s.update(extra or {})
    pre_why = s.pop("pre_why", None)
    more_why = [w for w in s.pop("more_why", None) or [] if w]
    s["drivers"] = [d for d in s.get("drivers") or [] if d]
    s["live_hm"] = start_hm(c, s["live_i"]) if s["live_i"] < len(c["bars"]) else \
        (I.et(c["bars"][-1]) + datetime.timedelta(minutes=step * (s["live_i"] - len(c["bars"]) + 1))).strftime("%H:%M")
    s["expire_hm"] = (I.et(c["bars"][0]) + datetime.timedelta(minutes=step * (ex + 1))).strftime("%H:%M")
    s["grade"] = grade_of(len(xs), st)
    # the costs are paid on the real price: a short's mirror price (P - p) is not what the broker charges on
    worst = cost_r(c["mirror"] - entry if c.get("mirror") else entry, risk, st, 1.0)
    s["cost_r"] = round(worst, 3)
    # context, never a confluence: the confirming candle (TJR D2) and the day's character
    kind = I.candle_kind(c["bars"][ci])
    s["candle"] = kind
    s["context"] = ["the confirming candle: %s (TJR D2: a single candle is context, never an entry by itself)" % kind]
    uh = ultra_heavy(c, ci)
    if uh:
        s["context"].append(uh)
    h4 = h4_down(c) if model != "tjr" and b.get("bias") == "bullish" else None
    if h4:
        s["context"].append(h4.replace("(TJR D34: skip it)", "(TJR D34 skips it; for this model it is context)"))
    if mid_range(c) and model != "tjr":
        s["context"].append("a mid-range day: the final target is nearby session liquidity, not a multi-day draw "
                            "(ICT Ep7: surgical strikes)")
    if c["day"].month == 5:
        s["context"].append(fact(c, "May: a bearish seasonal tendency for the index futures (ICT Ep21)%s; read it "
                                    "with the dollar" % (", with this short" if c.get("mirror") else "")))
    if c["day"].month in (7, 8):
        s["context"].append(fact(c, "%s: ICT finds the index hit-or-miss in July and August, cleaner the rest of the "
                                    "year (Ep5); the messy-chart check skips the summer chop" % c["day"].strftime("%B")))
    fr = news_reading(c, ci)
    if blind and fr["usd"] in ("good", "bad") and st.get("news_fraction", "confluence") != "off":
        s["context"].append("the released numbers (%s): ICT ignores them, only the release's time matters to him "
                            "(Ep17); TJR's fraction rule is not part of this model" % fr["short"])
        fr = dict(fr, usd=None)
    if fr["usd"] == "good" and st.get("news_fraction", "confluence") != "off":
        s["context"].append(fact(c, "the released numbers were %s for USD (%s): TJR D19's fraction rule says stocks "
                                    "%s, against this %s; price action overrides the headline" % (
                                        "bad" if c.get("mirror") else "good", fr["short"],
                                        "up" if c.get("mirror") else "down", "short" if c.get("mirror") else "long")))
    # Powell's red flag at 10:00 for a setup confirmed before it: an open position goes to breakeven at 10:00
    corr = (c.get("market") or {}).get("index_corr_10")
    if corr is not None and float(corr) < float(st["min_index_corr"]) and s["confirm_hm"] < "10:00":
        s["be_at_i"] = index_at(c, "10:00")
    # every rule, in order: the first one broken is the setup's reason (why_not); all the broken ones are kept
    # (fails) so the journal can tell what each rule alone stopped and what those trades would have done
    le = (st.get("last_entry") or {}).get(model)
    before = [pre_why] + more_why + [
              ("%d confluences, under %d (Powell)" % (len(conf), int(st["min_confluences"])))
              if len(conf) < int(st["min_confluences"]) else None,
              ("reward-to-risk 1:%.2f under 1:%g" % (math.floor((s["target"] - entry) / risk * 100 + 1e-6) / 100.0,
                                                      float(st["min_rr"].get(model, 2))))
              if (s["target"] - entry) / risk < float(st["min_rr"].get(model, 2)) - 1e-9 else None,
              ("a stop too tight for a stock's costs: fees and the slippage of a stop exit would cost %.2fR, over "
               "%gR (ICT Ep24: every trade starts underwater)" % (worst, float(st["max_cost_r"])))
              if st.get("max_cost_r") and worst > float(st["max_cost_r"]) else None,
              confirm_ok(c, model, ci, st),
              ("no time: the limit would go live at %s, when its window or the last entry time has passed or a "
               "news blackout has started" % cl(c, s["live_hm"])) if s["expire_i"] < s["live_i"] else None,
              ("past %s's last entry at %s: the limit would go live at %s (ICT Ep17: on the index a new trade goes on "
               "by 10:40-10:45; an unfilled limit is still cancelled by the window's end)" % (
                  NAMES[model], cl(c, le), cl(c, s["live_hm"])))
              if le and window_for(c, model, ci, st) == st["am_window"] and s["live_hm"] > le else None]
    ok, f, note = bias_check(c, st, model)
    if not ok and s.get("exhaustion") and b.get("bias") == "bearish":
        ok, f, note = True, 0.5, ("counter-trend: the daily bias is bearish, but %s: a long toward intraday buy-side "
                                  "liquidity at half size (ICT Ep26; half size: Ep7)" % s["exhaustion"])
    if not ok and not any(before):
        pass                                           # the bias is the reason: no note, no size
    elif note:
        s["notes"].append(note)
        s["size"] *= f
    after = [None if ok else note,
             chop_check(c, ci, st),
             dxy_check(c, st),
             fact(c, "the released numbers were %s for USD (%s): TJR D19's fraction rule says stocks %s "
                     "(news_fraction strict)" % ("bad" if c.get("mirror") else "good", fr["short"],
                                                 "up" if c.get("mirror") else "down"))
             if fr["usd"] == "good" and st.get("news_fraction") == "strict" else None,
             no_wick(c, ci, entry) if st.get("no_wick_rule", True) else None,
             ("none of Werlein's four reasons a market moves (hunt liquidity, generate liquidity, rebalance an "
              "inefficiency, rebalance to equilibrium): the pattern fails without them") if not s["drivers"] else None,
             seek_destroy(c, s.get("raid_i"), st),
             pre7_check(c, s)]
    broken = [w for w in before + after if w]
    why = broken[0] if broken else None
    s["fails"] = sorted(set(rule_of(w)[0] for w in broken))
    s["why_not"] = why
    return s


# ---------------------------------------------------------------- raids and taps

def raids(c, st, upto, taps=False):
    """Every sell-side raid of the day through bar `upto`, in order. A SWEEP: a candle trades under a level no
    one had traded under since it formed (the map's lows, today's confirmed swing lows, relative equal lows,
    the opening-range low, from 13:00 the lunch low) and closes back above it within two candles (a run does
    not count, ICT Ep23). With taps=True also ICT Ep24's second trigger: a candle trading into an older
    higher-time-frame bullish FVG (the map's daily FVGs, today's 15-minute FVGs); piercing its top is enough.
    -> [{"kind": "sweep"|"tap", "i", "back_i", "extreme", "levels": [(price, name)], "htf", "equal", "lunch",
         "zone": {"top", "bottom"} for a tap}]"""
    bars = c["bars"]
    atr_d = c.get("atr_d") or I.atr(bars)
    poke = max(2 * I.tick(bars[0]["c"]), float(st["max_poke_atr"]) * atr_d)
    tol = max(2 * I.tick(bars[0]["c"]), 0.0005 * bars[0]["c"])
    open_lv = []                                   # {"p", "name", "htf", "equal", "lunch"}
    run_low = bars[0]["l"]
    for p, n in static_below(c):
        if p < run_low:
            open_lv.append({"p": p, "name": n, "htf": True, "equal": False, "lunch": False})
    zones = []                                     # "known": its last candle; "age": bars it must wait (older FVGs only)
    if taps:
        dz = [z for z in c["map"]["draws"].get("zones_below") or [] if z["top"] < run_low]
        # Powell's stacked FVGs: of two stacked higher-time-frame bullish FVGs the one nearer the price is only
        # manipulation; wait for the deeper (discount) one
        fv = [z for z in dz if z.get("kind", "fvg").startswith("fvg")]
        stacked = set(id(a) for a, b_ in zip(fv, fv[1:]) if a["bottom"] - b_["top"] <= atr_d)
        for z in [z for z in dz if id(z) not in stacked][:4]:
            zones.append({"top": z["top"], "bottom": z["bottom"], "name": "the " + z["name"], "htf": True,
                          "known": -1, "age": 0})
        for tf, fr in htf_frames(c):              # the 1H and 4H bullish PD arrays (ICT Ep12: the 1H order block;
            hz = [z for z in fr["draws"]["zones_below"] if z["top"] < run_low]       # Powell: stacked 1H FVGs)
            hf = [z for z in hz if z.get("kind", "fvg").startswith("fvg")]
            up = set(id(a) for a, b_ in zip(hf, hf[1:]) if a["bottom"] - b_["top"] <= (fr.get("atr") or atr_d))
            for z in [z for z in hz if id(z) not in up][:2]:
                zones.append({"top": z["top"], "bottom": z["bottom"], "name": "the " + z["name"], "htf": True,
                              "known": -1, "age": 0})
        for k, g in enumerate((c["map"].get("gaps") or {}).get("nwog") or []):
            if g["ce"] < run_low:                  # Powell: the 50% line of a new-week opening gap bounces to the tick
                zones.append({"top": g["ce"], "bottom": g["bottom"], "htf": True, "known": -1, "age": 0,
                              "name": "the 50%% line %.2f of the new-week opening gap %.2f-%.2f (%s; Powell)" % (
                                  g["ce"], g["bottom"], g["top"], g["date"])})
        k15 = max(1, 15 // c["step"])
        n15 = (upto + 1) // k15
        b15 = I.aggregate(bars[:n15 * k15], 15) if k15 > 1 else bars[:n15]
        b15f = [f for f in I.fvgs(b15) if f["side"] == "bull"]
        for f in b15f:
            if any(g["top"] < f["bottom"] and g["i"] <= f["i"] and f["c1"] - g["c1"] <= 4 for g in b15f):
                continue                           # the upper of two stacked 15-minute FVGs (Powell)
            zones.append({"top": f["top"], "bottom": f["bottom"], "htf": True, "known": (f["i"] + 1) * k15 - 1,
                          "age": k15, "name": "the %s 15-minute bullish FVG %.2f-%.2f (ICT Ep18: the parent)" % (
                              cl(c, start_hm(c, f["c1"] * k15)), f["bottom"], f["top"])})
    swings = c["swings"]
    out = []
    n_or = max(1, int(5 / c["step"]))
    i_lunch = index_at(c, _win(st["lunch"])[1])
    i_lunch0 = index_at(c, _win(st["lunch"])[0])
    for i in range(1, upto + 1):
        # a swing low is known once the candle after it has closed: it joins the pool then
        for s in swings:
            if s["side"] == "low" and s["i"] + 1 == i - 1:
                lvl = {"p": s["price"], "name": "the %s swing low" % cl(c, start_hm(c, s["i"])), "htf": False,
                       "equal": False, "lunch": False}
                for o in open_lv:
                    if not o["htf"] and abs(o["p"] - s["price"]) <= tol:
                        o["equal"] = lvl["equal"] = True
                        o["name"] = lvl["name"] = "relative equal lows near %.2f" % min(o["p"], s["price"])
                open_lv.append(lvl)
        if i == n_or:
            open_lv.append({"p": min(b["l"] for b in bars[:n_or]), "name": "the opening-range low", "htf": False,
                            "equal": False, "lunch": False})
        if i == i_lunch and i_lunch0 < i:
            open_lv.append({"p": min(b["l"] for b in bars[i_lunch0:i]), "name": "the lunch low (ICT Ep30, Ep41)",
                            "htf": False, "equal": False, "lunch": True})
        b = bars[i]
        taken = [o for o in open_lv if b["l"] < o["p"]]
        if taken:
            open_lv = [o for o in open_lv if b["l"] >= o["p"]]
            swept = []
            for o in sorted(taken, key=lambda x: x["p"]):
                r = I.sweep_or_run(bars[:upto + 1], i, o["p"], "low", within=2, max_poke=poke)
                if r and r["kind"] == "sweep":
                    swept.append((o, r))
            if swept:
                r = swept[0][1]
                os_ = [o for o, _ in swept]
                names, levels = set(), []
                for o in os_:
                    if o["name"] not in names:
                        names.add(o["name"])
                        levels.append((o["p"], o["name"]))
                out.append({"kind": "sweep", "i": i, "back_i": r["back_i"], "extreme": r["extreme"],
                            "levels": levels, "htf": any(o["htf"] for o in os_),
                            "equal": any(o["equal"] for o in os_), "lunch": any(o["lunch"] for o in os_)})
                continue
        for z in list(zones):
            if z["known"] >= i:
                continue                           # not formed yet
            if b["l"] <= z["top"]:
                zones.remove(z)                    # only the first touch counts
                if i - z["known"] > z["age"] and b["c"] >= z["bottom"]:
                    out.append({"kind": "tap", "i": i, "back_i": i, "extreme": b["l"], "zone": z,
                                "levels": [(z["top"], z["name"])], "htf": True, "equal": False, "lunch": False})
                    break
    return out


# ---------------------------------------------------------------- ICT 2022

def leg_fvgs(c, i0, i1, upto, st):
    """The bullish FVGs inside the displacement leg (bars i0..i1) on every time frame of the cascade (ICT Ep6,
    Ep25: 5m, 4m, 3m, 2m, 1m). Each has "tf" (minutes), "pos" (its place in the cascade, 0 = the highest) and
    "known", the bar its third candle closed. ict2022 runs the cascade the way you run it live: at the first
    bar any of them is there, the highest time frame that shows one then. -> [fvg]"""
    bars = c["bars"]
    step = c["step"]
    out = []
    for pos, tf in enumerate(st["fvg_cascade"]):
        tf = int(tf)
        if tf < step or tf % step:
            continue
        k = tf // step
        if k == 1:
            gaps = [dict(f, known=f["i"], first=f["c1"]) for f in I.fvgs(bars, i0 + 2, min(upto, i1))
                    if f["side"] == "bull"]
        else:
            t0 = I.et(bars[0])
            base = t0.hour * 60 + t0.minute
            agg = I.aggregate(bars[:upto + 1], tf)
            first_i = []
            for a in agg:
                t = I.et(a)
                first_i.append(max(0, (t.hour * 60 + t.minute - base) // step))
            gaps = []
            for f in I.fvgs(agg):
                if f["side"] != "bull":
                    continue
                known = first_i[f["i"]] + k - 1
                if f["i"] + 1 < len(first_i):
                    known = min(known, first_i[f["i"] + 1] - 1)
                if first_i[f["c1"]] >= i0 - k + 1 and known <= min(upto, i1 + k) and known <= upto:
                    gaps.append(dict(f, known=known, first=first_i[f["c1"]]))
        out += [dict(g, tf=tf, pos=pos) for g in gaps]
    return out


def alive(f, bars, a, b):
    """No candle closed under the bullish FVG between bars a and b (an inverted gap is deleted: TJR D33)."""
    return all(bars[k]["c"] >= f["bottom"] for k in range(a, b + 1))


def consolidation_day(c):
    kinds = [f["kind"] for f in ((c["map"].get("three_day") or {}).get("flags") or [])]
    return "outside day" in kinds or "mid-range" in kinds


def swing15_high(c, i):
    """The last 15-minute swing high (3 candles) known before bar i: in a noisy range ICT's MSS has to break the
    15-minute swing, not a 1-minute one."""
    k15 = max(1, 15 // c["step"])
    n = i // k15
    if n < 3:
        return None
    b15 = I.aggregate(c["bars"][:n * k15], 15) if k15 > 1 else c["bars"][:n]
    hs = [s for s in I.swings(b15) if s["side"] == "high" and s["i"] + 1 < n]
    return hs[-1]["price"] if hs else None


def post_news(c, i0, i1, st):
    """A release inside the session that came while bars i0..i1 formed or in the post_news_min (30) minutes
    before them: their FVG is an elongated post-news FVG (ICT Ep40: longs only in its discount half, at or
    under its 50%). -> the release's "HH:MM" or None"""
    a, b = start_hm(c, i0), hm(c, i1)
    for t, _ in releases(c):
        if t <= b and a < minus_hm(t, -int(st.get("post_news_min") or 30)):
            return t
    return None


def parent_fvg(c, f, ci):
    """The 15-minute bullish FVG, known by bar ci, that the entry FVG sits in (ICT Ep18: the 15-minute FVG is
    the parent, the 5-minute one inside it the refinement). -> fvg or None"""
    if int(f.get("tf") or c["step"]) >= 15:
        return None
    k15 = max(1, 15 // c["step"])
    n = (ci + 1) // k15
    if n < 3:
        return None
    b15 = I.aggregate(c["bars"][:n * k15], 15) if k15 > 1 else c["bars"][:n]
    for g in I.fvgs(b15):
        if g["side"] == "bull" and g["bottom"] <= f["top"] and g["top"] >= f["bottom"]:
            return g
    return None


def drivers_of(r, fvg=None, eq=None, entry=None, generated=False):
    """Werlein's four reasons a market moves, the ones this long rides (every trade needs at least one)."""
    out = []
    if r and r.get("kind") == "sweep":
        out.append("hunt liquidity: the sweep of %s" % ", ".join(n for _, n in r["levels"]))
    if generated or (r and r.get("equal")):
        out.append("generate liquidity: lows engineered before the raid (relative equal lows, three drives)")
    if r and r.get("kind") == "tap":
        out.append("rebalance an inefficiency: the tap into %s" % r["levels"][0][1])
    if fvg:
        out.append("rebalance an inefficiency: %s" % fvg)
    if eq is not None and entry is not None and entry <= eq:
        out.append("rebalance to equilibrium: the entry sits at or under 50%% (%.2f) of the leg" % eq)
    return out


def ict2022(c, st, upto):
    bars = c["bars"]
    out, busy_until = [], -1
    within = max(2, int(float(st["mss_within_min"]) / c["step"]))
    am_raided = False
    lunch_a = _win(st["lunch"])[0]
    pm_a, pm_b = _win(st["pm_raid"])
    earlier = []
    for r in raids(c, st, upto, taps=True):
        t_raid = start_hm(c, r["i"])
        prev, earlier = list(earlier), earlier + [r]
        if t_raid < lunch_a:
            am_raided = True
        if r["i"] <= busy_until:
            continue
        # The triggers (checklist 12, Ep24): in the AM a sweep of an old low or relative equal lows, or a tap into
        # an older higher-time-frame bullish PD array, that comes UNDER the midnight or 08:30 open or, from 10:00,
        # the 10:00 open (the Judas swing, Ep9, Ep19; the reference's buying condition); in the PM the sweep of the
        # lunch low from 13:30 to 14:30 (checklist 12, Ep30, Ep41); from 15:00 on a Consolidation Day the MOC stop run under the
        # day's range (Ep32). Anything else is not ICT's model.
        under = []
        if t_raid < lunch_a:
            session = "AM"
            under = manipulation(c, r["extreme"], r["i"])
            if not under:
                continue
        elif t_raid >= st["moc_from"]:
            session = "MOC"
            if not (r["kind"] == "sweep" and consolidation_day(c) and
                    r["extreme"] < min(b["l"] for b in bars[:r["i"]])):
                continue
        elif pm_a <= t_raid <= pm_b and r["kind"] == "sweep" and r["lunch"]:
            session = "PM"
        else:
            continue
        sth = I.last_swing(c["swings"], "high", r["i"])
        if not sth:
            continue
        mss_lvl = sth["price"]
        mss_name = "the %s short-term high %.2f" % (cl(c, start_hm(c, sth["i"])), sth["price"])
        if I.choppy(bars, r["i"] - max(6, int(30 / c["step"])), r["i"] - 1)[0]:
            h15 = swing15_high(c, r["i"])            # a noisy range: the MSS must break the 15-minute swing
            if h15 is not None and h15 > mss_lvl:
                mss_lvl, mss_name = h15, "the 15-minute swing high %.2f (a noisy range: ICT reads the 15-minute " \
                                         "swing)" % h15
        low = r["extreme"]
        for j in range(r["i"], min(upto, r["i"] + within) + 1):
            if r["kind"] == "tap":
                if bars[j]["c"] < r["zone"]["bottom"]:
                    break                                 # closed through the old FVG: it failed
                low = min(low, bars[j]["l"])
            elif bars[j]["l"] < low:
                break                                     # a new low: the sweep failed
            if bars[j]["c"] <= mss_lvl:
                continue
            # the structure shift: a close above the nearest short-term high. Now the displacement and its FVG.
            if not any(I.displaced(bars, k, st["displacement_k"]) for k in range(r["i"], j + 1)):
                break                                     # a slow poke: no trade (ICT Ep5, Ep24)
            gaps = leg_fvgs(c, r["i"], j + 1, upto, st)
            if not gaps:
                break                                     # no FVG in the displacement leg: no trade (Ep6)
            li = min(range(r["i"], j + 1), key=lambda k: bars[k]["l"])
            orng = opening_range(c, low, r["i"]) if session == "AM" else None
            best = None
            for f in gaps:
                ci_f = max(j, f["known"])
                if min(b["l"] for b in bars[j:ci_f + 1]) < low:
                    continue                              # a new low before the gap was complete
                hi_f = max(b["h"] for b in bars[r["i"]:ci_f + 1])
                # a two-stage impulse: the Fibonacci goes on the second stage (ICT Ep35; Powell's 50% reset)
                anchor, two = low, False
                ul = I.unbalanced_leg(bars, li, "bull", ci_f)
                if ul["valid"] and ul["origin_i"] != li and ul["origin"] > low:
                    anchor, two = ul["origin"], True
                eq_f = (anchor + hi_f) / 2.0
                if f["bottom"] > eq_f or not alive(f, bars, f["known"] + 1, ci_f):
                    continue                              # in premium, or inverted (TJR D33: deleted)
                tick = I.tick(f["top"])
                entry_f = max(f["bottom"], min(f["top"] - tick, eq_f))   # 1 tick inside C3, at or under 50%
                pn = post_news(c, f["first"], f["known"], st)
                if pn:
                    entry_f = min(entry_f, f["ce"])       # ICT Ep40: a post-news FVG, its discount half only
                if any(bars[k]["l"] <= entry_f for k in range(f["known"] + 1, ci_f + 1)):
                    continue                              # it was back at the entry before the setup was complete
                inside = not orng or entry_f <= orng[0]
                cand = (inside, -ci_f, -f["pos"], f["top"], f, ci_f, hi_f, eq_f, entry_f, two, pn)
                if best is None or cand[:4] > best[:4]:
                    # a gap inside ICT's opening range first (Ep10: never chase outside it), then the first bar a
                    # gap in discount is there (what you would act on live), the cascade's highest time frame then,
                    # and of its gaps the closest (Ep3, Ep21: two FVGs)
                    best = cand
            if best is None:
                break                                     # every gap is in premium: no entry above 50%
            inside, _, _, _, f, ci, hi, eq, entry, two, pn = best
            chase = None if inside else (
                "the entry %.2f sits above ICT's opening range (up to %.2f: %s %.2f plus its distance down to the "
                "Judas low %.2f): the move left the range without you, no chasing (ICT Ep10)" % (
                    entry, orng[0], orng[2], orng[1], orng[3]))
            tf = f["tf"]
            tick = I.tick(entry)
            stop = low - st["buffer_ticks"] * tick
            final = None
            if session == "MOC":
                mid = (max(b["h"] for b in bars[:ci + 1]) + low) / 2.0
                final = (mid, "the 50% of the day's range into the close (ICT Ep32: the MOC profile)")
            exh = exhaustion(c, ci) if (c.get("bias") or {}).get("bias") == "bearish" else None
            if exh and final is None:                     # counter-trend: only as far as today's buy-side (Ep26)
                final = (max(b["h"] for b in bars[:ci + 1]), "today's high so far: intraday buy-side liquidity (ICT "
                                                             "Ep26: a counter-trend long's target)")
            tps = pick_targets(c, "ict2022", ci, entry, stop, st, leg=proj_leg(c, r["i"], ci), final=final,
                               tp1_floor=eq)
            if not tps:
                break
            if r["kind"] == "tap":
                setup = ["a tap into %s (ICT Ep24's second trigger)" % r["levels"][0][1]]
            else:
                setup = ["liquidity raid: %s" % ", ".join(n for _, n in r["levels"])]
            if session == "AM":
                setup.append("the raid came under %s: the Judas swing (ICT Ep9, Ep19)" % " and ".join(under))
            elif session == "PM":
                setup.append("the PM raid took the lunch low between %s and %s (ICT Ep30, Ep41)" % (
                    cl(c, pm_a), cl(c, pm_b)))
            elif session == "MOC":
                setup.append("a stop run under the day's range on a Consolidation Day (ICT Ep32)")
            setup += ["displacement broke %s (MSS)" % mss_name,
                      "entry in the %d-minute FVG %.2f-%.2f inside the leg (Ep6: no FVG, no trade)" % (
                          tf, f["bottom"], f["top"]),
                      "entry at or under 50%% (%.2f) of the leg: discount (ICT Ep25)%s" % (
                          eq, "; the second stage of a two-stage impulse (ICT Ep35)" if two else "")]
            if pn:
                setup.append("a post-news FVG (the %s release): the limit in its discount half, at or under its 50%% "
                             "(ICT Ep40)" % cl(c, pn))
            extras = []
            if r["htf"]:
                extras.append(("htf", "a higher-time-frame level was taken (ICT Ep2: daily, weekly, pre-market)"))
            if r["equal"]:
                extras.append(("equal", "relative equal lows swept (ICT Ep24: the obvious sell stops)"))
            rt = I.retrace(low, hi, entry)
            if 0.62 <= rt <= 0.79:
                extras.append(("ote", "entry inside the OTE 62-79%% (%.0f%%; ICT Ep22, Ep38)" % (rt * 100)))
            d = next(k for k in range(r["i"], j + 1) if I.displaced(bars, k, st["displacement_k"]))
            ob = I.order_block(bars, d, "bull")
            support = None
            if ob and ob["low"] <= f["top"] and ob["high"] >= f["bottom"]:
                extras.append(("ob", "the FVG overlaps the order block %.2f-%.2f (ICT Ep13, Ep41)" % (
                    ob["low"], ob["high"])))
                support = (ob["mean"], "the order block %.2f-%.2f" % (ob["low"], ob["high"]))
            if entry <= f["ce"] + tick / 2.0:
                extras.append(("ce", "the limit sits at or under the FVG's 50%% (%.2f), its most sensitive point "
                                     "(Powell's 50%% rule)" % f["ce"]))
            par = parent_fvg(c, f, ci)
            if par:
                extras.append(("parent", "the entry FVG sits inside a 15-minute bullish FVG %.2f-%.2f: the parent "
                                         "array (ICT Ep18)" % (par["bottom"], par["top"])))
            extras.append(smt_extra(c, r["i"], upto))
            extras.append(index_smt_extra(c, r["i"], upto))
            drives = I.three_drives(I.swings(bars[:r["i"] + 1]), "low", max(I.tick(low) * 3, 0.001 * low))
            if drives:
                extras.append(("drives", "three drives into the low before the raid (ICT Ep5)"))
            if r["kind"] == "sweep" and t_raid >= "09:30":
                for r0 in prev:
                    if (r0["kind"] == "sweep" and start_hm(c, r0["i"]) < "10:00" and r0["i"] < r["i"] and
                            low < r0["extreme"] and r["i"] - r0["i"] <= int(45 / c["step"]) and
                            not any(g["side"] == "bear" for g in I.fvgs(bars, r0["i"], r["i"]))):
                        extras.append(("double", "a double sweep: the %s sweep, a small bounce, then a second drop "
                                                 "that flushed the early longs with no bearish FVG (ICT Ep36)" % (
                                                     cl(c, start_hm(c, r0["i"])))))
                        break
            extras.append(macro_extra(c, r["i"]))
            extras.append(bellwether_extra(c, ci, low))
            extras.append(purge_extra(c, r))
            if session != "AM" and c["day"].weekday() == 4 and am_raided:
                extras.append(("friday", "a Friday PM long after the AM took sell-side: short covering (ICT Ep16, "
                                         "Ep27, Ep33)"))
            extras.append(tgif_extra(c, ci))
            extras += common_extras(c, entry)
            keys = set(x[0] for x in extras if x)
            variant = {"AM": "liquidity raid" if r["kind"] == "sweep" else "old FVG tap",
                       "PM": "PM: the lunch-low raid", "MOC": "MOC: a stop run under the day's low (Ep32)"}[session]
            if session == "PM" and {"ob", "ote"} <= keys:
                variant = "the gold standard: FVG + OB + OTE after the lunch low (Ep41)"
            if hm(c, ci) > _win(st["am_window"])[1] and window_for(c, "ict2022", ci, st) == st["fast_lunch"]:
                variant += ", working through lunch in a fast market (Ep38)"
            s = make(c, "ict2022", variant, ci, entry, stop, tps, setup, extras, st,
                     {"leg": (low, hi), "raid_i": r["i"], "mss_i": j, "fvg": (f["bottom"], f["top"]), "fvg_tf": tf,
                      "session": session, "support": support, "pre_why": deeper_draw(c, r), "more_why": [chase],
                      "exhaustion": exh,
                      "opening_range": orng[0] if orng else None,
                      "drivers": drivers_of(r, "the %d-minute FVG %.2f-%.2f" % (tf, f["bottom"], f["top"]), eq, entry,
                                            bool(drives))})
            if s:
                out.append(s)
                busy_until = s["expire_i"] if not s["why_not"] else ci
            break
    return out


# ---------------------------------------------------------------- TJR

def reaction(c, j0, j1, zone_top, zone_low, sweep_low):
    """TJR D16: never a blind limit in an FVG. The first 1-minute candle from j0 to j1 that trades into the zone
    and rejects it (a hammer, a dragonfly or a strong close up: D2's single candles), or a 1-minute BOS (a body
    close over the last 2-candle high, D6) after the zone was tapped. -> (bar, "rejection"|"BOS") or None."""
    bars = c["bars"]
    tapped = None
    for j in range(j0, j1 + 1):
        b = bars[j]
        if b["c"] < zone_low or b["l"] < sweep_low:
            return None                                       # the zone failed
        if b["l"] <= zone_top:
            if tapped is None:
                tapped = j
            kind = I.candle_kind(b)
            if I.up(b) and (kind in ("hammer", "dragonfly doji", "full-body up") or
                            I.lower_wick(b) >= I.body(b)):
                return j, "rejection"
        if tapped is not None and j > tapped:
            hs = [s for s in I.two_candle_swings(bars[tapped:j]) if s["side"] == "high"]
            if hs and b["c"] > hs[-1]["price"]:
                return j, "BOS"
    return None


def pure_eq(c, j0, j1, eq, low):
    """TJR D48: a pure 50% entry needs price to trade under the 50%, a candle BODY close back above it and a
    fresh 1-minute BOS (a close over the last 2-candle high since the dip). -> the BOS bar or None"""
    bars = c["bars"]
    dipped = back = None
    for j in range(j0, j1 + 1):
        b = bars[j]
        if b["l"] < low:
            return None                                   # the sweep failed
        if dipped is None:
            if b["l"] < eq:
                dipped = j
            continue
        if back is None and b["c"] > eq:
            back = j
        if back is not None:
            hs = [s for s in I.two_candle_swings(bars[dipped:j]) if s["side"] == "high"]
            if hs and b["c"] > hs[-1]["price"]:
                return j
    return None


def tjr(c, st, upto):
    bars = c["bars"]
    step = c["step"]
    b5, k5 = bars5(c, upto)
    sw5 = I.two_candle_swings(b5)
    out, busy_until = [], -1
    for r in raids(c, st, upto):
        if r["i"] <= busy_until:
            continue
        r5 = r["i"] // k5                             # the 5-minute candle of the sweep
        sth = None
        for s in reversed(sw5):
            if s["side"] == "high" and s["i"] < r5:
                sth = s
                break
        low = r["extreme"]
        found = None
        for j5 in range(r5 + 1, min(len(b5), r5 + 1 + int(60 / 5))):
            if b5[j5]["l"] < low:
                break
            if sth and b5[j5]["c"] > sth["price"]:
                found = ("BOS", j5, sth["price"])
                break
            inv = [x for x in I.inversions(b5, "bull", max(0, r5 - 6), j5) if x["i"] == j5]
            if inv:
                found = ("iFVG", j5, inv[0]["level"])
                break
        if not found:
            continue
        kind, j5, lvl = found
        c5 = (j5 + 1) * k5 - 1                         # the last 1-minute bar of that 5-minute candle
        if c5 > upto or c5 <= r["i"]:
            continue
        hi = max(b["h"] for b in bars[r["i"]:c5 + 1])
        eq = (low + hi) / 2.0
        tick = I.tick(eq)
        zone = None
        ob = I.order_block(bars, min(c5, r["i"] + 2), "bull")
        if ob and ob["first"] >= max(0, r["i"] - 10) and ob["open"] <= eq:
            zone = ("OB", ob["open"], ob["low"])             # D20: the order block first
        gaps = [f for f in I.fvgs(bars, r["i"] + 2, c5) if f["side"] == "bull" and f["bottom"] <= eq and
                alive(f, bars, f["i"] + 1, c5)]
        fvg = max(gaps, key=lambda x: x["top"]) if gaps else None
        pn = None
        if zone is None and fvg:
            e_f = min(fvg["top"] - I.tick(fvg["top"]), eq)
            pn = post_news(c, fvg["c1"], fvg["i"], st)
            if pn:
                e_f = min(e_f, fvg["ce"])              # ICT Ep40: a post-news FVG, its discount half only
            zone = ("FVG", e_f, fvg["bottom"])
        ci, how = c5, None
        if not zone:                                  # D48: a pure 50% entry needs a close back above it + a BOS
            pj = pure_eq(c, c5 + 1, min(upto, c5 + int(30 / step)), eq, low)
            if pj is None:
                continue
            zone = ("50%", on_grid(eq, eq), low)
            ci, how = pj, "body close back above the 50% and a fresh BOS (D48)"
        name, entry, zone_low = zone
        if name == "FVG":                             # D16: wait for the reaction in the FVG, never a blind limit
            rx = reaction(c, c5 + 1, min(upto, c5 + int(30 / step)), fvg["top"], fvg["bottom"], low)
            if not rx:
                continue
            ci, how = rx
        buf = int(st.get("tjr_buffer_ticks", st["buffer_ticks"])) * tick   # D38: a spread buffer, ~4 ticks
        stop = low - buf
        leg = proj_leg(c, r["i"], ci)
        tps = pick_targets(c, "tjr", ci, entry, stop, st, leg=leg, tp1_floor=eq)
        variant = "model 4: sweep + %s + %s in discount" % (kind, name)
        if not tps and name != "50%":                 # D38: the OB/FVG stop when the sweep ruins the reward
            stop = zone_low - buf
            tps = pick_targets(c, "tjr", ci, entry, stop, st, leg=leg, tp1_floor=eq)
            if tps:
                variant += ", stop under the %s (D38)" % name
        if not tps:
            continue
        under = manipulation(c, low, r["i"])
        setup = ["liquidity sweep of %s (TJR #1)" % ", ".join(n for _, n in r["levels"]),
                 ("a 5-minute body close above the 2-candle high %.2f (BOS, D6)" % lvl) if kind == "BOS" else
                 ("a 5-minute iFVG: a close through the bearish gap at %.2f (TJR #2)" % lvl),
                 "the retracement zone: the %s (D20: OB, then FVG, then 50%%)" % name,
                 "entry in discount, at or under 50%% (%.2f) of the leg (D26, D28: model 4)" % eq]
        if under:
            setup.append("the sweep came under %s (manipulation before the long)" % " and ".join(under))
        if how:
            setup.append("a 1-minute %s before the limit (D16: never blind)" % how if name == "FVG" else how)
        if pn:
            setup.append("a post-news FVG (the %s release): the limit at or under its 50%% (ICT Ep40)" % cl(c, pn))
        extras = []
        if r["htf"]:
            extras.append(("htf", "a higher-time-frame level was swept (TJR D4: the HTF overrules)"))
        if r["equal"]:
            extras.append(("equal", "relative equal lows swept"))
        if name == "OB" and fvg and fvg["bottom"] <= ob["high"] and fvg["top"] >= ob["low"]:
            extras.append(("ob", "the OB and an FVG stack in discount (D24)"))
        if name == "FVG" and entry <= fvg["ce"] + tick / 2.0:
            extras.append(("ce", "the limit sits at or under the FVG's 50%% (%.2f), its most sensitive point "
                                 "(Powell's 50%% rule)" % fvg["ce"]))
        extras.append(smt_extra(c, r["i"], upto))
        extras.append(index_smt_extra(c, r["i"], upto))
        extras.append(purge_extra(c, r))
        extras += common_extras(c, entry)
        s = make(c, "tjr", variant, ci, entry, stop, tps, setup, extras, st,
                 {"leg": (low, hi), "raid_i": r["i"], "mss_i": c5, "exit_15m_bos": True,
                  "support": (ob["mean"], "the order block %.2f-%.2f" % (ob["low"], ob["high"])) if name == "OB"
                  else None,
                  "pre_why": (None if under else no_manipulation(c)) or deeper_draw(c, r),
                  "drivers": drivers_of(r, ("the FVG %.2f-%.2f" % (fvg["bottom"], fvg["top"])) if name == "FVG"
                                        else None, eq, entry)})
        if s:
            out.append(s)
            busy_until = s["expire_i"] if not s["why_not"] else ci
    return out


# ---------------------------------------------------------------- Werlein

def mtf_cisd(c, ci, minutes):
    """Werlein checks the CISD on 1m, 5m and 15m: the last complete `minutes` candle closed over the open of
    the down run before it (closed candles only). -> True/False"""
    k = max(1, minutes // c["step"])
    if minutes <= c["step"]:
        return False
    n = (ci + 1) // k
    tf = I.aggregate(c["bars"][:n * k], minutes)
    if len(tf) <= 3:
        return False
    cz = I.cisd(tf, len(tf) - 2, "bull")
    return bool(cz and tf[-1]["c"] > cz["level"])


def werlein(c, st, upto):
    bars = c["bars"]
    if not (c.get("index") or {}).get(c.get("index_sym")):
        return []
    look = max(3, int(15 / c["step"]))
    out, busy_until, k = [], -1, look + 1
    all_raids = None
    while k <= upto:
        if k <= busy_until:
            k += 1
            continue
        sm = smt_with_index(c, k - look, k - 1, min(upto, k + 2))
        hid = None
        if not (sm and sm["diverged"] and sm["stronger"] == "stock"):
            hid = smt_with_index(c, k - look, k - 1, min(upto, k + 2), use="body")
            if not (hid and hid["diverged"] and hid["stronger"] == "stock"):
                k += 1
                continue
        # the protected swing: the stock's low over the test minutes (it held)
        seg = range(k, min(upto, k + 2) + 1)
        li = min(seg, key=lambda x: bars[x]["l"])
        low = bars[li]["l"]
        cis = I.cisd(bars, li, "bull")
        if not cis:
            k += 1
            continue
        ce = (I.body_bot(bars[li]) + low) / 2.0          # the CE of the protected wick: bodies must hold it
        done = None
        for j in range(li + 1, min(upto, li + int(30 / c["step"])) + 1):
            if bars[j]["l"] < low or bars[j]["c"] < ce:
                break
            if bars[j]["c"] > cis["level"] and I.displaced(bars, j, st["displacement_k"]):
                done = ("CISD", j, cis["level"])
                break
            inv = [x for x in I.inversions(bars, "bull", max(0, cis["first"] - 2), j) if x["i"] == j]
            if inv:
                done = ("iFVG", j, inv[0]["level"])
                break
        if not done:
            k += 1
            continue
        kind, ci, lvl = done
        seen_i = ci                                   # the bar whose close shows the whole setup
        if min(upto, k + 2) > ci and not any(
                x and x["diverged"] and x["stronger"] == "stock" for x in (
                    smt_with_index(c, k - look, k - 1, ci), smt_with_index(c, k - look, k - 1, ci, use="body"))):
            seen_i = min(upto, k + 2)                 # the 1-minute split showed only after the confirmation
        entry = max(cis["level"], lvl) if kind == "iFVG" else cis["level"]
        tick = I.tick(entry)
        entry = entry + tick
        stop = low - st["buffer_ticks"] * tick
        # Werlein: SMT is read on the 5- or 15-minute chart; a split that only the 1-minute chart shows fakes out
        tf_min = int(st.get("werlein_smt_tf") or 0)
        tf_read, tf_why = None, None
        if tf_min > c["step"]:
            tfs = [m_ for m_ in (5, 15) if m_ >= tf_min] or [tf_min]
            for m_ in tfs:
                u = tf_smt(c, li, ci, m_)
                if u:
                    tf_read = (m_, u)
                    break
            if not tf_read:
                tf_why = ("the SMT shows only on the 1-minute chart: on the %s chart the stock and %s did not split "
                          "(Werlein: 1-minute SMTs fake traders out; he reads SMT on the 5- and 15-minute charts)" % (
                              " and ".join("%d-minute" % m_ for m_ in tfs), c.get("index_sym")))
        # Werlein's Candle Range Theory on the daily: its first candle's 50% is a partial, its high the draw
        crt = crt_daily(c, ci)
        crt = crt if crt and entry < crt["high"] else None
        if crt:
            pb_x = [(crt["mid"], "the 50%% of the Candle Range Theory's first candle %.2f (Werlein: the default "
                                 "partial)" % crt["mid"])]
        else:
            pb_x = []
        # the propulsion block: the big impulsive candle of the shift; its high is the first partial (Werlein)
        prop = [x for x in range(li + 1, ci + 1) if I.up(bars[x]) and I.displaced(bars, x, st["displacement_k"])]
        pb = None
        if prop:
            x = max(prop, key=lambda q: I.body(bars[q]))
            if bars[x]["h"] > entry and all(b["h"] <= bars[x]["h"] for b in bars[x + 1:ci + 1]):
                pb = (bars[x]["h"], "the high of the %s propulsion candle (Werlein: the first partial)" % cl(
                    c, start_hm(c, x)))
        sd2 = I.fib(low, cis["level"], -2.0)            # the -2.0 standard deviation of the manipulation leg
        sd25 = I.fib(low, cis["level"], -2.5)           # Werlein: -2.0 to -2.5 is the primary terminus
        xs_ = ([pb] if pb else []) + pb_x
        tps = pick_targets(c, "werlein", ci, entry, stop, st, leg=(low, cis["level"]), extra=xs_ or None)
        if tps and tps["target"] > sd2 >= entry + float(st["min_rr"]["werlein"]) * (entry - stop):
            sd_name = "the -%s standard deviation of the manipulation leg (Werlein: exit at the deviation; expect " \
                      "a reversion to at least the leg's 50%%)"
            band = tps["target"] > sd25
            tps = pick_targets(c, "werlein", ci, entry, stop, st, leg=(low, cis["level"]), extra=xs_ or None,
                               final=(sd25, sd_name % "2.5") if band else (sd2, sd_name % "2.0"),
                               tp2_force=(sd2, sd_name % "2.0") if band else None)
            if tps and band and tps["tp2"] is None:     # no TP1 to scale from: the -2.0 is the exit (the band's start)
                tps = pick_targets(c, "werlein", ci, entry, stop, st, leg=(low, cis["level"]),
                                   extra=xs_ or None, final=(sd2, sd_name % "2.0"))
        if not tps:
            k = ci + 1
            continue
        # pillar 1 is required: a sweep at the protected low or the rejection of a higher-time-frame FVG (and SMT
        # is never traded alone: ICT Ep7)
        if all_raids is None:
            all_raids = raids(c, st, upto, taps=True)
        rs = [r for r in all_raids if li - 3 <= r["i"] <= li + 1 and (r["back_i"] if r["back_i"] is not None
                                                                      else r["i"]) <= ci]
        if not rs:
            k = ci + 1
            continue
        r0 = rs[0]
        under = manipulation(c, low, li)
        setup = [("pillar 1: a sweep of %s" % ", ".join(n for _, n in r0["levels"])) if r0["kind"] == "sweep" else
                 ("pillar 1: the rejection of %s" % r0["levels"][0][1]),
                 ("SMT on the %d-minute chart: the stock held its low while %s took its own (%s; buy the stronger)" % (
                     tf_read[0], c.get("index_sym"), "hidden SMT on bodies" if tf_read[1] == "bodies" else "wicks"))
                 if tf_read else
                 "SMT: the stock held its low while %s took its own (%s; buy the stronger)" % (
                     c.get("index_sym"), "hidden SMT on bodies" if hid else "wicks"),
                 ("CISD: a displacement close above %.2f, the open of the down run (Werlein)" % cis["level"])
                 if kind == "CISD" else ("iFVG: a close through the bearish gap at %.2f" % lvl),
                 "stop at the protected swing %.2f; its wick's CE %.2f held" % (low, ce)]
        if under:
            setup.append("the low came under %s (manipulation before the long)" % " and ".join(under))
        extras = []
        if r0["htf"]:
            extras.append(("htf", "the swept or rejected level is higher-time-frame (Werlein: HTF context)"))
        if mtf_cisd(c, ci, 5):
            extras.append(("mtf", "the CISD holds on the 5-minute chart too (Werlein: check 1m, 5m, 15m)"))
        if mtf_cisd(c, ci, 15):
            extras.append(("mtf15", "the CISD holds on the 15-minute chart too (Werlein: check 1m, 5m, 15m)"))
        drives = I.three_drives(I.swings(bars[:li + 2]), "low", max(I.tick(low) * 3, 0.001 * low))
        if drives:
            extras.append(("drives", "three taps of the internal low without displacement (Werlein)"))
        extras.append(macro_extra(c, li))
        extras.append(index_smt_extra(c, li, seen_i))
        extras.append(purge_extra(c, r0))
        if crt:
            extras.append(("crt", crt["text"]))
        if "equal highs" in (tps.get("target_label") or ""):
            extras.append(("dol", "the draw is relative equal highs: the strongest draw on liquidity (Werlein's ranking: "
                                  "equal highs, then trendline liquidity, then session highs)"))
        extras += common_extras(c, entry)
        drv = drivers_of(r0, generated=bool(drives))
        if kind == "iFVG":
            drv.append("rebalance an inefficiency: the inverted bearish FVG at %.2f" % lvl)
        # Werlein avoids the all-time high: past it there is no left-side reference for the draw
        ath = c["map"]["levels"].get("ATH")
        ath_why = ("the target %.2f is past the all-time high %.2f: no left-side reference to draw on (Werlein "
                   "avoids setups at all-time highs)" % (tps["target"], ath)) \
            if ath and tps["target"] > ath + I.tick(ath) else None
        s = make(c, "werlein", kind, ci, entry, stop, tps, setup, extras, st,
                 {"leg": (low, cis["level"]), "raid_i": li, "mss_i": ci, "trail": True,
                  "live_i": seen_i + 1 + max(1, int(round(float(st["lead_min"]) / c["step"]))),
                  "pre_why": (None if under else no_manipulation(c)) or deeper_draw(c, r0), "drivers": drv,
                  "more_why": [tf_why, ath_why]})
        if s:
            out.append(s)
            busy_until = s["expire_i"] if not s["why_not"] else ci
        k = ci + 1
    return out


# ---------------------------------------------------------------- Powell 10 AM

def bpr_at(c, upto, price):
    """Powell's BPR: a 5-minute bullish FVG overlapping a 5-minute inverted bearish FVG (an iFVG), with `price`
    inside the overlap. -> {"top", "bottom"} or None"""
    b5, k5 = bars5(c, upto)
    if len(b5) < 4:
        return None
    tick = I.tick(price)
    bulls = [f for f in I.fvgs(b5) if f["side"] == "bull"]
    for g in (x["fvg"] for x in I.inversions(b5, "bull")):
        for f in bulls:
            z = I.bpr(f, g)
            if z and z["bottom"] - tick <= price <= z["top"] + tick:
                return z
    return None


def sell_side_under(c, k, low, close):
    """The sell-side liquidity a candle at bar k (its low `low`, its close `close`) swept: the map's lows, today's
    swing lows known before it, the opening-range low. -> [names] (Powell: a rejection block is valid only when
    it sweeps liquidity)"""
    bars = c["bars"]
    out = [n for p, n in static_below(c) if low < p <= close]
    for s in c["swings"]:
        if s["side"] == "low" and s["i"] + 1 < k and low < s["price"] <= close:
            out.append("the %s swing low" % cl(c, start_hm(c, s["i"])))
    n_or = max(1, int(5 / c["step"]))
    if k >= n_or:
        orl = min(b["l"] for b in bars[:n_or])
        if low < orl <= close:
            out.append("the opening-range low")
    return out


def powell_stop(c, st, leg, rb, entry):
    """Powell's dynamic stops (volatility-adjusted) for a rejection-block entry in the 0.50-0.79 zone:
    (1) beyond the block's full wick, the default; (3) in a fast market, entering at 0.50-0.62: past the 0.62
    level and the 5-minute FVG there (his 25-27 points at 0.50 entries), when that is beyond the wick.
    -> (stop, the method's name)"""
    tick = I.tick(entry)
    buf = st["buffer_ticks"] * tick
    s1 = rb["stop_at"] - buf
    if not c.get("_fast") or I.retrace(leg["origin"], leg["end"], entry) >= 0.62:
        return s1, "beyond the block's full wick (Powell's stop 1)"
    l62 = I.fib(leg["origin"], leg["end"], 0.62)
    b5, _ = bars5(c, leg["end_i"] if leg["end_i"] is not None else len(c["bars"]) - 1)
    under = [f["bottom"] for f in I.fvgs(b5) if f["side"] == "bull" and f["bottom"] <= l62 <= f["top"]]
    s3 = min([l62] + under) - buf
    if s3 < s1:
        return s3, "past the 0.62 level %.2f%s in a fast market (Powell's stop 3)" % (
            l62, " and the 5-minute FVG there" if under else "")
    return s1, "beyond the block's full wick (Powell's stop 1)"


def powell_alternatives(c, st, ci, entry, stop, target, leg):
    """Powell's other stops for the 10 AM limit, for the ticket (the tool keeps stop 1, under the manipulation
    wick, which already sits past 0.62 and 0.79): (2) covering the 50% of the PD array the open sits in (a
    5-minute bullish FVG), tight, for high confluence; (4) R:R-anchored: the stop that makes the target 1:5.
    -> a line or None"""
    tick = I.tick(entry)
    buf = st["buffer_ticks"] * tick
    out = []
    b5, _ = bars5(c, ci)
    gaps = [f for f in I.fvgs(b5) if f["side"] == "bull" and f["bottom"] <= entry <= f["top"] + tick]
    if gaps and gaps[-1]["ce"] - buf < entry:
        s2 = gaps[-1]["ce"] - buf
        if s2 > stop:
            out.append("(2) covering the 50%% of the 5-minute FVG %.2f-%.2f: %.2f (1:%.1f)" % (
                gaps[-1]["bottom"], gaps[-1]["top"], s2, (target - entry) / (entry - s2)))
    s4 = entry - (target - entry) / 5.0
    if stop < s4 < entry:
        out.append("(4) R:R-anchored at 1:5 to the target: %.2f" % s4)
    if not out:
        return None
    return "Powell's other stops, if you choose one by hand: %s; the ticket keeps (1) %.2f, under the manipulation " \
           "wick (it covers 0.62 and 0.79, his stop 3)" % ("; ".join(out), stop)


def powell_pullback(c, st, upto, li, k, o10, lowest, pd, htf):
    """Powell's pullback entry: after the push and the close back above 10:00, a 5-minute bullish rejection block
    whose low reaches 0.50-0.79 of the unbalanced leg on a PD array (the 10 AM open, a 5-minute bullish FVG) and
    whose wick swept the low of the 5-minute candle before it (an RB is valid only when it swept liquidity):
    a limit at its opening edge, the stop beyond its wick. The Double-Tap: when that first block's stop trades,
    the bias is NOT flipped: a fresh 5-minute block deeper in the zone (0.62-0.79) is the second and last
    entry. Past 0.79 the leg is too extended."""
    bars = c["bars"]
    k5 = max(1, 5 // c["step"])
    tick = I.tick(o10)
    taps, out = [], []
    for j in range(k, upto + 1):
        if (j + 1) % k5:
            continue                                  # completed 5-minute candles only
        leg = I.unbalanced_leg(bars, li, "bull", j)
        if not leg["valid"]:
            break
        if not leg["anchored"] or leg["origin"] < lowest - tick:
            continue
        c5 = I.aggregate(bars[j + 1 - k5:j + 1], 5)[0] if k5 > 1 else bars[j]
        rt = I.retrace(leg["origin"], leg["end"], c5["l"])
        if rt > 0.79:
            break                                     # past 0.79: too extended (Powell's matrix)
        rb = I.rejection_block(c5, "bull")
        if not rb or rt < 0.5:
            continue
        if taps:
            first = taps[0]
            if len(taps) >= 2 or min(b["l"] for b in bars[first["j"] + 1:j + 1]) > first["stop"]:
                continue                              # one block per tap: the second only after the first's stop
            if rt < 0.62:
                continue                              # the Double-Tap is deeper: 0.62 (Powell)
        b5, _ = bars5(c, j)
        if len(b5) < 2 or c5["l"] >= b5[-2]["l"]:
            continue                                  # Powell: an RB is valid only when it swept liquidity
        gaps = [f for f in I.fvgs(b5) if f["side"] == "bull" and f["bottom"] <= rb["entry"] and c5["l"] <= f["top"]]
        arrays = (["the %s open %.2f" % (cl(c, "10:00"), o10)] if c5["l"] <= o10 <= c5["h"] else []) + \
                 (["a 5-minute bullish FVG %.2f-%.2f" % (gaps[-1]["bottom"], gaps[-1]["top"])] if gaps else [])
        if not arrays:
            continue
        entry = rb["entry"]
        c["_fast"] = fast_market(c, j, st)
        stop, how = powell_stop(c, st, leg, rb, entry)
        if not stop < entry:
            continue
        tps = pick_targets(c, "powell10", j, entry, stop, st, leg=proj_leg(c, li, j), partials=False)
        tap = "the Double-Tap" if taps else "the first tap"
        taps.append({"j": j, "stop": stop})
        if not tps:
            continue
        lv = dict((x, I.fib(leg["origin"], leg["end"], x)) for x in (0.5, 0.62, 0.79))
        setup = ["the %s open %.2f: the first push under it took %.2f (manipulation)" % (cl(c, "10:00"), o10, lowest),
                 "the push tapped %s (a PD array)" % ", ".join(pd),
                 "the pullback reached %.0f%% of the unbalanced leg %.2f-%.2f (0.50 %.2f, 0.62 %.2f, 0.79 %.2f)" % (
                     rt * 100, leg["origin"], leg["end"], lv[0.5], lv[0.62], lv[0.79]),
                 "a 5-minute bullish rejection block on %s, its wick under the %s candle's low %.2f (the sweep): the "
                 "limit at its opening edge %.2f, the stop %s" % (
                     " and ".join(arrays), cl(c, I.et(b5[-2]).strftime("%H:%M")), b5[-2]["l"], entry, how)]
        if len(taps) == 2:
            setup.append("the Double-Tap: the first block's stop traded; the bias is not flipped, the fresh block "
                          "deeper in the zone is the second and last entry (Powell)")
        extras = [("rb5", "a 5-minute rejection block (Powell: stronger than a 1-minute one)")]
        if htf:
            extras.append(("htf", "the push tapped a higher-time-frame level (Powell: high conviction)"))
        if rt >= 0.62:
            extras.append(("ote", "the block's low sits in the OTE of the leg (%.0f%%)" % (rt * 100)))
        extras.append(smt_extra(c, li, upto))
        extras.append(index_smt_extra(c, li, upto))
        extras += common_extras(c, entry)
        s = make(c, "powell10", "pullback: %s (a 5-minute rejection block at %.0f%%)" % (tap, rt * 100), j, entry,
                 stop, tps, setup, extras, st,
                 {"leg": (leg["origin"], leg["end"]), "raid_i": li, "mss_i": k, "open_10": o10, "trail": True,
                  "be_at_price": leg["end"], "double_tap": len(taps) == 2, "stop_method": how,
                  "drivers": ["rebalance to equilibrium: the pullback into %.0f%% of the leg" % (rt * 100),
                              "rebalance an inefficiency: %s" % arrays[0]]})
        if s:
            out.append(s)
    c.pop("_fast", None)
    return out


def rb15_extra(c, li, k):
    """Powell: a 15-minute bullish rejection block at the same low, closed by bar k: a 15-minute and a 5-minute block
    printing together (with the OTE and SMT) is his A+ reversal."""
    k15 = max(1, 15 // c["step"])
    j = li // k15
    if (j + 1) * k15 - 1 > k or (j + 1) * k15 > len(c["bars"]):
        return None
    c15 = I.aggregate(c["bars"][j * k15:(j + 1) * k15], 15)[0] if k15 > 1 else c["bars"][j]
    if I.rejection_block(c15, "bull") and c15["l"] <= c["bars"][li]["l"]:
        return ("rb15", "a 15-minute rejection block at the same low (Powell: a 15-minute and a 5-minute block "
                        "together, with the OTE and SMT, is his A+ reversal)")
    return None


def equal_taken(c, i, low):
    """Engineered liquidity (Powell): relative equal lows, today's or the map's, that the push to `low` at bar i
    took, untouched before it. -> (key, text) or None"""
    bars = c["bars"]
    tol = max(2 * I.tick(low), 0.0005 * low)
    known = [s for s in c["swings"] if s["side"] == "low" and s["i"] + 1 < i]
    for e in I.equal_levels(known, "low", tol):
        if low < e["price"] and all(b["l"] >= e["price"] for b in bars[max(e["i"]) + 2:i]):
            return ("equal", "the push swept relative equal lows near %.2f: engineered liquidity (Powell: the biggest "
                             "upgrade from a mediocre setup to an A+ one)" % e["price"])
    for p, n in static_below(c):
        if "equal" in n and low < p:
            return ("equal", "the push swept %s: engineered liquidity (Powell)" % n)
    return None


def powell10(c, st, upto):
    bars = c["bars"]
    o10, i10 = open_10(c)
    if o10 is None or i10 > upto:
        return []
    tick = I.tick(o10)
    min_push = min_wick(o10)                         # Powell: a 2-point wick on NQ is no manipulation
    lv = c["map"]["levels"]
    nwog = [lv[k] for k in sorted(lv) if k.startswith("NWOG") and k.endswith("_CE") and lv[k] > o10]
    k5 = max(1, 5 // c["step"])
    out, fade_done, rb_done = [], False, set()
    lowest, li, high_before_low = None, None, o10
    got1m = got5m = None

    def pd_under(lo):
        """The PD arrays the push tapped: the map's lows, the 09:30 open, a bullish FVG. -> (names, htf)"""
        pd, htf = [], False
        for p, n in static_below(c):
            if lo <= p <= o10:
                pd.append(n)
                htf = True
        if lo <= bars[0]["o"] <= o10:
            pd.append("the %s open" % cl(c, "09:30"))
        gaps = [f for f in I.fvgs(bars, 2, li) if f["side"] == "bull" and f["bottom"] <= o10 and lo <= f["top"]]
        if gaps:
            pd.append("a bullish FVG %.2f-%.2f" % (gaps[-1]["bottom"], gaps[-1]["top"]))
        return pd, htf

    for k in range(i10, upto + 1):
        b = bars[k]
        if lowest is None or b["l"] < lowest:
            lowest, li = b["l"], k
            high_before_low = max(x["h"] for x in bars[i10:k + 1])
            got1m = got5m = None                      # a new low: the closes back above must come again
        high_since = max(x["h"] for x in bars[i10:k + 1])
        # the no-wick rule: a fall straight from 10:00 with no upper wick returns to the untouched open. Its
        # rejection block on the 5-minute chart: Powell (October 2026) takes developing traders off the 1-minute
        # chart for entries ("powell_1m_entries": true brings the 1-minute block back)
        fb = None
        if not fade_done and high_since - o10 <= tick and o10 - lowest >= 4 * min_push:
            if st.get("powell_1m_entries") or k5 == 1:
                fb = b
            elif (k + 1) % k5 == 0 and k + 1 - k5 >= i10:
                fb = I.aggregate(bars[k + 1 - k5:k + 1], 5)[0]
            if fb is not None and fb["l"] > lowest + tick:
                fb = None
        if fb is not None:
            rb = I.rejection_block(fb, "bull")
            if rb and rb["stop_at"] - st["buffer_ticks"] * tick < rb["entry"] < o10:
                fade_done = True
                entry, stop = rb["entry"], rb["stop_at"] - st["buffer_ticks"] * tick
                swept = sell_side_under(c, k, fb["l"], fb["c"])
                tfw = "1-minute" if fb is b and k5 > 1 else "5-minute"
                setup = ["a fall straight from the %s open %.2f with no upper wick: 90-95%% return to it" % (
                             cl(c, "10:00"), o10),
                         "a %s bullish rejection block at the low %.2f (Powell; stop beyond the full wick)" % (
                             tfw, lowest),
                         "the target is the untouched 10 AM open"]
                if swept:
                    setup.append("the block swept %s (Powell: an RB is valid only when it sweeps liquidity)" %
                                 ", ".join(swept))
                extras = []
                if any(n for p, n in static_below(c) if fb["l"] < p <= fb["c"]):
                    extras.append(("htf", "the block swept a higher-time-frame level (Powell: high conviction)"))
                extras.append(rb15_extra(c, li, k))
                extras.append(equal_taken(c, li, lowest))
                extras += common_extras(c, entry)
                s = make(c, "powell10", "no-wick 10 AM open", k, entry, stop,
                         {"target": o10, "target_label": "the untouched %s open (Powell's no-wick rule)" % cl(c, "10:00")},
                         setup, extras, st,
                         {"leg": (lowest, o10), "raid_i": li, "mss_i": k, "open_10": o10,
                          "pre_why": None if swept else ("the rejection block swept no liquidity (Powell: an RB is "
                                                         "valid only when it sweeps liquidity)"),
                          "drivers": ["hunt liquidity: the rejection block swept %s" % ", ".join(swept)] if swept
                          else ["rebalance to equilibrium: the untouched 10 AM open"]})
                if s:
                    out.append(s)
        if k < i10 + 1 or o10 - lowest < min_push:
            continue
        if high_before_low - o10 > max(tick * 2, (o10 - lowest) * 0.25):
            return out                                # the first push went UP first: not the pattern
        if c["step"] == 1 and got1m is None and not b.get("filled") and b["c"] > o10:
            pr = next((j for j in range(k - 1, li, -1) if not bars[j].get("filled")), None)
            if pr is not None and bars[pr]["c"] > o10:
                got1m = k                             # two printed 1-minute closes back above the 10 AM open
        if got5m is None and (k + 1) % k5 == 0 and b["c"] > o10 and k // k5 >= li // k5:
            got5m = k                                 # a 5-minute close back above it (the 10:05 candle first)
        # the rejection-block entry: a 1m or 5m bullish RB at the low of the push, a limit at its opening edge
        rbs = []
        if k5 > 1 and st.get("powell_1m_entries") and k == li and I.rejection_block(b, "bull"):
            rbs.append((I.rejection_block(b, "bull"), "1-minute", li))
        if (k + 1) % k5 == 0 and k // k5 == li // k5:
            c5 = I.aggregate(bars[k + 1 - k5:k + 1], 5)[0] if k5 > 1 else b
            if I.rejection_block(c5, "bull") and c5["l"] <= lowest:
                rbs.append((I.rejection_block(c5, "bull"), "5-minute", k + 1 - k5))
        for rb, tf, at in rbs:
            if (li, tf) in rb_done or not rb["entry"] < o10:
                continue
            rb_done.add((li, tf))
            pd, htf = pd_under(lowest)
            if not pd:
                continue
            entry, stop = rb["entry"], lowest - st["buffer_ticks"] * tick
            swept = sell_side_under(c, li, lowest, max(x["c"] for x in bars[at:k + 1]))
            tps = pick_targets(c, "powell10", k, entry, stop, st, leg=proj_leg(c, li, k), partials=False)
            if not tps:
                continue
            setup = ["the %s open %.2f: the first push under it took %.2f (manipulation)" % (cl(c, "10:00"), o10,
                                                                                            lowest),
                     "the push tapped %s (a PD array)" % ", ".join(pd),
                     "a %s bullish rejection block at the low: the limit at its opening edge %.2f, the stop beyond "
                     "the full wick (Powell)" % (tf, rb["entry"])]
            if swept:
                setup.append("the block swept %s" % ", ".join(swept))
            extras = []
            if htf:
                extras.append(("htf", "the push tapped a higher-time-frame level (Powell: high conviction)"))
            if tf == "5-minute":
                extras.append(("rb5", "a 5-minute rejection block (Powell: stronger than a 1-minute one)"))
            extras.append(rb15_extra(c, li, k))
            extras.append(equal_taken(c, li, lowest))
            extras.append(smt_extra(c, li, upto))
            extras.append(index_smt_extra(c, li, upto))
            extras += common_extras(c, entry)
            s = make(c, "powell10", "10 AM: the %s rejection block" % tf, k, entry, stop, tps, setup, extras, st,
                     {"leg": (lowest, max(x["h"] for x in bars[li:k + 1])), "raid_i": li, "mss_i": k,
                      "open_10": o10, "trail": True, "be_at_price": max(x["h"] for x in bars[li:k + 1]),
                      "pre_why": None if swept else ("the rejection block swept no liquidity (Powell: an RB is "
                                                     "valid only when it sweeps liquidity)"),
                      "drivers": (["hunt liquidity: the push swept %s" % ", ".join(swept)] if swept else []) +
                                 ["rebalance an inefficiency: the push into %s" % pd[0]]})
            if s:
                out.append(s)
        confirmed = (got1m is not None and got5m is not None) if c["step"] == 1 else got5m is not None
        if not confirmed:
            continue
        pd, htf = pd_under(lowest)
        if not pd:
            return out                                # no PD array under the push: no manipulation into anything
        out += powell_pullback(c, st, upto, li, k, o10, lowest, pd, htf)
        # distribution is confirmed at k; the limit on the retest of 10:00 waits until 10:00 sits at 0.50-0.79 of
        # the unbalanced leg (Powell's anchor matrix), and dies if price comes back to it before (premium)
        ci, rt, leg = None, None, None
        for j in range(k, upto + 1):
            if j > k and bars[j]["l"] <= o10 + tick:
                return out                            # back at 10:00 while still in premium: no trade
            leg = I.unbalanced_leg(bars, li, "bull", j)
            if not leg["valid"]:
                return out
            if not leg["anchored"]:
                continue
            rt = I.retrace(leg["origin"], leg["end"], o10 + tick)
            if rt > 0.79:
                return out                            # past 0.79: too extended (Powell)
            if rt >= 0.5:
                ci = j
                break
        if ci is None:
            return out
        entry = o10 + tick
        stop = lowest - st["buffer_ticks"] * tick
        hi = leg["end"]
        tps = pick_targets(c, "powell10", ci, entry, stop, st, leg=proj_leg(c, li, ci), partials=False)
        # past 0.79 the pullback is too extended (Powell's matrix): the high at which 10:00 would sit at 0.79
        cancel_above = (o10 - 0.79 * leg["origin"]) / 0.21
        if not tps:
            return out
        swept = sell_side_under(c, li, lowest, max(x["c"] for x in bars[li:k + 1]))
        setup = ["the %s open %.2f: the first push under it took %.2f (manipulation)" % (cl(c, "10:00"), o10, lowest),
                 "the push tapped %s (a PD array)" % ", ".join(pd),
                 ("two 1-minute closes and a 5-minute close back above the 10 AM open (distribution)"
                  if c["step"] == 1 else "a 5-minute close back above the 10 AM open (distribution)"),
                 "the 10 AM open sits at %.0f%% of the unbalanced leg (0.50-0.79: Powell's entry zone)" % (rt * 100)]
        extras = []
        if htf:
            extras.append(("htf", "the push tapped a higher-time-frame level (Powell: high conviction)"))
        if I.rejection_block(bars[li], "bull"):
            extras.append(("rb", "a bullish rejection block at the low"))
        b5, kk5 = bars5(c, ci)
        if kk5 > 1 and li // kk5 < len(b5) and I.rejection_block(b5[li // kk5], "bull"):
            extras.append(("rb5", "a 5-minute rejection block at the low (Powell: stronger than a 1-minute one)"))
        extras.append(rb15_extra(c, li, ci))
        extras.append(equal_taken(c, li, lowest))
        if rt >= 0.62:
            extras.append(("ote", "the 10 AM open sits in the OTE of the leg (%.0f%%; Powell: 0.62 is where the OTE "
                                  "starts)" % (rt * 100)))
        z = bpr_at(c, ci, entry)
        if z:
            extras.append(("bpr", "the 10 AM open sits in a balanced price range %.2f-%.2f (a 5-minute FVG over a "
                                  "5-minute iFVG; Powell)" % (z["bottom"], z["top"])))
        if nwog and all(x["h"] < min(nwog) for x in bars[:i10]):
            extras.append(("nwog", "the new-week opening gap above was not tapped before 10:00 (Powell's near-miss "
                                   "filter)"))
        extras.append(smt_extra(c, li, upto))
        extras.append(index_smt_extra(c, li, upto))
        extras += common_extras(c, entry)
        alt = powell_alternatives(c, st, ci, entry, stop, tps["target"], leg)
        if alt:
            setup.append(alt)
        s = make(c, "powell10", "10 AM open", ci, entry, stop, tps, setup, extras, st,
                 {"leg": (lowest, hi), "raid_i": li, "mss_i": k, "open_10": o10,
                  "cancel_above": round(cancel_above, 4), "trail": True, "be_at_price": hi,
                  "drivers": (["hunt liquidity: the push swept %s" % ", ".join(swept)] if swept else []) +
                             ["rebalance an inefficiency: the push into %s" % pd[0],
                              "rebalance to equilibrium: the 10 AM open at %.0f%% of the leg" % (rt * 100)]})
        if s:
            out.append(s)
        return out
    return out


OPEN_LATE_MIN = 15      # a first trade this many minutes after 09:30 or later: too quiet to read the day


def session_bars(bars, day, step, cal=None):
    """The day's regular-session bars from 09:30, gaps filled flat at the last close, so bar k starts at
    09:30 + k * step minutes. Stops at the last bar present (a day still running). A quiet stock whose first
    trade comes after 09:30 (inside OPEN_LATE_MIN minutes: its opening print) gets the minutes before it
    flat at that first trade's open: nothing traded then. A later first trade: no session ([])."""
    sess = U.session(day, cal)
    if not sess:
        return []
    by = {}
    for b in bars or []:
        t = I.et(b)
        if t.date() != day or not (U.REG_OPEN <= t.time() < sess[1]):
            continue
        m = t.hour * 60 + t.minute - 570
        if m % step == 0:
            by[m // step] = b
    if not by or min(by) * step >= OPEN_LATE_MIN:
        return []
    t0 = datetime.datetime.combine(day, U.REG_OPEN)
    out = []
    for k in range(max(by) + 1):
        b = by.get(k)
        if b is None:
            pc = out[-1]["c"] if out else by[min(by)]["o"]      # before the first trade: flat at its open
            b = {"t": U.ts_of(U.et_to_utc(t0 + datetime.timedelta(minutes=step * k))), "o": pc, "h": pc, "l": pc,
                 "c": pc, "v": 0, "filled": True}
        out.append(b)
    return out


def flat_index(c, st):
    """The bar that closes at flat_by (15:50; 12:50 on a 13:00 early close)."""
    return index_at(c, day_settings(st, c["day"])["flat_by"]) - 1


def index_corr_10(index, step=1):
    """Powell's red flag: how QQQ and SPY moved together from 09:30 to 10:00 (one-bar returns). None without both."""
    q, s = (index or {}).get("QQQ"), (index or {}).get("SPY")
    if not q or not s:
        return None
    n = int(30 / step)
    a, b = I.align(q[:n], s[:n])
    if len(a) < n:
        return None
    return I.correlation(a, b)


# ---------------------------------------------------------------- the scan

def context(sym, day, bars, daily, step, ext=None, index=None, index_sym=None, news=None, mkt=None,
            catalyst=None, bias_=None, day_map=None):
    """Everything a model reads for one stock on one day. bars = the day's regular-session bars so far."""
    import bias as B
    daily = [b for b in daily or [] if I.et(b).date() < day]
    c = {"symbol": sym, "day": day, "bars": bars, "step": step, "daily": daily,
         "bias": bias_ if bias_ is not None else B.bias(daily, bars[0]["o"] if bars else None),
         "map": day_map if day_map is not None else B.day_map(daily, day, ext, bars[0]["o"] if bars else None),
         "atr_d": I.atr(daily[-15:]) if len(daily) > 2 else None, "index": index or {},
         "index_sym": index_sym, "news": news or {}, "market": mkt or {}, "catalyst": catalyst}
    c["map"]["draws"].setdefault("zones_below", [])
    c["map"]["draws"].setdefault("zones_above", [])
    c["swings"] = I.swings(bars)
    return c


def bias_flip(c, upto):
    """ICT Ep38: the day's bullish bias is abandoned when, with no valid setup yet and the draw on liquidity not
    reached, (1) price respected a daily bearish FVG above (traded into it, closed back under), (2) a bearish
    SMT showed at the 9:30 open (its index made a higher high in the first 15 minutes, the stock did not), and
    (3) a 15-minute candle closed under the last 15-minute swing low, with a 15-minute bearish FVG in that leg.
    -> (the bar all three are known, reason) or None"""
    bars = c["bars"]
    step = c["step"]
    n15 = max(3, int(15 / step))
    if upto < n15 + 2:
        return None
    dol = (c.get("bias") or {}).get("dol")
    i1, zname = None, None
    for z in c["map"]["draws"].get("zones_above") or []:
        for k in range(0, upto + 1):
            if bars[k]["c"] > z["top"]:
                break                                   # closed through it: not respected
            if bars[k]["h"] >= z["bottom"] and bars[k]["c"] < z["bottom"]:
                i1, zname = k, z["name"]
                break
        if i1 is not None:
            break
    if i1 is None:
        return None
    n5 = max(1, int(5 / step))
    sm = smt_with_index(c, 0, n5 - 1, n15 - 1, side="high")
    if not (sm and sm["diverged"] and sm["index_took"] and not sm["stock_took"]):
        return None
    k15 = max(1, 15 // step)
    n = (upto + 1) // k15
    b15 = I.aggregate(bars[:n * k15], 15) if k15 > 1 else bars[:n]
    sw = I.swings(b15)
    i3 = None
    for j in range(2, len(b15)):
        lows = [s for s in sw if s["side"] == "low" and s["i"] + 1 < j]
        if lows and b15[j]["c"] < lows[-1]["price"]:
            fv = [f for f in I.fvgs(b15, lows[-1]["i"], min(len(b15) - 1, j + 1)) if f["side"] == "bear"]
            if fv:
                i3 = (max(j, fv[0]["i"]) + 1) * k15 - 1
                break
    if i3 is None or i3 > upto:
        return None
    at = max(i1, n15 - 1, i3)
    if dol and dol[0] > bars[0]["o"] and max(b["h"] for b in bars[:at + 1]) >= dol[0]:
        return None                                     # the draw was reached: the bias did its job
    return at, ("the bias flipped (ICT Ep38): price respected %s, a bearish SMT at the 9:30 open, and a 15-minute "
                "break of structure with a 15-minute bearish FVG, with no setup and the draw not reached: no longs"
                % zname)


def scan(c, st, models=MODELS, upto=None):
    """Every setup the models find in c's bars through bar `upto` (default: the last closed bar),
    in the order they were confirmed. Setups with "why_not" failed a rule and are kept for the journal.
    After ICT Ep38's bias flip (bias_flip) no setup confirmed later is valid."""
    if len(c["bars"]) < 3:
        return []
    upto = len(c["bars"]) - 1 if upto is None else upto
    out = []
    for m in models:
        fn = {"ict2022": ict2022, "tjr": tjr, "werlein": werlein, "powell10": powell10}[m]
        out += fn(c, st, upto)
    out.sort(key=lambda s: (s["confirm_i"], s["model"]))
    fl = bias_flip(c, upto)
    if fl:
        first_ok = next((s["confirm_i"] for s in out if not s["why_not"]), None)
        if first_ok is None or first_ok > fl[0]:
            for s in out:
                if s["confirm_i"] >= fl[0] and not s["why_not"]:
                    s["why_not"] = fl[1]
                    s["fails"] = ["bias_flip"]
    # one trade idea once: the same model, entry and stop confirmed again a bar later is the same trade
    # (the first valid one is kept, else the first)
    first = {}
    for s in out:
        k = idea(s)
        if k not in first or (first[k]["why_not"] and not s["why_not"]):
            first[k] = s
    keep = set(id(s) for s in first.values())
    return [s for s in out if id(s) in keep]


def idea(s):
    """A trade idea's identity: the same model, stock, entry and stop."""
    return (s["symbol"], s["model"], s["entry"], s["stop"], s.get("side", "long"))


# ---------------------------------------------------------------- shorts: the long models on a mirror

# A short is the long models run on a MIRROR of the stock: every price p becomes P - p (P = twice the day's open,
# on the price grid), so highs become lows, a bearish FVG a bullish one, a sweep of buy stops a sweep of sell
# stops, and every distance (the risk, the R:R, the ATR, the retracement of a leg) stays exactly the same. The
# setups found there are flipped back: the entry, the stop ABOVE it, the targets UNDER it, and their texts. The
# market read is flipped the same way (bias.mirror_market), and the news facts keep their real words.
PRICE_KEYS = ("entry", "stop", "tp1", "tp2", "target", "open_10", "cancel_above", "be_at_price")
PAIR_KEYS = ("leg", "fvg")
TEXT_KEYS = ("name", "variant", "why_not", "tp1_label", "tp2_label", "target_label", "stop_method", "candle")
LIST_KEYS = ("setup", "confluences", "context", "notes", "drivers")
_PROTECT = ("higher-time-frame", "higher time frame", "higher-timeframe", "lower time frame", "lower-time-frame",
            "high-probability", "high probability", "higher probability", "high conviction", "high-conviction",
            "high-impact", "high impact", "highest odds", "up to", "set up")
_SWAP = {"high": "low", "highs": "lows", "higher": "lower", "highest": "lowest", "bullish": "bearish",
         "buy": "sell", "buys": "sells", "buying": "selling", "buyers": "sellers", "bought": "sold",
         "up": "down", "rising": "falling", "rises": "falls", "rise": "fall", "rallies": "drops", "rally": "drop",
         "support": "resistance", "supporting": "resisting", "discount": "premium", "stronger": "weaker",
         "strongest": "weakest", "top": "bottom", "tops": "bottoms", "risk-on": "risk-off", "PDH": "PDL",
         "PWH": "PWL", "PMH": "PML", "3DH": "3DL", "D2H": "D2L", "D3H": "D3L", "DH0830": "DL0830",
         "above": "under"}
_SWAP.update(dict((v, k) for k, v in list(_SWAP.items())))
_SWAP.update({"below": "above", "over": "under", "long": "short", "longs": "shorts"})
_REL = ("above", "under", "below", "over")
_PHRASES = (("at or under", "at or above"), ("at or above", "at or under"), ("at or below", "at or above"))
_NOT_PRICE = re.compile(r"\s+[-+]?(?:1:|\d+(?:\.\d)?(?![\d.])|\d+(?:\.\d+)?\s*(?:R\b|%|x\b|ATR|minutes|confluences|"
                        r"sessions|bars|days|hours|shares|points))")
_WORD = re.compile(r"[A-Za-z0-9]+(?:-[A-Za-z]+)*|\x00[^\x01]*\x01")
_PRICE = re.compile(r"(?<![\w.:+\-])(\$?)(\d+\.\d{2,4})(?:-(\$?)(\d+\.\d{2,4}))?(?![\d%x])(?!\s*R\b)")
_SIGNED = re.compile(r"(?<![\w.])([-+])(\d+(?:\.\d+)?)%")
_POS = re.compile(r"(premium|discount)( of the daily range [^()]*\()(\d+)%")


def fact(c, text):
    """A real-world fact (the news, the dollar, the season) inside a mirrored context keeps its words."""
    return "\x00%s\x01" % text if c.get("mirror") else text


def mirror_bars(bars, P):
    """Bars flipped around P: highs become lows. P = 0 or None: unchanged."""
    if not bars or not P:
        return bars
    return [dict(b, o=round(P - b["o"], 4), h=round(P - b["l"], 4), l=round(P - b["h"], 4), c=round(P - b["c"], 4))
            for b in bars]


def pivot(price):
    """The mirror's pivot for a stock trading at `price`: twice it, on the price grid (so the mirror's prices sit
    near the real ones and every percentage cost stays about the same)."""
    tk = I.tick(price)
    return round(round(2 * price / tk) * tk, 4)


def trim_for(bars, P):
    """The most recent bars a mirror around P can hold: older bars above 95% of P would flip under zero."""
    k = len(bars or [])
    while k > 0 and bars[k - 1]["h"] < 0.95 * P and bars[k - 1]["l"] > 0:
        k -= 1
    return (bars or [])[k:]


def until_open(ext, day):
    """The extended-hours bars that existed at `day`'s 09:30 New York open (what bias.premarket reads): a replay's
    series runs past the day, and a later bar must not decide what trim_for keeps."""
    return [b for b in ext or [] if I.et(b).date() < day or (I.et(b).date() == day and I.et(b).time() < U.REG_OPEN)]


def until_day(bars, day):
    """The bars from the sessions before `day` (what bias.htf reads), for the same reason."""
    return [b for b in bars or [] if I.et(b).date() < day]


def _case(src, word):
    if src.isupper() and len(src) > 1:
        return word.upper()
    if src[:1].isupper():
        return word[:1].upper() + word[1:]
    return word


def _num(text, P, band):
    """Prices (2-4 decimals, inside band) flipped around P in one pass; a range "a-b" stays low-high."""
    def inb(x):
        return not band or band[0] <= x <= band[1]

    def one(m):
        a = float(m.group(2))
        dec = len(m.group(2).split(".")[1])
        if m.group(4) is None:
            return "%s%.*f" % (m.group(1), dec, P - a) if inb(a) else m.group(0)
        b = float(m.group(4))
        if not (inb(a) and inb(b)):
            return m.group(0)
        lo, hi = sorted((P - a, P - b))
        return "%s%.*f-%s%.*f" % (m.group(1), dec, lo, m.group(3) or "", dec, hi)
    return _PRICE.sub(one, text)


def translate(text, P, band=None):
    """A text the long models wrote on the mirror, as the short reads on the real chart: its prices flipped back
    (only numbers with 2-4 decimals inside `band`, so R, %, x, R:R and times stay), its directions swapped (high and
    low, bullish and bearish, above and under, buy and sell, long to short) and the signed changes negated. A
    comparison with a plain number ("under 1:2", "over 0.25R") keeps its word. Facts marked with fact() stay."""
    if not text or not P:
        return text
    if isinstance(text, (list, tuple)):
        return [translate(t, P, band) for t in text]
    keep = {}

    def stash(m):
        tag = "\x00%d\x01" % len(keep)
        keep[tag] = m.group(1) if m.groups() else m.group(0)
        return tag
    text = re.sub("\x00([^\x01]*)\x01", stash, text)                    # the facts: fact()
    for ph in _PROTECT:
        text = re.sub(re.escape(ph), stash, text, flags=re.I)
    for ph, to in _PHRASES:                                              # a level, never a comparison

        def swap(m, to=to):
            tag = "\x00%d\x01" % len(keep)
            keep[tag] = _case(m.group(0), to)
            return tag
        text = re.sub(r"\b%s\b" % re.escape(ph), swap, text, flags=re.I)
    text = _POS.sub(lambda m: "%s%s%d%%" % (m.group(1), m.group(2), 100 - int(m.group(3))), text)
    text = _SIGNED.sub(lambda m: "%s%s%%" % ("-" if m.group(1) == "+" else "+", m.group(2)), text)
    text = _num(text, P, band)
    out, pos = [], 0
    for m in _WORD.finditer(text):
        out.append(text[pos:m.start()])
        w = m.group(0)
        pos = m.end()
        if w.startswith("\x00"):
            out.append(w)
            continue
        parts = w.split("-")
        lo = w.lower()
        if lo in _SWAP and "-" in lo:
            out.append(_case(w, _SWAP[lo]))
            continue
        new = []
        for p_ in parts:
            q = p_.lower() if not p_.isupper() or p_ in ("UP", "DOWN", "BUY", "SELL", "HIGH", "LOW") else p_
            if q in _REL and _NOT_PRICE.match(text, pos):
                new.append(p_)
            elif q in _SWAP:
                new.append(_case(p_, _SWAP[q]))
            else:
                new.append(p_)
        out.append("-".join(new))
    out.append(text[pos:])
    text = "".join(out)
    return re.sub("\x00\\d+\x01", lambda m: keep.get(m.group(0), ""), text)


def mirror_setup(s):
    """A short setup's prices as the mirror sees them (or a mirrored long's as the real chart does): P - p."""
    P = s["pivot"]
    out = dict(s)
    for k in PRICE_KEYS:
        if out.get(k) is not None:
            out[k] = round(P - out[k], 4)
    for k in PAIR_KEYS:
        if out.get(k):
            out[k] = tuple(round(P - x, 4) for x in out[k])
    if out.get("support"):
        out["support"] = (round(P - out["support"][0], 4), out["support"][1])
    out["side"] = "long" if s.get("side") == "short" else "short"
    return out


def unmirror(s, c):
    """A setup the long models found on c's mirror -> the short on the real chart."""
    P = c["mirror"]
    band = c.get("band")
    out = mirror_setup(dict(s, pivot=P))
    out["side"] = "short"
    out["pivot"] = P
    for k in TEXT_KEYS:
        if out.get(k):
            out[k] = translate(out[k], P, band)
    for k in LIST_KEYS:
        if out.get(k):
            out[k] = translate(list(out[k]), P, band)
    if out.get("support"):
        out["support"] = (out["support"][0], translate(out["support"][1], P, band))
    out["name"] = s["name"]
    out["variant"] = "SHORT: " + (out.get("variant") or "")
    return out


def context_short(sym, day, bars, daily, step, P, ext=None, index=None, index_sym=None, news=None, mkt=None,
                  catalyst=None, bias_=None, day_map=None, hist=None):
    """The context of the long models on the stock's mirror around P (pivot(the 09:30 open)): its bars, daily
    bars, pre-market and index bars flipped; the market read flipped (bias.mirror_market). bias_/day_map: the
    mirrored ones when already computed (pool.in_play_info_short). Its setups go through unmirror()."""
    import bias as B
    mb = mirror_bars(bars, P)
    md = mirror_bars(trim_for(daily, P), P)
    mi = dict((k, mirror_bars(v, 2 * v[0]["o"]) if v else v) for k, v in (index or {}).items())
    if day_map is None:
        ext, hist = until_open(ext, day), until_day(hist, day)
        day_map = B.day_map([b for b in md if I.et(b).date() < day], day,
                            mirror_bars(trim_for(ext, P), P) if ext else None, mb[0]["o"] if mb else None,
                            mirror_bars(trim_for(hist, P), P) if hist else None)
    c = context(sym, day, mb, md, step, index=mi, index_sym=index_sym, news=news, mkt=B.mirror_market(mkt),
                catalyst=catalyst, bias_=bias_, day_map=day_map)
    c["mirror"] = P
    lo = min([b["l"] for b in mb + md] or [0])
    hi = max([b["h"] for b in mb + md] or [P])
    pad = 0.25 * (hi - lo) + I.tick(P)
    c["band"] = (lo - pad, hi + pad)
    return c


def scan_short(c, st, models=MODELS, upto=None):
    """Every short setup on a mirrored context (context_short), flipped back to the real chart."""
    return [unmirror(s, c) for s in scan(c, st, models, upto)]


# ---------------------------------------------------------------- playing a setup out

def index_bars(c):
    """The index's bars of the day the stock is read against (its SMT partner), or None."""
    return (c.get("index") or {}).get(c.get("index_sym")) or None


def walk(s, bars, st, flat_i=None, index=None):
    """walk_long() for a long; a short is played out on the mirrored bars (the exact same rules, prices flipped
    around the setup's pivot) and its events are flipped back. -> (result, events)"""
    if s.get("side") != "short":
        return _walk_long(s, bars, st, flat_i, index)
    P = s["pivot"]
    ib = mirror_bars(index, 2 * index[0]["o"]) if index else None
    res, ev = _walk_long(mirror_setup(s), mirror_bars(bars, P), st, flat_i, ib, cost_px=s["entry"])
    px = [b["l"] for b in bars or []] + [b["h"] for b in bars or []] + [s["entry"], s["stop"], s["target"]]
    pad = 0.25 * (max(px) - min(px)) + I.tick(s["entry"])
    band = (P - max(px) - pad, P - min(px) + pad)       # the mirror's prices flip back, never a plain number
    res = dict(res)
    for k in ("exit", "lunch_partial"):
        if res.get(k) is not None:
            res[k] = round(P - res[k], 4)
    if res.get("breakaway"):
        res["breakaway"] = translate(res["breakaway"], P, band)
    for e in ev:
        for k in ("price", "stop"):
            if e.get(k) is not None:
                e[k] = round(P - e[k], 4)
        if e.get("note"):
            e["note"] = translate(e["note"], P, band)
    if res.get("reason"):
        res["reason"] = translate(res["reason"], P, band)
    return res, ev


def _walk_long(s, bars, st, flat_i=None, index=None, cost_px=None):
    """A limit setup on the day's bars, managed the guide's way, with every event on the way. Conservative
    where a bar cannot say what came first: a bar that reaches the stop counts the stop; a bar that
    reaches the first target before the limit filled cancels it (never chase).
    -> (result, events)
    result: {"status", "R", "fill_i", "exit_i", "exit", "tp1_hit", "tp2_hit", "mae_r", "wait_min", "held_min",
             "reason", "fill_hm", "exit_hm", "hindsight_r" (ICT Ep4: the most the trade could have made, to flat by),
             "lunch_partial" / "smt_trim" (the price a partial was sold at market, when it was)}
    status: late (touched during the heads-up), missed (ran to the target first), no fill (expired),
    win, loss, be (stopped at breakeven or better), tp1 + be, invalid (out early: the premise broke), flat
    (out at flat_by), time (out after max_hold_min), open / pending (the day is not over).
    events: [{"kind", "at", "i", "price", "stop", "note"}], "at" = how many bars must have closed before it is
    known (a time event: the bar boundary it rings at). kinds: late, missed, place, cancel-warn, no fill,
    cancel-corr, fill, lunch (ICT Ep16, Ep31: the partial secured before lunch), tp1, tp2, lad50, lad75, be-corr
    (Powell's 10 AM red flag), be-move (Powell: the leg's
    high broke), trail (Werlein, Powell: behind fresh displacement), trail-ob (ICT Ep10, Ep13: at breakeven, once
    an intermediate swing high breaks, under the order block that broke it), smt (an opposing SMT at a new swing
    high, the stock's or the index's: Powell's breakeven; Werlein's trail under the lows between the highs; the
    note says who led; needs `index`, the index's bars), smt-trim (Werlein: before TP1, the partial off at market at
    a conflicting SMT, the stop to breakeven), invalid (ICT Ep12's intermediate low, Ep39's no expansion, TJR's
    opposing 15-minute BOS, Werlein's disrespected FVG, Powell's opposing SMT near the take-profit), stop, be,
    target, hold-warn, time, flat-warn, flat.
    Bars past the last one given do not exist yet: a live day gets only the events it can know.
    cost_px: the price the costs are paid on (a short's real entry; its mirror's entry is not a real price)."""
    step = s.get("step") or 1
    entry, stop0, tp1, tp2, target = s["entry"], s["stop"], s.get("tp1"), s.get("tp2"), s["target"]
    cpx = cost_px or entry
    if tp2 and not tp1:
        tp2 = None
    risk = entry - stop0
    first_t = tp1 or target
    cancel_at = s.get("cancel_above")                   # Powell: past 0.79 of the leg the retest is too extended
    n = len(bars)
    end = n - 1
    flat_i = end if flat_i is None else flat_i
    lead = max(1, int(round(float(st["lead_min"]) / step)))
    ev = []

    def add(kind, at, i=None, price=None, stop=None, note=None):
        if at <= n:
            ev.append({"kind": kind, "at": at, "i": i, "price": price, "stop": stop, "note": note})

    def hm_of(i, close=False):
        if i is None or i >= n:
            return None
        return (I.et(bars[i]) + datetime.timedelta(minutes=step if close else 0)).strftime("%H:%M")

    res = {"status": None, "R": 0.0, "fill_i": None, "exit_i": None, "exit": None, "tp1_hit": False,
           "tp2_hit": False, "mae_r": None, "wait_min": None, "held_min": None, "reason": None, "fill_hm": None,
           "exit_hm": None}

    def missed(k, why):
        """MISSED: it ran to the first target without filling. ICT: an unfilled BREAKAWAY gap is not a
        retracement entry gap; when the index pulls back into its own move while the stock holds, the stronger
        one leaves without filling (SMT). A label for the journal: it is never chased."""
        note = "a breakaway gap: it left without coming back into the entry gap (ICT: never chase it)"
        if index:
            at_ = dict((x["t"], x) for x in index)
            c0 = s["confirm_i"]
            seg = [(bars[j], at_[bars[j]["t"]]) for j in range(c0 + 1, k + 1) if bars[j]["t"] in at_]
            if seg and bars[c0]["t"] in at_:
                rs, ri = bars[c0]["c"], at_[bars[c0]["t"]]["c"]
                ds = max(0.0, (rs - min(x[0]["l"] for x in seg)) / rs)
                di = max(0.0, (ri - min(x[1]["l"] for x in seg)) / ri)
                if di > 0 and di >= 2 * ds:
                    note += ("; the index pulled back %.2f%% while the stock held (%.2f%%): SMT, the stronger one "
                             "leaves without filling" % (di * 100, ds * 100))
        res.update(status="missed", reason=why, breakaway=note)
        add("missed", k + 1, k, first_t, note=note)
        return res, ev

    for k in range(s["confirm_i"] + 1, min(s["live_i"], end + 1)):
        if bars[k]["l"] <= entry:
            res.update(status="late", reason="the price came back to %.2f during the %d-minute heads-up: skipped, "
                                             "never chased" % (entry, int(st["lead_min"])))
            add("late", k + 1, k, entry)
            return res, ev
        if bars[k]["h"] >= first_t:
            return missed(k, "it ran to the %s %.2f before the limit was live" % (
                "first target" if tp1 else "target", first_t))
        if cancel_at and bars[k]["h"] >= cancel_at:
            res.update(status="missed", reason="it ran too far: the 10 AM open is past 0.79 of the leg (Powell)")
            add("missed", k + 1, k, cancel_at)
            return res, ev
    add("place", s["live_i"], s["live_i"], entry)
    fill = None
    for k in range(s["live_i"], min(s["expire_i"], end) + 1):
        if s.get("be_at_i") is not None and k >= s["be_at_i"]:
            res.update(status="no fill", reason="QQQ and SPY moved apart into 10:00 (Powell's red flag): the unfilled "
                                                "limit is cancelled")
            add("cancel-corr", k, k, entry)
            return res, ev
        b = bars[k]
        if b["l"] <= entry:                     # a bar that reaches the stop reached the limit first
            fill = k
            break
        if b["h"] >= first_t:
            return missed(k, "it ran to the %s %.2f before coming back to the limit" % (
                "first target" if tp1 else "target", first_t))
        if cancel_at and b["h"] >= cancel_at:
            res.update(status="missed", reason="it ran too far: the 10 AM open is past 0.79 of the leg (Powell)")
            add("missed", k + 1, k, cancel_at)
            return res, ev
    if fill is None or fill > s["expire_i"] - lead:
        if s["expire_i"] + 1 - lead > s["live_i"]:
            add("cancel-warn", s["expire_i"] + 1 - lead, s["expire_i"])
    if fill is None:
        if end < s["expire_i"]:
            res.update(status="pending", reason="the limit is still live")
        else:
            res.update(status="no fill", reason="not filled by %s" % s.get("expire_hm"))
            add("no fill", s["expire_i"] + 1, s["expire_i"], entry)
        return res, ev
    if fill <= s["expire_i"] - lead:
        ev[:] = [e for e in ev if e["kind"] != "cancel-warn"]
    res["fill_i"] = fill
    res["fill_hm"] = hm_of(fill)
    res["wait_min"] = (fill - s["confirm_i"]) * step
    # ICT Ep4's fourth backtest field: the whole range the trade had in hindsight, from the fill to flat by (a fill
    # at or after flat by is out at that bar's close: its own bar is the whole range)
    res["hindsight_r"] = round((max(b["h"] for b in bars[fill:max(fill, min(flat_i, end)) + 1]) - entry) / risk, 2)
    add("fill", fill + 1, fill, entry, stop0)
    part = float(st["partial_pct"]) / 100.0 if tp1 else 0.0
    part2 = (1.0 - part) * float(st.get("partial2_pct", 50)) / 100.0 if tp2 else 0.0
    max_hold = max(1, int(float(st["max_hold_min"]) / step))
    stop_cur, pos, realized, lowest = stop0, 1.0, 0.0, entry
    lad50 = lad75 = False
    use_ladder = s.get("model") in st.get("ladder_models", ["ict2022"])   # ICT Ep41's ladder is ICT's management
    # the ladder at the ticket's own grid prices (plan_of), so the walk, its alerts and the ticket agree to the cent
    lad = ladder_prices(entry, stop0, target) if use_ladder and target > entry else None
    # ICT Ep16: lunch is passive profit-taking only; Ep31: secure the partial before lunch. A trade still open at
    # the lunch start that is in profit and has not reached TP1 sells the partial at market and goes to breakeven.
    lunch_hm = _win(st["lunch"])[0] if s.get("model") in st.get("lunch_partial_models", ["ict2022"]) and tp1 else None
    lunch_done, mkt_part = False, 0.0
    status, out_px, out_i = None, None, None
    itl, gaps = None, []                             # the rebalanced intermediate low; FVGs since the fill
    why_out = None
    be_at_i, be_px, be_moved = s.get("be_at_i"), s.get("be_at_price"), False
    be_limit = None                                  # Powell's red flag while under water: out at the entry
    trail, bos15, support = s.get("trail"), s.get("exit_15m_bos"), s.get("support")
    k_disp = float(st.get("displacement_k", 1.5))
    k15 = max(1, 15 // step)
    expanded, new_lows, run_low = False, 0, None
    # ICT Ep10/Ep13: trail behind supporting order blocks, only once an intermediate-term swing breaks
    ob_trail = s.get("model") in st.get("ob_trail_models", ["ict2022"])
    highs, it_highs, broken = [], [], set()
    # an opposing (bearish) SMT at the stock's new swing high: the stock's higher high the index does not confirm, or
    # the index taking its high while the stock makes a lower one. Powell: breakeven, or out on the spot near the
    # take-profit; Werlein: the one exception to hands-off management, the partial off at once (stop to breakeven),
    # then trail under the lows between the highs
    smt_mode = {"powell10": "be", "werlein": "trim"}.get(s.get("model")) if index else None
    ix = {}
    if smt_mode:
        at = dict((x["t"], x) for x in index)
        ix = dict((k, at[b["t"]]) for k, b in enumerate(bars) if b["t"] in at)
    smt_done, trimmed = False, False
    # Werlein: a bullish FVG that formed after the fill and a 5-minute body closes under it: disrespected, the draw
    # flips lower; out at once, not at the stop (a wick through it does the damage, the body tells the story)
    fvg_exit = s.get("model") in (st.get("fvg_exit_models") or ())
    k5 = max(1, 5 // step)
    for k in range(fill, end + 1):
        b = bars[k]
        lowest = min(lowest, b["l"])
        if be_at_i is not None and k == be_at_i and k > fill and stop_cur < entry:
            # Powell: QQQ and SPY moved apart into 10:00: the open position goes to breakeven (known at 10:00)
            if bars[k - 1]["c"] > entry:
                stop_cur = entry
                add("be-corr", k, k, bars[k - 1]["c"], entry)
            else:
                be_limit = entry
                add("be-corr", k, k, bars[k - 1]["c"], None)
        if (lunch_hm and k > fill and not lunch_done and not trimmed and not res["tp1_hit"] and hm_of(k) == lunch_hm
                and bars[k - 1]["c"] > entry):
            lunch_done = True                              # known at the lunch start: the close before it
            px_l = bars[k - 1]["c"]
            realized += part * (px_l - entry) / risk
            pos -= part
            mkt_part += part
            stop_cur = max(stop_cur, entry)
            res["lunch_partial"] = round(px_l, 4)
            add("lunch", k, k, px_l, stop_cur)
        if k > fill and b["o"] <= stop_cur:
            status, out_px, out_i = ("loss" if stop_cur < entry else "be"), b["o"], k
            break
        if b["l"] <= stop_cur:
            status, out_px, out_i = ("loss" if stop_cur < entry else "be"), stop_cur, k
            break
        if k == fill:
            run_low = b["l"]
            continue                                # the fill bar: only its stop counts (worst case)
        if be_limit is not None and b["h"] >= be_limit:
            status, out_px, out_i = "be", be_limit, k
            break
        if tp1 and not res["tp1_hit"] and b["h"] >= tp1:
            res["tp1_hit"] = True
            if not lunch_done and not trimmed:            # the partial was not already taken (lunch, an SMT)
                realized += part * (tp1 - entry) / risk
                pos -= part
                if b["h"] < target and not (tp2 and b["h"] >= tp2):
                    add("tp1", k + 1, k, tp1, max(stop_cur, entry))
        if tp2 and res["tp1_hit"] and not res["tp2_hit"] and b["h"] >= tp2:
            res["tp2_hit"] = True
            realized += part2 * (tp2 - entry) / risk
            pos -= part2
            if b["h"] < target:
                add("tp2", k + 1, k, tp2, max(stop_cur, entry))
        if b["h"] >= target:
            status, out_px, out_i = "win", target, k
            break
        if lad and b["h"] >= lad["50"] and not lad50:
            lad50 = True
            new = max(stop_cur, lad["stop_at_50"])            # the ladder: the stop 25% closer at 50%
            if new > stop_cur and not res["tp1_hit"]:
                add("lad50", k + 1, k, b["h"], new)
            stop_cur = new
        if lad and b["h"] >= lad["75"] and not lad75:
            lad75 = True
            if stop_cur < entry:
                add("lad75", k + 1, k, b["h"], entry)
            stop_cur = max(stop_cur, entry)                    # breakeven at 75%
        if res["tp1_hit"]:
            stop_cur = max(stop_cur, entry)                    # breakeven after the first target
        if be_px and not be_moved and b["h"] > be_px:
            be_moved = True                                    # Powell: breakeven once the leg's high breaks
            if stop_cur < entry:
                add("be-move", k + 1, k, b["h"], entry)
            stop_cur = max(stop_cur, entry)
        if I.up(b) and I.displaced(bars, k, k_disp):
            expanded = True
            if trail and stop_cur >= entry:
                # Werlein, Powell: at breakeven, trail only behind fresh displacement (under its origin)
                new = on_grid(min(b["l"], bars[k - 1]["l"]) - I.tick(b["l"]), entry, down=True)
                if stop_cur < new < b["c"]:
                    stop_cur = new
                    add("trail", k + 1, k, b["c"], new)
        m = k - 1                                          # a 3-candle swing high at m is known at k
        if m - 1 >= fill and bars[m]["h"] > bars[m - 1]["h"] and bars[m]["h"] > b["h"]:
            highs.append(m)
            if len(highs) >= 3:
                a, mid, z = highs[-3], highs[-2], highs[-1]
                if bars[mid]["h"] > bars[a]["h"] and bars[mid]["h"] > bars[z]["h"]:
                    it_highs.append(mid)                   # an intermediate high: lower highs on both sides
            if smt_mode and not smt_done and len(highs) >= 2 and bars[m - 1]["c"] > entry:
                p, q = highs[-2], highs[-1]
                ip = max([ix[x]["h"] for x in range(p - 1, p + 2) if x in ix] or [None]) if p in ix else None
                iq = max([ix[x]["h"] for x in range(q - 1, q + 2) if x in ix] or [None]) if q in ix else None
                if ip is not None and iq is not None and (bars[q]["h"] > bars[p]["h"]) != (iq > ip):
                    smt_done = True                        # one made the higher high, the other did not: bearish SMT
                    led = "stock" if bars[q]["h"] > bars[p]["h"] else "index"
                    lows_between = [bars[x]["l"] for x in range(p, q + 1)]
                    # Powell: the index sweeps the target high ahead of the stock: the SMT's own high (the higher of
                    # the two) shows how near the take-profit the move came
                    near = target > entry and (max(bars[p]["h"], bars[q]["h"]) - entry) / (target - entry) >= 0.75
                    if smt_mode == "be" and near and b["c"] > entry:
                        status, out_px, out_i = "invalid", b["c"], k
                        why_out = ("an opposing SMT with %s near the take-profit: closed on the spot (Powell: never risk "
                                   "the reversal over the last points)" % (s.get("index_sym") or "the index"))
                        break
                    if smt_mode == "be":
                        new = entry
                    else:
                        new = on_grid(min(lows_between) - I.tick(entry), entry, down=True)
                    if smt_mode == "trim" and part and not res["tp1_hit"] and not lunch_done and b["c"] > entry:
                        trimmed = True                     # Werlein: the partial off now, the stop to breakeven
                        realized += part * (b["c"] - entry) / risk
                        pos -= part
                        mkt_part += part
                        res["smt_trim"] = round(b["c"], 4)
                        stop_cur = max(stop_cur, entry, new if new < b["c"] else stop_cur)
                        add("smt-trim", k + 1, k, b["c"], stop_cur, led)
                    elif stop_cur < new < b["c"]:
                        stop_cur = new
                        add("smt", k + 1, k, bars[q]["h"], new, led)
        if ob_trail and stop_cur >= entry:
            for h in it_highs:
                if h not in broken and b["c"] > bars[h]["h"]:
                    broken.add(h)
                    ob = I.order_block(bars, k, "bull")
                    if ob and ob["first"] > fill:
                        new = on_grid(ob["low"] - I.tick(entry), entry, down=True)
                        if stop_cur < new < b["c"]:
                            stop_cur = new
                            add("trail-ob", k + 1, k, bars[h]["h"], new)
        if b["l"] < run_low:
            new_lows += 1
            run_low = b["l"]
        if support and not expanded and new_lows >= 2 and b["c"] < support[0]:
            status, out_px, out_i = "invalid", b["c"], k
            why_out = ("lows kept being swept with no expansion and the close pierced %s: the premise is broken (ICT "
                       "Ep39)" % support[1])
            break
        if bos15 and (k + 1) % k15 == 0:
            n15 = (k + 1) // k15
            b15 = I.aggregate(bars[:n15 * k15], 15) if k15 > 1 else bars[:n15]
            lows15 = [x for x in I.two_candle_swings(b15[:-1]) if x["side"] == "low"]
            if lows15 and b15[-1]["c"] < lows15[-1]["price"] and lows15[-1]["price"] > stop_cur:
                status, out_px, out_i = "invalid", b["c"], k
                why_out = ("an opposing 15-minute break of structure: a 15-minute body close under the 15-minute low "
                           "%s (TJR: exit)" % U.px(lows15[-1]["price"]))
                break
        if fvg_exit and k > fill and (k + 1) % k5 == 0:
            g5 = fvg_disrespected(bars, k, fill, k5)
            if g5:
                status, out_px, out_i = "invalid", b["c"], k
                why_out = ("a 5-minute candle closed under the bullish FVG %s-%s that formed after the fill: it was "
                           "disrespected, the draw flips lower (Werlein: out now, not at the stop)" % (
                               U.px(g5[0]), U.px(g5[1])))
                break
        if st.get("invalid_exit", True) and k - fill >= 2:
            if bars[k - 2]["h"] < b["l"] and k - 2 >= fill:
                gaps.append({"top": b["l"], "bottom": bars[k - 2]["h"], "i": k})
            m = k - 1
            if m - 1 >= fill and bars[m - 1]["l"] > bars[m]["l"] < b["l"]:
                low_m = bars[m]["l"]
                if any(g["i"] < m and g["bottom"] <= low_m <= g["top"] for g in gaps) and low_m > stop_cur:
                    itl = max(itl or low_m, low_m)              # ICT Ep12: an intermediate low that rebalanced an FVG
            if itl is not None and b["c"] < itl:
                status, out_px, out_i = "invalid", b["c"], k
                why_out = "a candle closed under the intermediate low %s that rebalanced an FVG (ICT Ep12)" % U.px(itl)
                break
        if k - fill + 1 == max_hold - lead and k < flat_i - lead:   # rings 5 minutes before the exit
            add("hold-warn", k + 1, k)
        if k == flat_i - lead:
            add("flat-warn", k + 1, k)
        if k - fill + 1 >= max_hold:
            status, out_px, out_i = "time", b["c"], k
            break
        if k >= flat_i:
            status, out_px, out_i = "flat", b["c"], k
            break
    if status is None:
        res.update(status="open", reason="still open at the last bar", exit=bars[end]["c"])
        res["R"] = round(realized + pos * (bars[end]["c"] - entry) / risk - cost_r(cpx, risk, st, pos + mkt_part), 3)
        res["mae_r"] = round((entry - lowest) / risk, 2)
        return res, ev
    if status == "be" and res["tp1_hit"]:
        status = "tp1 + be"
    market = (0.0 if status == "win" else pos) + mkt_part
    res.update(status=status, exit=round(out_px, 4), exit_i=out_i, exit_hm=hm_of(out_i, close=True))
    res["R"] = round(realized + pos * (out_px - entry) / risk - cost_r(cpx, risk, st, market), 3)
    res["mae_r"] = round((entry - lowest) / risk, 2)
    res["held_min"] = (out_i - fill + 1) * step
    if status == "invalid":
        res["reason"] = why_out
    add({"loss": "stop", "be": "be", "tp1 + be": "be", "win": "target", "time": "time", "flat": "flat",
         "invalid": "invalid"}[status], out_i + 1, out_i, out_px, itl if status == "invalid" else None,
        why_out if status == "invalid" else None)
    return res, ev


def fvg_disrespected(bars, k, fill, k5):
    """Werlein's disrespect: the 5-minute candle that closes at bar k closes under a bullish 5-minute FVG that formed
    after the fill (bars of `k5` per 5 minutes, from a 5-minute boundary). -> (bottom, top) of that gap or None"""
    n5 = (k + 1) // k5
    b5 = I.aggregate(bars[:n5 * k5], 5) if k5 > 1 else bars[:n5]
    f5 = fill // k5
    for j in range(len(b5) - 2, f5 + 1, -1):
        if b5[j - 2]["h"] < b5[j]["l"] and b5[-1]["c"] < b5[j - 2]["h"]:
            return b5[j - 2]["h"], b5[j]["l"]
    return None


def simulate(s, bars, st, flat_i=None, index=None):
    """walk() without the events. -> the result dict."""
    return walk(s, bars, st, flat_i, index)[0]


# ---------------------------------------------------------------- tickets and their alerts

def on_grid(x, ref, down=False):
    """A price on the US grid (cents; $0.0001 under $1): the nearest step, or the step under it (a stop)."""
    tk = I.tick(ref)
    k = math.floor(x / tk + 1e-6) if down else round(x / tk)
    return round(k * tk, 4)


def ladder_prices(entry, stop, target):
    """ICT's risk ladder (Ep41; checklist 19) on the price grid, the one set of prices the ticket prints, the alerts
    send and the walk plays: "50" (halfway to the target: the stop moves 25% closer, to "stop_at_50") and "75"
    (three quarters of the way: breakeven). A long's prices; a short's are its mirror's, flipped back."""
    return {"50": on_grid(entry + 0.5 * (target - entry), entry),
            "75": on_grid(entry + 0.75 * (target - entry), entry),
            "stop_at_50": on_grid(entry - 0.75 * (entry - stop), entry, down=True)}


def management(s, st=None):
    """The model's own trade management beyond the shared ladder, as you read it. -> [text]"""
    out = []
    w = SHORT_WORDS if s.get("side") == "short" else LONG_WORDS
    if s.get("model") == "powell10" and not s.get("tp1"):
        out.append("no partials: one full target (Powell: 1:4 to 1:6, 1:5 for consistency)")
    if s.get("be_at_price"):
        out.append("stop to breakeven once %s breaks %s (Powell: the first internal %s)" % (
            s["symbol"], U.px(s["be_at_price"]), w["high"]))
    if s.get("trail"):
        out.append("at breakeven, trail the stop only behind fresh displacement (%s its origin)" % w["under"])
    if s.get("exit_15m_bos"):
        out.append("out on an opposing 15-minute break of structure (TJR)")
    if s.get("model") in (st or DEFAULTS).get("lunch_partial_models", []) and s.get("tp1"):
        out.append("still open at the %s lunch start, in profit and short of TP1: %s half there and move the stop "
                   "to breakeven (ICT Ep16, Ep31)" % (U.et_clock(_win((st or DEFAULTS)["lunch"])[0],
                                                              datetime.date.fromisoformat(s["date"])), w["sell"]))
    if s.get("support"):
        out.append("out if %ss keep being swept with no expansion and a close pierces %s (ICT Ep39)" % (
            w["low"], s["support"][1]))
    if s.get("be_at_i") is not None:
        out.append("QQQ and SPY moved apart into 10:00: at 10:00 the stop goes to breakeven, or the unfilled limit "
                   "is cancelled (Powell)")
    return out


def plan_of(s, st):
    """The plan nasdaq-budget sizes and nasdaq-alerts reads, for a setup's limit order (a short's ladder is the
    long ladder of its mirror, flipped back)."""
    if s.get("side") == "short":
        out = plan_of(mirror_setup(s), st)
        out.update({"side": "sell_short", "entry": s["entry"], "stop": s["stop"], "target": s["target"],
                    "tp1": s.get("tp1"), "tp2": s.get("tp2"), "be_at_price": s.get("be_at_price"),
                    "ladder": dict((k, round(s["pivot"] - v, 4)) for k, v in out["ladder"].items()),
                    "stop_label": "above the swept high" if s["model"] != "werlein" else "the protected SMT swing",
                    "management": management(s, st), "confluences": s.get("confluences") or [],
                    "setup_parts": s.get("setup") or [], "context": s.get("context") or [],
                    "drivers": s.get("drivers") or [], "bias_notes": s.get("notes") or [],
                    "target_label": s.get("target_label") or "", "tp1_label": s.get("tp1_label") or "",
                    "tp2_label": s.get("tp2_label") or "", "setup": "%s: %s" % (s["name"], s["variant"])})
        return out
    hold = int(st["max_hold_min"])
    return {"created_by": "nasdaq-data models.py", "symbol": s["symbol"], "side": "buy", "date": s["date"],
            "setup": "%s: %s" % (s["name"], s["variant"]), "model": s["model"], "order_type": "limit",
            "entry": s["entry"], "stop": s["stop"], "target": s["target"], "tp1": s.get("tp1"), "tp2": s.get("tp2"),
            "partial_pct": int(st["partial_pct"]) if s.get("tp1") else 0,
            "partial2_pct": int(st.get("partial2_pct", 50)) if s.get("tp2") else 0,
            "stop_label": "under the swept low" if s["model"] != "werlein" else "the protected SMT swing",
            "target_label": s.get("target_label") or "", "tp1_label": s.get("tp1_label") or "",
            "tp2_label": s.get("tp2_label") or "",
            "entry_time": s.get("live_hm"), "good_from": s.get("live_hm"), "good_until": s.get("expire_hm"),
            "flat_by": st["flat_by"], "max_hold_min": hold,
            "ladder": ladder_prices(s["entry"], s["stop"], s["target"])
            if s["model"] in st.get("ladder_models", ["ict2022"]) else {},
            "reward_risk": s["rr"], "risk_per_share": s["risk"], "grade": s.get("grade"),
            "bias_size": s.get("size", 1.0), "bias_notes": s.get("notes") or [],
            "confluences": s.get("confluences") or [], "setup_parts": s.get("setup") or [],
            "extras": s.get("extras") or [], "confirm_hm": s.get("confirm_hm"),
            "drivers": s.get("drivers") or [], "context": s.get("context") or [],
            "be_at_price": s.get("be_at_price"), "trail": bool(s.get("trail")),
            "exit_15m_bos": bool(s.get("exit_15m_bos")),
            "management": management(s, st),
            "chart": s.get("chart") or U.chart_url(s["symbol"]),   # TradingView 1m candles (+ playbook/guide.pine)
            "note": "A limit order you place yourself from your computer (ICT Ep27: never from a phone) at good_from, "
                    "5 minutes after the setup (the heads-up), never before; if the price came back to the entry before "
                    "then, skip it. A hard stop in the bracket, never a mental one (ICT checklist 16). Not financial "
                    "advice."}


LONG_WORDS = {"LIMIT": "BUY LIMIT", "sell": "sell", "Sell": "Sell", "SELL": "SELL", "sell1": "sell", "sells": "sells",
              "hold": "hold", "up": "up", "under": "under", "over": "over", "high": "high", "low": "low",
              "higher": "higher", "lower": "lower", "supporting": "supporting", "stop_does": "sells it", "paper": ""}
SHORT_WORDS = {"LIMIT": "SELL SHORT LIMIT", "sell": "buy back", "Sell": "Buy back", "SELL": "COVER",
               "sell1": "buy", "sells": "buys back", "hold": "are short", "up": "down", "under": "above",
               "over": "under", "high": "low", "low": "high", "higher": "lower", "lower": "higher",
               "supporting": "resisting",
               "stop_does": "buys it back", "paper": " A paper short: a cash account cannot short; practise it in "
                                                     "TradingView's paper trading."}


def event_text(s, e, qty=None, day=None, st=None):
    """One event of walk() -> (title, message, urgent) for the screen and the phone (st: the day's settings)."""
    sym = s["symbol"]
    st = st or DEFAULTS
    day = day or datetime.date.fromisoformat(s["date"])
    px = U.px
    short = s.get("side") == "short"
    w = SHORT_WORDS if short else LONG_WORDS

    def clock(hhmm):
        return U.et_clock(hhmm, day) if hhmm else "-"
    half = ""
    if qty:
        h = int(qty * 0.5)
        half = " (%d of %d shares)" % (h, qty) if h else ""
    k = e["kind"]
    if k == "late":
        return ("SKIP %s" % sym, "%s came back to %s during the 5-minute heads-up, before you could place the limit. "
                                 "Skip it: never chase." % (sym, px(s["entry"])), False)
    if k == "missed":
        return ("SKIP %s" % sym, "%s ran to %s before the limit was filled: the move is gone. Skip it (or cancel "
                                 "the unfilled limit): never chase.%s" % (
                                     sym, px(e["price"]), (" %s%s." % (e["note"][0].upper(), e["note"][1:]))
                                     if e.get("note") else ""), False)
    if k == "place":
        return ("PLACE NOW %s" % sym,
                "Place the %s%s %s at %s now, from your computer (ICT Ep27: never from a phone): bracket stop %s, "
                "take-profit %s%s%s. Cancel it at %s if it has not filled.%s"
                % (w["LIMIT"], (" %d" % qty) if qty else "", sym, px(s["entry"]), px(s["stop"]), px(s["target"]),
                   ("; at %s %s half and move the stop to %s" % (px(s["tp1"]), w["sell"], px(s["entry"])))
                   if s.get("tp1") else "",
                   ("; at %s %s half of the rest" % (px(s["tp2"]), w["sell"])) if s.get("tp2") else "",
                   clock(s.get("expire_hm")), w["paper"]), True)
    if k == "cancel-warn":
        return ("%s cancel in 5 minutes" % sym, "5-minute warning: if the %s limit at %s has not filled, you cancel it "
                                               "at %s." % (sym, px(s["entry"]), clock(s.get("expire_hm"))), False)
    if k == "no fill":
        return ("CANCEL %s" % sym, "The %s limit at %s did not fill by %s: CANCEL it now (and its bracket)."
                % (sym, px(s["entry"]), clock(s.get("expire_hm"))), True)
    if k == "fill":
        return ("FILLED? %s" % sym, "%s traded at your limit %s: it should have filled. The bracket's stop %s and "
                                    "take-profit %s are live.%s Ignore the floating P&L, watch the candles (ICT Ep14)."
                % (sym, px(s["entry"]), px(s["stop"]), px(s["target"]),
                   (" At %s %s half%s and move the stop to %s." % (px(s["tp1"]), w["sell"], half, px(s["entry"])))
                   if s.get("tp1") else ""), True)
    if k == "lunch":
        return ("LUNCH %s: %s half" % (sym, w["sell"]),
                "Lunch starts at %s and %s has not reached TP1 %s: %s half%s now at about %s and move the stop to "
                "breakeven %s (ICT Ep16: lunch is passive profit-taking only; Ep31: secure the partial before lunch)."
                % (clock(_win(st["lunch"])[0]), sym, px(s["tp1"]) if s.get("tp1") else "-", w["sell"], half,
                   px(e["price"]), px(s["entry"])), True)
    if k == "tp1":
        return ("TP1 %s: %s half" % (sym, w["sell"]),
                "%s reached the first target %s (%s): %s half%s now and move the stop to breakeven %s (ICT Ep14)." % (
                    sym, px(s["tp1"]), s.get("tp1_label") or "internal liquidity", w["sell"], half, px(s["entry"])),
                True)
    if k == "tp2":
        return ("TP2 %s: %s half of the rest" % (sym, w["sell"]),
                "%s reached the second target %s (%s): %s half of what you still %s; the rest rides to %s with the "
                "stop at breakeven %s (TJR D37: scale out across the targets)." % (
                    sym, px(s["tp2"]), s.get("tp2_label") or "the next liquidity", w["sell"], w["hold"], px(s["target"]),
                    px(s["entry"])), True)
    if k == "lad50":
        return ("%s halfway: stop %s" % (sym, w["up"]), "%s is halfway to the target: move the stop %s to %s, 25%% "
                                                         "closer (the risk ladder)." % (sym, w["up"], px(e["stop"])),
                True)
    if k == "lad75":
        return ("%s 75%%: stop to breakeven" % sym, "%s is 75%% of the way to the target: move the stop to breakeven "
                                                   "%s (the risk ladder)." % (sym, px(s["entry"])), True)
    if k == "invalid":
        return ("%s %s: premise broken" % (w["SELL"], sym),
                "%s the rest of %s now at about %s: %s. The premise is invalid: exit early." % (
                    w["Sell"], sym, px(e["price"]), e.get("note") or (
                        "a candle closed %s the intermediate %s %s that formed by rebalancing an FVG (ICT Ep12)" % (
                            w["under"], w["low"], px(e["stop"]) if e.get("stop") else "-"))), True)
    if k == "be-corr":
        if e.get("stop") is not None:
            return ("%s red flag: stop to breakeven" % sym,
                    "QQQ and SPY moved apart into 10:00 (Powell's red flag): move the %s stop to breakeven %s now." % (
                        sym, px(s["entry"])), True)
        return ("%s red flag: out at breakeven" % sym,
                "QQQ and SPY moved apart into 10:00 (Powell's red flag) and %s is %s your entry: replace the "
                "take-profit with a %s limit at your entry %s (out at breakeven); the stop stays." % (
                    sym, w["under"], w["sell1"], px(s["entry"])), True)
    if k == "cancel-corr":
        return ("CANCEL %s" % sym, "QQQ and SPY moved apart into 10:00 (Powell's red flag): CANCEL the unfilled %s "
                                   "limit at %s now (and its bracket)." % (sym, px(s["entry"])), True)
    if k == "be-move":
        return ("%s stop to breakeven" % sym, "%s broke the leg's %s %s: move the stop to breakeven %s (Powell: "
                                              "breakeven at the first internal %s)." % (
                                                  sym, w["high"], px(s.get("be_at_price") or e["price"]),
                                                  px(s["entry"]), w["high"]), True)
    if k == "trail":
        return ("%s trail the stop" % sym, "%s displaced %s again: move the stop %s to %s, %s the origin of the "
                                           "fresh displacement (trail only behind displacement)." % (
                                               sym, w["up"], w["up"], px(e["stop"]), w["under"]), True)
    if k == "trail-ob":
        return ("%s trail the stop" % sym, "%s closed %s the intermediate %s %s: move the stop %s to %s, %s the "
                                           "order block that broke it (ICT: trail behind %s order blocks, only once "
                                           "an intermediate swing breaks)." % (
                                               sym, w["over"], w["high"], px(e["price"]), w["up"], px(e["stop"]),
                                               w["under"], w["supporting"]), True)
    ix_ = s.get("index_sym") or "the index"

    def smt_what(price=None):
        at_ = (" %s" % px(price)) if price is not None else ""
        if e.get("note") == "index":                   # the index took its high first; the stock made a lower one
            return "%s took its %s while %s made a %s %s%s" % (ix_, w["high"], sym, w["lower"], w["high"], at_)
        return "%s made a %s %s%s that %s did not confirm" % (sym, w["higher"], w["high"], at_, ix_)
    if k == "smt":
        if s.get("model") == "powell10":
            return ("%s opposing SMT: stop to breakeven" % sym,
                    "%s (an opposing SMT): move the stop to breakeven %s (Powell)." % (
                        smt_what(e["price"]), px(e["stop"])), True)
        return ("%s conflicting SMT: trail the stop" % sym,
                "%s (an SMT against the trade): move the stop %s to %s, %s the %ss between the two %ss (Werlein: trail "
                "behind displacement or SMT; Powell: trail aggressively)." % (
                    smt_what(e["price"]), w["up"], px(e["stop"]), w["under"], w["low"], w["high"]), True)
    if k == "smt-trim":
        return ("%s conflicting SMT: %s half" % (sym, w["sell"]),
                "%s before TP1 (a conflicting SMT): %s half%s now at about %s and move the stop to %s, breakeven or "
                "better (Werlein: the one exception to hands-off management is a conflicting SMT: trim or close)." % (
                    smt_what(), w["sell"], half, px(e["price"]), px(e["stop"])), True)
    if k == "stop":
        return ("STOP %s" % sym, "%s hit the stop %s: you are out (the bracket's stop %s). Log it calmly: "
                                 "losses are part of it (ICT Ep24)." % (sym, px(e["price"]), w["stop_does"]), True)
    if k == "be":
        return ("%s out at breakeven" % sym, "%s came back to the stop %s: out at breakeven or better." % (
            sym, px(e["price"])), True)
    if k == "target":
        return ("TARGET %s" % sym, "%s reached the target %s (%s): the take-profit %s the rest." % (
            sym, px(s["target"]), s.get("target_label") or "external liquidity", w["sells"]), True)
    if k == "hold-warn":
        return ("%s 2-hour limit in 5 minutes" % sym, "5-minute warning: %s has been held almost %d minutes; at the "
                                                      "limit you %s the rest (ICT Ep21: 90 minutes to 2 hours max)."
                % (sym, int(float(st["max_hold_min"])), w["sell"]), False)
    if k == "time":
        return ("%s %s: time" % (w["SELL"], sym), "%s the rest of %s now at about %s: the 2-hour hold limit (ICT "
                                                  "Ep21)." % (w["Sell"], sym, px(e["price"])), True)
    if k == "flat-warn":
        return ("%s flat in 5 minutes" % sym, "5-minute warning: %s %s by %s, nothing overnight." % (
            w["sell"], sym, clock(st["flat_by"])), False)
    if k == "flat":
        return ("FLAT %s" % sym, "%s the rest of %s now at about %s: flat by %s, nothing overnight (ICT Ep21)." % (
            w["Sell"], sym, px(e["price"]), clock(st["flat_by"])), True)
    return (sym, k, False)
