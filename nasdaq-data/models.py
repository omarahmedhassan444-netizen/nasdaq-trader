#!/usr/bin/env python3
"""The guide's four setups, on US stocks, long only (this pack sizes long trades for a cash account).

    ict2022   ICT 2022 Mentorship: a liquidity raid (or a tap of an old FVG), a displacement that
              shifts structure (MSS) leaving an FVG, a limit in that FVG at or under the leg's 50%
              (ICT Ep2, Ep6, Ep24, Ep25); stop under the swept low; partial at internal liquidity,
              runner to external liquidity (Ep6). AM 09:30-11:00, PM 13:30-15:30 New York.
    tjr       TJR Boot Camp models 1-4 (D30): a sweep, a 5-minute break of structure (a BODY close,
              D6) or a 5-minute iFVG, then a retracement into the order block / FVG / 50% (D20, D26,
              D28) on the 1-minute chart; stop beyond the sweep plus a buffer (D38); TP1 at least
              1:1 (D37). The first 1.5 hours after the open only (D29).
    werlein   Justin Werlein's Forever Model: SMT (the stock held its low while its index took its
              own = the stronger asset), then a CISD close with displacement (or an iFVG); a limit on
              the retest of the CISD; stop at the protected swing; target the opposing liquidity or
              the -2.0 standard deviation of the manipulation leg; at least 1:2. NY AM.
    powell10  Powell's 10 AM model: the 10:00 open, a first push under it into a PD array with no
              opposing wick, two 1-minute closes back above it, a limit on the retest of 10:00;
              stop under the manipulation wick; target the draw on liquidity at 1:3 or better. Also
              the no-wick rule: a fall straight from 10:00 with no upper wick returns to the
              untouched open. 10:00-11:00.

Every setup needs at least 3 confluences (Powell), the model's minimum reward-to-risk, a stop wide
enough that the spread, slippage and fees cost at most max_cost_r (0.25R: ICT Ep24), the daily
bias not against it (TJR D34, D44; ICT Ep7 allows half size), a clean chart (ICT Ep19: the
Rattlesnake Rule) and the time windows. The heads-up rule: a limit is only counted as filled
lead_min (5) minutes after the setup is confirmed; a touch sooner is LATE (skipped, never
chased). simulate() then manages it the guide's way: half off at the first target with the stop
to breakeven (ICT Ep14; Werlein), the stop cut by 25% at 50% of the way and to breakeven at 75%
(the risk ladder), out after max_hold_min (120: ICT Ep21) or at flat_by. Not financial advice.
"""

import datetime

import ict as I
import us_data as U

MODELS = ("ict2022", "tjr", "werlein", "powell10")
NAMES = {"ict2022": "ICT 2022", "tjr": "TJR", "werlein": "Werlein Forever", "powell10": "Powell 10 AM",
         "orb": "Stocks in Play ORB"}
DEFAULTS = {"am_window": "09:30-11:00", "pm_window": "13:30-15:30", "lunch": "12:00-13:00",
            "powell_window": "10:00-11:00", "no_entries_after": "15:30", "flat_by": "15:50",
            "lead_min": 5, "expire_min": 30, "max_hold_min": 120, "partial_pct": 50,
            "min_confluences": 3, "buffer_ticks": 2, "displacement_k": 1.5, "counter_trend": "skip",
            "chop_check": True, "max_poke_atr": 0.1, "mss_within_min": 45, "fee_pct": 0.003,
            "slippage_pct": 0.05, "max_cost_r": 0.25,
            "min_rr": {"ict2022": 2.0, "tjr": 1.5, "werlein": 2.0, "powell10": 3.0},
            "tp1_min_r": {"ict2022": 0.8, "tjr": 1.0, "werlein": 0.8, "powell10": 1.0}}


def settings(cfg=None):
    """DEFAULTS, then the config's "models_settings" keys."""
    s = dict(DEFAULTS)
    s["min_rr"] = dict(DEFAULTS["min_rr"])
    s["tp1_min_r"] = dict(DEFAULTS["tp1_min_r"])
    for k, v in ((cfg or {}).get("models_settings") or {}).items():
        if k in ("min_rr", "tp1_min_r") and isinstance(v, dict):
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

