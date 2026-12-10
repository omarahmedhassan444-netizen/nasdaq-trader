#!/usr/bin/env python3
"""Entry Timer for nasdaq-entry: the study guide's four setups on one US stock, as limit orders: the
longs, and on a bearish daily the PAPER shorts (the same models on the chart's mirror; a cash account
cannot short). It never places an order: you enter it yourself in your broker app.

    python3 entry.py check NVDA                          # every setup today and what to do now
    python3 entry.py check NVDA --write                  # also save the newest valid one: trader-us/entry.json
    python3 entry.py check NVDA --now "2026-12-07 10:40" --offline data/
    python3 entry.py check NVDA --models tjr,powell10
    python3 entry.py watch NVDA                          # every minute until flat by: setups, PLACE NOW, fills...
    python3 entry.py watchlist                           # every stock in trader-us/watchlist.json (the scanner's)

The setups are nasdaq-data/models.py, the same code day.py runs:
  ict2022   ICT 2022: a raid on sell stops (or a tap of an older higher-time-frame FVG), a displacement
            that breaks the last short-term high (the MSS) leaving an FVG, a limit in that FVG at or
            under the leg's 50%, the stop under the swept low. AM 09:30-11:00, PM 13:30-15:30 after
            the lunch low, from 15:00 the MOC run on a Consolidation Day.
  tjr       TJR's model 4: a sweep, a 5-minute break of structure (a body close, his 2-candle rule) or
            an iFVG, then the order block or the FVG in discount with a 1-minute reaction in it; the
            stop beyond the sweep plus 4 ticks; TP1 at least 1:1. 09:30-11:00.
  werlein   Werlein's Forever Model: a sweep or an HTF FVG rejection, SMT against the index (the stock
            held its low), a CISD or an iFVG with displacement, a limit on the retest; the stop at the
            protected swing; the -2 standard deviation or the opposing liquidity; 1:2 or better.
  powell10  Powell's 10 AM model: the first push under the 10:00 open into a PD array, two 1-minute
            closes back over it (or the 10:05 candle), a limit on the retest of 10:00 at 0.50-0.79 of
            the unbalanced leg; the stop under the wick; 1:3 or better. 10:00-11:00.
Every setup also needs 3+ confluences, its model's reward to risk, a stop wide enough for the costs,
the daily bias bullish (no counter-daily longs; a bearish one for a short), a clean chart, no lunch and
no news blackout. One that breaks a rule is listed with the reason and never becomes a ticket. --write
saves only a long (nasdaq-exit, nasdaq-budget and the rest size a cash account); day.py manages a paper
short with its alerts.

What you do, the 5-minute heads-up: a setup is confirmed when its bar closes; you place its BUY LIMIT
5 minutes later ("place at"), never before, and only if the price has not come back to the entry in
those 5 minutes: then it is LATE, skip it, never chase. It also dies if the price runs to the first
target before the fill (MISSED). Cancel an unfilled limit at "cancel at". Once filled, nasdaq-exit
manages it: TP1 half off and the stop to breakeven, TP2, the ladder, the premise-broken exit, the
2-hour limit, flat by 15:50.

Statuses: waiting (no valid setup yet), heads-up (place it at "place at"), PLACE NOW, live (placed,
not filled yet), filled (in the trade), late, missed, no fill, done (out: win, loss, breakeven,
premise broken, time, flat), study (a study day: watch it, no ticket).

day.py adds your own caps on top (today's focus stocks, trades a day and a week, the drawdown ladder,
each model's edge gate); this tool shows one stock's setups. Every time prints in Cairo time with
New York (ET) in brackets. --now takes New York time, or Cairo time with the word Cairo. Data:
TradingView, real-time for US stocks (Cboe One). --offline PATH reads saved files: a folder with 5m/
and 1d/ (and 1m/, ext/, index/) or one chart file.

Exit codes: check 0 when there is a limit to place now, one in its heads-up, or one live; 1
otherwise. watch 0 when a setup filled, 1 otherwise. watchlist 0 when a stock has one to act on.
Not financial advice.
"""

