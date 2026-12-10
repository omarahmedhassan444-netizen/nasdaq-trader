#!/usr/bin/env python3
"""Chart Scanner for nasdaq-scanner: which US stocks the guide's four setups (ICT 2022, TJR, Werlein,
Powell 10 AM) watch today, graded the guide's way. It reads the market through the same code as
day.py (nasdaq-data/pool.py), so the stocks you are shown are the stocks the models watch.

    python3 scan.py premarket                   # before the open: the day, the market, the movers graded
    python3 scan.py inplay                      # after 16:35 Cairo (09:35 ET): the stocks in play and FOCUS
    python3 scan.py inplay --offline tests/fixtures/day1m --now "2026-12-07 09:36"
    python3 scan.py bias NET                    # one stock: its daily bias, pre-open grade and map
    python3 scan.py universe                    # the pool -> trader-us/universe.txt
    python3 scan.py week                        # the weekend prep: next week's news and expansion

premarket  The pre-market markup (the ICT checklist's steps 6-10, TJR D44), from 15:00 Cairo:
           - the day: the economic calendar's verdict (nasdaq-data/newsday.py): trade or study, the
             size, the news blackouts (ICT Ep10, Ep35-37, Ep40; TJR D19);
           - the market: SPY/QQQ/DIA/IWM's daily bias, the dollar index (ICT's teeter-totter, risk on or
             off) and NQ/ES overnight (an exhausted overnight skips the AM: ICT Ep9);
           - the pool: every common stock on NASDAQ, NYSE, NYSE American and Cboe over $5 that trades
             $20 million a day (TradingView's screener, one request), and among them the movers: a
             pre-market gap of --min-gap (2%) or more on --min-volume (50,000) shares;
           - each mover graded on its daily bias at the pre-market price (TJR D44: grade 30 minutes
             before the open; A = bullish daily with the weekly rising, B = bullish daily, the weekly in
             a range; skip = chop, a bullish daily inside a falling weekly, or a bearish daily: a bearish
             one is graded for the paper short at 09:35, by inplay);
           - earnings dates (trader-us/earnings.json; a stock reporting today is left out).
           Movers are candidates, not picks: at 09:35 the opening range decides (inplay).

inplay     The stocks in play, as day.py picks them at 16:35 Cairo (09:35 ET): every stock in the pool
           ranked by its opening range's relative volume (the 09:30 bar's volume against its own last 14
           sessions: the stocks the market trades hardest today; TJR D25: the best odds are at the open).
           The 20 highest over 1.5x (config "watch_n", "watch_min_rvol"), green or red (a red opening
           range is often the raid the models buy: ICT's Judas swing), without earnings today or a halt
           (Nasdaq Trader's halt list). Each is graded on its daily bias at the 09:30 open (TJR D44), and
           the "focus" (1) best grade (A before B, a clean 1H chart before a choppy one: ICT Ep19's
           Rattlesnake rule, then the higher RVOL) is today's FOCUS: the only stock that can get a
           ticket (TJR D29: the single-chart rule; "focus": 2 allows D4's one or two). A muddy 1H chart
           is skipped. A bearish daily grades the PAPER short the same way (the guide teaches both sides; a
           cash account cannot short): "SHORT (paper)", and a long ranks before a short of the same grade
           ("shorts": "off" in models_settings leaves them out). For each FOCUS stock it prints the map you
           mark before trading (the ICT checklist's
           steps 6-9): yesterday's, last week's and the 3-day highs and lows, the pre-market high, low
           and open, the 08:30 open, the opening gaps, the draws on liquidity, the 3-day profile.
           Writes trader-us/watchlist.json ("focus" and every stock in "hits").

bias       One stock's daily bias, pre-open grade and map (nasdaq-data/stock.py).

universe   The pool, one SYMBOL|Name a line, most traded (in dollars) first.

week       The weekend prep (ICT's checklist step 3, TJR D43's Sunday routine), for the coming week on a
           weekend: each day's news verdict; for QQQ and SPY, will the week expand higher or lower (the
           daily bias and the weekly line chart; never where it closes), the draw (last week's high or low,
           an untaken weekly high or low, an unfilled new-week opening gap), May's seasonal; and your
           Sunday routine. Writes trader-us/week.json. day.py prints the same weekly read every morning.

A scan is a list of charts the guide's models watch, never a list of stocks to buy: only a setup of
the four models (nasdaq-entry: entry.py check) makes a ticket. Bars count only once complete. Every
time prints in Cairo time with New York (ET) in brackets; --now takes New York time or Cairo time
with the word Cairo ("2026-12-07 16:36 Cairo"). The JSON files keep New York times.

Data: TradingView, real-time for US stocks (Cboe One). Tickers that fail are listed, never dropped
silently. --offline: premarket and universe read a saved screener JSON (premarket's --daily DIR adds
1d/ chart files for the grades); inplay and bias read a folder with 5m/ and 1d/ chart files (and ext/
for the pre-market levels), as modeltest.py --save writes it. Not financial advice. Exit code 0 when
the scan found something, 1 when it did not or could not run.
"""

