#!/usr/bin/env python3
"""The guide's four setups, on US stocks, long only (this pack sizes long trades for a cash account).
They are the ONLY way this pack trades.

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
Werlein: no bias = no trade), a clean chart (ICT Ep19's Rattlesnake Rule; Powell's disrespected
15-minute FVGs) and the time windows.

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
(120: ICT Ep21) or at flat_by. Costs: the entry and the targets are limit orders (fees only); a stop
or a market exit also pays slippage. Not financial advice.
"""

import datetime
import math

import ict as I
import us_data as U

MODELS = ("ict2022", "tjr", "werlein", "powell10")
NAMES = {"ict2022": "ICT 2022", "tjr": "TJR", "werlein": "Werlein Forever", "powell10": "Powell 10 AM"}
GRADES = ("A+", "A", "B", "C")
DEFAULTS = {"am_window": "09:30-11:00", "pm_window": "13:30-15:30", "lunch": "12:00-13:00",
            "pm_raid": "13:00-14:30", "powell_window": "10:00-11:00", "moc_from": "15:00",
            "no_entries_after": "15:30", "flat_by": "15:50",
            "lead_min": 5, "expire_min": 30, "max_hold_min": 120, "partial_pct": 50, "partial2_pct": 50,
            "min_confluences": 3, "buffer_ticks": 2, "tjr_buffer_ticks": 4, "displacement_k": 1.5,
            "counter_trend": "skip", "neutral_bias": "skip", "chop_check": True, "max_poke_atr": 0.1,
            "mss_within_min": 45, "fvg_cascade": [5, 4, 3, 2, 1], "invalid_exit": True, "min_index_corr": 0.5,
            "fee_pct": 0.003, "slippage_pct": 0.05, "max_cost_r": 0.25,
            "min_grade": "", "focus": 2,
            "grade_extras": {"A+": 3, "A": 2, "B": 1},
            "min_rr": {"ict2022": 2.0, "tjr": 1.5, "werlein": 2.0, "powell10": 3.0},
            "tp1_min_r": {"ict2022": 0.8, "tjr": 1.0, "werlein": 0.8, "powell10": 1.0}}
DICTS = ("min_rr", "tp1_min_r", "grade_extras")


def settings(cfg=None):
    """DEFAULTS, then the config's "models_settings" keys."""
    s = dict(DEFAULTS)
    for k in DICTS:
        s[k] = dict(DEFAULTS[k])
    s["fvg_cascade"] = list(DEFAULTS["fvg_cascade"])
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


# ---------------------------------------------------------------- the day's pools

MAP_BELOW = (("PDL", "yesterday's low"), ("PML", "the pre-market low"), ("PWL", "last week's low"),
             ("3DL", "the 3-day low"))
MAP_ABOVE = (("PDH", "yesterday's high"), ("PMH", "the pre-market high"), ("PWH", "last week's high"),
             ("3DH", "the 3-day high"))


def static_below(c):
    """Sell-side liquidity from the day map, every one a higher-time-frame level: (price, name)."""
    lv = c["map"]["levels"]
    out = [(lv[k], n) for k, n in MAP_BELOW if k in lv]
    for p, name in c["map"]["draws"]["below"][:3]:
        out.append((p, name))
    return out


def static_above(c):
    """Buy-side liquidity and imbalances above from the day map: (price, name)."""
    lv = c["map"]["levels"]
    out = [(lv[k], n) for k, n in MAP_ABOVE if k in lv]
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


def targets_above(c, i, entry, model=None):
    """Everything above `entry` that price is drawn to, known at bar i: the map's highs and draws, today's
    swing highs no one has traded through, today's high so far, and the un-wicked key opens (Powell: an
    untouched open is a target). Nearest first. -> [(price, name)]"""
    bars = c["bars"]
    out = [(p, n) for p, n in static_above(c) if p > entry]
    for s in intraday_highs(c, model, i):
        if s["known"] <= i and s["price"] > entry and all(b["h"] <= s["price"] for b in bars[s["known"] + 1:i + 1]):
            out.append((s["price"], s["name"]))
    hi_so_far = max(b["h"] for b in bars[:i + 1])
    if hi_so_far > entry:
        out.append((hi_so_far, "today's high so far"))
    lv = c["map"]["levels"]
    o930 = bars[0]["o"]
    for p, name in ((lv.get("PMO"), "the untouched pre-market open"), (o930, "the untouched %s open" % cl(c, "09:30")),
                    (lv.get("O0830"), "the untouched %s open" % cl(c, "08:30"))):
        if p and p > entry and all(b["h"] < p for b in bars[:i + 1]):
            out.append((p, name))
    seen, res = set(), []
    for p, n in sorted(out, key=lambda x: x[0]):
        k = round(p, 2)
        if k not in seen:
            seen.add(k)
            res.append((p, n))
    return res


def body_leg(bars, i0, i1):
    """The leg from bar i0 to bar i1 measured body to body (ICT Ep16, Ep23: projections are anchored on the
    bodies in normal volatility; wicks only on FOMC/NFP days, which this pack never trades). -> (low, high)"""
    seg = bars[i0:i1 + 1]
    return min(I.body_bot(b) for b in seg), max(I.body_top(b) for b in seg)


