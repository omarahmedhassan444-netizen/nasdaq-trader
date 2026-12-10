#!/usr/bin/env python3
"""The backtest of the guide's four models (models.py), the way day.py runs them.

    python3 nasdaq-data/modeltest.py                    # the 300 most traded US stocks, 1-minute bars (~12 sessions)
    python3 nasdaq-data/modeltest.py --interval 5m      # 5-minute bars: ~64 sessions, coarser entries
    python3 nasdaq-data/modeltest.py --top 100 --watch 20 --models ict2022,tjr
    python3 nasdaq-data/modeltest.py --save DIR         # keep the bars; --offline DIR replays them

Each session, like day.py at 09:35 ET (16:35 Cairo): the stocks in play are the `watch` highest by the
opening range's relative volume (its first 5 minutes against its own 14 sessions; a red range needs
the RVOL), each graded before the open on its daily bias (TJR D44) and cut to the day's FOCUS (the
config's "focus", 2: TJR D4, D29); the models run on each one's bars with its daily bias, its day map
(yesterday's and last week's levels, the pre-market from extended-hours bars, the opening gaps) and its
index (QQQ or SPY) for SMT. A trade idea found again a bar later is the same idea (models.idea): its
first valid version counts, as in day.py. Every setup is played out with models.simulate (the 5-minute
heads-up, the limit, TP1 half off with the stop to breakeven, TP2, the ladder, the 2-hour limit, the
invalid exit, flat by 15:50, fees both sides and the stop's slippage).

It reports each model twice: with your 5-minute heads-up (a touch of the entry during it is LATE:
skipped) and with none (what an instant order would have done), so you see what the warning costs.
Then "day.py's tickets": the setups day.py would have sent, with its rules: trade days only, FOCUS
stocks only, min_grade, the best grade first, one ticket live at a time, trades_per_day filled trades
and max_trades_per_day tickets a day, max_trades_per_week a week (3), ICT 2022 once a week while
learning, two losses end the day, 3 minutes between trades. Their R, and their dollars at the guide's
risk (journal.ticket_risk: the model's risk per ticket, the drawdown ladder over these tickets, the news
size, the bias size). Writes trader-us/modeltest.json. Past prices only; a dozen sessions is a small
sample. Nothing is placed. Not financial advice.
"""

import argparse
import collections
import datetime
import json
import os
import statistics
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import us_data as E  # noqa: E402
import rule as R  # noqa: E402
import pool as P  # noqa: E402
import models as M  # noqa: E402
import newsday as N  # noqa: E402
import ict as I  # noqa: E402
import journal as JR  # noqa: E402

OUT = os.path.join(E.WORK, "modeltest.json")
FILLED = JR.FILLED
LEARNING_WEEK = JR.LEARNING_WEEK  # as day.py: ICT once a week while a model is learning (every model is, on paper)
COOL_MIN = 3                     # Werlein: 3 minutes between trades


def say(*a):
    print(*a, flush=True)


def before(bars, day):
    return [b for b in bars or [] if I.et(b).date() < day]


def days_of(bars_by_sym, step):
    """Sessions where at least half the stocks have bars from 09:30."""
    count = collections.Counter()
    for bars in bars_by_sym.values():
        seen = set()
        for b in bars:
            t = I.et(b)
            if t.time() == E.REG_OPEN:
                seen.add(t.date())
        count.update(seen)
    if not count:
        return []
    most = max(count.values())
    return sorted(d for d, n in count.items() if n >= most / 2.0)


