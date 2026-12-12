#!/usr/bin/env python3
"""The daily bias and the day's map: where price is drawn, and the levels the models trade.

  bias(daily)              ICT's three steps (Ep10: framework, the next draw on liquidity,
                           premium/discount), TJR's daily BOS anchor (D34), the weekly read
                           (TJR D4 line chart; ICT Ep2 / Ep40 weekly expansion) and yesterday's
                           close through a daily order block's mean threshold (ICT Ep35)
  three_day(daily)         the 3-day context (ICT checklist 6): Daily Rebalance (Ep25), Purge and
                           Revert (Ep19), Outside Day -> Consolidation Day (Ep32), mid-range chop
                           (Ep7, Ep32), an indecisive daily candle (Ep9)
  day_map(daily, ext, day) the liquidity pools and key opens of the day for one stock
  market(...)              the index context: SPY/QQQ/DIA/IWM bias, the dollar index (rising DXY
                           = risk-off, ICT Ep21), the index futures overnight (ICT Ep9, Powell)

All prices are the stock's own; all times New York (the tools print Cairo with New York in
brackets). Pure functions: no network.
"""

import datetime

import ict as I
import us_data as U


def _line(bars):
    """TJR D4's line-chart hack: closes only (the noise of the wicks removed)."""
    return [{"t": b["t"], "o": b["c"], "h": b["c"], "l": b["c"], "c": b["c"], "v": b.get("v", 0)} for b in bars]


def _intact(level, side, bars_after):
    """A daily level nobody has traded through since: highs for "high", lows for "low"."""
    if side == "high":
        return all(b["h"] <= level for b in bars_after)
    return all(b["l"] >= level for b in bars_after)


def _untouched_below(top, bars_after):
    """A zone under the price that no later candle has traded into."""
    return all(b["l"] > top for b in bars_after)


def _stamp(b, tf):
    """When a bar of the `tf` chart opened: "05-12" on the daily, "05-12 21:30 Cairo (14:30 ET)" on 1H/4H."""
    t = I.et(b)
    if tf == "daily":
        return t.strftime("%m-%d")
    return "%s %s Cairo (%s ET)" % (t.strftime("%m-%d"), U.cairo_hm(t.strftime("%H:%M"), t.date()), t.strftime("%H:%M"))