def static_below(c):
    """Sell-side liquidity from the day map: (price, name)."""
    lv = c["map"]["levels"]
    out = [(lv[k], n) for k, n in (("PDL", "yesterday's low"), ("PML", "the pre-market low"),
                                   ("PWL", "last week's low"), ("3DL", "the 3-day low")) if k in lv]
    for p, name in c["map"]["draws"]["below"][:3]:
        out.append((p, name))
    return out


def static_above(c):
    """Buy-side liquidity and imbalances above from the day map: (price, name)."""
    lv = c["map"]["levels"]
    out = [(lv[k], n) for k, n in (("PDH", "yesterday's high"), ("PMH", "the pre-market high"),
                                   ("PWH", "last week's high"), ("3DH", "the 3-day high")) if k in lv]
    for p, name in c["map"]["draws"]["above"][:4]:
        out.append((p, name))
    return out


def targets_above(c, i, entry):
    """Everything above `entry` that price is drawn to, known at bar i: the map's highs and draws,
    today's intraday swing highs no one has traded through, today's high so far, and the un-wicked key
    opens (Powell: an untouched open is a target). Nearest first. -> [(price, name)]"""
    bars = c["bars"]
    out = [(p, n) for p, n in static_above(c) if p > entry]
    hi_so_far = max(b["h"] for b in bars[:i + 1])
    for s in c["swings"]:
        if s["side"] == "high" and s["i"] + 1 <= i and s["price"] > entry:
            if all(b["h"] <= s["price"] for b in bars[s["i"] + 1:i + 1]):
                out.append((s["price"], "the %s swing high" % cl(c, start_hm(c, s["i"]))))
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


def pick_targets(c, model, i, entry, stop, st, leg=None):
    """TP1 (internal liquidity, a partial) and the final target (external liquidity) for a long.
    -> (tp1, tp1_name, target, target_name) or None when nothing pays the model's minimum."""
    risk = entry - stop
    if risk <= 0:
        return None
    lv = targets_above(c, i, entry)
    tp1_min = entry + float(st["tp1_min_r"].get(model, 1.0)) * risk
    fin_min = entry + float(st["min_rr"].get(model, 2.0)) * risk
    tp1 = next(((p, n) for p, n in lv if p >= tp1_min), None)
    fin = next(((p, n) for p, n in lv if p >= fin_min), None)
    if fin is None and leg:
        proj = I.fib(leg[0], leg[1], -1.0)          # ICT Ep8: no liquidity to the left: -1 standard deviation
        if proj >= fin_min:
            fin = (proj, "the -1 standard deviation of the leg (ICT Ep8)")
    if fin is None:
        return None
    if tp1 is None or tp1[0] >= fin[0]:
        tp1 = None
    return (tp1[0] if tp1 else None, tp1[1] if tp1 else None, fin[0], fin[1])


# ---------------------------------------------------------------- shared checks

def confirm_ok(c, model, ci, st):
    """Time rules for a setup confirmed at bar ci: the model's window, never at lunch (ICT Ep16), never
    inside a news blackout (TJR D19), no AM after an exhausted overnight (ICT Ep9). -> reason or None."""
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
    if w == st["am_window"] and (c.get("market") or {}).get("skip_am"):
        return "overnight exhaustion: the AM is skipped (ICT Ep9)"
    if news and not news.get("am", True) and w != st["pm_window"]:
        return "no AM session today"
    if news and not news.get("pm", True) and w == st["pm_window"]:
        return "no PM session today"
    return None


def expire_index(c, model, ci, st):
    """The last bar an unfilled limit stays live: expire_min after it goes live, and never past the end
    of its window (the PM limit also stops at no_entries_after)."""
    step = c["step"]
    live = ci + 1 + max(1, int(round(float(st["lead_min"]) / step)))
    end = live + max(1, int(round(float(st["expire_min"]) / step))) - 1
    w = window_of(model, hm(c, ci), st) or st["am_window"]
    stop_t = min(_win(w)[1], st["no_entries_after"])
    last = index_at(c, stop_t) - 1
    return min(end, max(live, last)) if last >= live else live - 1