import argparse
import datetime
import json
import os
import sys
import time

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "nasdaq-data"))
import us_data as E  # noqa: E402
import models as M  # noqa: E402
import stock as S  # noqa: E402

ACT = ("heads-up", "place now", "live")
DONE = ("win", "loss", "be", "tp1 + be", "flat", "time", "invalid")


class EntryError(Exception):
    pass


def parse_now(text):
    """--now -> naive UTC (empty: the real clock)."""
    if not text:
        return E.utc_now()
    try:
        return E.parse_clock(text)
    except ValueError as e:
        raise EntryError("--now %s" % e)


def read_config(path):
    return E.read_json(path, {}) or {} if path and os.path.exists(path) else {}


def write_json(path, doc):
    E.write_json(path, doc)
    return path


def models_of(text, cfg):
    ms = [m.strip() for m in (text or cfg.get("models") or ",".join(M.MODELS)).split(",") if m.strip()]
    bad = [m for m in ms if m not in M.MODELS]
    if bad:
        raise EntryError("unknown model %s: the models are %s" % (", ".join(bad), ", ".join(M.MODELS)))
    return ms


# ---------------------------------------------------------------- the setups and their status

def status_of(s, res, n_closed):
    """A valid setup's state for you now. -> status word"""
    st = res["status"]
    if st == "pending":
        if n_closed < s["live_i"]:
            return "heads-up"
        return "place now" if n_closed == s["live_i"] else "live"
    if st == "open":
        return "filled"
    if st in DONE:
        return "done"
    return st                                   # late, missed, no fill


def evaluate(d, cfg, models):
    """-> {"ctx": stock.context, "setups": [setup + "res", "events", "status"], "n": closed bars}"""
    ctx = S.context(d, cfg)
    c, st = ctx["c"], ctx["st"]
    out = []
    if c is None:
        return {"ctx": ctx, "setups": out, "n": 0}
    n = len(ctx["bars"])
    flat_i = M.flat_index(c, st)
    found = M.scan(c, st, models) + (M.scan_short(ctx["cs"], st, models) if ctx.get("cs") else [])
    for s in sorted(found, key=lambda x: x["confirm_i"]):
        s = dict(s)
        if not s["why_not"]:
            res, evs = M.walk(s, ctx["bars"], st, flat_i, M.index_bars(c))
            s.update(res=res, events=[e for e in evs if e["at"] <= n], status=status_of(s, res, n))
            if ctx["study"]:
                s["status"] = "study"
        out.append(s)
    return {"ctx": ctx, "setups": out, "n": n}


def what_now(s, day):
    """One line: what you do with this setup now."""
    res = s.get("res") or {}
    k = s.get("status")
    if k == "study":
        return "a study day: watch it play out, no ticket"
    if k == "heads-up":
        return "the heads-up: place the limit at %s, not before, unless the price comes back to %s first" % (
            E.et_clock(s["live_hm"], day), E.px(s["entry"]))
    short = s.get("side") == "short"
    if k == "place now":
        return "PLACE NOW: the %s at %s with its bracket; cancel it at %s if it has not filled%s" % (
            "SELL SHORT LIMIT" if short else "BUY LIMIT", E.px(s["entry"]), E.et_clock(s["expire_hm"], day),
            " (paper: in TradingView's paper trading)" if short else "")
    if k == "live":
        return "live: the limit at %s waits for a fill until %s" % (E.px(s["entry"]), E.et_clock(s["expire_hm"], day))
    if k == "filled":
        return "FILLED at %s (%s): manage it with %s; open %+.2fR" % (
            E.et_clock(res.get("fill_hm") or "", day), E.px(s["entry"]),
            "day.py's alerts (a paper short; exit.py is long-only)" if short else "nasdaq-exit (exit.py manage)",
            res.get("R") or 0)
    if k == "late":
        return "LATE: %s" % res.get("reason")
    if k == "missed":
        return "MISSED: %s" % res.get("reason")
    if k == "no fill":
        return "no fill by %s: cancel the limit" % E.et_clock(s["expire_hm"], day)
    if k == "done":
        return "done: %s at %s, %+.2fR after costs%s" % (res["status"], E.et_clock(res.get("exit_hm") or "", day),
                                                        res.get("R") or 0,
                                                        (" (%s)" % res["reason"]) if res.get("reason") else "")
    return k or "-"