def draws(daily, price, tf="daily"):
    """The liquidity resting above and below `price` on the daily chart (ICT Ep2): old swing highs
    (buy stops) and lows (sell stops) still untouched, relative equal highs/lows, unfilled daily
    FVGs and unfilled new-week opening gaps (Powell: the strongest draw).
    -> {"above": [(price, name)], "below": [(price, name)], "zones_below": [{"top", "bottom", "name", "kind"}],
        "zones_above": [...]} nearest first. zones_below are the higher-time-frame bullish PD arrays under the
    price that no candle has traded into since they formed: ICT Ep24's second trigger is a tap into one
    (piercing its edge is enough); the reference: "a tap of an HTF bullish FVG/OB/breaker/daily bullish
    RB/50% NWOG". kind: "fvg", "ob" (the down-close candles before the displacement that left a daily
    FVG), "rb" (a daily bullish rejection block that swept a daily low, Powell), "breaker" (ICT Ep37).
    zones_above are the unfilled daily bearish FVGs over the price (ICT Ep38's bias flip reads them).
    tf = "1H" or "4H": the same read on those candles (htf()); their names say so, and the new-week gaps
    (a daily read) are left out."""
    sw = I.swings(daily)
    above, below, zones, zones_up = [], [], [], []
    for s in sw:
        after = daily[s["i"] + 1:]
        if s["side"] == "high" and s["price"] > price and _intact(s["price"], "high", after):
            above.append((s["price"], "%s swing high %s" % (tf, _stamp(daily[s["i"]], tf))))
        if s["side"] == "low" and s["price"] < price and _intact(s["price"], "low", after):
            below.append((s["price"], "%s swing low %s" % (tf, _stamp(daily[s["i"]], tf))))
    tol = max(0.02, price * 0.002)
    for e in I.equal_levels(sw, "high", tol):
        if e["price"] > price:
            above.append((e["price"], "%s equal highs x%d" % (tf, e["count"])))
    for e in I.equal_levels(sw, "low", tol):
        if e["price"] < price:
            below.append((e["price"], "%s equal lows x%d" % (tf, e["count"])))
    gaps = I.fvgs(daily)
    for f in gaps:
        life = I.fvg_life(f, daily)
        if life["filled"] is not None or life["inverted"] is not None:
            continue
        if f["side"] == "bear" and f["bottom"] > price:
            name = "%s bearish FVG %.2f-%.2f" % (tf, f["bottom"], f["top"])
            above.append((f["bottom"], name))
            zones_up.append({"top": f["top"], "bottom": f["bottom"], "name": name, "kind": "fvg"})
        if f["side"] == "bull" and f["top"] < price:
            name = "%s bullish FVG %.2f-%.2f" % (tf, f["bottom"], f["top"])
            below.append((f["top"], name))
            zones.append({"top": f["top"], "bottom": f["bottom"], "name": name, "kind": "fvg"})
    # the other bullish PD arrays of the daily chart, untouched since they formed
    for f in gaps:
        if f["side"] != "bull":
            continue
        ob = I.order_block(daily, f["c1"], "bull")
        if ob and ob["high"] < price and _untouched_below(ob["high"], daily[f["i"] + 1:]):
            zones.append({"top": ob["high"], "bottom": ob["low"], "kind": "ob",
                          "name": "%s bullish order block %.2f-%.2f (%s)" % (
                              tf, ob["low"], ob["high"], _stamp(daily[ob["first"]], tf))})
    for k in range(1, len(daily)):
        rb = I.rejection_block(daily[k], "bull")
        if not rb or rb["top"] >= price or not _untouched_below(rb["top"], daily[k + 1:]):
            continue
        olds = [s["price"] for s in sw if s["side"] == "low" and s["i"] + 1 < k] + [daily[k - 1]["l"]]
        if any(daily[k]["l"] < p <= daily[k]["c"] for p in olds):     # Powell: valid only when it swept a low
            zones.append({"top": rb["top"], "bottom": rb["bottom"], "kind": "rb",
                          "name": "%s bullish rejection block %.2f-%.2f (%s, Powell)" % (
                              tf, rb["bottom"], rb["top"], _stamp(daily[k], tf))})
    seen_br = set()
    for i in range(len(daily)):
        br = I.breaker(daily, sw, i, "bull")
        if not br or br["i"] in seen_br:
            continue
        seen_br.add(br["i"])
        if br["top"] < price and _untouched_below(br["top"], daily[i + 1:]):
            zones.append({"top": br["top"], "bottom": br["bottom"], "kind": "breaker",
                          "name": "%s bullish breaker %.2f-%.2f (%s, ICT Ep37)" % (
                              tf, br["bottom"], br["top"], _stamp(daily[br["i"]], tf))})
    seen_mb = set()
    for i in range(len(daily)):
        mb = I.mitigation_block(daily, sw, i, "bull")
        if not mb or mb["i"] in seen_mb:
            continue
        seen_mb.add(mb["i"])
        if mb["top"] < price and _untouched_below(mb["top"], daily[i + 1:]):
            zones.append({"top": mb["top"], "bottom": mb["bottom"], "kind": "mitigation",
                          "name": "%s bullish mitigation block %.2f-%.2f (%s, ICT Ep16)" % (
                              tf, mb["bottom"], mb["top"], _stamp(daily[mb["i"]], tf))})
    # ICT Ep16: a broken old high is support only with an overlapping imbalance and a draw above it
    if above:
        for z in zones:
            if z["kind"] != "fvg":
                continue
            olds = [s for s in sw if s["side"] == "high" and z["bottom"] <= s["price"] <= z["top"] and
                    any(b["c"] > s["price"] for b in daily[s["i"] + 1:])]
            if olds:
                z["kind"] = "fvg+old high"
                z["name"] += (" holding the broken old high %.2f (ICT Ep16: an old high is support with an "
                              "overlapping imbalance and a draw above)" % olds[-1]["price"])
    # unfilled new-week opening gaps (Powell: the strongest draw; ~90% fill the same week)
    for g in (I.opening_gaps(daily)["nwog"] if tf == "daily" else []):
        k0 = next((k for k, b in enumerate(daily) if I.et(b).date().isoformat() >= g["date"]), None)
        if k0 is None:
            continue
        seg = daily[k0:]
        if daily[k0]["o"] >= g["top"]:            # a gap up: filled once a low reaches Friday's close
            filled = any(b["l"] <= g["bottom"] for b in seg)
        else:                                     # a gap down: filled once a high reaches Friday's close
            filled = any(b["h"] >= g["top"] for b in seg)
        if filled:
            continue
        if g["bottom"] > price:
            above.append((g["bottom"], "the unfilled new-week opening gap %.2f-%.2f (%s; Powell: the strongest draw)"
                          % (g["bottom"], g["top"], g["date"])))
        elif g["top"] < price:
            below.append((g["top"], "the unfilled new-week opening gap %.2f-%.2f (%s)" % (
                g["bottom"], g["top"], g["date"])))
    above.sort(key=lambda x: x[0])
    below.sort(key=lambda x: -x[0])
    uniq = {}
    for z in zones:
        uniq.setdefault((round(z["top"], 4), round(z["bottom"], 4)), z)
    zones = sorted(uniq.values(), key=lambda z: -z["top"])
    zones_up.sort(key=lambda z: z["bottom"])
    return {"above": above, "below": below, "zones_below": zones, "zones_above": zones_up}


def bodies_on(daily, dates):
    """The daily bars with the wicks of `dates` cut to their bodies (ICT Ep40: the FOMC whipsaw wicks are
    ignored when the range is anchored)."""
    if not dates:
        return daily
    ds = set(str(d) for d in dates)
    out = []
    for b in daily:
        if I.et(b).date().isoformat() in ds:
            b = dict(b, h=I.body_top(b), l=I.body_bot(b))
        out.append(b)
    return out