def run(five, daily, fine, step, ext=None, index=None, cfg=None, models=M.MODELS, watch=20, min_rvol=1.5,
        days=None, progress=None):
    """five = {SYM: 5m bars} (the in-play ranking), daily = {SYM: 1d bars}, fine = {SYM: bars} at `step` minutes
    (1 or 5) for the models, ext = {SYM: extended-hours 5m bars}, index = {"QQQ": bars, "SPY": bars} at `step`.
    -> list of rows {date, symbol, setup..., focus, result (lead), result0 (no heads-up), study}"""
    cfg = cfg or {}
    st_r = R.settings(cfg)
    cal_doc = N.load(N.LOCAL)
    rows = []
    days = days or days_of(fine, step)
    for d in days:
        if not E.session(d):
            continue
        st = M.day_settings(M.settings(cfg), d)
        st0 = dict(st, lead_min=0)
        v = N.verdict(d, cal_doc, cfg)
        vm = v if v["trade"] else dict(v, am=True, pm=True)    # a study day: the models see a normal day
        now = E.et_to_utc(datetime.datetime.combine(d, datetime.time(9, 35)))
        cands, _, _ = P.rank(five, daily, d, st_r, None, now)       # rank() reads the bars closed by 09:35
        wl = P.watchlist(cands, watch, min_rvol)
        info = dict((c["symbol"], P.in_play_info(c, daily.get(c["symbol"]), d, (ext or {}).get(c["symbol"]),
                                                  hist=five.get(c["symbol"])))
                    for c in wl)
        focus = set(P.focus([c["symbol"] for c in wl], info, int(st.get("focus") or 0)))
        idx = dict((s, M.session_bars(b, d, step)) for s, b in (index or {}).items())
        for cnd in wl:
            sym = cnd["symbol"]
            bars = M.session_bars(fine.get(sym), d, step)
            if len(bars) < 30 // step:
                continue
            inf = info[sym]
            c = M.context(sym, d, bars, inf["daily"], step, ext=(ext or {}).get(sym), index=idx,
                          index_sym="QQQ" if E.LISTING.get(sym, E.HOME_LISTING) == "NASDAQ" else "SPY", news=vm,
                          catalyst=inf["catalyst"], bias_=inf["bias"], day_map=inf["map"])
            fl = M.flat_index(c, st)
            ideas = {}
            for s in sorted(M.scan(c, st, models), key=lambda x: x["confirm_i"]):
                ik = M.idea(s)
                if ideas.get(ik) == "valid" or (ideas.get(ik) == "invalid" and s["why_not"]):
                    continue                                    # the same trade found again a bar later
                ideas[ik] = "invalid" if s["why_not"] else "valid"
                r = M.simulate(s, bars, st, fl, M.index_bars(c))
                s0 = dict(s, live_i=s["confirm_i"] + 1)
                r0 = M.simulate(s0, bars, st0, fl, M.index_bars(c))
                rows.append({"date": d.isoformat(), "symbol": sym, "model": s["model"], "variant": s["variant"],
                             "confirm_hm": s["confirm_hm"], "live_hm": s.get("live_hm"),
                             "expire_hm": s.get("expire_hm"), "entry": s["entry"], "stop": s["stop"],
                             "tp1": s["tp1"], "target": s["target"], "rr": s["rr"], "grade": s["grade"],
                             "size": s.get("size", 1.0), "notes": s.get("notes") or [], "why_not": s["why_not"],
                             "rvol": cnd["rvol"], "focus": sym in focus, "preopen": inf["grade"][0],
                             "study": not v["trade"], "news_size": v["size"] if v["trade"] else 0.0,
                             "min_grade": st.get("min_grade") or "", "result": r, "result0": r0})
        if progress:
            progress(d, len(rows))
    return rows


def week_of(iso):
    d = datetime.date.fromisoformat(iso)
    return (d - datetime.timedelta(days=d.weekday())).isoformat()


def plus_min(hm, n):
    t = datetime.datetime.strptime(hm, "%H:%M") + datetime.timedelta(minutes=n)
    return t.strftime("%H:%M")


