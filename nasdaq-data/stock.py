#!/usr/bin/env python3
"""One stock's day for the guide's four models: its bars, its daily bias and map, its index and the
market's context, read the way day.py reads them. The entry, exit, scanner and time machine tools
read a stock through here.

    python3 nasdaq-data/stock.py NVDA                     # its daily bias, its map and the pre-open grade
    python3 nasdaq-data/stock.py NVDA --offline DIR --now "2026-12-07 10:30"

Live: TradingView, real-time for US stocks: today's 1-minute bars (5-minute with --interval 5m),
60 daily bars, the extended-hours 5-minute bars (the pre-market high, low and open), QQQ and SPY at
the same step (SMT; Powell's 10 AM correlation) and the market's context (SPY/QQQ/DIA/IWM daily
bias, the dollar index, NQ/ES overnight: ICT Ep9's exhausted overnight skips the AM). Offline: a
folder with 5m/ and 1d/ chart files, and 1m/, ext/ and index/ when they were saved (modeltest.py
--save), or one chart file for the bars. Bars count once they have closed. Not financial advice.
"""

import argparse
import datetime
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import us_data as E  # noqa: E402
import ict as I  # noqa: E402
import bias as B  # noqa: E402
import models as M  # noqa: E402
import newsday as N  # noqa: E402
import official as O  # noqa: E402

INDEXES = ("QQQ", "SPY")
HIST_SESSIONS = 16     # the sessions of 5-minute bars the 1H and 4H charts are built from (as day.py reads)


class StockError(Exception):
    pass


def index_of(sym):
    """QQQ for a NASDAQ listing, else SPY: the index a stock's SMT is read against."""
    return "QQQ" if E.LISTING.get(sym, E.HOME_LISTING) == "NASDAQ" else "SPY"


# ---------------------------------------------------------------- files

def read_bars(path):
    """A saved chart file (the tools' chart JSON, or {"symbol", "bars"}) -> (bars, meta)."""
    doc = json.loads(E.read_text(path))
    if "bars" in doc:
        if doc.get("exchange") and doc.get("symbol"):
            E.LISTING[doc["symbol"]] = doc["exchange"]
        return doc["bars"], doc
    bars, meta = E.bars_of_chart(doc)
    return bars, meta


def find_file(folder, sub, sym):
    for name in (sym + ".json", sym + ".json.gz"):
        p = os.path.join(folder, sub, name) if sub else os.path.join(folder, name)
        if os.path.exists(p):
            return p
    return None


def _offline(sym, path, interval):
    """-> (fine bars, step, daily, ext, index) from a saved folder or one chart file."""
    if os.path.isfile(path):
        bars, meta = read_bars(path)
        if meta.get("exchangeName") or meta.get("exchange"):
            E.LISTING.setdefault(sym, meta.get("exchangeName") or meta.get("exchange"))
        step = 1 if (len(bars) > 1 and bars[1]["t"] - bars[0]["t"] == 60) else 5
        return bars, step, [], None, {}
    p1 = find_file(path, "1m", sym) if interval == "1m" else None
    p5 = find_file(path, "5m", sym) or find_file(path, "", sym)
    if not (p1 or p5):
        raise StockError("no saved bars for %s in %s (want 5m/%s.json or 1m/%s.json)" % (sym, path, sym, sym))
    bars, _ = read_bars(p1 or p5)
    step = 1 if p1 else 5
    pd = find_file(path, "1d", sym)
    daily = read_bars(pd)[0] if pd else []
    px = find_file(path, "ext", sym)
    ext = read_bars(px)[0] if px else None
    index = {}
    for s in INDEXES:
        pi = find_file(path, "index", s)
        if pi:
            ib = read_bars(pi)[0]
            if len(ib) > 1 and (ib[1]["t"] - ib[0]["t"]) == 60 * step:
                index[s] = ib
    return bars, step, daily, ext, index