def ob_through(daily, look=3):
    """ICT Ep35: a daily candle through a bearish order block's mean threshold means strength (and through a
    bullish one's, weakness). Yesterday's candle against the order blocks of the last `look` daily swing highs
    and lows: a block that worked (a later close beyond its far side) and that no close had gone through since,
    crossed by yesterday's close (opened, or the day before closed, on the other side of its 50%).
    -> {"dir": "up"|"down", "mean", "low", "high", "date", "text"} or None (none, or both ways)"""
    if len(daily) < 6:
        return None
    y, prior = daily[-1], daily[:-1]
    sw = I.swings(prior)
    found = []
    for side, want in (("bear", "high"), ("bull", "low")):
        for s in [x for x in sw if x["side"] == want][-look:][::-1]:
            ob = I.order_block(prior, s["i"], side)
            if not ob:
                continue
            after = prior[ob["last"] + 1:]
            m = ob["mean"]
            if side == "bear":
                worked = any(b["c"] < ob["low"] for b in after)
                held = all(b["c"] <= m for b in after)
                crossed = y["c"] > m and (y["o"] <= m or prior[-1]["c"] <= m)
            else:
                worked = any(b["c"] > ob["high"] for b in after)
                held = all(b["c"] >= m for b in after)
                crossed = y["c"] < m and (y["o"] >= m or prior[-1]["c"] >= m)
            if worked and held and crossed:
                d = I.et(prior[ob["first"]]).date().isoformat()
                found.append({"dir": "up" if side == "bear" else "down", "mean": m, "low": ob["low"],
                              "high": ob["high"], "date": d,
                              "text": "yesterday closed %s the mean threshold %.2f of the daily %s order block "
                                      "%.2f-%.2f (%s): %s (ICT Ep35)" % (
                                          "above" if side == "bear" else "under", m,
                                          "bearish" if side == "bear" else "bullish", ob["low"], ob["high"], d,
                                          "strength" if side == "bear" else "weakness")})
                break
    if len(set(f["dir"] for f in found)) != 1:
        return None
    return found[0]


def bias(daily, price=None, whipsaw=None):
    """The daily bias of one chart from its daily bars (the days BEFORE today, oldest first). whipsaw = the
    FOMC decision dates: their wicks are left out of the dealing range (ICT Ep40: ignore FOMC whipsaw wicks).
    -> {"bias": "bullish"|"bearish"|"neutral", "score", "why": [...], "weekly", "daily_bos",
        "framework", "ob_through" (ICT Ep35, ob_through()), "dol": (price, name) or None, "zone", "dealing_range"}"""
    out = {"bias": "neutral", "score": 0.0, "why": [], "weekly": "range", "daily_bos": None,
           "framework": None, "ob_through": None, "dol": None, "zone": None, "dealing_range": None}
    if len(daily) < 10:
        out["why"].append("fewer than 10 daily bars: no bias")
        return out
    price = daily[-1]["c"] if price is None else price
    score = 0.0
    # the weekly read: the line chart's structure
    wk = I.weekly(daily)
    wt = I.trend(I.swings(_line(wk))) if len(wk) >= 5 else "range"
    out["weekly"] = wt
    if wt != "range":
        score += 1 if wt == "up" else -1
        out["why"].append("weekly closes make %s (TJR D4)" % ("higher highs and lows" if wt == "up"
                                                                else "lower lows and highs"))
    # the daily BOS anchor (TJR D34): the last close beyond a daily swing
    last = None
    for b in I.breaks(daily):
        last = b
    if last:
        out["daily_bos"] = {"dir": last["dir"], "level": last["level"],
                            "date": I.et(daily[last["i"]]).date().isoformat()}
        score += 1 if last["dir"] == "up" else -1
        out["why"].append("the last daily break of structure was %s through %.2f on %s (TJR D34)" % (
            "UP" if last["dir"] == "up" else "DOWN", last["level"], out["daily_bos"]["date"]))
    # ICT step 1, the framework: what yesterday did at the old highs and lows
    y, prior = daily[-1], daily[:-1]
    psw = I.swings(prior)
    lows = [s["price"] for s in psw if s["side"] == "low"][-3:] + [prior[-1]["l"]]
    highs = [s["price"] for s in psw if s["side"] == "high"][-3:] + [prior[-1]["h"]]
    took_low = [x for x in lows if y["l"] < x <= y["c"]]
    took_high = [x for x in highs if y["h"] > x >= y["c"]]
    if took_low and not took_high:
        out["framework"] = "yesterday swept sell stops under %.2f and closed back above (ICT Ep10)" % min(took_low)
        score += 1
    elif took_high and not took_low:
        out["framework"] = "yesterday swept buy stops over %.2f and closed back under (ICT Ep10)" % max(took_high)
        score -= 1
    if out["framework"]:
        out["why"].append(out["framework"])
    # ICT Ep35: yesterday's candle through an order block's mean threshold
    obt = ob_through(daily)
    out["ob_through"] = obt
    if obt:
        score += 0.5 if obt["dir"] == "up" else -0.5
        out["why"].append(obt["text"])
    # ICT step 2, the next draw on liquidity
    d = draws(daily, price)
    up_d, dn_d = (d["above"][0] if d["above"] else None), (d["below"][0] if d["below"] else None)
    if score > 0 and up_d:
        out["dol"] = up_d
    elif score < 0 and dn_d:
        out["dol"] = dn_d
    elif up_d and dn_d:
        out["dol"] = up_d if (up_d[0] - price) <= (price - dn_d[0]) else dn_d
    else:
        out["dol"] = up_d or dn_d
    if out["dol"]:
        out["why"].append("the draw on liquidity: %s at %.2f (ICT Ep2: never pick tops or bottoms)" % (
            out["dol"][1], out["dol"][0]))
    # ICT step 3, premium or discount of the daily dealing range (an FOMC day counts by its body)
    rd = bodies_on(daily, whipsaw)
    hs = [s for s in I.swings(rd[:-1]) + I.swings(rd) if s["side"] == "high"]
    ls = [s for s in I.swings(rd[:-1]) + I.swings(rd) if s["side"] == "low"]
    if hs and ls:
        hi = max(s["price"] for s in hs[-2:])
        lo = min(s["price"] for s in ls[-2:])
        if hi > lo:
            pd = I.premium_discount(lo, hi, price)
            out["zone"], out["dealing_range"] = pd["zone"], (lo, hi, pd["eq"])
            if pd["zone"] == "discount":
                score += 0.5
            elif pd["zone"] == "premium":
                score -= 0.5
            out["why"].append("price is in the %s of the daily range %.2f-%.2f (%.0f%%; ICT Ep2)" % (
                pd["zone"], lo, hi, pd["pct"]))
    out["score"] = score
    out["bias"] = "bullish" if score >= 1.5 else "bearish" if score <= -1.5 else "neutral"
    if out["bias"] == "bearish":
        out["why"].append("dual mindset (ICT Ep10): with a bearish daily bias up-candles are sells and the open "
                          "gets a Judas swing above it; longs are counter-trend")
    return out