import argparse
import datetime
import json
import os
import re
import sys
import time

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "nasdaq-data"))
import us_data as E  # noqa: E402
import rule as R  # noqa: E402
import pool as P  # noqa: E402
import models as M  # noqa: E402
import newsday as N  # noqa: E402
import stock as S  # noqa: E402
import bias as B  # noqa: E402

DEFAULT_UNIVERSE = os.path.join(E.WORK, "universe.txt")
DEFAULT_WATCHLIST = os.path.join(E.WORK, "watchlist.json")
DEFAULT_EARNINGS = os.path.join(E.WORK, "earnings.json")
NOTE = ("A scan is a list of charts the guide's models watch, not a list of stocks to buy: only a setup of the "
        "four models makes a ticket.")


class ScanError(Exception):
    pass


# ---------------------------------------------------------------- helpers

def parse_now(text):
    """--now -> naive UTC: New York time, or Cairo time with the word Cairo, or ...Z. Empty: the real clock."""
    if not text:
        return E.utc_now()
    try:
        return E.parse_clock(text)
    except ValueError as e:
        raise ScanError("--now %s" % e)


def read_config(path):
    if not path or not os.path.exists(path):
        return {}
    try:
        with open(path, encoding="utf-8") as fh:
            cfg = json.load(fh)
    except ValueError as e:
        raise ScanError("%s is not valid JSON: %s" % (path, e))
    return cfg if isinstance(cfg, dict) else {}


def saved_rows(path):
    """A saved screener answer: TradingView's raw JSON ({"data": [...]}) or a list of rows."""
    if not os.path.exists(path):
        raise ScanError("no offline file %s" % path)
    text = E.read_text(path)
    try:
        doc = json.loads(text)
    except ValueError:
        raise ScanError("%s is not JSON" % path)
    if isinstance(doc, list):
        return [r for r in doc if isinstance(r, dict) and r.get("symbol")]
    return E.parse_scan(text)


def symbols_from_file(path):
    """A watchlist.json ("hits"), a list, or a text file of SYMBOL|Name lines."""
    if not os.path.exists(path):
        raise ScanError("no file at %s" % path)
    text = E.read_text(path)
    if text.lstrip().startswith(("{", "[")):
        try:
            doc = json.loads(text)
        except ValueError as e:
            raise ScanError("%s is not valid JSON: %s" % (path, e))
        items = (doc.get("hits") or doc.get("stocks") or []) if isinstance(doc, dict) else doc
        return [str(x.get("symbol") if isinstance(x, dict) else x).upper() for x in items if x]
    return [ln.split("|")[0].strip().upper() for ln in text.splitlines() if ln.strip() and not ln.startswith("#")]


def session_day(now):
    """Today's New York session if it has not closed yet, else the next one."""
    local = E.to_et(now)
    sess = E.session(local.date())
    if sess and local.time() < sess[1]:
        return local.date()
    nxt = E.next_open(local.date())
    if not nxt:
        raise ScanError("no US session in the next 20 days after %s" % local.date())
    return datetime.date.fromisoformat(nxt[:10])