def extended(symbols, offline=None):
    """The extended-hours 5-minute bars of each symbol (the pre-market high, low and open for the map):
    TradingView, or a saved folder's ext/ files. -> {SYMBOL: bars}; a symbol without them is left out."""
    symbols = list(symbols or [])
    if not symbols:
        return {}
    if offline:
        out = {}
        for sym in symbols:
            p = find_file(offline, "ext", sym) if os.path.isdir(offline) else None
            if p:
                out[sym] = read_bars(p)[0]
        return out
    r = E.chart_many(symbols, "5m", 250, extended_hours=True)
    return dict((s, ser["bars"]) for s, ser in r["ok"].items())


def extremes(symbols, day, daily=None, offline=None):
    """Each symbol's all-time high and low before `day` (Werlein sets up nothing that draws past the all-time high:
    no left-side reference; Powell and ICT: the last buy stops, a target). TradingView's monthly candles, or a saved
    folder's 1mo/ files. -> {SYMBOL: (high, low)}; a symbol without them is left out."""
    symbols = list(symbols or [])
    if not symbols:
        return {}
    mo = {}
    if offline:
        for sym in symbols:
            p = find_file(offline, "1mo", sym) if os.path.isdir(offline) else None
            if p:
                mo[sym] = read_bars(p)[0]
    else:
        try:
            r = E.chart_many(symbols, "1mo", 600)
            mo = dict((s, ser["bars"]) for s, ser in r["ok"].items())
        except E.USDataError:
            mo = {}
    out = {}
    for sym, bars in mo.items():
        hi, lo = B.all_time(bars, (daily or {}).get(sym), day)
        if hi is not None:
            out[sym] = (hi, lo)
    return out


# ---------------------------------------------------------------- the market's context

def market_context(day, cfg=None, live=True):
    """SPY/QQQ/DIA/IWM daily bias, the dollar index and NQ/ES overnight (bias.market). -> (context, notes)"""
    notes = []
    if not live:
        return {}, notes
    idx, dxy, fut = {}, None, {}
    try:
        r = E.chart_many(["SPY", "QQQ", "DIA", "IWM"], "1d", 60)
        idx = dict((s, [b for b in ser["bars"] if E.et_of_ts(b["t"]).date() < day]) for s, ser in r["ok"].items())
        for s, e in r["errors"].items():
            notes.append("%s daily bars: %s" % (s, e))
    except E.USDataError as e:
        notes.append("index daily bars: %s" % e)
    try:
        ok, err = E._chart_once(["DXY"], {"DXY": "TVC:DXY"}, "1d", 60, False)
        dxy = [b for b in ok["DXY"]["bars"] if E.et_of_ts(b["t"]).date() < day] if "DXY" in ok else None
        notes += ["the dollar index: %s" % e for e in err.values()]
    except E.USDataError as e:
        notes.append("the dollar index: %s" % e)
    try:
        ok, err = E._chart_once(["NQ", "ES"], {"NQ": "CME_MINI:NQ1!", "ES": "CME_MINI:ES1!"}, "5m", 400, True)
        fut = dict((s, ser["bars"]) for s, ser in ok.items())
        notes += ["%s futures: %s" % (s, e) for s, e in err.items()]
    except E.USDataError as e:
        notes.append("NQ/ES futures: %s" % e)
    return B.market(idx, dxy, fut, day, cfg) or {}, notes


def market_lines(mkt):
    if not mkt:
        return []
    out = []
    ib = ", ".join("%s %s" % (s, v["bias"]) for s, v in sorted((mkt.get("indexes") or {}).items()))
    if ib:
        out.append("Indexes (daily bias): %s; risk %s." % (ib, mkt.get("risk")))
    if mkt.get("dxy"):
        out.append("Dollar index: %s, %+.2f%% over 5 days." % (mkt["dxy"]["bias"], mkt["dxy"]["change_5d_pct"]))
    for s, o in sorted(mkt.get("overnight", {}).items()):
        out.append("%s overnight: range %.2f%%%s." % (s, o["range_pct"], (", %+.2f%% before 07:00 New York" %
                                                                           o["pre7_run_pct"]) if
                                                     o.get("pre7_run_pct") is not None else ""))
    for s, w in sorted((mkt.get("week") or {}).items()):
        out.append(week_line(s, w))
    for f in mkt.get("flags", []):
        out.append("! " + f)
    return out