def preopen_grade(b, m=None):
    """TJR D44: grade a chart 30 minutes before the open on its daily bias, and skip chop, conflicting
    time frames and counter-daily trades. m = the day_map(): a 4H against the daily lowers an A to a B
    (TJR D34; his own model skips it: models.bias_check); a muddy 1H chart is skipped (ICT Ep19's Rattlesnake
    rule). -> (grade, why); grade "A", "B" or "skip"."""
    b = b or {}
    snake = rattlesnake(m)
    if snake and b.get("bias") == "bullish":
        return "skip", snake
    if b.get("bias") == "bullish":
        if b.get("weekly") == "down":
            return "skip", "conflicting time frames: a bullish daily inside a falling weekly (TJR D44)"
        h4 = h4_conflict(m)
        if h4:
            return "B", "daily bias bullish, but " + h4
        if b.get("weekly") == "up":
            return "A", "daily bias bullish, the weekly rising with it"
        return "B", "daily bias bullish, the weekly in a range"
    if b.get("bias") == "bearish":
        return "skip", "daily bias bearish: a long is counter-daily (TJR D44)"
    return "skip", "no daily bias: chop (TJR D44; ICT Ep40)"

OUTSIDE_NEAR_ATR = 0.15     # "stops just short" of an old daily low: within this share of the daily ATR (ICT: 1 handle)
OUTSIDE_LOOKBACK = 40       # the old daily lows and highs looked at, sessions


def outside_short_of(daily, atr=None):
    """ICT Ep32: yesterday's Outside Day closed bearish and stopped just short of an old daily low that is still
    untaken (or, mirrored, closed bullish just short of an old daily high): a Consolidation Day next.
    -> ("bearish"|"bullish", the old level, how far short) or None"""
    if len(daily) < 6:
        return None
    d1 = daily[-1]
    atr = atr or I.atr(daily[-15:])
    if not atr:
        return None
    old = daily[-(OUTSIDE_LOOKBACK + 1):-2]
    bear = d1["c"] < d1["o"]
    best = None
    for k in range(1, len(old) - 1):
        b = old[k]
        later = old[k + 1:] + [daily[-2], d1]
        if bear and b["l"] < old[k - 1]["l"] and b["l"] < old[k + 1]["l"] and b["l"] < min(x["l"] for x in later):
            gap = d1["l"] - b["l"]
        elif not bear and b["h"] > old[k - 1]["h"] and b["h"] > old[k + 1]["h"] and \
                b["h"] > max(x["h"] for x in later):
            gap = b["h"] - d1["h"]
        else:
            continue
        if 0 < gap <= OUTSIDE_NEAR_ATR * atr and (best is None or gap < best[2]):
            best = ("bearish" if bear else "bullish", b["l"] if bear else b["h"], gap)
    return best