def failed_lines(failed, show=8):
    if not failed:
        return []
    items = sorted(failed.items())
    out = ["%d ticker%s failed (listed, not dropped): %s%s." % (
        len(items), "" if len(items) == 1 else "s", ", ".join("%s (%s)" % (s, e) for s, e in items[:show]),
        (" and %d more" % (len(items) - show)) if len(items) > show else "")]
    return out


def day_lines(day, cfg):
    """The economic calendar's verdict for the day (newsday.py), as you read it."""
    v = N.verdict(day, N.load(N.LOCAL), cfg)
    return v, N.lines(v, day)


def progress(a, msg):
    if not getattr(a, "json", False) and not getattr(a, "quiet", False):
        print(msg, file=sys.stderr)


# ---------------------------------------------------------------- commands

def cmd_premarket(a):
    now = parse_now(a.now)
    cfg = read_config(a.config)
    day = session_day(now)
    local = E.to_et(now)
    v, vlines = day_lines(day, cfg)
    rows = P.pool_rows(cfg, a.limit, saved_rows(a.offline) if a.offline else None)
    movers = P.premarket(rows, a.min_gap, a.min_volume)
    emap = P.earnings_map(rows)
    today_e = P.earnings_today(emap, day)
    mkt, notes = S.market_context(day, cfg, live=not a.offline)
    graded = movers[:a.show]
    daily, failed = {}, {}
    syms = [m["symbol"] for m in graded]
    if syms and a.daily:
        for sym in syms:
            p = S.find_file(a.daily, "1d", sym)
            if p:
                daily[sym] = S.read_bars(p)[0]
    elif syms and not a.offline:
        r = E.chart_many(syms, "1d", P.DAILY_BARS + 20)
        daily = dict((s, ser["bars"]) for s, ser in r["ok"].items())
        failed = dict(r["errors"])
    for m in movers:
        if m["symbol"] in today_e:
            m["earnings"] = today_e[m["symbol"]]
        gr = P.premarket_grade(m, daily.get(m["symbol"]), day) if m["symbol"] in daily else None
        if gr:
            m["grade"], m["grade_why"], m["bias"] = gr[0], gr[1], gr[2]["bias"]
    order = {"A": 0, "B": 1, "skip": 2}
    ranked = sorted(graded, key=lambda m: (order.get(m.get("grade"), 3), -m["premarket_dollars"]))
    doc = {"created_by": "nasdaq-scanner scan.py", "created_at": now.strftime("%Y-%m-%dT%H:%M:%SZ"),
           "mode": "premarket", "market": "US", "currency": "USD", "as_of": "%s ET" % local.strftime("%Y-%m-%d %H:%M"),
           "as_of_cairo": E.cairo_stamp(now), "session": day.isoformat(), "universe": len(rows),
           "source": "offline" if a.offline else "tradingview", "day": {"trade": v["trade"], "size": v["size"],
                                                                         "reasons": v["reasons"]},
           "market_context": dict((k, mkt.get(k)) for k in ("risk", "flags", "skip_am") if k in mkt),
           "filters": {"min_gap": a.min_gap, "min_volume": a.min_volume}, "earnings_today": today_e,
           "note": NOTE, "hits": movers}
    if not a.no_write:
        E.write_json(a.out, doc)
        P.save_earnings(a.earnings_out, emap, now)
    if a.json:
        print(json.dumps(doc, indent=2))
        return 0 if movers else 1
    print("Pre-market markup, %s, for the session of %s." % (E.cairo_et(now, date=True), day.strftime("%a %Y-%m-%d")))
    if E.phase(local) != "pre-market" and not a.offline and day == local.date():
        print("Note: it is %s, not pre-market (%s to %s): the pre-market numbers may be stale." % (
            E.phase(local), E.et_clock("04:00", day), E.et_clock("09:30", day)))
    print("The day: " + vlines[0].split(": ", 1)[1])
    for ln in vlines[1:]:
        print(ln)
    for ln in S.market_lines(mkt):
        print("The market: " + ln)
    for n_ in notes[:3]:
        print("note: " + n_)
    print("The pool: %d stocks you can day trade (common stocks over $%g trading $%.0f million a day or more)." % (
        len(rows), float(cfg.get("min_price") or R.DEFAULTS["min_price"]),
        float(cfg.get("min_dollar_volume") if cfg.get("min_dollar_volume") is not None
              else R.DEFAULTS["min_dollar_volume"]) / 1e6))
    if movers:
        print("%d moving before the open (a gap of %g%%+ either way on %s+ shares); the %d with the most pre-market "
              "dollars, graded on the daily bias (TJR D44), A first:" % (
                  len(movers), a.min_gap, "{:,}".format(a.min_volume), len(graded)))
        for m in ranked:
            print("  %-6s %+7.2f%%  %10s  %9s shares  %-4s %s%s" % (
                m["symbol"], m["premarket_gap"], E.money(m["premarket_price"]), "{:,}".format(m["premarket_volume"]),
                m.get("grade") or "-", m.get("grade_why") or ("no daily bars" if a.offline and not a.daily
                                                               else "fewer than 10 daily bars"),
                ("  EARNINGS " + m["earnings"]) if m.get("earnings") else ""))
    else:
        print("No pre-market movers over the floors.")
    for ln in failed_lines(failed):
        print(ln)
    if today_e:
        print("Earnings today or before the next open (left out while \"earnings_blackout\" is true): %s." % (
            ", ".join(sorted(today_e)[:20]) + (" and %d more" % (len(today_e) - 20) if len(today_e) > 20 else "")))
    if not a.no_write:
        print("Wrote %s (mode premarket) and the earnings dates to %s." % (a.out, a.earnings_out))
    print("These are candidates, not picks: at %s the opening range picks the stocks in play and today's FOCUS "
          "(scan.py inplay; day.py does it itself). %s Not financial advice." % (E.et_clock("09:35", day), NOTE))
    return 0 if movers else 1