def week_line(sym, w):
    """The weekend prep's one line for an index (bias.week_outlook)."""
    if w["expect"] == "unclear":
        return "The week (%s): no clear expansion yet; last week's range %s-%s (%s)." % (
            sym, E.money(w["week_low"]) if w.get("week_low") else "-", E.money(w["week_high"]) if w.get("week_high")
            else "-", (w["why"] or ["no read"])[-1])
    d = w.get("draw")
    return "The week (%s): expected to expand %s (ICT Ep40: where it expands, never where it closes)%s." % (
        sym, w["expect"], ("; the draw at %s: %s" % (E.money(d[0]), d[1])) if d else "")


# ---------------------------------------------------------------- one stock's day

def load(sym, now_utc, offline=None, interval="1m", market=True, cfg=None):
    """Everything the models read for one stock on now_utc's New York day.
    -> {"symbol", "day", "now", "step", "bars" (today and before, raw), "daily", "ext", "index", "market",
        "notes", "source", "delay"}"""
    sym = E.norm_symbol(sym)
    day = E.to_et(now_utc).date()
    notes = []
    hist = None
    if offline:
        bars, step, daily, ext, index = _offline(sym, offline, interval)
        src, delay, mkt = "saved files (%s)" % offline, None, {}
    else:
        step = 1 if interval == "1m" else 5
        sess = E.session(day)
        mins = int((E.to_et(now_utc) - datetime.datetime.combine(day, E.REG_OPEN)).total_seconds() // 60) if sess else 0
        n = max(60, min(E.MAX_BARS, mins // step + 30))
        r = E.chart_many([sym] + [s for s in INDEXES if s != sym], interval, n)
        if sym not in r["ok"]:
            raise StockError("%s: %s" % (sym, r["errors"].get(sym) or "no bars from TradingView"))
        bars = r["ok"][sym]["bars"]
        delay = r["ok"][sym].get("delay_seconds")
        index = dict((s, r["ok"][s]["bars"]) for s in INDEXES if s in r["ok"])
        daily, ext = [], None
        try:
            daily = E.chart_one(sym, "1d", 60)["bars"]
        except E.USDataError as e:
            notes.append("daily bars: %s" % e)
        try:
            ext = E.chart_one(sym, "5m", 250, extended_hours=True)["bars"]
        except E.USDataError as e:
            notes.append("extended hours: %s" % e)
        if step == 1:                            # the sessions before today, for the 1H and 4H charts (bias.htf)
            try:
                hist = E.chart_one(sym, "5m", E.bars_for_days("5m", HIST_SESSIONS))["bars"]
            except E.USDataError as e:
                notes.append("1H/4H history: %s" % e)
        mkt, mnotes = market_context(day, cfg, True) if market else ({}, [])
        notes += mnotes
        notes += N.ensure(day, now_utc)[:1]      # the news rules read today's Red/Orange events
        if day == E.to_et(now_utc).date():       # and the numbers already out (TJR D19's fraction rule)
            err = O.refresh_actuals(day, now_utc)[1]
            if err:
                notes.append(err)
        src = "TradingView, real-time for US stocks"
    ath = atl = None                             # the all-time extremes: live, or a saved folder's 1mo/ file
    if not offline or os.path.isdir(offline):
        ath, atl = extremes([sym], day, {sym: daily}, offline).get(sym) or (None, None)
    return {"symbol": sym, "day": day, "now": now_utc, "step": step, "bars": bars, "daily": daily, "ext": ext,
            "index": index, "market": mkt, "notes": notes, "source": src, "delay": delay, "hist": hist,
            "ath": ath, "atl": atl}



def refresh(d, now_utc):
    """A loaded day's newest bars (the stock and its index), merged in place: the live minute's read."""
    day = d["day"]
    mins = int((E.to_et(now_utc) - datetime.datetime.combine(day, E.REG_OPEN)).total_seconds() // 60)
    n = max(10, min(E.MAX_BARS, mins // d["step"] + 10))
    r = E.chart_many([d["symbol"]] + [s for s in INDEXES if s != d["symbol"]], "1m" if d["step"] == 1 else "5m", n)
    if d["symbol"] not in r["ok"]:
        raise StockError("%s: %s" % (d["symbol"], r["errors"].get(d["symbol"]) or "no bars"))
    for s, ser in r["ok"].items():
        old = d["bars"] if s == d["symbol"] else d["index"].get(s, [])
        by_t = dict((b["t"], b) for b in old)
        by_t.update((b["t"], b) for b in ser["bars"])
        merged = [by_t[t] for t in sorted(by_t)]
        if s == d["symbol"]:
            d["bars"] = merged
            d["delay"] = ser.get("delay_seconds")
        else:
            d["index"][s] = merged
    d["now"] = now_utc
    return d

def closed(bars, now_utc, step):
    cut = E.ts_of(now_utc)
    return [b for b in bars or [] if b["t"] + 60 * step <= cut]


def with_ath(day_map, ath):
    """A day map with the all-time high (all_time(); a short's mirror gets its all-time low, flipped) among its
    levels: a target above (MAP_ABOVE), and Werlein's line (nothing past it to draw on)."""
    if ath:
        day_map["levels"]["ATH"] = ath
    return day_map


def context(d, cfg=None, upto_now=True, verdict=None):
    """The models' context for a loaded day (load()). Only bars closed by d["now"] (upto_now).
    -> {"c": models.context, "cs": the short side's (models.context_short, None with "shorts": "off"), "st": the
        day's settings, "verdict": the news verdict, "study": bool}"""
    cfg = cfg or {}
    day, step, sym = d["day"], d["step"], d["symbol"]
    st = M.day_settings(M.settings(cfg), day)
    cut = (lambda b: closed(b, d["now"], step)) if upto_now else (lambda b: b or [])
    bars = M.session_bars(cut(d["bars"]), day, step)
    index = dict((s, M.session_bars(cut(b), day, step)) for s, b in (d.get("index") or {}).items())
    daily = [b for b in d.get("daily") or [] if I.et(b).date() < day]
    o930 = bars[0]["o"] if bars else None
    v = verdict or N.verdict(day, N.load(N.LOCAL), cfg)
    vm = v if v["trade"] else dict(v, am=True, pm=True)       # a study day: the models see a normal day
    mkt = dict(d.get("market") or {})
    corr = M.index_corr_10(index, step) if len(bars) * step >= 30 else None
    if corr is not None:
        mkt["index_corr_10"] = corr
    ext = d.get("ext")
    c = M.context(sym, day, bars, daily, step, ext=ext, index=index, index_sym=index_of(sym), news=vm, mkt=mkt,
                  bias_=B.bias(daily, o930, whipsaw=N.fomc_days()),
                  day_map=with_ath(B.day_map(daily, day, ext, o930, d.get("hist") or d["bars"]), d.get("ath"))) \
        if bars else None
    cs = None
    if c is not None and st.get("shorts", "paper") != "off":
        # the paper short: the same models on the stock's mirror (models.context_short; a cash account cannot short)
        pv = M.pivot(o930)
        md = M.mirror_bars(M.trim_for(daily, pv), pv)
        hist = M.until_day(d.get("hist") or d["bars"], day)      # as bias.premarket and bias.htf read them
        ext_s = M.until_open(ext, day)
        cs = M.context_short(sym, day, bars, daily, step, pv, ext=ext, index=index, index_sym=index_of(sym), news=vm,
                             mkt=mkt, bias_=B.bias(md, pv - o930, whipsaw=N.fomc_days()),
                             day_map=with_ath(B.day_map(md, day, M.mirror_bars(M.trim_for(ext_s, pv), pv) if ext_s
                                                        else None, pv - o930, M.mirror_bars(M.trim_for(hist, pv), pv)),
                                              pv - d["atl"] if d.get("atl") else None))
    return {"c": c, "cs": cs, "st": st, "verdict": v, "study": not v["trade"], "bars": bars, "daily": daily}


# ---------------------------------------------------------------- printing

def bias_lines(b, day_map=None):
    """A stock's daily bias and map, as you read them."""
    out = ["Daily bias: %s (score %+.1f; the weekly %s)." % (b["bias"].upper(), b["score"], b["weekly"])]
    for w in b["why"]:
        out.append("  - " + w)
    g, why = B.preopen_grade(b)
    out.append("Pre-open grade (TJR D44): %s: %s." % (g, why))
    if day_map:
        lv = day_map.get("levels") or {}
        names = [k for k in ("PDH", "PDL", "PDC", "PWH", "PWL", "3DH", "3DL", "D2H", "D2L", "D3H", "D3L", "PMH", "PML",
                             "PMO", "O0830")
                 if lv.get(k) is not None] + sorted(k for k in lv if k.startswith("NWOG"))
        if names:
            out.append("The map: %s." % ", ".join("%s %s" % (k, E.px(lv[k])) for k in names))
        dr = day_map.get("draws") or {}
        if dr.get("above"):
            out.append("Draws above: %s." % ", ".join("%s %s" % (n, E.px(p)) for p, n in dr["above"][:3]))
        if dr.get("below"):
            out.append("Draws below: %s." % ", ".join("%s %s" % (n, E.px(p)) for p, n in dr["below"][:3]))
        for f in (day_map.get("three_day") or {}).get("flags") or []:
            out.append("  - " + f["text"])
    return out


def bias_report(sym, now_utc, offline=None, cfg=None):
    """One stock's daily bias, pre-open grade and map as you read them, on now_utc's day (the 09:30 open
    once it is there). Raises StockError."""
    d = load(sym, now_utc, offline, "5m", market=False, cfg=cfg)
    daily = [b for b in d["daily"] if I.et(b).date() < d["day"]]
    if len(daily) < 10:
        raise StockError("%s: fewer than 10 daily bars: no bias" % d["symbol"])
    bars = M.session_bars(closed(d["bars"], now_utc, d["step"]), d["day"], d["step"])
    o930 = bars[0]["o"] if bars else None
    out = ["%s  %s  %s" % (d["symbol"], E.cairo_et(now_utc, date=True), d["source"])]
    out += bias_lines(B.bias(daily, o930, whipsaw=N.fomc_days()), B.day_map(daily, d["day"], d["ext"], o930))
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description="One stock's daily bias, map and pre-open grade (never places orders).")
    ap.add_argument("symbol")
    ap.add_argument("--now", help='pretend it is this time: "2026-12-07 09:36" (New York) or "... 16:36 Cairo"')
    ap.add_argument("--offline", metavar="PATH", help="a saved folder (5m/, 1d/) or one chart file")
    ap.add_argument("--config", default=E.CONFIG)
    a = ap.parse_args(argv)
    try:
        now = E.parse_clock(a.now) if a.now else E.utc_now()
    except ValueError as e:
        print("--now %s" % e)
        return 1
    try:
        lines = bias_report(a.symbol, now, a.offline, E.read_json(a.config, {}) or {})
    except (StockError, E.USDataError) as e:
        print("stock.py: %s" % e)
        return 1
    for ln in lines:
        print(ln)
    print("Not financial advice.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