def setup_lines(s, day, n=None):
    """A valid setup as you read it."""
    out = ["%s%s: %s (grade %s), confirmed %s:" % (("%d. " % n) if n else "", s["name"], s["variant"], s["grade"],
                                                 E.et_clock(s["confirm_hm"], day))]
    short = s.get("side") == "short"
    out.append("   %s %s %s, bracket stop %s, take-profit %s (%s), 1:%.1f.%s" % (
        "SELL SHORT LIMIT" if short else "BUY LIMIT", s["symbol"], E.px(s["entry"]), E.px(s["stop"]),
        E.px(s["target"]), s.get("target_label") or "the target", s["rr"],
        " A PAPER short: a cash account cannot short." if short else ""))
    if s.get("tp1"):
        out.append("   TP1 %s (%s): %s half, the stop to breakeven.%s" % (
            E.px(s["tp1"]), s.get("tp1_label") or "internal liquidity", "buy back" if short else "sell",
            (" TP2 %s (%s): half of the rest." % (E.px(s["tp2"]), s.get("tp2_label") or "the next liquidity"))
            if s.get("tp2") else ""))
    out.append("   Place at %s, cancel at %s. Costs at the worst %.2fR." % (
        E.et_clock(s["live_hm"], day), E.et_clock(s["expire_hm"], day), s.get("cost_r") or 0))
    out.append("   Confluences (%d): %s." % (len(s["confluences"]), "; ".join(s["confluences"])))
    for note in s.get("notes") or []:
        out.append("   Note: %s." % note)
    out.append("   Now: %s." % what_now(s, day))
    return out


def report(sym, r, now, d, show_invalid=12):
    day = d["day"]
    ctx = r["ctx"]
    out = ["%s  %s  %s" % (sym, E.cairo_et(now, date=True), d["source"])]
    if not E.session(day):
        out.append("The US market is closed today (%s): no setups." % (E.trading_day(day)[1] or "holiday"))
        return out
    v = ctx["verdict"]
    out.append("Today: %s%s." % ("STUDY DAY: no tickets (%s)" % "; ".join(v["reasons"])[:160] if ctx["study"]
                                 else "a trade day", (", size x%g" % v["size"]) if v.get("trade") and v["size"] != 1
                                 else ""))
    c = ctx["c"]
    if c is None:
        out.append("No regular-session bar has closed yet (the US open is %s)." % E.et_clock("09:30", day))
        return out
    b = c["bias"]
    out.append("Daily bias %s: %s." % (b["bias"], "; ".join(b["why"][:2])))
    valid = [s for s in r["setups"] if not s["why_not"]]
    bad = [s for s in r["setups"] if s["why_not"]]
    if not valid:
        out.append("No valid setup so far (%d bars closed, %d found that broke a rule)." % (r["n"], len(bad)))
    for k, s in enumerate(valid, 1):
        out += setup_lines(s, day, k)
    if bad:
        out.append("Broke a rule (journaled by day.py, never a ticket):")
        for s in bad[-show_invalid:]:
            out.append("   . %s %s: %s at %s: %s" % (s["symbol"], s["name"], s["variant"],
                                                    E.et_clock(s["confirm_hm"], day), s["why_not"]))
    for nt in d.get("notes") or []:
        out.append("note: %s" % nt)
    out.append(E.late_sentence(d.get("delay")))
    out.append("This shows one stock; day.py also applies your caps (focus, trades a day and a week, the ladder, "
               "the edge gate). Not financial advice.")
    return out


def pick(r):
    """The setup to act on: the newest valid one still to place or live, else the newest valid one. Longs only:
    nasdaq-exit, nasdaq-budget, nasdaq-risk and nasdaq-broker size a cash account (a paper short is day.py's)."""
    valid = [s for s in r["setups"] if not s["why_not"] and s.get("side") != "short"]
    act = [s for s in valid if s.get("status") in ACT + ("filled",)]
    return (act or valid or [None])[-1]


