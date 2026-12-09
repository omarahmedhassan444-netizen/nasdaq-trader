"""The stocks in play, in one place: which US stocks the guide's four setups watch today.

day.py, modeltest.py and nasdaq-scanner pick them through these functions, so the stocks you
test are the stocks you trade. This file does not trade anything: the only setups this pack
trades are the study guide's (models.py: ICT 2022, TJR, Werlein, Powell 10 AM).

  1. The pool: US common stocks over min_price ($5) with min_dollar_volume ($20 million a day
     over 20 days) and a 14-day ATR of at least $0.50.
  2. In play: the opening range is the first range_minutes (5: the 09:30 bar, 16:30 Cairo). Its
     relative volume (RVOL) is that bar's volume over its average on the last 14 sessions (the
     same feed both sides, so the ratio is fair): the stocks the market trades hardest today
     (TJR D25: the highest odds are at the open). pool.watchlist keeps the highest, green or red
     (a red opening range is often the raid the models buy: ICT's Judas swing).

All times here are New York (the market's clock); the tools print them in Cairo time
(New York + 7 hours, + 6 in a few weeks of spring and autumn). Not financial advice.
"""

import datetime
import statistics

import us_data as U

DEFAULTS = {"range_minutes": 5, "min_rvol": 1.0, "top_n": 20, "min_price": 5.0, "min_dollar_volume": 20e6,
            "min_atr": 0.5, "rvol_days": 14}
STEP = 5                     # minutes a bar
SESSION_BARS = 78            # 09:30 to 16:00 in 5-minute bars
MIN_HISTORY = 10             # sessions of first-bar volume needed for an RVOL


class RuleError(Exception):
    pass


def settings(cfg=None, **over):
    """The rule's settings: DEFAULTS, then the config's keys, then explicit overrides."""
    s = dict(DEFAULTS)
    for k in DEFAULTS:
        if cfg and cfg.get(k) not in (None, ""):
            s[k] = cfg[k]
    for k, v in over.items():
        if v is not None:
            s[k] = v
    s["range_minutes"] = int(s["range_minutes"])
    if s["range_minutes"] <= 0 or s["range_minutes"] % STEP:
        raise RuleError("range_minutes must be a multiple of 5 (5, 15, 30)")
    return s


def hhmm(text):
    h, m = str(text).split(":")
    return datetime.time(int(h), int(m))


def tick(price):
    """US stocks quote in cents over $1, in hundredths of a cent under $1."""
    return 0.0001 if price < 1 else 0.01


def shift_for_close(day, t, cal=None):
    """A clock time moves up with an early close: 15:50 becomes 12:50 when the market closes at 13:00."""
    s = U.session(day, cal)
    if not s or s[1] >= U.REG_CLOSE:
        return t
    dt = datetime.datetime.combine(day, t) - (datetime.datetime.combine(day, U.REG_CLOSE) -
                                              datetime.datetime.combine(day, s[1]))
    return dt.time()


# ---------------------------------------------------------------- bars