def cmd_inplay(a):
    t0 = time.time()
    now = parse_now(a.now)
    cfg = read_config(a.config)
    st_r = R.settings(cfg)
    st = M.settings(cfg)
    local = E.to_et(now)
    day = local.date()
    ok, why = E.trading_day(day)
    if not ok:
        raise ScanError("No US session on %s (%s)." % (day.strftime("%a %Y-%m-%d"), why))
    range_end = datetime.datetime.combine(day, E.REG_OPEN) + datetime.timedelta(minutes=st_r["range_minutes"])
    if local < range_end:
        raise ScanError("It is %s: the %d-minute opening range closes at %s. Run inplay after that." % (
            E.cairo_et(now), st_r["range_minutes"], E.cairo_et(E.et_to_utc(range_end))))
    v, vlines = day_lines(day, cfg)
    rows = []
    if a.symbols:
        symbols = [E.norm_symbol(x) for x in re.split(r"[,\s]+", a.symbols) if x]
    elif a.universe:
        symbols = symbols_from_file(a.universe)[:a.limit]
    elif a.offline:
        symbols = sorted(P.read_saved(a.offline)[0])[:a.limit]
    else:
        rows = P.pool_rows(cfg, a.limit)
        symbols = [r["symbol"] for r in rows]
    gaps = dict((r["symbol"], r.get("premarket_gap")) for r in rows)
    earnings = {}
    if cfg.get("earnings_blackout", True):
        edoc = E.read_json(a.earnings, {}) or {}
        earnings = P.earnings_today(edoc.get("earnings") or {}, day)
    halted, halt_note = set(), None
    if not a.offline:
        try:
            halted = set(s for s, h in E.halts_today(now).items() if E.halted_now(h))
        except E.USDataError as e:
            halt_note = "today's halts were not read (%s)" % e
    progress(a, "Reading %d sessions of 5-minute bars and %d daily bars for %d stocks..." % (
        P.SESSIONS, P.DAILY_BARS, len(symbols)))
    intraday, daily, failed = P.history(symbols, P.SESSIONS, a.offline,
                                        progress=lambda k, n: progress(a, "  %d of %d" % (k, n)) if k % 200 == 0
                                        else None)
    cands, _, skipped = P.rank(intraday, daily, day, st_r, earnings, now)
    n_watch = a.watch or int(cfg.get("watch_n") or 20)
    min_rvol = a.min_rvol if a.min_rvol is not None else float(cfg.get("watch_min_rvol") or 1.5)
    wl = P.watchlist(cands, n_watch, min_rvol, halted, earnings)
    watch = [c["symbol"] for c in wl]
    ext = S.extended(watch, a.offline)
    info = {}
    for c in wl:
        info[c["symbol"]] = P.in_play_info(c, daily.get(c["symbol"]), day, ext.get(c["symbol"]), gaps.get(c["symbol"]),
                                           hist=intraday.get(c["symbol"]))
        if st.get("shorts", "paper") != "off":     # the paper short (day.py's): the models on the stock's mirror
            info[c["symbol"]]["short"] = P.in_play_info_short(c, daily.get(c["symbol"]), day, ext.get(c["symbol"]),
                                                              gaps.get(c["symbol"]), hist=intraday.get(c["symbol"]))
    focus_n = int(st.get("focus") or 0)
    focus = P.focus(watch, info, focus_n)
    hits = []
    for c in wl:
        sym = c["symbol"]
        side, (g, gwhy) = P.side_of(info[sym])
        hits.append({"symbol": sym, "focus": sym in focus, "side": side, "rvol": c["rvol"],
                     "green": bool(c.get("green")), "gap_pct": c.get("gap_pct"), "open": (c.get("range") or {}).get("open"),
                     "bias": info[sym]["bias"]["bias"], "weekly": info[sym]["bias"].get("weekly"), "grade": g,
                     "grade_why": gwhy, "index": S.index_of(sym), "atr": c.get("atr"),
                     "dollar_volume": c.get("dollar_volume"), "catalyst": info[sym]["catalyst"]})
    doc = {"created_by": "nasdaq-scanner scan.py", "created_at": now.strftime("%Y-%m-%dT%H:%M:%SZ"),
           "mode": "inplay", "market": "US", "currency": "USD", "as_of": "%s ET" % local.strftime("%Y-%m-%d %H:%M"),
           "as_of_cairo": E.cairo_stamp(now), "date": day.isoformat(), "universe": len(symbols),
           "with_range": len(cands), "failed": len(failed), "failed_symbols": failed, "no_range": len(skipped),
           "source": "offline" if a.offline else "tradingview",
           "rule": {"range_minutes": st_r["range_minutes"], "rvol_days": st_r["rvol_days"], "watch_n": n_watch,
                    "min_rvol": min_rvol, "focus": focus_n},
           "day": {"trade": v["trade"], "size": v["size"], "reasons": v["reasons"]},
           "halted_left_out": sorted(halted), "earnings_left_out": sorted(earnings), "focus": focus,
           "note": NOTE, "hits": hits}
    if not a.no_write:
        E.write_json(a.out, doc)
    if a.json:
        print(json.dumps(dict(doc, seconds=round(time.time() - t0, 1)), indent=2))
        return 0 if hits else 1
    print("Stocks in play, %s." % E.cairo_et(now, date=True))
    print("The day: " + vlines[0].split(": ", 1)[1])
    print("%d of %d stocks had a complete opening range; %d in play for the models (opening-range RVOL >= %gx its "
          "%d-session average, the %d highest, green or red%s%s)." % (
              len(cands), len(symbols), len(watch), min_rvol, st_r["rvol_days"], n_watch,
              ", %d halted left out" % len(halted) if halted else "",
              ", %d with earnings left out" % len(earnings) if earnings else ""))
    if halt_note:
        print("note: " + halt_note)
    for ln in failed_lines(failed):
        print(ln)
    for h in hits:
        print("  %-6s RVOL %6.2fx  %-5s range  %-5s  daily bias %-8s %-4s %s" % (
            h["symbol"], h["rvol"], "green" if h["green"] else "red", "FOCUS" if h["focus"] else "watch",
            h["bias"], h["grade"], ("SHORT (paper): " if h["side"] == "short" else "") + h["grade_why"]))
    if not hits:
        print("Nothing in play for the models.")
    elif focus_n:
        print("Focus: %s (TJR D29: one chart; D4: two at most, never thirty). The others are watched and journaled, no "
              "tickets." % (("%s: the only %s that can get a ticket today" % (
                  ", ".join(focus), "stock" if len(focus) == 1 else "stocks")) if focus else
                            "none: no stock in play has a clear daily bias with the weekly not against it, so no "
                            "tickets today"))
    for sym in focus[:a.maps]:
        print("")
        print("%s (index %s, %s):" % (sym, S.index_of(sym), info[sym]["catalyst"]))
        for ln in S.bias_lines(info[sym]["bias"], info[sym]["map"]):
            print("  " + ln)
    if not v["trade"]:
        print("")
        print("STUDY DAY (%s): no tickets today; watch the FOCUS charts and journal what the models see." %
              E.clip("; ".join(v["reasons"]), 200))
    if not a.no_write:
        print("Wrote %s (mode inplay, %d in play, focus %s)." % (a.out, len(hits), ", ".join(focus) or "none"))
    print("Next: entry.py check %s (the models' setups so far), or day.py runs the whole day. %s Not financial "
          "advice." % (focus[0] if focus else "SYMBOL", NOTE))
    return 0 if hits else 1