def entry_doc(s, now, d):
    keep = dict((k, v) for k, v in s.items() if k not in ("res", "events"))
    keep["chart"] = keep.get("chart") or E.chart_url(s["symbol"])   # its exchange is known here (the loader)
    return {"created_by": "nasdaq-entry entry.py", "symbol": s["symbol"], "date": s["date"],
            "checked_at": now.strftime("%Y-%m-%dT%H:%M:%SZ"),
            "status": s.get("status"), "result": s.get("res"), "setup": keep, "source": d["source"],
            "note": "A setup of the study guide's models (nasdaq-data/models.py). nasdaq-exit plan reads it. "
                    "Not financial advice."}


# ---------------------------------------------------------------- commands

def cmd_check(a):
    cfg = read_config(a.config)
    models = models_of(a.models, cfg)
    now = parse_now(a.now)
    d = S.load(a.symbol, now, a.offline, a.interval, market=not a.no_market, cfg=cfg)
    r = evaluate(d, cfg, models)
    if a.json:
        print(json.dumps({"symbol": d["symbol"], "setups": [dict((k, v) for k, v in s.items() if k != "events")
                                                             for s in r["setups"]]}, indent=1, default=str))
    else:
        for ln in report(d["symbol"], r, now, d):
            print(ln)
    s = pick(r)
    if a.write:
        if not s:
            print("Nothing written: no valid setup today.")
        else:
            print("Wrote %s (%s: %s, %s)." % (write_json(a.write, entry_doc(s, now, d)), s["name"], s["variant"],
                                             s.get("status")))
    return 0 if s and s.get("status") in ACT else 1


