#!/usr/bin/env python3
"""The pool and who is in play: shared by nasdaq-scanner (scan.py premarket and inplay),
modeltest.py and day.py, so the stocks you are shown are the stocks the models watch.

  pool_rows      every day-tradable US common stock over min_price, from TradingView's
                 screener (one request), with their pre-market numbers and next
                 earnings date
  premarket      the pre-market movers among them (gap and volume before 09:30)
  earnings_map   {SYMBOL: "YYYY-MM-DD HH:MM"} New York time of the next report
  history        5-minute bars (enough sessions for the relative volume) and daily
                 bars for a list of tickers, or the same from saved files
  rank           the candidates on one day (rule.candidate) and the in-play list
                 (rule.in_play)
  watchlist      the stocks in play for the models (green or red opening range)
  premarket_grade  a pre-market mover graded on its daily bias (TJR D44)
  in_play_info   a stock in play graded the guide's way: its daily bias, map and
                 pre-open grade (TJR D44)
  focus          today's FOCUS: the one chart that can get a ticket (TJR D29; "focus": 2 allows D4's two)

Every failure names the ticker and the reason; a ticker is never dropped silently.
"""

import datetime
import json
import os

import us_data as E
import rule as R
import bias as B
import newsday as N

POOL = 2000                  # every liquid US stock (about 1,700 over $5 and $20 million a day)
SESSIONS = R.DEFAULTS["rvol_days"] + 2
DAILY_BARS = 40


class PoolError(Exception):
    pass


def _f(x):
    try:
        return float(x)
    except (TypeError, ValueError):
        return None


def day_tradable(r, min_price, min_dollar_volume):
    """None when a screener row is a stock you can day trade here, else the reason: a common stock or
    depositary receipt (no preferred, fund, ETF, unit or warrant) over min_price whose average dollar volume
    (10-day average volume x price; the last session's value when there is no average) is at least
    min_dollar_volume."""
    if r.get("type") not in ("stock", "dr", None):
        return "not a stock (%s)" % r.get("type")
    specs = [str(x).lower() for x in (r.get("typespecs") or []) if x]
    bad = [x for x in specs if x in E.NOT_STOCKS]
    if bad:
        return "a %s, not a common stock" % bad[0]
    px = _f(r.get("close")) or 0
    if px < min_price:
        return "under $%g" % min_price
    avg = _f(r.get("average_volume_10d_calc"))
    dv = avg * px if avg else (_f(r.get("Value.Traded")) or 0)
    if min_dollar_volume and dv < min_dollar_volume:
        return "trades $%.1f million a day, under $%.0f million" % (dv / 1e6, min_dollar_volume / 1e6)
    return None


def pool_rows(cfg=None, limit=POOL, rows=None):
    """The pool, most traded first: every common stock (and depositary receipt) on the config's exchanges
    (default: NASDAQ, NYSE, NYSE American, Cboe) over min_price that trades at least min_dollar_volume a day.
    rows = saved screener rows (parse_scan output) instead of the network."""
    cfg = cfg or {}
    min_price = float(cfg.get("min_price") or R.DEFAULTS["min_price"])
    min_dv = float(cfg.get("min_dollar_volume") if cfg.get("min_dollar_volume") is not None
                   else R.DEFAULTS["min_dollar_volume"])
    exchanges = tuple(cfg.get("exchanges") or E.EXCHANGES)
    if rows is None:
        try:
            rows = E.universe(exchanges=exchanges, limit=max(limit * 2, 600), min_price=min_price,
                              min_value=min_dv / 4 if min_dv else None)
        except E.USDataError as e:
            raise PoolError(str(e))
    out = []
    blocked = {str(b).upper() for b in cfg.get("blocked") or []}
    for r in rows:
        if r.get("exchange") not in exchanges + (None,):
            continue
        try:
            sym = E.norm_symbol(r.get("symbol") or "")
        except E.USDataError:
            continue
        if not sym or sym in blocked or day_tradable(r, min_price, min_dv):
            continue
        out.append(dict(r, symbol=sym))
    out.sort(key=lambda r: (-(_f(r.get("Value.Traded")) or 0), r["symbol"]))
    return out[:limit]