def coming_monday(now, week=None):
    """The week the prep is for: --week's Monday; on a Saturday, a Sunday or a Friday after the close, the
    coming Monday; otherwise this week's Monday."""
    if week:
        d = datetime.date.fromisoformat(week)
        return d - datetime.timedelta(days=d.weekday())
    local = E.to_et(now)
    d = local.date()
    if d.weekday() >= 5 or (d.weekday() == 4 and local.time() >= E.REG_CLOSE):
        return d + datetime.timedelta(days=7 - d.weekday())
    return d - datetime.timedelta(days=d.weekday())


def cmd_week(a):
    now = parse_now(a.now)
    cfg = read_config(a.config)
    mon = coming_monday(now, a.week)
    syms = [x.strip().upper() for x in a.symbols.split(",") if x.strip()]
    daily, failed = {}, {}
    if a.offline:
        for sym in syms:
            p = S.find_file(a.offline, "1d", sym)
            if p:
                daily[sym] = S.read_bars(p)[0]
            else:
                failed[sym] = "no 1d/ file in %s" % a.offline
    else:
        r = E.chart_many(syms, "1d", P.DAILY_BARS + 20)
        daily = dict((s_, ser["bars"]) for s_, ser in r["ok"].items())
        failed = dict(r["errors"])
    doc = N.load(N.LOCAL)
    out = {"created_by": "nasdaq-scanner scan.py week", "created_at": now.strftime("%Y-%m-%dT%H:%M:%SZ"),
           "week_of": mon.isoformat(), "days": [], "indexes": {}}
    lines = ["# Weekend prep for the week of %s (%s)" % (mon.strftime("%a %Y-%m-%d"), E.cairo_et(now, date=True)), "",
             "ICT's checklist step 3 and TJR D43's Sunday routine: the week's news, where the indexes should "
             "expand (never where they close), the draws, and your mark-up. Every time in Cairo with New York in "
             "brackets.", "", "## The week's news (TJR D43: skip the CPI, PPI and jobs-report mornings)"]
    for k in range(5):
        d = mon + datetime.timedelta(days=k)
        v = N.verdict(d, doc, cfg)
        out["days"].append({"date": d.isoformat(), "trade": v["trade"], "size": v["size"], "reasons": v["reasons"]})
        lines += N.lines(v, d)
    lines += ["", "## The indexes: will the week expand higher or lower?"]
    seasonal = None
    for sym in syms:
        bars = [b for b in daily.get(sym) or [] if E.et_of_ts(b["t"]).date() < mon]
        if not bars:
            continue
        w = B.week_outlook(bars, mon)
        out["indexes"][sym] = {"expect": w["expect"], "draw": w["draw"], "week_high": w["week_high"],
                               "week_low": w["week_low"], "above": w["above"][:4], "below": w["below"][:4],
                               "why": w["why"]}
        seasonal = seasonal or w.get("seasonal")
        lines.append("- " + S.week_line(sym, w))
        for why in w["why"][:4]:
            lines.append("  - %s" % why)
        if w["above"]:
            lines.append("  - Above: %s." % "; ".join("%s %s" % (E.money(p_), n_) for p_, n_ in w["above"][:3]))
        if w["below"]:
            lines.append("  - Below: %s." % "; ".join("%s %s" % (E.money(p_), n_) for p_, n_ in w["below"][:3]))
    for sym, e in sorted(failed.items()):
        lines.append("- %s: no daily bars (%s)." % (sym, e))
    if seasonal:
        lines.append("- " + seasonal + ".")
    ex = [o["expect"] for o in out["indexes"].values()]
    if ex and all(x == "lower" for x in ex):
        lines.append("- Both indexes are expected to expand lower: long setups go against the week; the models "
                     "need the daily bias of the stock itself, and a falling market makes most of them skip.")
    lines += ["", "## Your Sunday routine",
              "- TJR D43: mark up the monthly, weekly, daily and 4H on the charts you watch; on Monday the "
              "opening range picks the stocks in play and one FOCUS (TJR D29).",
              "- The weekend review: timemachine.py review --write (TJR D42), then journal.py rate N (1-10).",
              "- Rest: come in on Monday rested and calm, never emotionally compromised or sleep-deprived "
              "(Werlein's routine), and place orders from your computer, never from a phone (ICT Ep27).",
              "", "Not financial advice."]
    for ln in lines:
        print(ln)
    if not a.no_write:
        E.write_json(a.out, out)
        print("Wrote %s." % a.out)
    return 0 if out["indexes"] else 1


