#!/usr/bin/env python3
"""Price action the way the study guide reads it: pure functions on bars, no network.

Every function takes bars [{"t","o","h","l","c","v"}], oldest first (t = the bar's start in
unix seconds, UTC), and returns plain dicts and lists. models.py, bias.py, the backtest and
the tests all read a chart through these functions, so a rule means the same thing everywhere.

The source of each rule is named on its function:
  ICT Ep6   the ICT 2022 Mentorship, episode 6
  TJR D16   the TJR Boot Camp, day 16
  Werlein   Justin Werlein's Forever Model
  Powell    Powell Trades
The guide teaches index futures and forex; nasdaq-playbook/PLAYBOOK.md says how each rule is
carried over to US stocks (a tick is one cent, a handle is a dollar move, NQ/ES/YM are read
through QQQ/SPY/DIA, the overnight sessions through the pre-market).
"""

import datetime
import statistics

import us_data as U

# ---------------------------------------------------------------- one candle


def up(b):
    """An up-close (bullish) candle: it closed above its open."""
    return b["c"] > b["o"]


def down(b):
    """A down-close (bearish) candle: it closed under its open."""
    return b["c"] < b["o"]


def body_top(b):
    return max(b["o"], b["c"])


def body_bot(b):
    return min(b["o"], b["c"])


def body(b):
    return abs(b["c"] - b["o"])


def span(b):
    return b["h"] - b["l"]


def upper_wick(b):
    return b["h"] - body_top(b)


def lower_wick(b):
    return body_bot(b) - b["l"]


def tick(price):
    """US stocks quote in cents (hundredths of a cent under $1). ICT's tick on ES/NQ is 0.25."""
    return 0.0001 if price < 1 else 0.01


def candle_kind(b):
    """TJR D2: the single-candle reading ("wicks don't lie"; judge closed candles only), context only,
    never an entry by itself: doji / long-legged doji / cross doji (the lower wick the longer) /
    inverse cross doji (the upper wick the longer) / dragonfly / gravestone (the inverse dragonfly) /
    hammer / inverted hammer / strong full-body close / plain."""
    r = span(b)
    if r <= 0:
        return "flat"
    bd, uw, lw = body(b), upper_wick(b), lower_wick(b)
    if bd <= 0.1 * r:
        if uw >= 0.4 * r and lw >= 0.4 * r:
            return "long-legged doji"
        if lw >= 0.7 * r:
            return "dragonfly doji"
        if uw >= 0.7 * r:
            return "gravestone doji"
        if lw >= 1.5 * uw and lw > 0:
            return "cross doji"
        if uw >= 1.5 * lw and uw > 0:
            return "inverse cross doji"
        return "doji"
    if lw >= 2 * bd and uw <= 0.25 * r:
        return "hammer"
    if uw >= 2 * bd and lw <= 0.25 * r:
        return "inverted hammer"
    if bd >= 0.8 * r:
        return "full-body up" if up(b) else "full-body down"
    return "plain"


# ---------------------------------------------------------------- bars and time frames

def et(b):
    """The bar's start, New York time."""
    return U.et_of_ts(b["t"])