def three_day(daily, atr=None):
    """ICT's 3-day context from the last three daily bars (oldest first). -> {"flags": [...], "levels": {...}}"""
    out = {"flags": [], "levels": {}}
    if len(daily) < 4:
        return out
    d3, d2, d1 = daily[-3], daily[-2], daily[-1]
    atr = atr or I.atr(daily[-15:])
    out["levels"] = {"three_day_high": max(d3["h"], d2["h"], d1["h"]),
                     "three_day_low": min(d3["l"], d2["l"], d1["l"]),
                     "yesterday_mid": (d1["h"] + d1["l"]) / 2.0}
    if d1["h"] > d2["h"] and d1["l"] < d2["l"]:
        near = outside_short_of(daily, atr)
        if near:
            out["flags"].append({"kind": "outside day", "caution": True, "level": near[1],
                                 "text": "yesterday was a %s Outside Day that stopped %.2f short of the old daily %s "
                                         "%.2f: expect a choppy Consolidation Day; mid-range odds are 50/50 (ICT Ep32)"
                                         % (near[0], near[2], "low" if near[0] == "bearish" else "high", near[1])})
        else:
            out["flags"].append({"kind": "outside day (open)", "caution": False,
                                 "text": "yesterday was an Outside Day (it took both the day before's high and low) "
                                         "that did not stop just short of an old daily level: not ICT's Consolidation "
                                         "Day warning (Ep32)"})
    if I.span(d1) > 0 and I.body(d1) <= 0.25 * I.span(d1):
        out["flags"].append({"kind": "indecisive", "caution": False,
                             "text": "yesterday's daily candle was indecisive: a short retracement, then continuation "
                                     "(ICT Ep9)"})
    wide = atr and I.span(d1) >= 1.5 * atr
    if wide and I.down(d1) and d1["c"] < d2["l"]:
        out["flags"].append({"kind": "daily rebalance", "caution": False, "level": d2["l"], "dir": "down",
                             "text": "Daily Rebalance (ICT Ep25): after yesterday's wide bearish day, price may rally to "
                                     "the day before's low %.2f (a doji) before dumping under yesterday's low" % d2["l"]})
    if wide and I.up(d1) and d1["c"] > d2["h"]:
        out["flags"].append({"kind": "daily rebalance", "caution": False, "level": d2["h"], "dir": "up",
                             "text": "Daily Rebalance (ICT Ep25, mirrored): after yesterday's wide bullish day, price "
                                     "may dip to the day before's high %.2f before running over yesterday's high" % d2["h"]})
    if wide:
        mid = out["levels"]["yesterday_mid"]
        if abs(d1["c"] - mid) <= 0.1 * I.span(d1):
            out["flags"].append({"kind": "mid-range", "caution": True,
                                 "text": "price sits near 50%% (%.2f) of a large daily range: intraday surgical strikes at "
                                         "nearby session liquidity only (ICT Ep7, Ep32)" % mid})
    out["flags"].append({"kind": "purge and revert", "caution": False,
                         "text": "Purge and Revert (ICT Ep19): a sweep of sell stops under a short-term low at or below "
                                 "%.2f (50%% of yesterday) points back to the 3-day high %.2f" % (
                                     out["levels"]["yesterday_mid"], out["levels"]["three_day_high"])})
    return out


PM_MIN_BARS = 5        # a pre-market of fewer bars than this is a few odd prints, not a range
PM_MIN_VOLUME = 1000   # nor is one of fewer shares


def premarket(ext, day):
    """Today's pre-market (04:00-09:30 New York) from extended-hours bars: high, low, the 04:00 open
    (the stock's PO3 anchor, standing in for ICT's midnight open, Ep19), the 08:30 open (the
    news embargo lift, Ep19) and the 08:30 data candle's high and low (Powell reads them on 8:30
    news days). -> dict or None: None too when it barely traded (under PM_MIN_BARS bars or PM_MIN_VOLUME
    shares: one print of 1 share is not a high, a low and an open), so the rules use the 09:30 open."""
    pre = [b for b in ext or [] if I.et(b).date() == day and I.et(b).time() < U.REG_OPEN]
    if len(pre) < PM_MIN_BARS or sum(b.get("v", 0) or 0 for b in pre) < PM_MIN_VOLUME:
        return None
    k = I.bar_at(pre, "08:30", day)
    data = pre[k] if k is not None else None
    after = pre[k + 1:] if k is not None else []
    return {"high": max(b["h"] for b in pre), "low": min(b["l"] for b in pre), "open": pre[0]["o"],
            "open_0830": I.open_at(pre, "08:30", day), "volume": sum(b.get("v", 0) for b in pre),
            "first": I.et(pre[0]).strftime("%H:%M"),
            "data_high": data["h"] if data else None, "data_low": data["l"] if data else None,
            # was an open traded back up to after its own candle? (Powell: an untouched open is a magnet)
            "open_bar_high": pre[0]["h"], "high_after_open": max(b["h"] for b in pre[1:]) if len(pre) > 1 else None,
            "high_after_0830": max(b["h"] for b in after) if after else None}


HTF_FRAMES = (("1H", 60), ("4H", 240))


def htf(bars, day, price=None):
    """The 1H and 4H charts the guide reads above the intraday ones (ICT Ep12: the daily draw, the 1H order
    block, the entry inside it; Ep40: W, D, 4H, 1H, 15m; TJR D34: the 4H/1H building blocks, skip when the 4H
    conflicts with the daily; Werlein: the W/D/4H/1H/15m liquidity; Powell: daily/4H/1H/15m, stacked 1H FVGs).
    Built from the 5-minute regular-session bars of the sessions BEFORE `day` (closed candles only), anchored
    at the 09:30 open as TradingView draws a stock's 1H and 4H candles.
    -> {"1H": {...}, "4H": {...}} with, for each: "draws" (draws() on its candles: untouched swing highs and
    lows, equal highs/lows, unfilled FVGs, untouched bullish order blocks, rejection blocks and breakers),
    "bos" (its last break of structure: {"dir", "level", "at"} or None), "atr", "n" (candles). {} without bars."""
    reg = [b for b in bars or [] if I.et(b).date() < day and U.REG_OPEN <= I.et(b).time() < U.REG_CLOSE]
    out = {}
    if not reg:
        return out
    px = price if price is not None else reg[-1]["c"]
    for tf, minutes in HTF_FRAMES:
        hb = I.aggregate(reg, minutes, anchor="09:30")
        if len(hb) < 6:
            continue
        last = None
        for b in I.breaks(hb):
            last = b
        out[tf] = {"draws": draws(hb, px, tf), "atr": I.atr(hb[-14:]), "n": len(hb),
                   "bos": {"dir": last["dir"], "level": last["level"], "at": _stamp(hb[last["i"]], tf)}
                   if last else None, "chop": chop(hb[-CHOP_N:])}
    return out