def common_confluences(c, entry, raid_names=None):
    """The confluences every model can claim (ICT: time first; the draw; the opens; news)."""
    out = []
    b = c.get("bias") or {}
    if b.get("bias") == "bullish":
        out.append("daily bias bullish (%s)" % "; ".join(b.get("why", [])[:1]))
    lv = c["map"]["levels"]
    o930 = c["bars"][0]["o"]
    pmo = lv.get("PMO")
    if entry < o930 and (pmo is None or entry < pmo):
        out.append("entry under the %s%s open: discount in the day's PO3 (ICT Ep19)" % (
            cl(c, "09:30"), " and pre-market" if pmo is not None else ""))
    news = c.get("news") or {}
    if news.get("news_day"):
        out.append("a Red/Orange news day (ICT Ep40)")
    if c.get("catalyst"):
        out.append("a stock in play: %s" % c["catalyst"])
    return out


def bias_check(c, st):
    """-> (allowed, size factor, note). TJR D34/D44 skip counter-daily trades; ICT Ep7 cuts their size."""
    b = (c.get("bias") or {}).get("bias")
    if b != "bearish":
        return True, 1.0, None
    if st["counter_trend"] == "half":
        return True, 0.5, "counter-trend: the daily bias is bearish, half size (ICT Ep7)"
    return False, 0.0, "the daily bias is bearish: a long is counter-trend (TJR D44: skip it)"


def chop_check(c, ci, st):
    if not st["chop_check"]:
        return None
    look = max(6, int(30 / c["step"]))
    flag, info = I.choppy(c["bars"], ci - look, ci)
    if flag:
        return "a messy chart (efficiency %.2f, overlap %.0f%%): the Rattlesnake Rule, back away (ICT Ep19)" % (
            info["efficiency"], info["overlap"] * 100)
    if I.disrespected(c["bars"], max(0, ci - look), ci) >= 2:
        return "FVGs disrespected and regained: close the laptop (Powell)"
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


def make(c, model, variant, ci, entry, stop, tps, conf, st, extra=None):
    """A setup dict (entry, stop, targets, times, confluences), or None when it fails a rule.
    extra: anything the model wants kept (the leg, the raid ...)."""
    tick = I.tick(entry)
    entry = round(round(entry / tick) * tick, 4)
    stop = round(round(stop / tick) * tick, 4)
    if stop >= entry:
        return None
    tp1, tp1_name, target, target_name = tps
    risk = entry - stop
    step = c["step"]
    lead = max(1, int(round(float(st["lead_min"]) / step)))
    ex = expire_index(c, model, ci, st)
    s = {"model": model, "name": NAMES[model], "variant": variant, "symbol": c["symbol"],
         "date": c["day"].isoformat(), "side": "long", "order": "limit", "confirm_i": ci,
         "confirm_t": c["bars"][ci]["t"] + 60 * step, "confirm_hm": hm(c, ci), "lead_bars": lead,
         "live_i": ci + 1 + lead, "expire_i": ex, "entry": entry, "stop": stop,
         "tp1": round(tp1, 4) if tp1 else None, "tp1_label": tp1_name, "target": round(target, 4),
         "target_label": target_name, "risk": round(risk, 4), "rr": round((target - entry) / risk, 2),
         "rr_tp1": round((tp1 - entry) / risk, 2) if tp1 else None, "confluences": conf,
         "size": 1.0, "notes": [], "step": step}
    s.update(extra or {})
    s["live_hm"] = start_hm(c, s["live_i"]) if s["live_i"] < len(c["bars"]) else \
        (I.et(c["bars"][-1]) + datetime.timedelta(minutes=step * (s["live_i"] - len(c["bars"]) + 1))).strftime("%H:%M")
    s["expire_hm"] = (I.et(c["bars"][0]) + datetime.timedelta(minutes=step * (ex + 1))).strftime("%H:%M")
    n = len(conf)
    s["grade"] = "A+" if n >= 6 else "A" if n >= 5 else "B" if n >= 4 else "C" if n >= 3 else "-"
    why = None
    cost_r = entry * (float(st["slippage_pct"]) + float(st["fee_pct"])) / 100.0 * 2 / risk
    s["cost_r"] = round(cost_r, 3)
    if n < int(st["min_confluences"]):
        why = "%d confluences, under %d (Powell)" % (n, int(st["min_confluences"]))
    elif s["rr"] < float(st["min_rr"].get(model, 2)):
        why = "reward-to-risk 1:%.1f under 1:%g" % (s["rr"], float(st["min_rr"].get(model, 2)))
    elif st.get("max_cost_r") and cost_r > float(st["max_cost_r"]):
        why = ("a stop too tight for a stock's costs: the spread, slippage and fees would cost %.2fR, over %gR "
               "(ICT Ep24: every trade starts underwater)" % (cost_r, float(st["max_cost_r"])))
    if why is None:
        why = confirm_ok(c, model, ci, st)
    if why is None and s["expire_i"] < s["live_i"]:
        why = "no time: the limit would go live at %s, when its window or the last entry time has passed" % s["live_hm"]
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