def cmd_bias(a):
    now = parse_now(a.now)
    try:
        lines = S.bias_report(a.symbol, now, a.offline, read_config(a.config))
    except S.StockError as e:
        raise ScanError(str(e))
    for ln in lines:
        print(ln)
    print("The grade ranks the day's charts (TJR D44); only a setup of the four models makes a ticket. "
          "Not financial advice.")
    return 0


def cmd_universe(a):
    cfg = read_config(a.config)
    rows = P.pool_rows(cfg, a.limit or P.POOL, saved_rows(a.offline) if a.offline else None)
    if not a.no_write:
        d = os.path.dirname(a.out)
        if d:
            os.makedirs(d, exist_ok=True)
        with open(a.out, "w", encoding="utf-8") as fh:
            for r in rows:
                fh.write("%s|%s\n" % (r["symbol"], " ".join(str(r.get("description") or "").split())))
    if a.json:
        print(json.dumps({"count": len(rows), "out": None if a.no_write else a.out}, indent=2))
    else:
        print("The pool: %d stocks you can day trade, most traded first." % len(rows))
        if rows:
            print("Top 5: " + ", ".join("%s (%s)" % (r["symbol"], " ".join(str(r.get("description") or "").split())[:30])
                                        for r in rows[:5]) + ".")
        if not a.no_write:
            print("Wrote %s (one SYMBOL|Name a line)." % a.out)
    return 0 if rows else 1