def day_slots(bars, cal=None):
    """[{t,o,h,l,c,v}] (5-minute) -> {date: {slot: bar}}: regular-session bars, slot 0 = 09:30."""
    out = {}
    for b in bars:
        local = U.et_of_ts(b["t"])
        m = U.minutes_of(local) - 570
        if m < 0 or m % STEP:
            continue
        s = U.session(local.date(), cal)
        if not s or local.time() >= s[1]:
            continue
        out.setdefault(local.date(), {})[m // STEP] = b
    return out


def full_session(slots, day, cal=None):
    """{slot: bar} -> [bar] for every slot of the day's session, gaps filled flat at the last close
    (no trade means no change). None if the first bar is missing."""
    s = U.session(day, cal)
    if not s or 0 not in slots:
        return None
    n = (U.minutes_of(s[1]) - 570) // STEP
    row = []
    for i in range(n):
        b = slots.get(i)
        if b is None:
            pc = row[-1]["c"]
            b = {"t": None, "o": pc, "h": pc, "l": pc, "c": pc, "v": 0, "filled": True}
        row.append(b)
    return row


def opening_range(slots, n):
    """The first n bars -> {"high","low","open","close","volume","bars"} or None if any is missing."""
    if any(i not in slots for i in range(n)):
        return None
    bs = [slots[i] for i in range(n)]
    return {"high": max(b["h"] for b in bs), "low": min(b["l"] for b in bs), "open": bs[0]["o"],
            "close": bs[-1]["c"], "volume": sum(b["v"] for b in bs), "bars": n}


def daily_context(daily_bars):
    """Daily bars -> {date: {"atr", "dollar_volume", "prev_close"}}, each from the days BEFORE that date:
    the 14-day average true range, the 20-day average dollar volume, the last close. One pass."""
    out, trs, dvs, prev = {}, [], [], None
    for b in daily_bars:
        d = U.et_of_ts(b["t"]).date()
        out[d] = {"atr": statistics.mean(trs[-14:]) if len(trs) >= 14 else None,
                  "dollar_volume": statistics.mean(dvs[-20:]) if len(dvs) >= 10 else None,
                  "prev_close": prev["c"] if prev else None}
        trs.append(b["h"] - b["l"] if prev is None else max(b["h"], prev["c"]) - min(b["l"], prev["c"]))
        dvs.append(b["v"] * b["c"])
        prev = b
    if prev is not None:   # the day after the last daily bar (today, before its daily bar exists)
        out["next"] = {"atr": statistics.mean(trs[-14:]) if len(trs) >= 14 else None,
                       "dollar_volume": statistics.mean(dvs[-20:]) if len(dvs) >= 10 else None,
                       "prev_close": prev["c"], "after": U.et_of_ts(prev["t"]).date()}
    return out


def context_on(ctx, day):
    """The daily context for `day`: its own entry, or "next" when the daily bars stop before it."""
    if day in ctx:
        return ctx[day]
    nxt = ctx.get("next")
    if nxt and day > nxt["after"]:
        return nxt
    return {"atr": None, "dollar_volume": None, "prev_close": None}


# ---------------------------------------------------------------- in play

def range_volumes(days, n):
    """{date: the opening range's volume} for every day with a complete range."""
    out = {}
    for d, sl in days.items():
        r = opening_range(sl, n)
        if r:
            out[d] = r["volume"]
    return out


def candidate(sym, days, day, ctx, st, earnings=None, volumes=None):
    """One stock on one day -> a candidate dict (with "why_not" when it does not qualify), or None
    when today's range is not complete yet. days = day_slots() of its 5-minute bars, ctx =
    daily_context() of its daily bars, volumes = range_volumes() (computed here when not given)."""
    n = st["range_minutes"] // STEP
    today = days.get(day) or {}
    orr = opening_range(today, n)
    if not orr:
        return None
    vols = volumes if volumes is not None else range_volumes(days, n)
    prior = [vols[d] for d in sorted(x for x in vols if x < day)[-int(st["rvol_days"]):]]
    dc = context_on(ctx, day)
    c = {"symbol": sym, "date": day.isoformat(), "range": orr, "rvol": None, "atr": dc["atr"],
         "dollar_volume": dc["dollar_volume"], "prev_close": dc["prev_close"],
         "green": orr["close"] > orr["open"], "why_not": None}
    if len(prior) >= MIN_HISTORY and statistics.mean(prior) > 0:
        c["rvol"] = round(orr["volume"] / statistics.mean(prior), 2)
    c["gap_pct"] = round((orr["open"] / c["prev_close"] - 1) * 100, 2) if c["prev_close"] else None
    min_dv, min_atr = float(st["min_dollar_volume"] or 0), float(st["min_atr"] or 0)
    if orr["open"] < float(st["min_price"]):
        c["why_not"] = "under $%g" % float(st["min_price"])
    elif min_dv > 0 and (c["dollar_volume"] is None or c["dollar_volume"] < min_dv):
        c["why_not"] = ("no daily bars for its dollar volume" if c["dollar_volume"] is None
                        else "thin (under $%gM a day)" % (min_dv / 1e6))
    elif min_atr > 0 and (c["atr"] is None or c["atr"] < min_atr):
        c["why_not"] = ("no daily bars for its ATR" if c["atr"] is None
                        else "moves too little (ATR under $%.2f)" % min_atr)
    elif c["rvol"] is None:
        c["why_not"] = "not enough history for its relative volume"
    elif c["rvol"] < float(st["min_rvol"]):
        c["why_not"] = "relative volume %.2fx under %.2fx" % (c["rvol"], float(st["min_rvol"]))
    elif not c["green"]:
        c["why_not"] = "the opening range is red (long only)"
    elif earnings and sym in earnings:
        c["why_not"] = "earnings %s" % earnings[sym]
    return c


def in_play(cands, st):
    """The qualifying candidates, highest RVOL first, at most top_n."""
    ok = [c for c in cands if c and not c["why_not"]]
    ok.sort(key=lambda c: (-c["rvol"], c["symbol"]))
    return ok[:int(st["top_n"])]