def earnings_map(rows):
    """{SYMBOL: "YYYY-MM-DD HH:MM"} in New York time, from the screener's next earnings date."""
    out = {}
    for r in rows:
        ts = r.get("earnings_release_next_date")
        if isinstance(ts, (int, float)) and ts > 0:
            out[r["symbol"]] = E.et_of_ts(int(ts)).strftime("%Y-%m-%d %H:%M")
    return out


def earnings_today(emap, day):
    """The symbols that report between `day` 00:00 and the next session's open (New York time)."""
    start = datetime.datetime.combine(day, datetime.time(0, 0))
    end = datetime.datetime.combine(E.add_trading_days(day, 1), E.REG_OPEN)
    out = {}
    for s, w in (emap or {}).items():
        try:
            when = datetime.datetime.strptime(str(w)[:16], "%Y-%m-%d %H:%M")
        except ValueError:
            continue
        if start <= when < end:
            out[s] = "reports %s" % E.et_clock(when, date=True)
    return out


def premarket(rows, min_gap=2.0, min_volume=50000):
    """The pre-market movers: |premarket_gap| >= min_gap % on at least min_volume shares before the open.
    Biggest dollar volume before the open first."""
    out = []
    for r in rows:
        gap = _f(r.get("premarket_gap"))
        vol = _f(r.get("premarket_volume"))
        if gap is None or vol is None or abs(gap) < min_gap or vol < min_volume:
            continue
        px = _f(r.get("premarket_close")) or _f(r.get("close")) or 0
        out.append({"symbol": r["symbol"], "name": " ".join(str(r.get("description") or "").split())[:40],
                    "premarket_gap": round(gap, 2), "premarket_volume": int(vol),
                    "premarket_price": round(px, 4 if px < 1 else 2),
                    "premarket_dollars": int(vol * px), "rvol_10d": _f(r.get("relative_volume_10d_calc")),
                    "atr": _f(r.get("ATR")), "float": _f(r.get("float_shares_outstanding")),
                    "sector": r.get("sector")})
    out.sort(key=lambda x: (-x["premarket_dollars"], x["symbol"]))
    return out


def save_earnings(path, emap, now_utc):
    if not emap:
        return
    old = E.read_json(path, {}) or {}
    cur = dict(old.get("earnings") or {})
    cur.update(emap)
    E.write_json(path, {"created_by": "nasdaq-scanner", "as_of": now_utc.strftime("%Y-%m-%dT%H:%M:%SZ"),
                        "note": "Next earnings report, New York time (TradingView's screener).",
                        "earnings": cur})


# ---------------------------------------------------------------- bars

def read_saved(folder):
    """A folder with 5m/ and 1d/ chart files (modeltest.py --save writes it) -> ({sym: bars}, {sym: bars})."""
    def load(sub):
        out = {}
        d = os.path.join(folder, sub)
        if not os.path.isdir(d):
            return out
        for name in sorted(os.listdir(d)):
            if name.endswith((".json", ".json.gz")):
                doc = json.loads(E.read_text(os.path.join(d, name)))
                if "bars" in doc:                         # {"symbol", "exchange", "bars"} (modeltest.py --save)
                    bars, meta = doc["bars"], doc
                    if doc.get("exchange") and doc.get("symbol"):
                        E.LISTING[doc["symbol"]] = doc["exchange"]
                else:
                    bars, meta = E.bars_of_chart(doc)
                out[E.norm_symbol(meta.get("symbol") or name.split(".")[0])] = bars
        return out
    if not os.path.isdir(folder):
        raise PoolError("no folder %s (it wants 5m/ and 1d/ chart files)" % folder)
    return load("5m"), load("1d")