def pick_targets(c, model, i, entry, stop, st, leg=None, extra=None, final=None):
    """The targets of a long: TP1 (internal liquidity, half off), TP2 (the next level, half of the rest;
    TJR D37: scale across 3-4 targets) and the final target (external liquidity). leg = (low, high) for the
    -1 standard deviation projection when nothing to the left pays (body to body); extra = more candidates;
    final = (price, name) forced as the final target (the MOC's 50%, Werlein's standard deviation).
    -> {"tp1", "tp1_label", "tp2", "tp2_label", "target", "target_label"} or None when nothing pays the
    model's minimum."""
    risk = entry - stop
    if risk <= 0:
        return None
    lv = sorted(targets_above(c, i, entry, model) + [(p, n) for p, n in (extra or []) if p > entry],
                key=lambda x: x[0])
    tp1_min = entry + float(st["tp1_min_r"].get(model, 1.0)) * risk
    fin_min = entry + float(st["min_rr"].get(model, 2.0)) * risk
    fin = final if final and final[0] >= fin_min else None
    if fin is None and final is None:
        fin = next(((p, n) for p, n in lv if p >= fin_min), None)
        if fin is None and leg:
            proj = I.fib(leg[0], leg[1], -1.0)          # ICT Ep8: no liquidity to the left: -1 standard deviation
            if proj >= fin_min:
                fin = (proj, "the -1 standard deviation of the leg (ICT Ep8)")
    if fin is None:
        return None
    tp1 = next(((p, n) for p, n in lv if tp1_min <= p < fin[0] - I.tick(p)), None)
    tp2 = None
    if tp1:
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
    w = window_of(model, t, st)
    if not w:
        return "outside the model's window"
    if in_window(t, st["lunch"]) and t != _win(st["lunch"])[1]:
        return "lunch: no new entries (ICT Ep16)"
    news = c.get("news") or {}
    for a, b, why in news.get("blackouts") or []:
        if a <= t < b:
            return "news: %s" % why
    mkt = c.get("market") or {}
    if w == st["am_window"] and mkt.get("skip_am"):
        return "overnight exhaustion: the AM is skipped (ICT Ep9)"
    corr = mkt.get("index_corr_10")
    if (w != st["pm_window"] and corr is not None and t >= "10:00" and
            float(corr) < float(st["min_index_corr"])):
        return ("QQQ and SPY moved apart into 10 AM (correlation %.2f): Powell's red flag, no AM trade" % float(corr))
    if news and not news.get("am", True) and w != st["pm_window"]:
        return "no AM session today"
    if news and not news.get("pm", True) and w == st["pm_window"]:
        return "no PM session today"
    return None


def expire_index(c, model, ci, st):
    """The last bar an unfilled limit stays live: expire_min after it goes live, never past the end of its
    window (the PM limit also stops at no_entries_after), and cancelled before a news blackout starts: a
    resting limit must not fill on the release (TJR D19). A limit that would go live inside one has no time."""
    step = c["step"]
    live = ci + 1 + max(1, int(round(float(st["lead_min"]) / step)))
    end = live + max(1, int(round(float(st["expire_min"]) / step))) - 1
    w = window_of(model, hm(c, ci), st) or st["am_window"]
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


def common_extras(c, entry):
    """The extra confluences any model can have: the entry under BOTH PO3 opens (ICT Ep19: below both on a
    bullish day = deep intraday discount), risk-on (ICT Ep20, Ep21: a falling dollar). -> [(key, text)]"""
    out = []
    anchors = po3_anchors(c)
    if all(entry < p for p, _ in anchors):
        out.append(("po3", "entry under %s: deep discount in the day's PO3 (ICT Ep19)" % " and ".join(
            n for _, n in anchors)))
    dxy = (c.get("market") or {}).get("dxy") or {}
    if dxy and (dxy.get("bias") == "bearish" or float(dxy.get("change_5d_pct") or 0) < -0.5):
        out.append(("riskon", "the dollar index is falling: risk-on for stocks (ICT Ep20, Ep21)"))
    return out


def macro_extra(c, i):
    """Werlein's key times: the first macro 09:45-09:50 and the 10:00 4-hour open's manipulation wick."""
    t = start_hm(c, i)
    if "09:45" <= t < "09:50":
        return ("macro", "the raid came in the 9:45-9:50 macro (%s; Werlein)" % cl(c, t))
    if "10:00" <= t < "10:05":
        return ("macro", "the raid came at the 10:00 4-hour open (%s; Werlein)" % cl(c, t))
    return None


def bias_check(c, st):
    """-> (allowed, size factor, note). TJR D29/D34/D44 trade with the daily bias only (a counter-daily long
    is skipped; ICT Ep7 allows half size with counter_trend "half"); with no bias there is no trade (ICT Ep40:
    no every-day bias; Werlein: "I don't know" means risk-off) unless neutral_bias is "allow"."""
    b = (c.get("bias") or {}).get("bias")
    if b == "bullish":
        return True, 1.0, None
    if b == "bearish":
        if st["counter_trend"] == "half":
            return True, 0.5, "counter-trend: the daily bias is bearish, half size (ICT Ep7)"
        return False, 0.0, "the daily bias is bearish: a long is counter-trend (TJR D44: skip it)"
    if st.get("neutral_bias", "skip") == "allow":
        return True, 1.0, "no daily bias today (neutral)"
    return False, 0.0, "no daily bias (neutral): no trade (ICT Ep40; Werlein: I don't know = risk-off)"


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


def smt_with_index(c, i0, i1, i2, use="wick"):
    """SMT of the stock against its index over the same minutes: reference i0..i1, test i1+1..i2.
    -> {"diverged", "stronger": "stock"|"index"|None, ...} or None without index bars."""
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
    r = I.smt(a, b, j0, j1, j2, "low", use)
    r["stronger"] = {"a": "stock", "b": "index"}.get(r["stronger"])
    return r


def smt_extra(c, r_i, upto):
    sm = smt_with_index(c, max(0, r_i - int(15 / c["step"])), r_i - 1, min(upto, r_i + 2))
    if sm and sm["diverged"] and sm["stronger"] == "stock":
        return ("smt", "SMT with %s: the stock held its low while %s took its own (ICT Ep7; buy the stronger)" % (
            c.get("index_sym"), c.get("index_sym")))
    return None