def tickets(rows, cfg=None):
    """The setups day.py would have ticketed, in order, with its caps (see the module's docstring), and each
    one's dollars at the guide's risk. -> [{"row", "max_loss", "usd"}], [(row, why it got no ticket)]"""
    cfg = cfg or {}
    trades = int(cfg.get("trades_per_day") or 1)
    cap = int(cfg.get("max_trades_per_day") or 3)
    week_cap = int(cfg.get("max_trades_per_week", 3) or 0)
    out, skipped = [], []
    blank = {"setups": []}
    rs_so_far = []
    week_n = collections.Counter()
    model_week = collections.Counter()
    by_day = collections.defaultdict(list)
    for r in rows:
        if not r["why_not"] and not r["study"]:
            by_day[r["date"]].append(r)
    for d in sorted(by_day):
        day = datetime.date.fromisoformat(d)
        wk = week_of(d)
        # the order day.py sees them: by the minute they confirm, the best grade first, then the reward
        rs = sorted(by_day[d], key=lambda r: (r["confirm_hm"], M.GRADES.index(r["grade"]) if r["grade"] in M.GRADES
                                              else 9, -(r["rr"] or 0)))
        day_t = []
        busy_until = None
        for r in rs:
            res = r["result"]
            filled = [t for t in day_t if t["row"]["result"]["status"] in FILLED]
            losses = [t for t in day_t if (t["row"]["result"].get("R") or 0) < 0 and
                      t["row"]["result"]["status"] in FILLED]
            why = None
            if busy_until and r["confirm_hm"] < busy_until:
                why = "a ticket is still live: one trade at a time"
            elif len(filled) >= trades:
                why = "trades_per_day"
            elif len(day_t) >= cap:
                why = "max_trades_per_day"
            elif week_cap and week_n[wk] >= week_cap:
                why = "max_trades_per_week"
            elif LEARNING_WEEK.get(r["model"]) and model_week[(wk, r["model"])] >= LEARNING_WEEK[r["model"]]:
                why = "ICT once a week while learning"
            elif len(losses) >= 2:
                why = "two losses today"
            elif not r["focus"]:
                why = "not a focus stock"
            elif not M.grade_ok(r["grade"], r.get("min_grade")):
                why = "under min_grade"
            if why:
                skipped.append((r, why))
                continue
            v = {"trade": True, "size": r.get("news_size") or 1.0}
            tr = JR.ticket_risk(cfg, r["model"], blank, v, day, r.get("size") or 1.0, r.get("notes"),
                                today=list(rs_so_far), real=False)
            t = {"row": r, "max_loss": tr["max_loss"], "factor": tr["factor"], "usd": None}
            day_t.append(t)
            out.append(t)
            st_ = res["status"]
            if st_ in FILLED:
                t["usd"] = round(res["R"] * tr["max_loss"], 2)
                rs_so_far.append(res["R"])
                week_n[wk] += 1
                model_week[(wk, r["model"])] += 1
                busy_until = plus_min(res.get("exit_hm") or r["expire_hm"] or r["confirm_hm"], COOL_MIN)
            else:
                busy_until = r["live_hm"] if st_ == "late" else (r["expire_hm"] or r["confirm_hm"])
    return out, skipped


def stats(rs):
    rs = [x for x in rs if x is not None]
    if not rs:
        return {"n": 0}
    wins = [r for r in rs if r > 0]
    gl = -sum(r for r in rs if r < 0)
    return {"n": len(rs), "win_rate": round(100.0 * len(wins) / len(rs), 1), "avg_r": round(statistics.mean(rs), 3),
            "total_r": round(sum(rs), 2), "pf": round(sum(wins) / gl, 2) if gl else None,
            "se": round(statistics.stdev(rs) / len(rs) ** 0.5, 3) if len(rs) > 1 else None}


def fmt(s):
    if not s.get("n"):
        return "no filled trades"
    return "%3d filled, win %5.1f%%, avg %+.3fR (se %s), total %+.1fR, PF %s" % (
        s["n"], s["win_rate"], s["avg_r"], ("%.3f" % s["se"]) if s.get("se") is not None else "-", s["total_r"],
        s["pf"] if s["pf"] is not None else "-")