CHOP_N = 14                 # the last 14 1H candles: two sessions
CHOP_ER = 0.15              # muddy: under 15% net progress for the candles' bodies...
CHOP_OVERLAP = 0.6          # ...and each candle overlapping 60%+ of its range with the one before
CLEAN_ER = 0.3              # clean: 30%+ net progress (the focus picks clean charts first)


def chop(hb):
    """ICT Ep19's Rattlesnake rule on a chart's candles: compare clean structure with muddy chop and back away
    from a messy chart. er = the net move over the sum of the bodies (1 = a straight line, 0 = no progress);
    overlap = how much of each candle's range the one before covered, on average.
    -> {"er", "overlap", "muddy", "clean"} or None with fewer than 6 candles"""
    if len(hb) < 6:
        return None
    er = abs(hb[-1]["c"] - hb[0]["o"]) / max(1e-9, sum(I.body(b) for b in hb))
    ov = [max(0.0, min(a["h"], b["h"]) - max(a["l"], b["l"])) / I.span(b) for a, b in zip(hb, hb[1:]) if I.span(b) > 0]
    overlap = sum(ov) / len(ov) if ov else 1.0
    return {"er": round(min(er, 1.0), 2), "overlap": round(overlap, 2),
            "muddy": er < CHOP_ER and overlap >= CHOP_OVERLAP, "clean": er >= CLEAN_ER}


def rattlesnake(m):
    """The reason to back away from a muddy 1H chart (ICT Ep19; checklist 6), or None."""
    ch = (((m or {}).get("htf") or {}).get("1H") or {}).get("chop")
    if ch and ch["muddy"]:
        return ("the 1H chart is muddy: %.0f%% net progress over the last %d candles, each overlapping %.0f%% of "
                "the one before (the Rattlesnake rule, ICT Ep19: back away from a messy chart)" % (
                    ch["er"] * 100, CHOP_N, ch["overlap"] * 100))
    return None


def h4_conflict(m):
    """TJR D34: with a bullish daily, a 4H whose last break of structure was DOWN conflicts with it.
    m = a day_map(). -> the reason, or None"""
    bos = ((m or {}).get("htf") or {}).get("4H", {}).get("bos")
    if bos and bos["dir"] == "down":
        return ("the 4H's last break of structure was DOWN through %.2f (%s): the 4H conflicts with the daily "
                "(TJR D34: skip it)" % (bos["level"], bos["at"]))
    return None


def all_time(monthly, daily, day):
    """The all-time high and low before `day`: the monthly candles of the months before day's month (TradingView
    stamps each on its first session), then the daily candles of day's month before day. -> (high, low) or
    (None, None)"""
    m0 = day.replace(day=1)
    bars = [b for b in monthly or [] if I.et(b).date() < m0] + \
           [b for b in daily or [] if m0 <= I.et(b).date() < day]
    if not bars:
        return None, None
    return max(b["h"] for b in bars), min(b["l"] for b in bars)


def day_map(daily, day, ext=None, price=None, hist=None):
    """The day's liquidity pools and key levels for one stock (daily = bars BEFORE `day`; hist = 5-minute
    bars of the sessions before it, for the 1H and 4H charts: htf()).
    -> {"levels": {name: price}, "below_names", "above_names", "gaps", "three_day", "pm", "htf"}"""
    lv = {}
    if daily:
        y = daily[-1]
        lv.update({"PDH": y["h"], "PDL": y["l"], "PDC": y["c"]})
        for k in (2, 3):                    # ICT Ep18: each of the prior 3 days' highs and lows, attacked all day
            if len(daily) >= k:
                lv.update({"D%dH" % k: daily[-k]["h"], "D%dL" % k: daily[-k]["l"]})
        wk = I.weekly(daily)
        if wk and I.et(wk[-1]).date() >= day - datetime.timedelta(days=day.weekday()):
            wk = wk[:-1]                                    # this week is still forming
        if wk:
            lv.update({"PWH": wk[-1]["h"], "PWL": wk[-1]["l"]})
    td = three_day(daily)
    lv.update({"3DH": td["levels"].get("three_day_high"), "3DL": td["levels"].get("three_day_low")})
    pm = premarket(ext, day)
    if pm:
        lv.update({"PMH": pm["high"], "PML": pm["low"], "PMO": pm["open"]})
        if pm.get("open_0830") is not None:
            lv["O0830"] = pm["open_0830"]
        if pm.get("data_high") is not None:
            lv.update({"DH0830": pm["data_high"], "DL0830": pm["data_low"]})
        lv.update({"PMO_BAR_H": pm.get("open_bar_high"), "PM_HI_AFTER_O": pm.get("high_after_open"),
                   "PM_HI_AFTER_0830": pm.get("high_after_0830")})
    gaps = I.opening_gaps(daily) if daily else {"nwog": [], "ndog": None}
    for k, g in enumerate(gaps["nwog"]):
        lv["NWOG%d_CE" % (k + 1)] = g["ce"]
    px = price if price is not None else (daily[-1]["c"] if daily else None)
    dr = draws(daily, px) if daily and px is not None else {"above": [], "below": [], "zones_below": [],
                                                            "zones_above": []}
    return {"levels": dict((k, v) for k, v in lv.items() if v is not None), "draws": dr, "gaps": gaps,
            "three_day": td, "pm": pm, "htf": htf(hist, day, px) if hist else {}}