# ---------------------------------------------------------------- raids

def raids(c, st, upto, side="low"):
    """Every sell-side raid of the day through bar `upto`, in order: a candle trades under a level no
    one had traded under since it formed (the map's lows, today's confirmed swing lows, the opening
    range low) and closes back above it within two candles (a SWEEP; a run does not count).
    -> [{"i", "back_i", "extreme", "levels": [(price, name)]}]"""
    bars = c["bars"]
    atr_d = c.get("atr_d") or I.atr(bars)
    poke = max(2 * I.tick(bars[0]["c"]), float(st["max_poke_atr"]) * atr_d)
    open_lv = []
    run_low = bars[0]["l"]
    for p, n in static_below(c):
        if p < run_low:
            open_lv.append((p, n))
    swings = c["swings"]
    out = []
    n_or = max(1, int(5 / c["step"]))
    for i in range(1, upto + 1):
        # a swing low is known once the candle after it has closed: it joins the pool then
        for s in swings:
            if s["side"] == "low" and s["i"] + 1 == i - 1:
                open_lv.append((s["price"], "the %s swing low" % cl(c, start_hm(c, s["i"]))))
        if i == n_or:
            open_lv.append((min(b["l"] for b in bars[:n_or]), "the opening-range low"))
        b = bars[i]
        taken = [(p, n) for p, n in open_lv if b["l"] < p]
        if not taken:
            continue
        open_lv = [(p, n) for p, n in open_lv if b["l"] >= p]
        swept = []
        for p, n in sorted(taken):
            r = I.sweep_or_run(bars[:upto + 1], i, p, "low", within=2, max_poke=poke)
            if r and r["kind"] == "sweep":
                swept.append((p, n, r))
        if swept:
            r = swept[0][2]
            out.append({"i": i, "back_i": r["back_i"], "extreme": r["extreme"],
                        "levels": [(p, n) for p, n, _ in swept]})
    return out


# ---------------------------------------------------------------- ICT 2022

def ict2022(c, st, upto):
    bars = c["bars"]
    out, busy_until = [], -1
    within = max(2, int(float(st["mss_within_min"]) / c["step"]))
    for r in raids(c, st, upto):
        if r["i"] <= busy_until:
            continue
        sth = None
        for s in reversed(c["swings"]):
            if s["side"] == "high" and s["i"] < r["i"]:
                sth = s
                break
        if not sth:
            continue
        low = r["extreme"]
        for j in range(r["back_i"] + 1 if r["back_i"] is not None else r["i"] + 1, min(upto, r["i"] + within) + 1):
            if bars[j]["l"] < low:
                break                                     # a new low: the sweep failed
            if bars[j]["c"] <= sth["price"]:
                continue
            # the structure shift: a close above the nearest short-term high. Now the displacement and its FVG.
            if not any(I.displaced(bars, k, st["displacement_k"]) for k in range(r["i"], j + 1)):
                break                                     # a slow poke: no trade (ICT Ep5, Ep24)
            gaps = [f for f in I.fvgs(bars, r["i"] + 2, min(upto, j + 1)) if f["side"] == "bull"]
            if not gaps:
                break
            ci = max(j, max(f["i"] for f in gaps))
            hi = max(b["h"] for b in bars[r["i"]:ci + 1])
            eq = (low + hi) / 2.0
            ok = [f for f in gaps if f["bottom"] <= eq and fvg_alive(f, bars, ci)]
            if not ok:
                break                                     # every gap is in premium: no entry above 50%
            f = max(ok, key=lambda x: x["top"])           # the closest gap that reaches the discount
            tick = I.tick(f["top"])
            entry = min(f["top"] - tick, eq)
            if entry < f["bottom"]:
                entry = f["bottom"]
            stop = low - st["buffer_ticks"] * tick
            tps = pick_targets(c, "ict2022", ci, entry, stop, st, leg=(low, hi))
            if not tps:
                break
            conf = ["liquidity raid: %s" % ", ".join(n for _, n in r["levels"]),
                    "displacement broke the %s short-term high %.2f (MSS)" % (cl(c, start_hm(c, sth["i"])), sth["price"]),
                    "entry in the FVG %.2f-%.2f" % (f["bottom"], f["top"]),
                    "entry at or under 50%% (%.2f) of the leg: discount (ICT Ep25)" % eq]
            rt = I.retrace(low, hi, entry)
            if 0.62 <= rt <= 0.79:
                conf.append("entry inside the OTE 62-79%% (%.0f%%)" % (rt * 100))
            d = next(k for k in range(r["i"], j + 1) if I.displaced(bars, k, st["displacement_k"]))
            ob = I.order_block(bars, d, "bull")
            if ob and ob["low"] <= f["top"] and ob["high"] >= f["bottom"]:
                conf.append("the FVG overlaps the order block %.2f-%.2f (ICT Ep13, Ep41)" % (ob["low"], ob["high"]))
            sm = smt_with_index(c, max(0, r["i"] - int(15 / c["step"])), r["i"] - 1, min(upto, r["i"] + 2))
            if sm and sm["diverged"]:
                conf.append("SMT with %s: the %s held its low (ICT Ep7)" % (c.get("index_sym"), sm["stronger"]))
            conf += common_confluences(c, entry)
            s = make(c, "ict2022", "liquidity raid", ci, entry, stop, tps, conf, st,
                     {"leg": (low, hi), "raid_i": r["i"], "mss_i": j, "fvg": (f["bottom"], f["top"])})
            if s:
                out.append(s)
                busy_until = s["expire_i"] if not s["why_not"] else ci
            break
    return out