def report(rows, models, step, cfg=None):
    valid = [r for r in rows if not r["why_not"]]
    out = {"models": {}, "tickets": {}}
    say("")
    say("Setups found: %d; %d passed every rule (%d on study days). Rules that stopped the rest:" % (
        len(rows), len(valid), sum(1 for r in valid if r["study"])))
    why = collections.Counter((r["why_not"] or "").split(":")[0].split("(")[0].strip()[:60] for r in rows
                              if r["why_not"])
    for w, n in why.most_common(8):
        say("  %4d  %s" % (n, w))
    for m in models:
        mv = [r for r in valid if r["model"] == m]
        st = collections.Counter(r["result"]["status"] for r in mv)
        a = stats([r["result"]["R"] for r in mv if r["result"]["status"] in FILLED])
        b = stats([r["result0"]["R"] for r in mv if r["result0"]["status"] in FILLED])
        trade_days = stats([r["result"]["R"] for r in mv if r["result"]["status"] in FILLED and not r["study"]])
        out["models"][m] = {"valid": len(mv), "status": dict(st), "with_heads_up": a, "no_heads_up": b,
                            "trade_days": trade_days}
        say("")
        say("%s: %d valid setups: %s" % (M.NAMES[m], len(mv), ", ".join("%s %d" % kv for kv in st.most_common())))
        say("  with the 5-minute heads-up: %s" % fmt(a))
        say("  trade days only:            %s" % fmt(trade_days))
        say("  no heads-up (instant):      %s" % fmt(b))
    # day.py's tickets, with its caps
    tk, skipped = tickets(rows, cfg)
    filled = [t for t in tk if t["row"]["result"]["status"] in FILLED]
    t = stats([x["row"]["result"]["R"] for x in filled])
    usd = round(sum(x["usd"] for x in filled), 2)
    out["tickets"] = dict(t, tickets=len(tk), usd=usd)
    say("")
    say("day.py's tickets: %d sent, %d filled: %s; %s at the guide's risk (the ladder over these tickets)." % (
        len(tk), len(filled), fmt(t), ("+$%.2f" % usd) if usd >= 0 else "-$%.2f" % -usd))
    why = collections.Counter(w for _, w in skipped)
    if why:
        say("  valid setups on trade days that got no ticket: %s" % ", ".join("%s %d" % kv for kv in why.most_common()))
    for x in tk:
        r = x["row"]
        say("  %s %-6s %-16s %s  grade %-2s 1:%.1f  %-9s %+.2fR  risk $%.2f%s" % (
            r["date"], r["symbol"], M.NAMES[r["model"]][:16],
            E.et_clock(r["confirm_hm"], datetime.date.fromisoformat(r["date"])), r["grade"], r["rr"],
            r["result"]["status"], r["result"]["R"], x["max_loss"],
            ("  %+.2f$" % x["usd"]) if x["usd"] is not None else ""))
    return out


def fetch(symbols, interval, n_fine, save=None):
    say("Reading 5-minute bars (64 sessions), daily bars and extended hours for %d stocks..." % len(symbols))
    r5 = E.chart_many(symbols, "5m", E.MAX_BARS)
    rd = E.chart_many(sorted(r5["ok"]), "1d", 300)
    rx = E.chart_many(sorted(r5["ok"]), "5m", E.MAX_BARS, extended_hours=True)
    five = dict((s, x["bars"]) for s, x in r5["ok"].items())
    daily = dict((s, x["bars"]) for s, x in rd["ok"].items())
    ext = dict((s, x["bars"]) for s, x in rx["ok"].items())
    if interval == "1m":
        say("Reading 1-minute bars (TradingView keeps about 12 sessions)...")
        r1 = E.chart_many(sorted(five) + ["QQQ", "SPY"], "1m", n_fine)
        fine = dict((s, x["bars"]) for s, x in r1["ok"].items())
    else:
        r1 = E.chart_many(["QQQ", "SPY"], "5m", E.MAX_BARS)
        fine = dict(five)
        fine.update((s, x["bars"]) for s, x in r1["ok"].items())
    index = dict((s, fine.pop(s)) for s in ("QQQ", "SPY") if s in fine)
    if save:
        for sub, data in (("5m", five), ("1d", daily), ("ext", ext), (interval if interval == "1m" else "fine", fine),
                          ("index", index)):
            os.makedirs(os.path.join(save, sub), exist_ok=True)
            for s, bars in data.items():
                with open(os.path.join(save, sub, s + ".json"), "w") as fh:
                    json.dump({"symbol": s, "exchange": E.LISTING.get(s), "bars": bars}, fh)
    return five, daily, fine, ext, index