def cmd_watch(a):
    cfg = read_config(a.config)
    models = models_of(a.models, cfg)
    sim = a.now is not None
    now = parse_now(a.now)
    d = S.load(a.symbol, now, a.offline, a.interval, market=not a.no_market, cfg=cfg)
    day = d["day"]
    if not E.session(day):
        print("The US market is closed today (%s)." % (E.trading_day(day)[1] or "holiday"))
        return 1
    st = M.day_settings(M.settings(cfg), day)
    until_t = E.parse_hhmm_et(a.until, day) if a.until else datetime.datetime.strptime(st["flat_by"], "%H:%M").time()
    until = E.et_to_utc(datetime.datetime.combine(day, until_t))
    told, bad, rung, filled = {}, set(), set(), False
    print("Watching %s every %s until %s (Ctrl + C stops it). Models: %s." % (
        d["symbol"], "minute" if d["step"] == 1 else "5 minutes", E.cairo_et(until),
        ", ".join(M.NAMES[m] for m in models)))
    while now <= until:
        if not sim and not a.offline:
            try:
                S.refresh(d, now)
            except (E.USDataError, S.StockError) as e:
                print("%s  note: no bars this minute (%s)" % (E.cairo_et(now), e))
        d["now"] = now
        r = evaluate(d, cfg, models)
        for s in r["setups"]:
            ik = M.idea(s)                              # one trade idea once: the version you were shown
            if s["why_not"]:
                if ik not in told and ik not in bad:
                    bad.add(ik)
                    print("%s  . %s: %s: %s" % (E.cairo_et(now), s["name"], s["variant"], s["why_not"]))
                continue
            if ik in told:
                continue
            told[ik] = s
            for ln in setup_lines(s, day):
                print("%s  %s" % (E.cairo_et(now), ln.strip()))
            if not a.no_notify and s["status"] != "study":
                E.notify("NASDAQ SETUP %s" % s["symbol"], " ".join(x.strip() for x in setup_lines(s, day)),
                         cfg, urgent=False, click=E.chart_url(s["symbol"]))
        c = r["ctx"]["c"]
        if c is not None:
            flat_i, n = M.flat_index(c, st), len(r["ctx"]["bars"])
            for ik, s in told.items():
                _, evs = M.walk(s, r["ctx"]["bars"], st, flat_i, M.index_bars(c))
                for e in evs:
                    ek = ik + (e["kind"],)
                    if e["at"] > n or ek in rung:
                        continue
                    rung.add(ek)
                    title, body, urgent = M.event_text(s, e, None, day, st)
                    print("%s  ALERT  %s" % (E.cairo_et(now), body))
                    if not a.no_notify and not r["ctx"]["study"]:
                        E.notify("NASDAQ %s" % title, body, cfg, urgent=urgent, click=E.chart_url(s["symbol"]))
                    if e["kind"] == "fill":
                        filled = True
        step = 60 * d["step"]
        nxt = E.utc_of(((E.ts_of(now) // step) + 1) * step + 5)
        if sim:
            now = nxt
        else:
            time.sleep(max(1, (nxt - E.utc_now()).total_seconds()))
            now = E.utc_now()
    print("Done at %s." % E.cairo_et(min(now, until)))
    return 0 if filled else 1


def cmd_watchlist(a):
    cfg = read_config(a.config)
    models = models_of(a.models, cfg)
    doc = E.read_json(a.watchlist, {}) or {}
    syms = [x["symbol"] if isinstance(x, dict) else x for x in (doc.get("stocks") or doc.get("hits") or [])]
    if not syms:
        print("No stocks in %s: run nasdaq-scanner (scan.py inplay) after 16:35 Cairo (09:35 ET)." % a.watchlist)
        return 1
    now = parse_now(a.now)
    act = 0
    for sym in syms:
        try:
            d = S.load(sym, now, a.offline, a.interval, market=False, cfg=cfg)
        except (E.USDataError, S.StockError) as e:
            print("%-6s error: %s" % (sym, e))
            continue
        r = evaluate(d, cfg, models)
        s = pick(r)
        if s is None:
            print("%-6s waiting: no valid setup (%d found that broke a rule)" % (sym, len(r["setups"])))
            continue
        act += s.get("status") in ACT
        print("%-6s %s: %s (grade %s): %s" % (sym, s["name"], s["variant"], s["grade"], what_now(s, d["day"])))
    print("Not financial advice.")
    return 0 if act else 1


def main(argv=None):
    ap = argparse.ArgumentParser(description="The study guide's four setups on one stock (never places orders).")
    sub = ap.add_subparsers(dest="cmd")

    def common(p):
        p.add_argument("--models", help="comma separated: %s (default: all, or the config's \"models\")"
                                        % ",".join(M.MODELS))
        p.add_argument("--now", help='pretend it is this time: "2026-12-07 10:36" (New York) or "... 17:36 Cairo"')
        p.add_argument("--offline", metavar="PATH", help="a saved folder (5m/, 1d/, 1m/, index/) or one chart file")
        p.add_argument("--interval", choices=["1m", "5m"], default="1m", help="the models' bars (default 1m)")
        p.add_argument("--no-market", action="store_true", help="skip the index and futures context (faster)")
        p.add_argument("--config", default=E.CONFIG)

    p = sub.add_parser("check", help="every setup today and what to do now")
    p.add_argument("symbol")
    common(p)
    p.add_argument("--write", nargs="?", const=os.path.join(E.WORK, "entry.json"), metavar="PATH",
                   help="save the setup to act on (default trader-us/entry.json) for nasdaq-exit")
    p.add_argument("--json", action="store_true")
    p = sub.add_parser("watch", help="every minute until flat by: new setups and their events")
    p.add_argument("symbol")
    common(p)
    p.add_argument("--until", help='stop at this time: HH:MM New York, or "22:50 Cairo" (default flat_by)')
    p.add_argument("--no-notify", action="store_true", help="print only: no Mac or phone notification")
    p = sub.add_parser("watchlist", help="every stock in trader-us/watchlist.json")
    common(p)
    p.add_argument("--watchlist", default=os.path.join(E.WORK, "watchlist.json"))
    a = ap.parse_args(argv)
    if not a.cmd:
        ap.print_help()
        return 1
    try:
        return {"check": cmd_check, "watch": cmd_watch, "watchlist": cmd_watchlist}[a.cmd](a)
    except KeyboardInterrupt:
        print("Stopped.")
        return 1
    except (EntryError, S.StockError, E.USDataError, ValueError) as e:
        print("entry.py: %s" % e)
        return 1


if __name__ == "__main__":
    sys.exit(main())