def week_outlook(daily, week_of=None):
    """The weekend prep (ICT checklist step 3; ICT Ep2 / Ep40; TJR D43): will the coming week EXPAND higher or
    lower? Never where it closes. From the daily bars of completed sessions: the daily bias and the weekly
    line chart (TJR D4), last week's high and low, the untaken weekly swing highs and lows, and the new-week
    opening gaps nobody has filled (ICT Ep34: magnets). week_of = the coming Monday (for May's seasonal).
    -> {"expect": "higher"|"lower"|"unclear", "why": [...], "draw": (price, name) or None, "week_high",
        "week_low", "above": [(price, name)], "below": [(price, name)], "seasonal": text or None}"""
    out = {"expect": "unclear", "why": [], "draw": None, "week_high": None, "week_low": None, "above": [],
           "below": [], "seasonal": None}
    wk = I.weekly(daily)
    if len(wk) < 5:
        out["why"].append("fewer than 5 weeks of daily bars: no weekly read")
        return out
    b = bias(daily)
    price = daily[-1]["c"]
    last = wk[-1]
    out["week_high"], out["week_low"] = last["h"], last["l"]
    out["above"].append((last["h"], "last week's high"))
    out["below"].append((last["l"], "last week's low"))
    sw = I.swings(wk)
    for s in reversed(sw):
        after = wk[s["i"] + 1:]
        if s["side"] == "high" and s["price"] > last["h"] and _intact(s["price"], "high", after):
            out["above"].append((s["price"], "the untaken weekly high of the week of %s" %
                                 I.et(wk[s["i"]]).date().isoformat()))
        elif s["side"] == "low" and s["price"] < last["l"] and _intact(s["price"], "low", after):
            out["below"].append((s["price"], "the untaken weekly low of the week of %s" %
                                 I.et(wk[s["i"]]).date().isoformat()))
    for g in I.opening_gaps(daily)["nwog"]:
        # unfilled: nothing has traded through its 50% line since it opened (ICT Ep34: the CE is the measure)
        after = [x for x in daily if I.et(x).date().isoformat() >= g["date"]]
        name = "the unfilled new-week opening gap of %s, its 50%% at %.2f (ICT Ep34: a magnet)" % (g["date"], g["ce"])
        if g["bottom"] > price and all(x["h"] < g["ce"] for x in after):
            out["above"].append((g["bottom"], name))
        elif g["top"] < price and all(x["l"] > g["ce"] for x in after):
            out["below"].append((g["top"], name))
    out["above"].sort(key=lambda x: x[0])
    out["below"].sort(key=lambda x: -x[0])
    if b["bias"] == "bullish" and b.get("weekly") != "down":
        out["expect"] = "higher"
        out["draw"] = out["above"][0] if out["above"] else None
    elif b["bias"] == "bearish" and b.get("weekly") != "up":
        out["expect"] = "lower"
        out["draw"] = out["below"][0] if out["below"] else None
    out["why"] = list(b.get("why") or [])
    if out["expect"] == "unclear":
        out["why"].append("the daily bias is %s and the weekly %s: no clear expansion; let Monday and Tuesday show "
                          "the week's direction (ICT Ep40)" % (b["bias"], {"up": "rising", "down": "falling"}.get(
                              b.get("weekly"), "in a range")))
    if week_of is not None and week_of.month == 5:
        out["seasonal"] = ("May: a bearish seasonal tendency for the index futures (ICT Ep21); read it with the "
                           "dollar index, never alone")
    return out


FLIP = {"bullish": "bearish", "bearish": "bullish", "rising": "falling", "falling": "rising", "on": "off",
        "off": "on", "higher": "lower", "lower": "higher", "up": "down", "down": "up"}


def mirror_market(mkt):
    """The market read as a short sees it, for the long models run on a mirrored chart (models.context_short): a
    falling dollar is the risk-off a short wants, a bearish index the trend it joins, a run DOWN before 07:00 the
    run ICT Ep35 warns about. The facts are the same; only their direction is flipped. -> a new dict"""
    if not mkt:
        return {}
    out = dict(mkt)
    out["indexes"] = dict((s, dict(b, bias=FLIP.get(b.get("bias"), b.get("bias"))))
                          for s, b in (mkt.get("indexes") or {}).items())
    if mkt.get("dxy"):
        d = dict(mkt["dxy"])
        d["bias"] = FLIP.get(d.get("bias"), d.get("bias"))
        d["state"] = FLIP.get(d.get("state"), d.get("state"))
        d["change_5d_pct"] = -float(d.get("change_5d_pct") or 0)
        out["dxy"] = d
    out["risk"] = FLIP.get(mkt.get("risk"), mkt.get("risk"))
    if mkt.get("pre7"):
        out["pre7"] = dict(mkt["pre7"], run_pct=-float(mkt["pre7"]["run_pct"]))
    if mkt.get("week"):
        out["week"] = dict((s, dict(w, expect=FLIP.get(w.get("expect"), w.get("expect"))))
                           for s, w in mkt["week"].items())
    out["mirrored"] = True
    return out