def cost_r(entry, risk, st, market_frac=1.0):
    """What a trade costs in R: the fees on both sides, and the slippage on the part that leaves at a stop or at
    market (a limit entry and limit targets pay no spread)."""
    return entry * (2 * float(st["fee_pct"]) + float(st["slippage_pct"]) * market_frac) / 100.0 / risk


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
    for x in extras:
        if x and x[0] not in seen:
            seen.add(x[0])
            xs.append(x)
    b = c.get("bias") or {}
    setup = list(setup)
    if b.get("bias") == "bullish":                     # required, so it is a part of the setup, not a grade point
        setup.append("daily bias bullish (%s; TJR D34, ICT Ep10)" % "; ".join(b.get("why", [])[:1]))
    conf = setup + [t for _, t in xs]
    s = {"model": model, "name": NAMES[model], "variant": variant, "symbol": c["symbol"],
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
    s["live_hm"] = start_hm(c, s["live_i"]) if s["live_i"] < len(c["bars"]) else \
        (I.et(c["bars"][-1]) + datetime.timedelta(minutes=step * (s["live_i"] - len(c["bars"]) + 1))).strftime("%H:%M")
    s["expire_hm"] = (I.et(c["bars"][0]) + datetime.timedelta(minutes=step * (ex + 1))).strftime("%H:%M")
    s["grade"] = grade_of(len(xs), st)
    worst = cost_r(entry, risk, st, 1.0)
    s["cost_r"] = round(worst, 3)
    why = None
    if len(conf) < int(st["min_confluences"]):
        why = "%d confluences, under %d (Powell)" % (len(conf), int(st["min_confluences"]))
    elif s["rr"] < float(st["min_rr"].get(model, 2)):
        why = "reward-to-risk 1:%.1f under 1:%g" % (s["rr"], float(st["min_rr"].get(model, 2)))
    elif st.get("max_cost_r") and worst > float(st["max_cost_r"]):
        why = ("a stop too tight for a stock's costs: fees and the slippage of a stop exit would cost %.2fR, over %gR "
               "(ICT Ep24: every trade starts underwater)" % (worst, float(st["max_cost_r"])))
    if why is None:
        why = confirm_ok(c, model, ci, st)
    if why is None and s["expire_i"] < s["live_i"]:
        why = ("no time: the limit would go live at %s, when its window or the last entry time has passed or a news "
               "blackout has started" % cl(c, s["live_hm"]))
    ok, f, note = bias_check(c, st)
    if why is None and not ok:
        why = note
    elif note:
        s["notes"].append(note)
        s["size"] *= f
    if why is None:
        why = chop_check(c, ci, st)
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
        for z in (c["map"]["draws"].get("zones_below") or [])[:3]:
            if z["top"] < run_low:
                zones.append({"top": z["top"], "bottom": z["bottom"], "name": "the " + z["name"], "htf": True,
                              "known": -1, "age": 0})
        k15 = max(1, 15 // c["step"])
        n15 = (upto + 1) // k15
        b15 = I.aggregate(bars[:n15 * k15], 15) if k15 > 1 else bars[:n15]
        for f in I.fvgs(b15):
            if f["side"] == "bull":                # ICT Ep18: the 15-minute FVG is the parent array
                zones.append({"top": f["top"], "bottom": f["bottom"], "htf": True, "known": (f["i"] + 1) * k15 - 1,
                              "age": k15, "name": "the %s 15-minute bullish FVG %.2f-%.2f" % (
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


def ict2022(c, st, upto):
    bars = c["bars"]
    out, busy_until = [], -1
    within = max(2, int(float(st["mss_within_min"]) / c["step"]))
    am_raided = False
    anchors = po3_anchors(c)
    lunch_a = _win(st["lunch"])[0]
    pm_a, pm_b = _win(st["pm_raid"])
    for r in raids(c, st, upto, taps=True):
        t_raid = start_hm(c, r["i"])
        if t_raid < lunch_a:
            am_raided = True
        if r["i"] <= busy_until:
            continue
        # The triggers (checklist 12, Ep24): in the AM a sweep of an old low or relative equal lows that comes
        # UNDER the midnight or 08:30 open (the Judas swing, Ep9, Ep19), or a tap into an older higher-time-frame
        # FVG; in the PM the sweep of the lunch low from 13:00 to 14:30 (Ep30, Ep41); from 15:00 on a
        # Consolidation Day the MOC stop run under the day's range (Ep32). Anything else is not ICT's model.
        if t_raid < lunch_a:
            session = "AM"
            under = [n for p, n in anchors if r["extreme"] < p]
            if r["kind"] == "sweep" and not under:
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
        low = r["extreme"]
        for j in range(r["i"], min(upto, r["i"] + within) + 1):
            if r["kind"] == "tap":
                if bars[j]["c"] < r["zone"]["bottom"]:
                    break                                 # closed through the old FVG: it failed
                low = min(low, bars[j]["l"])
            elif bars[j]["l"] < low:
                break                                     # a new low: the sweep failed
            if bars[j]["c"] <= sth["price"]:
                continue
            # the structure shift: a close above the nearest short-term high. Now the displacement and its FVG.
            if not any(I.displaced(bars, k, st["displacement_k"]) for k in range(r["i"], j + 1)):
                break                                     # a slow poke: no trade (ICT Ep5, Ep24)
            gaps = leg_fvgs(c, r["i"], j + 1, upto, st)
            if not gaps:
                break                                     # no FVG in the displacement leg: no trade (Ep6)
            best = None
            for f in gaps:
                ci_f = max(j, f["known"])
                if min(b["l"] for b in bars[j:ci_f + 1]) < low:
                    continue                              # a new low before the gap was complete
                hi_f = max(b["h"] for b in bars[r["i"]:ci_f + 1])
                eq_f = (low + hi_f) / 2.0
                if f["bottom"] > eq_f or not alive(f, bars, f["known"] + 1, ci_f):
                    continue                              # in premium, or inverted (TJR D33: deleted)
                tick = I.tick(f["top"])
                entry_f = max(f["bottom"], min(f["top"] - tick, eq_f))   # 1 tick inside C3, at or under 50%
                if any(bars[k]["l"] <= entry_f for k in range(f["known"] + 1, ci_f + 1)):
                    continue                              # it was back at the entry before the setup was complete
                cand = (-ci_f, -f["pos"], f["top"], f, ci_f, hi_f, eq_f, entry_f)
                if best is None or cand[:3] > best[:3]:
                    # the first bar a gap in discount is there (what you would act on live), the cascade's
                    # highest time frame then, and of its gaps the closest (Ep3, Ep21: two FVGs)
                    best = cand
            if best is None:
                break                                     # every gap is in premium: no entry above 50%
            _, _, _, f, ci, hi, eq, entry = best
            tf = f["tf"]
            tick = I.tick(entry)
            stop = low - st["buffer_ticks"] * tick
            final = None
            if session == "MOC":
                mid = (max(b["h"] for b in bars[:ci + 1]) + low) / 2.0
                final = (mid, "the 50% of the day's range into the close (ICT Ep32: the MOC profile)")
            tps = pick_targets(c, "ict2022", ci, entry, stop, st, leg=body_leg(bars, r["i"], ci), final=final)
            if not tps:
                break
            if r["kind"] == "tap":
                setup = ["a tap into %s (ICT Ep24's second trigger)" % r["levels"][0][1]]
            else:
                setup = ["liquidity raid: %s" % ", ".join(n for _, n in r["levels"])]
            if session == "AM" and r["kind"] == "sweep":
                setup.append("the raid came under %s: the Judas swing (ICT Ep9, Ep19)" % " and ".join(under))
            elif session == "PM":
                setup.append("the PM raid took the lunch low between %s and %s (ICT Ep30, Ep41)" % (
                    cl(c, pm_a), cl(c, pm_b)))
            elif session == "MOC":
                setup.append("a stop run under the day's range on a Consolidation Day (ICT Ep32)")
            setup += ["displacement broke the %s short-term high %.2f (MSS)" % (cl(c, start_hm(c, sth["i"])),
                                                                                 sth["price"]),
                      "entry in the %d-minute FVG %.2f-%.2f inside the leg (Ep6: no FVG, no trade)" % (
                          tf, f["bottom"], f["top"]),
                      "entry at or under 50%% (%.2f) of the leg: discount (ICT Ep25)" % eq]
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
            if ob and ob["low"] <= f["top"] and ob["high"] >= f["bottom"]:
                extras.append(("ob", "the FVG overlaps the order block %.2f-%.2f (ICT Ep13, Ep41)" % (
                    ob["low"], ob["high"])))
            extras.append(smt_extra(c, r["i"], upto))
            drives = I.three_drives(I.swings(bars[:r["i"] + 1]), "low", max(I.tick(low) * 3, 0.001 * low))
            if drives:
                extras.append(("drives", "three drives into the low before the raid (ICT Ep5)"))
            extras.append(macro_extra(c, r["i"]))
            if session != "AM" and c["day"].weekday() == 4 and am_raided:
                extras.append(("friday", "a Friday PM long after the AM took sell-side: short covering (ICT Ep16, "
                                         "Ep27, Ep33)"))
            extras += common_extras(c, entry)
            keys = set(x[0] for x in extras if x)
            variant = {"AM": "liquidity raid" if r["kind"] == "sweep" else "old FVG tap",
                       "PM": "PM: the lunch-low raid", "MOC": "MOC: a stop run under the day's low (Ep32)"}[session]
            if session == "PM" and {"ob", "ote"} <= keys:
                variant = "the gold standard: FVG + OB + OTE after the lunch low (Ep41)"
            s = make(c, "ict2022", variant, ci, entry, stop, tps, setup, extras, st,
                     {"leg": (low, hi), "raid_i": r["i"], "mss_i": j, "fvg": (f["bottom"], f["top"]), "fvg_tf": tf,
                      "session": session})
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
        if zone is None and fvg:
            zone = ("FVG", min(fvg["top"] - I.tick(fvg["top"]), eq), fvg["bottom"])
        if not zone:
            continue                                  # D48: no pure 50% trade without a fresh close back above it
        name, entry, zone_low = zone
        ci, how = c5, None
        if name == "FVG":                             # D16: wait for the reaction in the FVG, never a blind limit
            rx = reaction(c, c5 + 1, min(upto, c5 + int(30 / step)), fvg["top"], fvg["bottom"], low)
            if not rx:
                continue
            ci, how = rx
        buf = int(st.get("tjr_buffer_ticks", st["buffer_ticks"])) * tick   # D38: a spread buffer, ~4 ticks
        stop = low - buf
        leg = body_leg(bars, r["i"], ci)
        tps = pick_targets(c, "tjr", ci, entry, stop, st, leg=leg)
        variant = "model 4: sweep + %s + %s in discount" % (kind, name)
        if not tps:                                   # D38: the OB/FVG stop when the sweep ruins the reward
            stop = zone_low - buf
            tps = pick_targets(c, "tjr", ci, entry, stop, st, leg=leg)
            if not tps:
                continue
            variant += ", stop under the %s (D38)" % name
        setup = ["liquidity sweep of %s (TJR #1)" % ", ".join(n for _, n in r["levels"]),
                 ("a 5-minute body close above the 2-candle high %.2f (BOS, D6)" % lvl) if kind == "BOS" else
                 ("a 5-minute iFVG: a close through the bearish gap at %.2f (TJR #2)" % lvl),
                 "the retracement zone: the %s (D20: OB, then FVG, then 50%%)" % name,
                 "entry in discount, at or under 50%% (%.2f) of the leg (D26, D28: model 4)" % eq]
        if how:
            setup.append("a 1-minute %s in the FVG before the limit (D16: never blind)" % how)
        extras = []
        if r["htf"]:
            extras.append(("htf", "a higher-time-frame level was swept (TJR D4: the HTF overrules)"))
        if r["equal"]:
            extras.append(("equal", "relative equal lows swept"))
        if name == "OB" and fvg and fvg["bottom"] <= ob["high"] and fvg["top"] >= ob["low"]:
            extras.append(("ob", "the OB and an FVG stack in discount (D24)"))
        extras.append(smt_extra(c, r["i"], upto))
        extras += common_extras(c, entry)
        s = make(c, "tjr", variant, ci, entry, stop, tps, setup, extras, st,
                 {"leg": (low, hi), "raid_i": r["i"], "mss_i": c5})
        if s:
            out.append(s)
            busy_until = s["expire_i"] if not s["why_not"] else ci
    return out


# ---------------------------------------------------------------- Werlein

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
        entry = max(cis["level"], lvl) if kind == "iFVG" else cis["level"]
        tick = I.tick(entry)
        entry = entry + tick
        stop = low - st["buffer_ticks"] * tick
        sd2 = I.fib(low, cis["level"], -2.0)            # the -2.0 standard deviation of the manipulation leg
        tps = pick_targets(c, "werlein", ci, entry, stop, st, leg=(low, cis["level"]))
        if tps and tps["target"] > sd2 >= entry + float(st["min_rr"]["werlein"]) * (entry - stop):
            tps = pick_targets(c, "werlein", ci, entry, stop, st, leg=(low, cis["level"]),
                               final=(sd2, "the -2.0 standard deviation of the manipulation leg (Werlein: exit there)"))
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
        setup = [("pillar 1: a sweep of %s" % ", ".join(n for _, n in r0["levels"])) if r0["kind"] == "sweep" else
                 ("pillar 1: the rejection of %s" % r0["levels"][0][1]),
                 "SMT: the stock held its low while %s took its own (%s; buy the stronger)" % (
                     c.get("index_sym"), "hidden SMT on bodies" if hid else "wicks"),
                 ("CISD: a displacement close above %.2f, the open of the down run (Werlein)" % cis["level"])
                 if kind == "CISD" else ("iFVG: a close through the bearish gap at %.2f" % lvl),
                 "stop at the protected swing %.2f; its wick's CE %.2f held" % (low, ce)]
        extras = []
        if r0["htf"]:
            extras.append(("htf", "the swept or rejected level is higher-time-frame (Werlein: HTF context)"))
        b5 = I.aggregate(bars[:ci + 1], 5) if c["step"] < 5 else None
        if b5 and len(b5) > 3:
            c5 = I.cisd(b5, len(b5) - 2, "bull")
            if c5 and b5[-1]["c"] > c5["level"]:
                extras.append(("mtf", "the CISD holds on the 5-minute chart too (Werlein: check 1m, 5m, 15m)"))
        drives = I.three_drives(I.swings(bars[:li + 2]), "low", max(I.tick(low) * 3, 0.001 * low))
        if drives:
            extras.append(("drives", "three taps of the internal low without displacement (Werlein)"))
        extras.append(macro_extra(c, li))
        extras += common_extras(c, entry)
        s = make(c, "werlein", kind, ci, entry, stop, tps, setup, extras, st,
                 {"leg": (low, cis["level"]), "raid_i": li, "mss_i": ci})
        if s:
            out.append(s)
            busy_until = s["expire_i"] if not s["why_not"] else ci
        k = ci + 1
    return out


# ---------------------------------------------------------------- Powell 10 AM

def powell10(c, st, upto):
    bars = c["bars"]
    i10 = index_at(c, "10:00")
    if i10 >= len(bars) or i10 > upto or start_hm(c, i10) != "10:00":
        return []
    o10 = bars[i10]["o"]
    tick = I.tick(o10)
    min_push = max(3 * tick, o10 * 0.001)            # Powell: a 2-point wick on NQ is no manipulation
    lv = c["map"]["levels"]
    nwog = [lv[k] for k in sorted(lv) if k.startswith("NWOG") and k.endswith("_CE") and lv[k] > o10]
    out, fade_done = [], False
    lowest, li, high_before_low = None, None, o10
    for k in range(i10, upto + 1):
        b = bars[k]
        if lowest is None or b["l"] < lowest:
            lowest, li = b["l"], k
            high_before_low = max(x["h"] for x in bars[i10:k + 1])
        high_since = max(x["h"] for x in bars[i10:k + 1])
        # the no-wick rule: a fall straight from 10:00 with no upper wick returns to the untouched open
        if (not fade_done and high_since - o10 <= tick and o10 - lowest >= 4 * min_push and
                b["l"] <= lowest + tick):
            rb = I.rejection_block(b, "bull")
            if rb and rb["stop_at"] - st["buffer_ticks"] * tick < rb["entry"] < o10:
                fade_done = True
                entry, stop = rb["entry"], rb["stop_at"] - st["buffer_ticks"] * tick
                swept = [n for p, n in static_below(c) if b["l"] < p <= b["c"]]
                setup = ["a fall straight from the %s open %.2f with no upper wick: 90-95%% return to it" % (
                             cl(c, "10:00"), o10),
                         "a bullish rejection block at the low %.2f (Powell; stop beyond the full wick)" % lowest,
                         "the target is the untouched 10 AM open"]
                extras = []
                if swept:
                    extras.append(("htf", "the block swept %s (Powell: high conviction)" % ", ".join(swept)))
                extras += common_extras(c, entry)
                s = make(c, "powell10", "no-wick 10 AM open", k, entry, stop,
                         {"target": o10, "target_label": "the untouched %s open (Powell's no-wick rule)" % cl(c, "10:00")},
                         setup, extras, st, {"leg": (lowest, o10), "raid_i": li, "mss_i": k, "open_10": o10})
                if s:
                    out.append(s)
        if k < i10 + 1 or o10 - lowest < min_push:
            continue
        two_1m = c["step"] == 1 and b["c"] > o10 and bars[k - 1]["c"] > o10 and k - 1 > li
        k5 = max(1, 5 // c["step"])
        c1005 = (k == i10 + 2 * k5 - 1 and b["c"] > o10 and li <= k)    # the 10:05 5-minute candle closes above
        if not (two_1m or c1005):
            continue
        if high_before_low - o10 > max(tick * 2, (o10 - lowest) * 0.25):
            return out                                # the first push went UP first: not the pattern
        pd, htf = [], False
        for p, n in static_below(c):
            if lowest <= p <= o10:
                pd.append(n)
                htf = True
        if lowest <= bars[0]["o"] <= o10:
            pd.append("the %s open" % cl(c, "09:30"))
        gaps = [f for f in I.fvgs(bars, 2, li) if f["side"] == "bull" and f["bottom"] <= o10 and lowest <= f["top"]]
        if gaps:
            pd.append("a bullish FVG %.2f-%.2f" % (gaps[-1]["bottom"], gaps[-1]["top"]))
        if not pd:
            return out                                # no PD array under the push: no manipulation into anything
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
        tps = pick_targets(c, "powell10", ci, entry, stop, st, leg=body_leg(bars, li, ci))
        # past 0.79 the pullback is too extended (Powell's matrix): the high at which 10:00 would sit at 0.79
        cancel_above = (o10 - 0.79 * leg["origin"]) / 0.21
        if not tps:
            return out
        setup = ["the %s open %.2f: the first push under it took %.2f (manipulation)" % (cl(c, "10:00"), o10, lowest),
                 "the push tapped %s (a PD array)" % ", ".join(pd),
                 ("two 1-minute closes back above the 10 AM open (distribution)" if two_1m else
                  "the 10:05 5-minute candle closed back above the 10 AM open (distribution)"),
                 "the 10 AM open sits at %.0f%% of the unbalanced leg (0.50-0.79: Powell's entry zone)" % (rt * 100)]
        extras = []
        if htf:
            extras.append(("htf", "the push tapped a higher-time-frame level (Powell: high conviction)"))
        if I.rejection_block(bars[li], "bull"):
            extras.append(("rb", "a bullish rejection block at the low"))
        b5, k5 = bars5(c, ci)
        if k5 > 1 and li // k5 < len(b5) and I.rejection_block(b5[li // k5], "bull"):
            extras.append(("rb5", "a 5-minute rejection block at the low (Powell: stronger than a 1-minute one)"))
        if nwog and all(x["h"] < min(nwog) for x in bars[:i10]):
            extras.append(("nwog", "the new-week opening gap above was not tapped before 10:00 (Powell's near-miss "
                                   "filter)"))
        extras.append(smt_extra(c, li, upto))
        extras += common_extras(c, entry)
        s = make(c, "powell10", "10 AM open", ci, entry, stop, tps, setup, extras, st,
                 {"leg": (lowest, hi), "raid_i": li, "mss_i": k, "open_10": o10,
                  "cancel_above": round(cancel_above, 4)})
        if s:
            out.append(s)
        return out
    return out


def session_bars(bars, day, step, cal=None):
    """The day's regular-session bars from 09:30, gaps filled flat at the last close, so bar k starts at
    09:30 + k * step minutes. Stops at the last bar present (a day still running)."""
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
    if 0 not in by:
        return []
    t0 = datetime.datetime.combine(day, U.REG_OPEN)
    out = []
    for k in range(max(by) + 1):
        b = by.get(k)
        if b is None:
            pc = out[-1]["c"]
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
    c["swings"] = I.swings(bars)
    return c


def scan(c, st, models=MODELS, upto=None):
    """Every setup the models find in c's bars through bar `upto` (default: the last closed bar),
    in the order they were confirmed. Setups with "why_not" failed a rule and are kept for the journal."""
    if len(c["bars"]) < 3:
        return []
    upto = len(c["bars"]) - 1 if upto is None else upto
    out = []
    for m in models:
        fn = {"ict2022": ict2022, "tjr": tjr, "werlein": werlein, "powell10": powell10}[m]
        out += fn(c, st, upto)
    out.sort(key=lambda s: (s["confirm_i"], s["model"]))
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
    return (s["symbol"], s["model"], s["entry"], s["stop"])


# ---------------------------------------------------------------- playing a setup out

def walk(s, bars, st, flat_i=None):
    """A limit setup on the day's bars, managed the guide's way, with every event on the way. Conservative
    where a bar cannot say what came first: a bar that reaches the stop counts the stop; a bar that
    reaches the first target before the limit filled cancels it (never chase).
    -> (result, events)
    result: {"status", "R", "fill_i", "exit_i", "exit", "tp1_hit", "tp2_hit", "mae_r", "wait_min", "held_min",
             "reason", "fill_hm", "exit_hm"}
    status: late (touched during the heads-up), missed (ran to the target first), no fill (expired),
    win, loss, be (stopped at breakeven or better), tp1 + be, invalid (out early: the premise broke), flat
    (out at flat_by), time (out after max_hold_min), open / pending (the day is not over).
    events: [{"kind", "at", "i", "price", "stop"}], "at" = how many bars must have closed before it is
    known (a time event: the bar boundary it rings at). kinds: late, missed, place, cancel-warn, no fill,
    fill, tp1, tp2, lad50, lad75, invalid, stop, be, target, hold-warn, time, flat-warn, flat. Bars past the
    last one given do not exist yet: a live day gets only the events it can know."""
    step = s.get("step") or 1
    entry, stop0, tp1, tp2, target = s["entry"], s["stop"], s.get("tp1"), s.get("tp2"), s["target"]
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

    def add(kind, at, i=None, price=None, stop=None):
        if at <= n:
            ev.append({"kind": kind, "at": at, "i": i, "price": price, "stop": stop})

    def hm_of(i, close=False):
        if i is None or i >= n:
            return None
        return (I.et(bars[i]) + datetime.timedelta(minutes=step if close else 0)).strftime("%H:%M")

    res = {"status": None, "R": 0.0, "fill_i": None, "exit_i": None, "exit": None, "tp1_hit": False,
           "tp2_hit": False, "mae_r": None, "wait_min": None, "held_min": None, "reason": None, "fill_hm": None,
           "exit_hm": None}
    for k in range(s["confirm_i"] + 1, min(s["live_i"], end + 1)):
        if bars[k]["l"] <= entry:
            res.update(status="late", reason="the price came back to %.2f during the %d-minute heads-up: skipped, "
                                             "never chased" % (entry, int(st["lead_min"])))
            add("late", k + 1, k, entry)
            return res, ev
        if bars[k]["h"] >= first_t:
            res.update(status="missed", reason="it ran to the %s %.2f before the limit was live" % (
                "first target" if tp1 else "target", first_t))
            add("missed", k + 1, k, first_t)
            return res, ev
        if cancel_at and bars[k]["h"] >= cancel_at:
            res.update(status="missed", reason="it ran too far: the 10 AM open is past 0.79 of the leg (Powell)")
            add("missed", k + 1, k, cancel_at)
            return res, ev
    add("place", s["live_i"], s["live_i"], entry)
    fill = None
    for k in range(s["live_i"], min(s["expire_i"], end) + 1):
        b = bars[k]
        if b["l"] <= entry:                     # a bar that reaches the stop reached the limit first
            fill = k
            break
        if b["h"] >= first_t:
            res.update(status="missed", reason="it ran to the %s %.2f before coming back to the limit" % (
                "first target" if tp1 else "target", first_t))
            add("missed", k + 1, k, first_t)
            return res, ev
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
    add("fill", fill + 1, fill, entry, stop0)
    part = float(st["partial_pct"]) / 100.0 if tp1 else 0.0
    part2 = (1.0 - part) * float(st.get("partial2_pct", 50)) / 100.0 if tp2 else 0.0
    max_hold = max(1, int(float(st["max_hold_min"]) / step))
    stop_cur, pos, realized, lowest = stop0, 1.0, 0.0, entry
    lad50 = lad75 = False
    status, out_px, out_i = None, None, None
    itl, gaps = None, []                             # the rebalanced intermediate low; FVGs since the fill
    for k in range(fill, end + 1):
        b = bars[k]
        lowest = min(lowest, b["l"])
        if k > fill and b["o"] <= stop_cur:
            status, out_px, out_i = ("loss" if stop_cur < entry else "be"), b["o"], k
            break
        if b["l"] <= stop_cur:
            status, out_px, out_i = ("loss" if stop_cur < entry else "be"), stop_cur, k
            break
        if k == fill:
            continue                                # the fill bar: only its stop counts (worst case)
        if tp1 and not res["tp1_hit"] and b["h"] >= tp1:
            res["tp1_hit"] = True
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
        prog = (b["h"] - entry) / (target - entry) if target > entry else 0
        if prog >= 0.5 and not lad50:
            lad50 = True
            new = max(stop_cur, entry - 0.75 * risk)          # the ladder: the stop 25% closer at 50%
            if new > stop_cur and not res["tp1_hit"]:
                add("lad50", k + 1, k, b["h"], new)
            stop_cur = new
        if prog >= 0.75 and not lad75:
            lad75 = True
            if stop_cur < entry:
                add("lad75", k + 1, k, b["h"], entry)
            stop_cur = max(stop_cur, entry)                    # breakeven at 75%
        if res["tp1_hit"]:
            stop_cur = max(stop_cur, entry)                    # breakeven after the first target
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
        res["R"] = round(realized + pos * (bars[end]["c"] - entry) / risk - cost_r(entry, risk, st, pos), 3)
        res["mae_r"] = round((entry - lowest) / risk, 2)
        return res, ev
    if status == "be" and res["tp1_hit"]:
        status = "tp1 + be"
    market = 0.0 if status == "win" else pos
    res.update(status=status, exit=round(out_px, 4), exit_i=out_i, exit_hm=hm_of(out_i, close=True))
    res["R"] = round(realized + pos * (out_px - entry) / risk - cost_r(entry, risk, st, market), 3)
    res["mae_r"] = round((entry - lowest) / risk, 2)
    res["held_min"] = (out_i - fill + 1) * step
    if status == "invalid":
        res["reason"] = "a candle closed under the intermediate low %.2f that rebalanced an FVG (ICT Ep12)" % itl
    add({"loss": "stop", "be": "be", "tp1 + be": "be", "win": "target", "time": "time", "flat": "flat",
         "invalid": "invalid"}[status], out_i + 1, out_i, out_px, itl if status == "invalid" else None)
    return res, ev


def simulate(s, bars, st, flat_i=None):
    """walk() without the events. -> the result dict."""
    return walk(s, bars, st, flat_i)[0]


# ---------------------------------------------------------------- tickets and their alerts

def on_grid(x, ref, down=False):
    """A price on the US grid (cents; $0.0001 under $1): the nearest step, or the step under it (a stop)."""
    tk = I.tick(ref)
    k = math.floor(x / tk + 1e-6) if down else round(x / tk)
    return round(k * tk, 4)


def plan_of(s, st):
    """The plan nasdaq-budget sizes and nasdaq-alerts reads, for a setup's limit order."""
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
            "ladder": {"50": on_grid(s["entry"] + 0.5 * (s["target"] - s["entry"]), s["entry"]),
                       "75": on_grid(s["entry"] + 0.75 * (s["target"] - s["entry"]), s["entry"]),
                       "stop_at_50": on_grid(s["entry"] - 0.75 * (s["entry"] - s["stop"]), s["entry"], down=True)},
            "reward_risk": s["rr"], "risk_per_share": s["risk"], "grade": s.get("grade"),
            "bias_size": s.get("size", 1.0), "bias_notes": s.get("notes") or [],
            "confluences": s.get("confluences") or [], "setup_parts": s.get("setup") or [],
            "extras": s.get("extras") or [], "confirm_hm": s.get("confirm_hm"),
            "note": "A limit order you place yourself from your computer (ICT Ep27: never from a phone) at good_from, "
                    "5 minutes after the setup (the heads-up), never before; if the price came back to the entry before "
                    "then, skip it. A hard stop in the bracket, never a mental one (ICT checklist 16). Not financial "
                    "advice."}


def event_text(s, e, qty=None, day=None, st=None):
    """One event of walk() -> (title, message, urgent) for the screen and the phone (st: the day's settings)."""
    sym = s["symbol"]
    st = st or DEFAULTS
    day = day or datetime.date.fromisoformat(s["date"])
    px = U.px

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
                                 "the unfilled limit): never chase." % (sym, px(e["price"])), False)
    if k == "place":
        return ("PLACE NOW %s" % sym,
                "Place the BUY LIMIT%s %s at %s now, from your computer (ICT Ep27: never from a phone): bracket stop %s, "
                "take-profit %s%s%s. Cancel it at %s if it has not filled."
                % ((" %d" % qty) if qty else "", sym, px(s["entry"]), px(s["stop"]), px(s["target"]),
                   ("; at %s sell half and move the stop to %s" % (px(s["tp1"]), px(s["entry"]))) if s.get("tp1") else "",
                   ("; at %s sell half of the rest" % px(s["tp2"])) if s.get("tp2") else "",
                   clock(s.get("expire_hm"))), True)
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
                   (" At %s sell half%s and move the stop to %s." % (px(s["tp1"]), half, px(s["entry"])))
                   if s.get("tp1") else ""), True)
    if k == "tp1":
        return ("TP1 %s: sell half" % sym, "%s reached the first target %s (%s): sell half%s now and move the stop to "
                                           "breakeven %s (ICT Ep14)." % (sym, px(s["tp1"]), s.get("tp1_label") or
                                                                         "internal liquidity", half, px(s["entry"])),
                True)
    if k == "tp2":
        return ("TP2 %s: sell half of the rest" % sym,
                "%s reached the second target %s (%s): sell half of what you still hold; the rest rides to %s with the "
                "stop at breakeven %s (TJR D37: scale out across the targets)." % (
                    sym, px(s["tp2"]), s.get("tp2_label") or "the next liquidity", px(s["target"]), px(s["entry"])),
                True)
    if k == "lad50":
        return ("%s halfway: stop up" % sym, "%s is halfway to the target: move the stop up to %s, 25%% closer (the "
                                             "risk ladder)." % (sym, px(e["stop"])), True)
    if k == "lad75":
        return ("%s 75%%: stop to breakeven" % sym, "%s is 75%% of the way to the target: move the stop to breakeven "
                                                   "%s (the risk ladder)." % (sym, px(s["entry"])), True)
    if k == "invalid":
        return ("SELL %s: premise broken" % sym,
                "Sell the rest of %s now at about %s: a candle closed under the intermediate low %s that formed by "
                "rebalancing an FVG. The premise is invalid (ICT Ep12, Ep39: exit early)." % (
                    sym, px(e["price"]), px(e["stop"]) if e.get("stop") else "-"), True)
    if k == "stop":
        return ("STOP %s" % sym, "%s hit the stop %s: you are out (the bracket's stop sells it). Log it calmly: "
                                 "losses are part of it (ICT Ep24)." % (sym, px(e["price"])), True)
    if k == "be":
        return ("%s out at breakeven" % sym, "%s came back to the stop %s: out at breakeven or better." % (
            sym, px(e["price"])), True)
    if k == "target":
        return ("TARGET %s" % sym, "%s reached the target %s (%s): the take-profit sells the rest." % (
            sym, px(s["target"]), s.get("target_label") or "external liquidity"), True)
    if k == "hold-warn":
        return ("%s 2-hour limit in 5 minutes" % sym, "5-minute warning: %s has been held almost %d minutes; at the "
                                                      "limit you sell the rest (ICT Ep21: 90 minutes to 2 hours max)."
                % (sym, int(float(st["max_hold_min"]))), False)
    if k == "time":
        return ("SELL %s: time" % sym, "Sell the rest of %s now at about %s: the 2-hour hold limit (ICT Ep21)." % (
            sym, px(e["price"])), True)
    if k == "flat-warn":
        return ("%s flat in 5 minutes" % sym, "5-minute warning: sell %s by %s, nothing overnight." % (
            sym, clock(st["flat_by"])), False)
    if k == "flat":
        return ("FLAT %s" % sym, "Sell the rest of %s now at about %s: flat by %s, nothing overnight (ICT Ep21)." % (
            sym, px(e["price"]), clock(st["flat_by"])), True)
    return (sym, k, False)