def fvg_alive(f, bars, upto):
    return I.fvg_life(f, bars, upto)["inverted"] is None


# ---------------------------------------------------------------- TJR

def tjr(c, st, upto):
    bars = c["bars"]
    step = c["step"]
    k5 = max(1, int(5 / step))                       # 1-minute bars per 5-minute bar
    b5 = I.aggregate(bars[:upto + 1], 5) if step < 5 else bars[:upto + 1]
    sw5 = I.swings(b5)
    out, busy_until = [], -1
    for r in raids(c, st, upto):
        if r["i"] <= busy_until:
            continue
        r5 = r["i"] // k5                             # the 5-minute bar of the sweep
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
        ci = min(upto, (j5 + 1) * k5 - 1)             # the last 1-minute bar of that 5-minute bar
        if ci > upto or ci <= r["i"]:
            continue
        hi = max(b["h"] for b in bars[r["i"]:ci + 1])
        eq = (low + hi) / 2.0
        zones = []
        ob = I.order_block(bars, min(ci, r["i"] + 2), "bull")
        if ob and ob["first"] >= max(0, r["i"] - 10) and ob["open"] <= eq:
            zones.append(("OB", ob["open"], ob["low"]))
        gaps = [f for f in I.fvgs(bars, r["i"] + 2, ci) if f["side"] == "bull" and f["bottom"] <= eq and
                fvg_alive(f, bars, ci)]
        if gaps:
            f = max(gaps, key=lambda x: x["top"])
            zones.append(("FVG", min(f["top"] - I.tick(f["top"]), eq), f["bottom"]))
        if not zones:
            continue                                  # D48: no pure 50% trade without a fresh close back above it
        name, entry, zone_low = zones[0]               # D20: the OB first, then the FVG
        model_no = 4 if len(zones) == 2 else (2 if name == "OB" else 3)
        tick = I.tick(entry)
        stop = low - st["buffer_ticks"] * tick
        tps = pick_targets(c, "tjr", ci, entry, stop, st, leg=(low, hi))
        variant = "model %d (sweep + %s%s)" % (model_no, kind, {2: " + OB", 3: " + FVG", 4: " + OB/FVG + 50%"}[model_no])
        if not tps:                                   # D38: the OB/FVG stop when the sweep ruins the reward
            stop = zone_low - st["buffer_ticks"] * tick
            tps = pick_targets(c, "tjr", ci, entry, stop, st, leg=(low, hi))
            if not tps:
                continue
            variant += ", stop under the %s (D38)" % name
        conf = ["sweep of %s" % ", ".join(n for _, n in r["levels"]),
                ("a 5-minute body close above %.2f (BOS, D6)" % lvl) if kind == "BOS" else
                ("a 5-minute iFVG: a close through the bearish gap at %.2f (TJR #2)" % lvl),
                "retracement into the %s (D20: OB, then FVG, then 50%%)" % name,
                "entry in discount, at or under 50%% (%.2f) of the leg (D26, D28)" % eq]
        if len(zones) == 2:
            conf.append("the OB and the FVG both sit in discount (model 4)")
        conf += common_confluences(c, entry)
        s = make(c, "tjr", variant, ci, entry, stop, tps, conf, st,
                 {"leg": (low, hi), "raid_i": r["i"], "mss_i": ci})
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
        done = None
        for j in range(li + 1, min(upto, li + int(30 / c["step"])) + 1):
            if bars[j]["l"] < low:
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
        if tps and tps[2] > sd2 >= entry + float(st["min_rr"]["werlein"]) * (entry - stop):
            tps = (tps[0] if tps[0] and tps[0] < sd2 else None, tps[1] if tps[0] and tps[0] < sd2 else None,
                   sd2, "the -2.0 standard deviation of the manipulation leg (Werlein: exit there)")
        if not tps:
            k = ci + 1
            continue
        conf = ["SMT: the stock held its low while %s took its own (%s; buy the stronger)" % (
                    c.get("index_sym"), "hidden SMT on bodies" if hid else "wicks"),
                ("CISD: a displacement close above %.2f, the open of the down run (Werlein)" % cis["level"])
                if kind == "CISD" else ("iFVG: a close through the bearish gap at %.2f" % lvl),
                "stop at the protected swing %.2f" % low]
        rs = [r for r in raids(c, st, ci) if li - 3 <= r["i"] <= li + 1]
        if rs:
            conf.append("sweep of %s" % ", ".join(n for _, n in rs[0]["levels"]))
        b5 = I.aggregate(bars[:ci + 1], 5) if c["step"] < 5 else None
        if b5 and len(b5) > 3:
            c5 = I.cisd(b5, len(b5) - 2, "bull")
            if c5 and b5[-1]["c"] > c5["level"]:
                conf.append("the CISD holds on the 5-minute chart too")
        drives = I.three_drives(I.swings(bars[:li + 2]), "low", max(I.tick(low) * 3, 0.001 * low))
        if drives:
            conf.append("three taps of the internal low without displacement (Werlein)")
        conf += common_confluences(c, entry)
        s = make(c, "werlein", kind, ci, entry, stop, tps, conf, st,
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
                conf = ["a fall straight from the %s open %.2f with no upper wick: 90-95%% return to it" % (
                            cl(c, "10:00"), o10),
                        "a bullish rejection block at the low %.2f (Powell)" % lowest]
                if swept:
                    conf.append("the block swept %s" % ", ".join(swept))
                conf += common_confluences(c, entry)
                s = make(c, "powell10", "no-wick 10 AM open", k, entry, stop,
                         (None, None, o10, "the untouched %s open (Powell's no-wick rule)" % cl(c, "10:00")), conf, st,
                         {"leg": (lowest, o10), "raid_i": li, "mss_i": k, "open_10": o10})
                if s:
                    out.append(s)
        if k < i10 + 1 or o10 - lowest < min_push:
            continue
        if not (b["c"] > o10 and bars[k - 1]["c"] > o10 and k - 1 > li):
            continue
        if high_before_low - o10 > max(tick * 2, (o10 - lowest) * 0.25):
            return out                                # the first push went UP first: not the pattern
        pd = []
        for p, n in static_below(c) + [(bars[0]["o"], "the %s open" % cl(c, "09:30"))]:
            if lowest <= p <= o10:
                pd.append(n)
        gaps = [f for f in I.fvgs(bars, 2, li) if f["side"] == "bull" and f["bottom"] <= o10 and lowest <= f["top"]]
        if gaps:
            pd.append("a bullish FVG %.2f-%.2f" % (gaps[-1]["bottom"], gaps[-1]["top"]))
        if not pd:
            return out                                # no PD array under the push: no manipulation into anything
        entry = o10 + tick
        stop = lowest - st["buffer_ticks"] * tick
        hi = max(x["h"] for x in bars[li:k + 1])
        tps = pick_targets(c, "powell10", k, entry, stop, st, leg=(lowest, hi))
        if not tps:
            return out
        leg = I.unbalanced_leg(bars, li, "bull", k)
        conf = ["the %s open %.2f: the first push under it took %.2f (manipulation)" % (cl(c, "10:00"), o10, lowest),
                "the push tapped %s (a PD array)" % ", ".join(pd),
                "two 1-minute closes back above the 10 AM open (distribution)"]
        rt = I.retrace(leg["origin"], leg["end"], entry)
        if 0.5 <= rt <= 0.79:
            conf.append("the 10 AM open sits at %.0f%% of the unbalanced leg (0.50-0.79)" % (rt * 100))
        if I.rejection_block(bars[li], "bull"):
            conf.append("a bullish rejection block at the low")
        conf += common_confluences(c, entry)
        s = make(c, "powell10", "10 AM open", k, entry, stop, tps, conf, st,
                 {"leg": (lowest, hi), "raid_i": li, "mss_i": k, "open_10": o10})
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
    return out


# ---------------------------------------------------------------- playing a setup out

def walk(s, bars, st, flat_i=None):
    """A limit setup on the day's bars, managed the guide's way, with every event on the way. Conservative
    where a bar cannot say what came first: a bar that reaches the stop counts the stop; a bar that
    reaches the first target before the limit filled cancels it (never chase).
    -> (result, events)
    result: {"status", "R", "fill_i", "exit_i", "exit", "tp1_hit", "mae_r", "wait_min", "held_min", "reason",
             "fill_hm", "exit_hm"}
    status: late (touched during the heads-up), missed (ran to the target first), no fill (expired),
    win, loss, be (stopped at breakeven or better), tp1 + be, flat (out at flat_by), time (out after
    max_hold_min), open / pending (the day is not over).
    events: [{"kind", "at", "i", "price", "stop"}], "at" = how many bars must have closed before it is
    known (a time event: the bar boundary it rings at). kinds: late, missed, place, cancel-warn, no fill,
    fill, tp1, lad50, lad75, stop, be, target, hold-warn, time, flat-warn, flat. Bars past the last one
    given do not exist yet: a live day gets only the events it can know."""
    step = s.get("step") or 1
    entry, stop0, tp1, target = s["entry"], s["stop"], s.get("tp1"), s["target"]
    risk = entry - stop0
    first_t = tp1 or target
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
           "mae_r": None, "wait_min": None, "held_min": None, "reason": None, "fill_hm": None, "exit_hm": None}
    for k in range(s["confirm_i"] + 1, min(s["live_i"], end + 1)):
        if bars[k]["l"] <= entry:
            res.update(status="late", reason="the price came back to %.2f during the %d-minute heads-up: skipped, "
                                             "never chased" % (entry, int(st["lead_min"])))
            add("late", k + 1, k, entry)
            return res, ev
        if bars[k]["h"] >= first_t:
            res.update(status="missed", reason="it ran to the target before the limit was live")
            add("missed", k + 1, k, first_t)
            return res, ev
    add("place", s["live_i"], s["live_i"], entry)
    fill = None
    for k in range(s["live_i"], min(s["expire_i"], end) + 1):
        b = bars[k]
        if b["l"] <= entry:                     # a bar that reaches the stop reached the limit first
            fill = k
            break
        if b["h"] >= first_t:
            res.update(status="missed", reason="it ran to the target before coming back to the limit")
            add("missed", k + 1, k, first_t)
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
    cost_r = entry * (float(st["slippage_pct"]) + float(st["fee_pct"])) / 100.0 * 2 / risk
    part = float(st["partial_pct"]) / 100.0 if tp1 else 0.0
    max_hold = max(1, int(float(st["max_hold_min"]) / step))
    stop_cur, pos, realized, lowest = stop0, 1.0, 0.0, entry
    lad50 = lad75 = False
    status, out_px, out_i = None, None, None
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
            if b["h"] < target:
                add("tp1", k + 1, k, tp1, max(stop_cur, entry))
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
        res["R"] = round(realized + pos * (bars[end]["c"] - entry) / risk - cost_r, 3)
        res["mae_r"] = round((entry - lowest) / risk, 2)
        return res, ev
    if status == "be" and res["tp1_hit"]:
        status = "tp1 + be"
    res.update(status=status, exit=round(out_px, 4), exit_i=out_i, exit_hm=hm_of(out_i, close=True))
    res["R"] = round(realized + pos * (out_px - entry) / risk - cost_r, 3)
    res["mae_r"] = round((entry - lowest) / risk, 2)
    res["held_min"] = (out_i - fill + 1) * step
    add({"loss": "stop", "be": "be", "tp1 + be": "be", "win": "target", "time": "time", "flat": "flat"}[status],
        out_i + 1, out_i, out_px)
    return res, ev