def market(index_daily=None, dxy_daily=None, futures=None, day=None, cfg=None):
    """The index context of the day.
    index_daily = {"SPY": daily bars, "QQQ": ..., "DIA": ..., "IWM": ...}
    dxy_daily = the dollar index's daily bars
    futures = {"NQ": 5m bars (overnight included), "ES": ...}
    -> {"indexes": {sym: bias}, "dxy": {...}, "overnight": {...}, "flags": [...], "risk": "on"|"off"|"mixed",
        "week": {"QQQ": week_outlook, "SPY": ...} (the weekend prep, from the weeks before this one)}"""
    cfg = cfg or {}
    out = {"indexes": {}, "dxy": None, "overnight": {}, "flags": [], "risk": "mixed"}
    for sym, bars in (index_daily or {}).items():
        if bars:
            out["indexes"][sym] = bias(bars)
    votes = [v["bias"] for v in out["indexes"].values()]
    if dxy_daily and len(dxy_daily) >= 6:
        ch = dxy_daily[-1]["c"] / dxy_daily[-6]["c"] - 1
        b = bias(dxy_daily)
        out["dxy"] = {"bias": b["bias"], "change_5d_pct": round(ch * 100, 2), "state": "flat"}
        if b["bias"] == "bullish" or ch > 0.005:
            out["dxy"]["state"] = "rising"
            out["flags"].append("the dollar index is rising: risk-off, bearish for indexes (ICT Ep20, Ep21 teeter-totter): "
                                "no longs (the buying condition is DXY bearish / risk-on)")
            votes.append("bearish")
        elif b["bias"] == "bearish" or ch < -0.005:
            out["dxy"]["state"] = "falling"
            out["flags"].append("the dollar index is falling: risk-on (ICT Ep21)")
            votes.append("bullish")
    if votes:
        bull, bear = votes.count("bullish"), votes.count("bearish")
        out["risk"] = "on" if bull > bear and bull >= 2 else "off" if bear > bull and bear >= 2 else "mixed"
    if day is not None:
        mon = day - datetime.timedelta(days=day.weekday())
        for sym in ("QQQ", "SPY"):
            bars = [b for b in (index_daily or {}).get(sym) or [] if I.et(b).date() < mon]
            if len(bars) >= 25:
                out.setdefault("week", {})[sym] = week_outlook(bars, mon)
    lim = {"NQ": float(cfg.get("overnight_nq_pct") or 2.8), "ES": float(cfg.get("overnight_es_pct") or 2.2)}
    for sym, bars in (futures or {}).items():
        if not bars or day is None:
            continue
        start = U.et_to_utc(datetime.datetime.combine(day - datetime.timedelta(days=1), datetime.time(18, 0)))
        end = U.et_to_utc(datetime.datetime.combine(day, U.REG_OPEN))
        on = [b for b in bars if U.ts_of(start) <= b["t"] < U.ts_of(end)]
        if not on:
            continue
        hi, lo = max(b["h"] for b in on), min(b["l"] for b in on)
        rng = (hi - lo) / lo * 100 if lo else 0
        mid = I.open_at(on, "00:00", day)
        o830 = I.open_at(on, "08:30", day)
        early = [b for b in on if I.et(b).date() == day and I.et(b).time() < datetime.time(7, 0)]
        info = {"high": hi, "low": lo, "range_pct": round(rng, 2), "midnight_open": mid, "open_0830": o830,
                "london": I.session_range(on, "02:00", "05:00", day), "asia": I.session_range(on, "19:00", "21:00")}
        if early and mid:
            run = (early[-1]["c"] / mid - 1) * 100
            info["pre7_run_pct"] = round(run, 2)
            if abs(run) >= lim.get(sym, 2.5) / 2:
                out["flags"].append("%s ran %.1f%% before 7 AM: expect a deeper pullback and look for 9:30 SMT "
                                    "(ICT checklist 7, Ep35): AM longs need SMT%s" % (
                                        sym, run, ", and after a run up an entry in the OTE (62% or deeper)"
                                        if run > 0 else ""))
                if abs(run) > abs((out.get("pre7") or {}).get("run_pct") or 0):
                    out["pre7"] = {"sym": sym, "run_pct": round(run, 2)}
        out["overnight"][sym] = info
        if rng >= lim.get(sym, 2.5):
            out["flags"].append("RED FLAG: %s expanded %.1f%% overnight: overnight exhaustion, skip the AM and wait "
                                "for the PM to raid the morning consolidation (ICT Ep9; Powell: 600-700+ NQ points)"
                                % (sym, rng))
            out["skip_am"] = True
    return out