def history(symbols, sessions=SESSIONS, offline=None, progress=None):
    """5-minute bars for `sessions` sessions (today's included) and daily bars, for each ticker.
    -> (intraday, daily, failed) with failed = {SYMBOL: reason}."""
    if offline:
        intraday, daily = read_saved(offline)
        failed = {}
        for s in symbols:
            if s not in intraday:
                failed[s] = "no 5-minute file in %s/5m" % offline
        return ({s: intraday[s] for s in symbols if s in intraday},
                {s: daily[s] for s in symbols if s in daily}, failed)
    n = E.bars_for_days("5m", sessions)
    r5 = E.chart_many(symbols, "5m", n, progress=progress)
    r1 = E.chart_many(sorted(r5["ok"]), "1d", DAILY_BARS)
    failed = dict(r5["errors"])
    for s, e in r1["errors"].items():
        failed[s] = "daily bars: %s" % e
    return ({s: ser["bars"] for s, ser in r5["ok"].items()},
            {s: ser["bars"] for s, ser in r1["ok"].items()}, failed)


def closed_only(bars, now_utc, step=300):
    """Bars that have closed by now_utc (a bar counts once start + 5 minutes <= now)."""
    cut = E.ts_of(now_utc)
    return [b for b in bars if b["t"] + step <= cut]


def rank(intraday, daily, day, st, earnings=None, now_utc=None):
    """The rule on one day for every ticker. -> (candidates, in_play, skipped)
    candidates: every rule.candidate() (with "why_not" for the ones that do not qualify)
    in_play:    the top_n by RVOL that pass every floor (rule.in_play)
    skipped:    {SYMBOL: reason} for tickers with no complete range today"""
    cands, skipped = [], {}
    n = st["range_minutes"] // R.STEP
    for sym in sorted(intraday):
        bars = intraday[sym]
        if now_utc is not None:
            bars = closed_only(bars, now_utc)
        days = R.day_slots(bars)
        if day not in days or any(i not in days[day] for i in range(n)):
            skipped[sym] = "no complete %d-minute range on %s" % (st["range_minutes"], day.isoformat())
            continue
        ctx = R.daily_context([b for b in daily.get(sym, []) if E.et_of_ts(b["t"]).date() < day])
        c = R.candidate(sym, days, day, ctx, st, earnings)
        if c is not None:
            cands.append(c)
    return cands, R.in_play(cands, st), skipped


# reasons rule.py's in-play test gives that do not keep a stock off the models' watchlist: its RVOL floor
# is the watchlist's own min_rvol, and a red opening range is often the raid the models buy (ICT's Judas swing)
SOFT_WHY = ("the opening range is red", "relative volume ")


def watchlist(cands, n, min_rvol, halted=None, earnings=None):
    """The stocks in play for the models: the highest opening-range RVOL first, green or red, without a
    data problem, earnings today or a halt."""
    out = []
    for c in sorted(cands, key=lambda c: (-(c.get("rvol") or 0), c["symbol"])):
        why = c.get("why_not") or ""
        if (why and not why.startswith(SOFT_WHY)) or c.get("rvol") is None or c["rvol"] < min_rvol:
            continue
        if halted and c["symbol"] in halted:
            continue
        if earnings and c["symbol"] in earnings:
            continue
        out.append(c)
    return out[:n]


def before(daily, day):
    """The daily bars from before `day` (today's bar is not a closed day yet)."""
    return [b for b in daily or [] if E.et_of_ts(b["t"]).date() < day]


def in_play_info(c, daily, day, ext=None, gap=None, whipsaw=None, hist=None, ath=None):
    """A stock in play (a watchlist() candidate) graded the guide's way: its daily bias on the 09:30 open
    (bias.py; whipsaw = the FOMC dates whose wicks the range leaves out, ICT Ep40), its map (ext: the
    extended-hours bars, for the pre-market high, low and open; hist: its 5-minute bars of the sessions
    before, for the 1H and 4H charts; ath: its all-time high, stock.extremes) and the pre-open grade (TJR D44: skip
    chop, conflicting time frames and counter-daily trades; D34: the 4H against the daily).
    -> {"daily", "bias", "map", "grade": (grade, why), "catalyst"}"""
    dd = before(daily, day)
    o930 = (c.get("range") or {}).get("open")
    b = B.bias(dd, o930, whipsaw=N.fomc_days() if whipsaw is None else whipsaw)
    m = B.day_map(dd, day, ext, o930, hist)
    if ath:
        m["levels"]["ATH"] = ath
    return {"daily": dd, "bias": b, "map": m, "grade": B.preopen_grade(b, m),
            "catalyst": "opening-range RVOL %.1fx%s" % (
                c["rvol"], (", a %+.1f%% pre-market gap" % gap) if gap and abs(gap) >= 2 else "")}