def read_saved(folder, interval):
    def load(sub):
        out = {}
        d = os.path.join(folder, sub)
        if not os.path.isdir(d):
            return out
        for name in sorted(os.listdir(d)):
            if name.endswith((".json", ".json.gz")):
                doc = json.loads(E.read_text(os.path.join(d, name)))
                if "bars" not in doc:                     # a raw chart file (the tests' saved days)
                    bars, meta = E.bars_of_chart(doc)
                    out[E.norm_symbol(meta.get("symbol") or name.split(".")[0])] = bars
                    continue
                if doc.get("exchange"):
                    E.LISTING[doc["symbol"]] = doc["exchange"]
                out[doc["symbol"]] = doc["bars"]
        return out
    five, daily = load("5m"), load("1d")
    fine = load("1m" if interval == "1m" else "fine") or dict(five)
    return five, daily, fine, load("ext"), load("index")


def main(argv=None):
    ap = argparse.ArgumentParser(description="Backtest the guide's four models the way day.py runs them.")
    ap.add_argument("symbols", nargs="*")
    ap.add_argument("--top", type=int, default=300, help="the N most traded US stocks (default 300)")
    ap.add_argument("--interval", choices=["1m", "5m"], default="1m")
    ap.add_argument("--watch", type=int, default=20)
    ap.add_argument("--watch-rvol", type=float, default=1.5)
    ap.add_argument("--models", default=",".join(M.MODELS))
    ap.add_argument("--config", default=E.CONFIG)
    ap.add_argument("--save", metavar="DIR")
    ap.add_argument("--offline", metavar="DIR")
    ap.add_argument("--write", default=OUT)
    a = ap.parse_args(argv)
    cfg = E.read_json(a.config, {}) or {}
    models = [m for m in a.models.split(",") if m]
    step = 1 if a.interval == "1m" else 5
    if a.offline:
        five, daily, fine, ext, index = read_saved(a.offline, a.interval)
    else:
        syms = [E.norm_symbol(s) for s in a.symbols] or [r["symbol"] for r in P.pool_rows(cfg, a.top)]
        five, daily, fine, ext, index = fetch(syms, a.interval, E.MAX_BARS, a.save)
    days = days_of(fine, step)
    say("%d stocks, %d sessions of %s bars (%s to %s); %d in play a day (opening-range RVOL >= %gx); models: %s." % (
        len(fine), len(days), a.interval, days[0] if days else "-", days[-1] if days else "-", a.watch,
        a.watch_rvol, ", ".join(M.NAMES[m] for m in models)))
    rows = run(five, daily, fine, step, ext, index, cfg, models, a.watch, a.watch_rvol, days,
               progress=lambda d, n: say("  %s: %d setups so far" % (d, n)))
    out = report(rows, models, step, cfg)
    out.update({"created_by": "nasdaq-data modeltest.py", "interval": a.interval, "days": [str(d) for d in days],
                "stocks": len(fine), "watch": a.watch, "note": "Past prices only; not financial advice."})
    E.write_json(a.write, dict(out, rows=rows))
    say("")
    say("Wrote %s. Past prices only: a dozen sessions is a small sample, and the past is not the future. "
        "Not financial advice." % a.write)
    return 0


if __name__ == "__main__":
    sys.exit(main())