def main(argv=None):
    ap = argparse.ArgumentParser(description="Chart Scanner (nasdaq-scanner): the pre-market markup, the stocks in "
                                             "play and today's FOCUS, graded the guide's way.")
    sub = ap.add_subparsers(dest="cmd")
    p = sub.add_parser("premarket", help="before the open: the day, the market, the movers graded (TJR D44)")
    p.add_argument("--offline", metavar="FILE", help="a saved screener JSON instead of the network")
    p.add_argument("--daily", metavar="DIR", help="with --offline: a folder with 1d/ chart files for the grades")
    p.add_argument("--min-gap", type=float, default=2.0, help="pre-market gap, percent (default 2)")
    p.add_argument("--min-volume", type=int, default=50000, help="pre-market shares (default 50,000)")
    p.add_argument("--limit", type=int, default=P.POOL, help="the pool: the N most traded (default %d)" % P.POOL)
    p.add_argument("--show", type=int, default=15, help="movers to grade and print (default 15)")
    p.add_argument("--config", default=E.CONFIG)
    p.add_argument("--now")
    p.add_argument("--out", default=DEFAULT_WATCHLIST)
    p.add_argument("--earnings-out", default=DEFAULT_EARNINGS)
    p.add_argument("--no-write", action="store_true")
    p.add_argument("--json", action="store_true")
    p = sub.add_parser("inplay", help="after 09:35 New York: the stocks in play and today's FOCUS")
    g = p.add_mutually_exclusive_group()
    g.add_argument("--symbols", help="comma-separated tickers instead of the pool")
    g.add_argument("--universe", help="a symbol list, one SYMBOL|Name a line")
    p.add_argument("--limit", type=int, default=P.POOL, help="the pool: the N most traded (default %d)" % P.POOL)
    p.add_argument("--offline", metavar="DIR", help="a folder with 5m/ and 1d/ chart files (and ext/)")
    p.add_argument("--watch", type=int, help="how many in play (default: config watch_n, 20)")
    p.add_argument("--min-rvol", type=float, help="the RVOL floor (default: config watch_min_rvol, 1.5)")
    p.add_argument("--maps", type=int, default=2, help="FOCUS stocks to print the map for (default 2)")
    p.add_argument("--config", default=E.CONFIG)
    p.add_argument("--earnings", default=DEFAULT_EARNINGS)
    p.add_argument("--now")
    p.add_argument("--out", default=DEFAULT_WATCHLIST)
    p.add_argument("--no-write", action="store_true")
    p.add_argument("--quiet", action="store_true")
    p.add_argument("--json", action="store_true")
    p = sub.add_parser("bias", help="one stock: its daily bias, pre-open grade and map")
    p.add_argument("symbol")
    p.add_argument("--now")
    p.add_argument("--offline", metavar="PATH", help="a saved folder (5m/, 1d/, ext/) or one chart file")
    p.add_argument("--config", default=E.CONFIG)
    p = sub.add_parser("week", help="the weekend prep: next week's news and where the indexes should expand")
    p.add_argument("--week", help="any day of the week to prepare (YYYY-MM-DD; default: the coming week)")
    p.add_argument("--symbols", default="QQQ,SPY", help="the indexes to read (default QQQ,SPY)")
    p.add_argument("--offline", metavar="DIR", help="a folder with 1d/ chart files")
    p.add_argument("--config", default=E.CONFIG)
    p.add_argument("--now")
    p.add_argument("--out", default=os.path.join(E.WORK, "week.json"))
    p.add_argument("--no-write", action="store_true")
    p = sub.add_parser("universe", help="the pool -> trader-us/universe.txt")
    p.add_argument("--out", default=DEFAULT_UNIVERSE)
    p.add_argument("--limit", type=int, help="the N most traded (default %d)" % P.POOL)
    p.add_argument("--offline", metavar="FILE", help="a saved screener JSON instead of the network")
    p.add_argument("--config", default=E.CONFIG)
    p.add_argument("--no-write", action="store_true")
    p.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)
    if not a.cmd:
        ap.print_help()
        return 1
    try:
        return {"premarket": cmd_premarket, "inplay": cmd_inplay, "bias": cmd_bias, "universe": cmd_universe,
                "week": cmd_week}[a.cmd](a)
    except (ScanError, P.PoolError, R.RuleError, S.StockError, E.USDataError) as e:
        print("scan.py: %s" % e, file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        print("scan.py: stopped", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