def in_play_info_short(c, daily, day, ext=None, gap=None, whipsaw=None, hist=None, atl=None):
    """The short side of a stock in play (paper only): in_play_info() on the stock's mirror around the pivot of its
    09:30 open (models.context_short), so a bearish daily grades A or B the way a bullish one does for a long
    (atl: the all-time low, the mirror's all-time high).
    -> {"pivot", "daily" (the real bars), "bias", "map", "grade", "catalyst"} (bias and map are the mirror's)"""
    import models as M
    o930 = (c.get("range") or {}).get("open")
    if not o930:
        return None
    pv = M.pivot(o930)
    dd = before(daily, day)
    md = M.mirror_bars(M.trim_for(dd, pv), pv)
    mc = dict(c, range=dict(c.get("range") or {}, open=pv - o930))
    ext, hist = M.until_open(ext, day), M.until_day(hist, day)       # the bars bias.premarket and bias.htf read
    out = in_play_info(mc, md, day, M.mirror_bars(M.trim_for(ext, pv), pv) if ext else None, gap, whipsaw,
                       M.mirror_bars(M.trim_for(hist, pv), pv) if hist else None, pv - atl if atl else None)
    lo = min([b["l"] for b in md] or [0])
    hi = max([b["h"] for b in md] or [pv])
    out["grade"] = (out["grade"][0], M.translate(out["grade"][1], pv, (lo - 0.25 * (hi - lo), hi + 0.25 * (hi - lo))))
    out["daily"] = dd
    out["pivot"] = pv
    return out


def side_of(inf):
    """The side a stock in play can be traded on today: ("long"|"short", (grade, why)). A short only when its long
    grade is skip and its short grade is not (the two never both pass: a daily bias is one or the other)."""
    sh = inf.get("short")
    if inf["grade"][0] == "skip" and sh and sh["grade"][0] in GRADE_ORDER:
        return "short", sh["grade"]
    return "long", inf["grade"]


def premarket_grade(m, daily, day):
    """A pre-market mover (premarket()) graded before the open (TJR D44: 30 minutes before; skip chop,
    conflicting time frames and counter-daily trades) on its daily bias at the pre-market price.
    -> (grade, why, bias), or None with fewer than 10 daily bars."""
    dd = before(daily, day)
    if len(dd) < 10:
        return None
    price = m.get("premarket_price") or dd[-1]["c"] * (1 + float(m.get("premarket_gap") or 0) / 100.0)
    b = B.bias(dd, price)
    g, why = B.preopen_grade(b)
    return g, why, b


GRADE_ORDER = {"A+": 0, "A": 1, "B": 2}


def clean_1h(inf):
    """True when the stock's 1H chart is clean (bias.chop): ICT Ep19's Rattlesnake rule picks the clean chart."""
    if side_of(inf)[0] == "short":
        inf = inf["short"]
    ch = (((inf.get("map") or {}).get("htf") or {}).get("1H") or {}).get("chop")
    return bool(ch and ch["clean"])


def focus(watch, info, n):
    """Today's FOCUS (TJR D29: the single-chart rule; D4: one or two at most): the n best of the stocks in
    play by pre-open grade (A before B; "skip" never) on the side they can be traded (side_of: a bearish daily
    grades the paper short), then the clean 1H charts first (ICT Ep19's Rattlesnake rule: compare clean structure
    with chop), a long before a short, then by opening-range RVOL (the order of `watch`). n = 0: every stock in
    play. -> [symbols], best first."""
    if not n:
        return list(watch)
    ranked = [s for s in watch if side_of(info[s])[1][0] in GRADE_ORDER]
    ranked.sort(key=lambda s: (GRADE_ORDER[side_of(info[s])[1][0]], 0 if clean_1h(info[s]) else 1,
                               0 if side_of(info[s])[0] == "long" else 1, watch.index(s)))
    return ranked[:n]