def aggregate(bars, minutes, anchor=None):
    """Bars -> bars of `minutes` (2, 3, 5, 15, 60, ...), on the New York clock: a 15-minute bar
    starts at :00, :15, :30 or :45, an hour bar on the hour (so 10:00 opens an hour, as on the
    futures charts the guide uses). ICT Ep6: scan 15m -> 5m -> 4m -> 3m -> 2m -> 1m.
    anchor = "HH:MM": the bars start there instead and every `minutes` after it, as TradingView draws a
    stock's 1H and 4H candles from the 09:30 open (09:30, 10:30, ...; a 4H: 09:30-13:30, 13:30-16:00)."""
    a = int(anchor[:2]) * 60 + int(anchor[3:5]) if anchor else None
    out, key = [], None
    for b in bars:
        t = et(b)
        m = t.hour * 60 + t.minute
        k = (t.date(), m - m % minutes if a is None else a + ((m - a) // minutes) * minutes)
        if k != key:
            key = k
            start = datetime.datetime.combine(t.date(), datetime.time(k[1] // 60, k[1] % 60))
            out.append({"t": U.ts_of(U.et_to_utc(start)), "o": b["o"], "h": b["h"], "l": b["l"],
                        "c": b["c"], "v": b.get("v", 0)})
        else:
            cur = out[-1]
            cur["h"] = max(cur["h"], b["h"])
            cur["l"] = min(cur["l"], b["l"])
            cur["c"] = b["c"]
            cur["v"] = cur["v"] + b.get("v", 0)
    return out


def weekly(daily):
    """Daily bars -> weekly bars (Monday to Friday)."""
    out, key = [], None
    for b in daily:
        d = et(b).date()
        k = d - datetime.timedelta(days=d.weekday())
        if k != key:
            key = k
            out.append(dict(b))
        else:
            cur = out[-1]
            cur["h"] = max(cur["h"], b["h"])
            cur["l"] = min(cur["l"], b["l"])
            cur["c"] = b["c"]
            cur["v"] = cur.get("v", 0) + b.get("v", 0)
    return out


def median_body(bars, i, look=20):
    """The median candle body of the `look` bars before bar i (displacement is measured against it)."""
    xs = [body(b) for b in bars[max(0, i - look):i]]
    xs = [x for x in xs if x > 0]
    return statistics.median(xs) if xs else 0.0


def atr(bars, n=14):
    """The average true range of the last n bars."""
    trs = []
    for k in range(1, len(bars)):
        b, p = bars[k], bars[k - 1]
        trs.append(max(b["h"], p["c"]) - min(b["l"], p["c"]))
    trs = trs[-n:]
    return sum(trs) / len(trs) if trs else (span(bars[0]) if bars else 0.0)


# ---------------------------------------------------------------- swings and structure

def swings(bars, n=1, upto=None):
    """ICT Ep3: a swing high is a candle whose high is above the n candles on each side (n=1: the
    3-candle swing; ICT Ep16 rejects 5-candle MT4 fractals as the definition); a swing low the
    reverse. A swing is only known once the n candles after it have closed: `upto` = the last
    closed bar (default: the last bar). -> [{"i", "side": "high"|"low", "price", "t"}], in time order."""
    last = (len(bars) - 1) if upto is None else upto
    out = []
    for i in range(n, last - n + 1):
        h, lo = bars[i]["h"], bars[i]["l"]
        if all(bars[i - k]["h"] < h and bars[i + k]["h"] < h for k in range(1, n + 1)):
            out.append({"i": i, "side": "high", "price": h, "t": bars[i]["t"]})
        if all(bars[i - k]["l"] > lo and bars[i + k]["l"] > lo for k in range(1, n + 1)):
            out.append({"i": i, "side": "low", "price": lo, "t": bars[i]["t"]})
    return out


def two_candle_swings(bars, upto=None):
    """TJR D6, the 2-candle rule: an up-close candle followed by a down-close candle makes a HIGH at the
    higher of their two wicks; a down-close candle followed by an up-close candle makes a LOW at the
    lower of their two wicks. Known once the second candle has closed.
    -> [{"i" (the second candle), "side", "price", "t"}], in time order."""
    last = (len(bars) - 1) if upto is None else upto
    out = []
    for k in range(1, last + 1):
        a, b = bars[k - 1], bars[k]
        if up(a) and down(b):
            out.append({"i": k, "side": "high", "price": max(a["h"], b["h"]), "t": b["t"]})
        elif down(a) and up(b):
            out.append({"i": k, "side": "low", "price": min(a["l"], b["l"]), "t": b["t"]})
    return out


def tiers(sw):
    """ICT Ep12, the swing tiers, added as "tier" to each swing (in place; returns sw):
    ST  short-term: any 3-candle swing;
    IT  intermediate: a short-term high with a LOWER short-term high on each side (a low: higher lows);
    LT  long-term: an intermediate high with lower intermediate highs on each side.
    (Ep12 also counts as intermediate a swing that rebalanced an FVG and rejected: models check that.)"""
    for side, better in (("high", lambda a, b: a["price"] > b["price"]),
                         ("low", lambda a, b: a["price"] < b["price"])):
        xs = [s for s in sw if s["side"] == side]
        for s in xs:
            s["tier"] = "ST"
        mids = []
        for k in range(1, len(xs) - 1):
            if better(xs[k], xs[k - 1]) and better(xs[k], xs[k + 1]):
                xs[k]["tier"] = "IT"
                mids.append(xs[k])
        for k in range(1, len(mids) - 1):
            if better(mids[k], mids[k - 1]) and better(mids[k], mids[k + 1]):
                mids[k]["tier"] = "LT"
    return sw


def last_swing(sw, side, before_i, min_i=0):
    """The most recent swing of `side` at an index before before_i (and at or after min_i)."""
    for s in reversed(sw):
        if s["side"] == side and min_i <= s["i"] < before_i:
            return s
    return None


def trend(sw):
    """TJR D4: uptrend = higher highs and higher lows, downtrend = lower lows and lower highs,
    else consolidation. Reads the last two swing highs and lows. -> "up" | "down" | "range"."""
    hs = [s["price"] for s in sw if s["side"] == "high"][-2:]
    ls = [s["price"] for s in sw if s["side"] == "low"][-2:]
    if len(hs) < 2 or len(ls) < 2:
        return "range"
    if hs[1] > hs[0] and ls[1] > ls[0]:
        return "up"
    if hs[1] < hs[0] and ls[1] < ls[0]:
        return "down"
    return "range"


def closes_beyond(b, level, side):
    """TJR D6: a break needs the candle's BODY to close beyond the level; a wick does not count."""
    return b["c"] > level if side == "up" else b["c"] < level


def breaks(bars, n=1, start=0, end=None):
    """TJR D6 / ICT Ep3: every break of structure (BOS), in order. A bullish BOS is a candle that
    CLOSES above the most recent swing high known at that time (its right-hand candle had closed);
    a bearish BOS closes under the most recent swing low. A wick through without the close is a
    sweep, not a break ("wicks never count"). Each swing breaks once.
    -> [{"i", "dir": "up"|"down", "level", "swing_i"}]"""
    end = len(bars) - 1 if end is None else end
    sw = swings(bars, n, upto=end)
    out, used = [], set()
    for i in range(max(start, 1), end + 1):
        for side, d in (("high", "up"), ("low", "down")):
            s = last_swing([x for x in sw if x["i"] + n < i], side, i)
            if s and s["i"] not in used and closes_beyond(bars[i], s["price"], d):
                used.add(s["i"])
                out.append({"i": i, "dir": d, "level": s["price"], "swing_i": s["i"]})
    return out


def displaced(bars, i, k=1.5, look=20):
    """ICT Ep5 ("an elephant in a pool"): candle i is an energetic expansion: its body is at least
    k times the median body of the `look` candles before it, and it closes in the outer third of
    its range, in its own direction. A slow poke is not displacement."""
    b = bars[i]
    mb = median_body(bars, i, look)
    if body(b) <= 0 or (mb > 0 and body(b) < k * mb):
        return False
    r = span(b)
    if r <= 0:
        return False
    return (b["c"] - b["l"]) >= (2.0 / 3) * r if up(b) else (b["h"] - b["c"]) >= (2.0 / 3) * r


def strongest(bars, i0, i1, look=20):
    """The largest body between bars i0 and i1 against the median body before i0 (a leg's energy)."""
    mb = median_body(bars, i0, look) or 1e-9
    return max(body(bars[k]) for k in range(i0, i1 + 1)) / mb if i1 >= i0 else 0.0


# ---------------------------------------------------------------- liquidity

def took(b, level, side):
    """The candle traded through `level`: side "low" = under it (sell stops), "high" = over it (buy stops)."""
    return b["l"] < level if side == "low" else b["h"] > level


def sweep_or_run(bars, i, level, side, within=2, max_poke=None):
    """ICT Ep23 / TJR D8: candle i trades through `level`. A SWEEP is a shallow poke and reversal: a
    close back inside within `within` candles, never closing farther than `max_poke` beyond it. A
    RUN is an energetic expansion through the liquidity (it keeps closing beyond).
    -> {"kind": "sweep"|"run", "i", "back_i", "extreme"} or None when candle i did not take the level."""
    b = bars[i]
    if not took(b, level, side):
        return None
    extreme = b["l"] if side == "low" else b["h"]
    for k in range(i, min(len(bars), i + within + 1)):
        c = bars[k]
        extreme = min(extreme, c["l"]) if side == "low" else max(extreme, c["h"])
        beyond = (level - c["c"]) if side == "low" else (c["c"] - level)
        if max_poke is not None and beyond > max_poke:
            return {"kind": "run", "i": i, "back_i": None, "extreme": extreme}
        if beyond < 0:   # closed back inside
            return {"kind": "sweep", "i": i, "back_i": k, "extreme": extreme}
    if i + within >= len(bars):
        return {"kind": "open", "i": i, "back_i": None, "extreme": extreme}
    return {"kind": "run", "i": i, "back_i": None, "extreme": extreme}


def equal_levels(sw, side, tol):
    """ICT Ep2 / Ep17: relative equal highs (lows): two or more swing highs within `tol` of each other,
    the obvious resting buy (sell) stops. -> [{"price" (the most extreme of the group), "count", "i": [..]}]."""
    xs = sorted((s for s in sw if s["side"] == side), key=lambda s: s["price"])
    out, group = [], []
    for s in xs:
        if group and s["price"] - group[0]["price"] > tol:
            if len(group) > 1:
                out.append(group)
            group = []
        group.append(s)
    if len(group) > 1:
        out.append(group)
    res = []
    for g in out:
        p = max(s["price"] for s in g) if side == "high" else min(s["price"] for s in g)
        res.append({"price": p, "count": len(g), "i": sorted(s["i"] for s in g)})
    return res


def three_drives(sw, side, tol):
    """ICT Ep5: three pushes toward an old high (low), each a little beyond or level with the last,
    build stop liquidity before a reversal. -> the last three swings, or None."""
    xs = [s for s in sw if s["side"] == side][-3:]
    if len(xs) < 3:
        return None
    if side == "high":
        ok = xs[1]["price"] >= xs[0]["price"] - tol and xs[2]["price"] >= xs[1]["price"] - tol
    else:
        ok = xs[1]["price"] <= xs[0]["price"] + tol and xs[2]["price"] <= xs[1]["price"] + tol
    return xs if ok else None


# ---------------------------------------------------------------- PD arrays

def fvgs(bars, start=0, end=None, min_size=0.0):
    """ICT Ep6 ("paint roller") / TJR D14, D16: a fair value gap is three candles where the wicks of
    candles 1 and 3 do not overlap (overlapping wicks = no FVG).
      bullish: candle 1's high < candle 3's low; bottom = C1 high, top = C3 low
      bearish: candle 1's low > candle 3's high; top = C1 low, bottom = C3 high
    ce = the middle (consequent encroachment, Werlein's CE / Powell's most sensitive 50%).
    -> [{"side": "bull"|"bear", "i" (candle 3), "top", "bottom", "ce", "size", "c1"}]"""
    end = len(bars) - 1 if end is None else end
    out = []
    for i in range(max(start, 2), end + 1):
        c1, c3 = bars[i - 2], bars[i]
        if c1["h"] < c3["l"] and c3["l"] - c1["h"] > min_size:
            out.append({"side": "bull", "i": i, "bottom": c1["h"], "top": c3["l"],
                        "ce": (c1["h"] + c3["l"]) / 2.0, "size": c3["l"] - c1["h"], "c1": i - 2})
        elif c1["l"] > c3["h"] and c1["l"] - c3["h"] > min_size:
            out.append({"side": "bear", "i": i, "bottom": c3["h"], "top": c1["l"],
                        "ce": (c1["l"] + c3["h"]) / 2.0, "size": c1["l"] - c3["h"], "c1": i - 2})
    return out


def fvg_life(fvg, bars, upto=None):
    """What price did to an FVG after its third candle, through bar `upto`:
    tapped (first trade into it), ce (reached the middle), filled (traded through the far edge),
    inverted: a candle CLOSED through it (TJR #2 confluence, the iFVG: support becomes resistance;
    TJR D33: a blown-through FVG is deleted as an FVG). -> dict of the first index of each, or None."""
    last = len(bars) - 1 if upto is None else upto
    st = {"tapped": None, "ce": None, "filled": None, "inverted": None}
    for k in range(fvg["i"] + 1, last + 1):
        b = bars[k]
        if fvg["side"] == "bull":
            if st["tapped"] is None and b["l"] <= fvg["top"]:
                st["tapped"] = k
            if st["ce"] is None and b["l"] <= fvg["ce"]:
                st["ce"] = k
            if st["filled"] is None and b["l"] <= fvg["bottom"]:
                st["filled"] = k
            if st["inverted"] is None and b["c"] < fvg["bottom"]:
                st["inverted"] = k
        else:
            if st["tapped"] is None and b["h"] >= fvg["bottom"]:
                st["tapped"] = k
            if st["ce"] is None and b["h"] >= fvg["ce"]:
                st["ce"] = k
            if st["filled"] is None and b["h"] >= fvg["top"]:
                st["filled"] = k
            if st["inverted"] is None and b["c"] > fvg["top"]:
                st["inverted"] = k
    return st


def open_fvgs(bars, side, upto=None, start=0):
    """FVGs of `side` that no candle has closed through yet (still valid PD arrays) by bar `upto`."""
    last = len(bars) - 1 if upto is None else upto
    out = []
    for f in fvgs(bars, start, last):
        if f["side"] == side and fvg_life(f, bars, last)["inverted"] is None:
            out.append(f)
    return out


def inversions(bars, side, start=0, upto=None):
    """TJR #2 / Werlein: inverse FVGs. side "bull" = bearish FVGs a candle closed ABOVE (now support);
    side "bear" = bullish FVGs closed under. -> [{"fvg", "i" (the closing candle), "level"}]"""
    last = len(bars) - 1 if upto is None else upto
    want = "bear" if side == "bull" else "bull"
    out = []
    for f in fvgs(bars, start, last):
        if f["side"] != want:
            continue
        k = fvg_life(f, bars, last)["inverted"]
        if k is not None:
            out.append({"fvg": f, "i": k, "level": f["top"] if side == "bull" else f["bottom"]})
    return out


def bpr(bull, bear):
    """Powell: a balanced price range = the overlap of a bullish and a bearish FVG (a 5m FVG plus a
    5m iFVG). -> {"top", "bottom"} or None."""
    top, bot = min(bull["top"], bear["top"]), max(bull["bottom"], bear["bottom"])
    return {"top": top, "bottom": bot} if top > bot else None


def order_block(bars, i, side):
    """ICT Ep3 / Ep13 / Ep19: the order block before the displacement at candle i.
    bullish: the run of consecutive DOWN-close candles right before the up-move that starts at or
    before i; bearish: the run of up-close candles before a down-move.
    -> {"first", "last", "high", "low", "open", "mean"} or None. Its four levels, easiest first
    (Ep19, for a bullish block price comes down into it): high, body open (the open of the first
    candle of the run, ICT's key level = the CISD), mean threshold (50% of the bodies), low (must hold)."""
    want = down if side == "bull" else up
    k = i
    while k >= 0 and not want(bars[k]):
        k -= 1
        if i - k > 6:
            return None
    if k < 0:
        return None
    last = k
    while k - 1 >= 0 and want(bars[k - 1]):
        k -= 1
    first = k
    run = bars[first:last + 1]
    hi, lo = max(b["h"] for b in run), min(b["l"] for b in run)
    if side == "bull":
        op = run[0]["o"]                      # the top of the first down candle's body
        bot = min(body_bot(b) for b in run)
    else:
        op = run[0]["o"]                      # the bottom of the first up candle's body
        bot = max(body_top(b) for b in run)
    return {"first": first, "last": last, "high": hi, "low": lo, "open": op,
            "mean": (op + bot) / 2.0, "side": side}


def cisd(bars, i, side, look=12):
    """Werlein / ICT Ep3: the change in state of delivery. For longs: the final run of DOWN-close
    candles before bar i; its level is the body open of that run's FIRST candle. Delivery turns
    bullish when a candle CLOSES above that level (with displacement). Shorts mirror it.
    -> {"level", "first", "last"} for the run ending at or before i, or None."""
    want = down if side == "bull" else up
    k = i
    while k >= max(0, i - look) and not want(bars[k]):
        k -= 1
    if k < max(0, i - look):
        return None
    last = k
    while k - 1 >= 0 and want(bars[k - 1]):
        k -= 1
    return {"level": bars[k]["o"], "first": k, "last": last}


def breaker(bars, sw, i, side):
    """ICT Ep37 / Ep39. Bullish breaker: a low, a high, then a LOWER low (the stop run), then a close
    above that high (bar i); the block is the highest up-close candle before the lower low, and
    price returning into it is the entry. Bearish mirrors it (raid above highs, break of the prior
    low, return to the lowest down-close candle before the stop-run high). -> {"top","bottom","i"} or None."""
    if side == "bull":
        lows = [s for s in sw if s["side"] == "low" and s["i"] < i]
        highs = [s for s in sw if s["side"] == "high" and s["i"] < i]
        if len(lows) < 2:
            return None
        l1, l2 = lows[-2], lows[-1]
        mid = [h for h in highs if l1["i"] < h["i"] < l2["i"]]
        if l2["price"] >= l1["price"] or not mid or bars[i]["c"] <= max(h["price"] for h in mid):
            return None
        cands = [k for k in range(l1["i"], l2["i"]) if up(bars[k])]
        if not cands:
            return None
        k = max(cands, key=lambda j: bars[j]["h"])
        return {"top": bars[k]["h"], "bottom": bars[k]["l"], "i": k}
    highs = [s for s in sw if s["side"] == "high" and s["i"] < i]
    lows = [s for s in sw if s["side"] == "low" and s["i"] < i]
    if len(highs) < 2:
        return None
    h1, h2 = highs[-2], highs[-1]
    mid = [lo for lo in lows if h1["i"] < lo["i"] < h2["i"]]
    if h2["price"] <= h1["price"] or not mid or bars[i]["c"] >= min(lo["price"] for lo in mid):
        return None
    cands = [k for k in range(h1["i"], h2["i"]) if down(bars[k])]
    if not cands:
        return None
    k = min(cands, key=lambda j: bars[j]["l"])
    return {"top": bars[k]["h"], "bottom": bars[k]["l"], "i": k}


def mitigation_block(bars, sw, i, side):
    """ICT Ep16: a mitigation block is a breaker without the stop run. Bullish: a low, a high, then a HIGHER low
    (the sellers failed to make a lower low), then a close above that high (bar i); the block is the highest
    up-close candle between the two lows, and price returning into it is support. Bearish mirrors it.
    -> {"top", "bottom", "i"} or None."""
    if side == "bull":
        lows = [s for s in sw if s["side"] == "low" and s["i"] < i]
        highs = [s for s in sw if s["side"] == "high" and s["i"] < i]
        if len(lows) < 2:
            return None
        l1, l2 = lows[-2], lows[-1]
        mid = [h for h in highs if l1["i"] < h["i"] < l2["i"]]
        if l2["price"] <= l1["price"] or not mid or bars[i]["c"] <= max(h["price"] for h in mid):
            return None
        if any(bars[k]["c"] > max(h["price"] for h in mid) for k in range(mid[-1]["i"] + 1, i)):
            return None                           # the break happened earlier: this is not the breaking candle
        cands = [k for k in range(l1["i"], l2["i"]) if up(bars[k])]
        if not cands:
            return None
        k = max(cands, key=lambda j: bars[j]["h"])
        return {"top": bars[k]["h"], "bottom": bars[k]["l"], "i": k}
    highs = [s for s in sw if s["side"] == "high" and s["i"] < i]
    lows = [s for s in sw if s["side"] == "low" and s["i"] < i]
    if len(highs) < 2:
        return None
    h1, h2 = highs[-2], highs[-1]
    mid = [lo for lo in lows if h1["i"] < lo["i"] < h2["i"]]
    if h2["price"] >= h1["price"] or not mid or bars[i]["c"] >= min(lo["price"] for lo in mid):
        return None
    if any(bars[k]["c"] < min(lo["price"] for lo in mid) for k in range(mid[-1]["i"] + 1, i)):
        return None
    cands = [k for k in range(h1["i"], h2["i"]) if down(bars[k])]
    if not cands:
        return None
    k = min(cands, key=lambda j: bars[j]["l"])
    return {"top": bars[k]["h"], "bottom": bars[k]["l"], "i": k}


def rejection_block(b, side, min_wick=0.5):
    """Powell: a bullish rejection block is a candle with a FAT lower wick that closes bullish; a
    bearish one a fat upper wick closing bearish. Fat: the wick is at least `min_wick` of the candle's
    range and at least its body. The entry is a limit at the block's start (its opening edge: the
    open), the stop beyond the full wick. -> {"entry", "stop_at", "top", "bottom"} or None."""
    r = span(b)
    if r <= 0:
        return None
    if side == "bull":
        w = lower_wick(b)
        if up(b) and w >= min_wick * r and w >= body(b):
            return {"entry": b["o"], "stop_at": b["l"], "top": b["o"], "bottom": b["l"]}
        return None
    w = upper_wick(b)
    if down(b) and w >= min_wick * r and w >= body(b):
        return {"entry": b["o"], "stop_at": b["h"], "top": b["h"], "bottom": b["o"]}
    return None


# ---------------------------------------------------------------- ranges and Fibonacci

FIB_LEVELS = (0.0, 0.5, 0.62, 0.705, 0.79, 1.0)        # ICT Ep22: 0, 0.5, 1, OTE 0.62/0.705/0.79
STD_DEV = (-0.5, -1.0, -2.0, -2.5)                      # ICT Ep22 -0.5/-1/-2; Werlein -2.0 to -2.5


def fib(origin, end, r):
    """The level r of a leg from `origin` (1.00) to `end` (0.00): 0.5 is the middle, 0.62 to 0.79 is
    the OTE pocket, negative levels are standard-deviation projections beyond the end."""
    return end + (origin - end) * r


def fib_levels(origin, end):
    """{"0", "0.5", "0.62", "0.705", "0.79", "1", "-0.5", "-1", "-2", "-2.5"} prices of a leg."""
    return {("%g" % r): fib(origin, end, r) for r in FIB_LEVELS + STD_DEV}


def retrace(origin, end, price):
    """How far `price` has retraced the leg: 0 at the end, 1 at the origin."""
    d = origin - end
    return (end - price) / -d if d else 0.0


def premium_discount(low, high, price):
    """ICT Ep2 / TJR D26, D28 (the Gann box at 0 / 0.5 / 1): above the range's 50% is premium (sell),
    under it discount (buy). -> {"eq", "zone": "premium"|"discount"|"equilibrium", "pct"}"""
    eq = (low + high) / 2.0
    pct = (price - low) / (high - low) * 100 if high > low else 50.0
    zone = "equilibrium" if abs(price - eq) <= (high - low) * 0.02 else ("premium" if price > eq else "discount")
    return {"eq": eq, "zone": zone, "pct": round(pct, 1)}


def ote(origin, end):
    """ICT Ep22 / Ep38: the optimal trade entry pocket, 0.62 to 0.79 of the leg. -> (near, far)."""
    return fib(origin, end, 0.62), fib(origin, end, 0.79)


def unbalanced_leg(bars, start, side, end_i=None):
    """Powell's anchor protocol for the Fibonacci on the leg that starts at bars[start] (the bar that
    tapped the higher-time-frame PD array or swept liquidity; its low is the first origin, 1.00, for
    side "bull"; its high for "bear"):
      - the end (0.00) follows each new extreme;
      - a pullback under 50% followed by a new extreme keeps the origin and extends the end;
      - a pullback of 50% or more followed by a new extreme RESETS the origin to that pullback's
        extreme (the old origin is dead: "the 50% reset");
      - the leg is only anchored once a candle closes AGAINST it (wait for the first opposing close);
      - trading through the origin (1.00) invalidates it.
    -> {"origin", "end", "origin_i", "end_i", "anchored", "valid", "levels"}"""
    last = len(bars) - 1 if end_i is None else end_i
    bull = side == "bull"
    origin = bars[start]["l"] if bull else bars[start]["h"]
    oi = start
    end = bars[start]["h"] if bull else bars[start]["l"]
    ei = start
    pull, pi = None, None          # the deepest pullback since the last extreme
    anchored = False
    valid = True
    for k in range(start + 1, last + 1):
        b = bars[k]
        new_ext = b["h"] > end if bull else b["l"] < end
        if new_ext:
            if pull is not None and abs(end - pull) >= 0.5 * abs(end - origin):
                origin, oi = pull, pi
            end, ei = (b["h"] if bull else b["l"]), k
            pull, pi = None, None
            anchored = (down(b) if bull else up(b))
            continue
        p = b["l"] if bull else b["h"]
        if pull is None or (p < pull if bull else p > pull):
            pull, pi = p, k
        if (bull and b["l"] < origin) or (not bull and b["h"] > origin):
            valid = False
            break
        if (down(b) if bull else up(b)):
            anchored = True
    return {"origin": origin, "end": end, "origin_i": oi, "end_i": ei, "anchored": anchored,
            "valid": valid, "levels": fib_levels(origin, end)}


# ---------------------------------------------------------------- correlation (SMT)

def _low_high(bars, i0, i1):
    seg = bars[i0:i1 + 1]
    return min(b["l"] for b in seg), max(b["h"] for b in seg)


def align(a, b):
    """Two bar lists -> the two lists cut to their common start times (same minutes, same order)."""
    tb = dict((x["t"], x) for x in b)
    aa, bb = [], []
    for x in a:
        if x["t"] in tb:
            aa.append(x)
            bb.append(tb[x["t"]])
    return aa, bb


def smt(a, b, ref_i0, ref_i1, now_i, side, use="wick"):
    """ICT Ep7 / Ep35 / Werlein: SMT divergence between two correlated charts over the SAME candles
    (align() them first). The reference swing is the extreme between ref_i0 and ref_i1; the test is
    ref_i1+1 .. now_i. Bullish (side "low"): one chart takes its reference low and the other does NOT
    -> the one that held is the STRONGER (buy the stronger, short the weaker). Bearish: highs.
    use "body" = hidden SMT on candle bodies (Werlein); ICT Ep35 plots the source Low for bullish,
    High for bearish (wicks). -> {"diverged", "stronger": "a"|"b"|None, "a_took", "b_took"}"""
    if now_i <= ref_i1 or ref_i1 < ref_i0:
        return {"diverged": False, "stronger": None, "a_took": False, "b_took": False}

    def lvl(bars, k, s):
        if use == "body":
            return body_bot(bars[k]) if s == "low" else body_top(bars[k])
        return bars[k]["l"] if s == "low" else bars[k]["h"]
    took_ = {}
    for name, bars in (("a", a), ("b", b)):
        ref = [lvl(bars, k, side) for k in range(ref_i0, ref_i1 + 1)]
        test = [lvl(bars, k, side) for k in range(ref_i1 + 1, now_i + 1)]
        took_[name] = (min(test) < min(ref)) if side == "low" else (max(test) > max(ref))
    div = took_["a"] != took_["b"]
    stronger = None
    if div:
        stronger = "b" if took_["a"] else "a"
    return {"diverged": div, "stronger": stronger, "a_took": took_["a"], "b_took": took_["b"]}


def correlation(a, b):
    """The correlation of two aligned bar lists' one-bar returns (Powell: poor NQ/ES correlation at
    10 AM is a no-trade flag). None with fewer than 5 bars."""
    if len(a) < 6:
        return None
    ra = [a[k]["c"] / a[k - 1]["c"] - 1 for k in range(1, len(a)) if a[k - 1]["c"]]
    rb = [b[k]["c"] / b[k - 1]["c"] - 1 for k in range(1, len(b)) if b[k - 1]["c"]]
    n = min(len(ra), len(rb))
    ra, rb = ra[:n], rb[:n]
    try:
        ma, mb = statistics.mean(ra), statistics.mean(rb)
        sa, sb = statistics.pstdev(ra), statistics.pstdev(rb)
    except statistics.StatisticsError:
        return None
    if not sa or not sb:
        return None
    return sum((x - ma) * (y - mb) for x, y in zip(ra, rb)) / n / sa / sb


# ---------------------------------------------------------------- key times and opens

def bar_at(bars, hhmm, day=None):
    """The index of the bar that starts at hh:mm New York time (on `day`), or None."""
    h, m = (int(x) for x in hhmm.split(":"))
    for k, b in enumerate(bars):
        t = et(b)
        if (day is None or t.date() == day) and t.hour == h and t.minute == m:
            return k
    return None


def open_at(bars, hhmm, day=None):
    """The opening price at hh:mm (ICT Ep19: the exact candle open, not a daily open). The first bar
    at or after hh:mm when no bar starts exactly then (a quiet pre-market minute)."""
    h, m = (int(x) for x in hhmm.split(":"))
    for b in bars:
        t = et(b)
        if day is not None and t.date() != day:
            continue
        if (t.hour, t.minute) >= (h, m):
            return b["o"]
    return None


def session_range(bars, start, end, day=None):
    """High and low of the bars that start in [start, end) New York time (ICT Ep3: Asia 19:00-21:00,
    London 02:00-05:00, NY 07:00-10:00, the pre-equities range before 09:30). -> {"high","low","hi_t","lo_t"} or None."""
    h0, m0 = (int(x) for x in start.split(":"))
    h1, m1 = (int(x) for x in end.split(":"))
    a, z = h0 * 60 + m0, h1 * 60 + m1
    seg = []
    for b in bars:
        t = et(b)
        if day is not None and t.date() != day:
            continue
        m = t.hour * 60 + t.minute
        if (a <= m < z) if a <= z else (m >= a or m < z):
            seg.append(b)
    if not seg:
        return None
    hi = max(seg, key=lambda b: b["h"])
    lo = min(seg, key=lambda b: b["l"])
    return {"high": hi["h"], "low": lo["l"], "hi_t": hi["t"], "lo_t": lo["t"]}


def opening_gaps(daily, weeks=3):
    """Powell / ICT Ep34: the last `weeks` NEW WEEK opening gaps (for a stock: Friday's close to
    Monday's open) and today's new DAY opening gap (yesterday's close to today's open), each with
    its 50% line. -> {"nwog": [{"date", "top", "bottom", "ce"}], "ndog": {...} or None}"""
    out = []
    for k in range(1, len(daily)):
        d0, d1 = et(daily[k - 1]).date(), et(daily[k]).date()
        if d1.isocalendar()[1] != d0.isocalendar()[1]:
            a, b = daily[k - 1]["c"], daily[k]["o"]
            if a != b:
                out.append({"date": d1.isoformat(), "top": max(a, b), "bottom": min(a, b), "ce": (a + b) / 2.0})
    ndog = None
    if len(daily) >= 2:
        a, b = daily[-2]["c"], daily[-1]["o"]
        if a != b:
            ndog = {"date": et(daily[-1]).date().isoformat(), "top": max(a, b), "bottom": min(a, b),
                    "ce": (a + b) / 2.0}
    return {"nwog": out[-weeks:], "ndog": ndog}


# ---------------------------------------------------------------- the chart's character

def choppy(bars, i0, i1, max_eff=0.25, min_overlap=0.7):
    """ICT Ep19's Rattlesnake Rule (back away from messy charts) and Powell's 'pure accumulation':
    the bars from i0 to i1 go nowhere (efficiency = net move / path under max_eff) and mostly overlap
    the candle before (min_overlap of them). -> (bool, {"efficiency", "overlap"})"""
    seg = bars[max(0, i0):i1 + 1]
    if len(seg) < 6:
        return False, {"efficiency": None, "overlap": None}
    path = sum(abs(seg[k]["c"] - seg[k - 1]["c"]) for k in range(1, len(seg))) or 1e-9
    eff = abs(seg[-1]["c"] - seg[0]["o"]) / path
    ov = 0
    for k in range(1, len(seg)):
        a, b = seg[k - 1], seg[k]
        if min(a["h"], b["h"]) - max(a["l"], b["l"]) > 0.5 * min(span(a), span(b) or 1e-9):
            ov += 1
    overlap = ov / float(len(seg) - 1)
    return (eff < max_eff and overlap >= min_overlap), {"efficiency": round(eff, 3), "overlap": round(overlap, 3)}


def disrespected(bars, i0, i1):
    """Powell: FVGs disrespected AND regained (closed through, then reclaimed) both ways in the window
    = close the laptop. -> how many FVGs between i0 and i1 were inverted and then closed back."""
    n = 0
    for f in fvgs(bars, i0, i1):
        life = fvg_life(f, bars, i1)
        k = life["inverted"]
        if k is None:
            continue
        for j in range(k + 1, i1 + 1):
            b = bars[j]
            if (f["side"] == "bull" and b["c"] > f["top"]) or (f["side"] == "bear" and b["c"] < f["bottom"]):
                n += 1
                break
    return n