def simulate(s, bars, st, flat_i=None):
    """walk() without the events. -> the result dict."""
    return walk(s, bars, st, flat_i)[0]


# ---------------------------------------------------------------- tickets and their alerts

def plan_of(s, st):
    """The plan nasdaq-budget sizes and nasdaq-alerts reads, for a setup's limit order."""
    hold = int(st["max_hold_min"])
    return {"created_by": "nasdaq-data models.py", "symbol": s["symbol"], "side": "buy", "date": s["date"],
            "setup": "%s: %s" % (s["name"], s["variant"]), "model": s["model"], "order_type": "limit",
            "entry": s["entry"], "stop": s["stop"], "target": s["target"], "tp1": s.get("tp1"),
            "partial_pct": int(st["partial_pct"]) if s.get("tp1") else 0,
            "stop_label": "under the swept low" if s["model"] != "werlein" else "the protected SMT swing",
            "target_label": s.get("target_label") or "", "tp1_label": s.get("tp1_label") or "",
            "entry_time": s.get("live_hm"), "good_from": s.get("live_hm"), "good_until": s.get("expire_hm"),
            "flat_by": st["flat_by"], "max_hold_min": hold,
            "ladder": {"50": round(s["entry"] + 0.5 * (s["target"] - s["entry"]), 4),
                       "75": round(s["entry"] + 0.75 * (s["target"] - s["entry"]), 4),
                       "stop_at_50": round(s["entry"] - 0.75 * (s["entry"] - s["stop"]), 4)},
            "reward_risk": s["rr"], "risk_per_share": s["risk"], "grade": s.get("grade"),
            "confluences": s.get("confluences") or [], "confirm_hm": s.get("confirm_hm"),
            "note": "A limit order you place yourself at good_from (5 minutes after the setup: the heads-up), "
                    "never before; if the price came back to the entry before then, skip it. Not financial advice."}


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
                "Place the BUY LIMIT%s %s at %s now: bracket stop %s, take-profit %s%s. Cancel it at %s if it has "
                "not filled." % ((" %d" % qty) if qty else "", sym, px(s["entry"]), px(s["stop"]), px(s["target"]),
                                 ("; at %s sell half and move the stop to %s" % (px(s["tp1"]), px(s["entry"])))
                                 if s.get("tp1") else "", clock(s.get("expire_hm"))), True)
    if k == "cancel-warn":
        return ("%s cancel in 5 minutes" % sym, "5-minute warning: if the %s limit at %s has not filled, you cancel it "
                                               "at %s." % (sym, px(s["entry"]), clock(s.get("expire_hm"))), False)
    if k == "no fill":
        return ("CANCEL %s" % sym, "The %s limit at %s did not fill by %s: CANCEL it now (and its bracket)."
                % (sym, px(s["entry"]), clock(s.get("expire_hm"))), True)
    if k == "fill":
        return ("FILLED? %s" % sym, "%s traded at your limit %s: it should have filled. The bracket's stop %s and "
                                    "take-profit %s are live.%s" % (
                                        sym, px(s["entry"]), px(s["stop"]), px(s["target"]),
                                        (" At %s sell half%s and move the stop to %s." % (
                                            px(s["tp1"]), half, px(s["entry"]))) if s.get("tp1") else ""), True)
    if k == "tp1":
        return ("TP1 %s: sell half" % sym, "%s reached the first target %s (%s): sell half%s now and move the stop to "
                                           "breakeven %s (ICT Ep14)." % (sym, px(s["tp1"]), s.get("tp1_label") or
                                                                         "internal liquidity", half, px(s["entry"])),
                True)
    if k == "lad50":
        return ("%s halfway: stop up" % sym, "%s is halfway to the target: move the stop up to %s, 25%% closer (the "
                                             "risk ladder)." % (sym, px(e["stop"])), True)
    if k == "lad75":
        return ("%s 75%%: stop to breakeven" % sym, "%s is 75%% of the way to the target: move the stop to breakeven "
                                                   "%s (the risk ladder)." % (sym, px(s["entry"])), True)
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
