#!/usr/bin/env python3
"""The backtest of the guide's four models (models.py), the way day.py runs them.

    python3 nasdaq-data/modeltest.py                    # the 300 most traded US stocks, 1-minute bars (~12 sessions)
    python3 nasdaq-data/modeltest.py --interval 5m      # 5-minute bars: ~64 sessions, coarser entries
    python3 nasdaq-data/modeltest.py --top 100 --watch 20 --models ict2022,tjr
    python3 nasdaq-data/modeltest.py --save DIR         # keep the bars; --offline DIR replays them
    python3 nasdaq-data/modeltest.py --archive trader-us/bars --archive-only   # add this week's bars to the archive
    python3 nasdaq-data/modeltest.py --offline trader-us/bars                  # the backtest on every session kept

The archive (trader-us/bars, gzip): TradingView keeps 1-minute bars for only about 12 sessions, so a dozen
sessions is all one reading can test. --archive merges each reading into the folder by the bar's time, and day.py
does it after the close on the week's last session (or when the archive is a week behind), so the sessions pile
up: weeks of the same stocks' bars, each week's 300 most traded as they were then. --offline takes several
folders, comma separated, merged the same way; --since YYYY-MM-DD tests only the sessions from that day.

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
size, the bias size) in the whole shares your budget buys (journal.position: a tight stop on a small
budget risks less than the max loss), less the broker's fee per order (commission_per_order, in R too:
a ticket's R, the ladder and the stats are after it; a ticket whose fees and costs pass max_cost_r is
skipped, as day.py skips it). Then what each rule saved or cost
(journal.rule_report: the setups one rule alone stopped, played out). Writes trader-us/modeltest.json. Past prices only; a dozen sessions, or a few
months of them, is a small sample. Nothing is placed. Not financial advice.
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
import bias as B  # noqa: E402

OUT = os.path.join(E.WORK, "modeltest.json")
FILLED = JR.FILLED
LEARNING_WEEK = JR.LEARNING_WEEK  # as day.py: ICT once a week while a model is learning (every model is, on paper)
COOL_MIN = 3                     # Werlein: 3 minutes between trades
MONTHLY = {}                     # the last reading's monthly candles (fetch, read_saved): {SYM: bars}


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


def days_with_bars(bars):
    """The New York dates a stock has bars on: one regular session each, a night apart."""
    out, prev = set(), None
    for b in bars or []:
        if prev is None or b["t"] - prev > 6 * 3600:
            out.add(I.et(b).date())
        prev = b["t"]
    return out


def run(five, daily, fine, step, ext=None, index=None, cfg=None, models=M.MODELS, watch=20, min_rvol=1.5,
        days=None, progress=None, monthly=None):
    """five = {SYM: 5m bars} (the in-play ranking), daily = {SYM: 1d bars}, fine = {SYM: bars} at `step` minutes
    (1 or 5) for the models, ext = {SYM: extended-hours 5m bars}, index = {"QQQ": bars, "SPY": bars} at `step`,
    monthly = {SYM: 1mo bars} (the all-time high each day, bias.all_time; none: no all-time high on the map).
    -> list of rows {date, symbol, setup..., focus, result (lead), result0 (no heads-up), study}"""
    cfg = cfg or {}
    st_r = R.settings(cfg)
    cal_doc = N.load(N.LOCAL)
    rows = []
    days = days_of(fine, step) if days is None else days
    have = None
    if fine is not five:     # only a stock with bars at `step` that day can be in play (an archive's later stocks)
        have = collections.defaultdict(set)
        for sym, bars in fine.items():
            for dd in days_with_bars(bars):
                have[dd].add(sym)
    for d in days:
        if not E.session(d):
            continue
        st = M.day_settings(M.settings(cfg), d)
        st0 = dict(st, lead_min=0)
        v = N.verdict(d, cal_doc, cfg)
        vm = v if v["trade"] else dict(v, am=True, pm=True)    # a study day: the models see a normal day
        now = E.et_to_utc(datetime.datetime.combine(d, datetime.time(9, 35)))
        five_d = five if have is None else dict((s, b) for s, b in five.items() if s in have[d])
        cands, _, _ = P.rank(five_d, daily, d, st_r, None, now)     # rank() reads the bars closed by 09:35
        wl = P.watchlist(cands, watch, min_rvol)
        info = dict((c["symbol"], P.in_play_info(c, daily.get(c["symbol"]), d, (ext or {}).get(c["symbol"]),
                                                  hist=five.get(c["symbol"]),
                                                  ath=B.all_time((monthly or {}).get(c["symbol"]),
                                                                 daily.get(c["symbol"]), d)[0]
                                                  if (monthly or {}).get(c["symbol"]) else None))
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
                             "fails": s.get("fails"), "risk": s.get("risk"),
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
    one's R and dollars at the guide's risk: "R" is the row's R less the fee per order on its shares ("fee_r",
    models.with_order_fee), the R the ladder, the two losses and the stats count. -> [{"row", "max_loss", "usd", "R",
    "fee_r", "qty", ...}], [(row, why it got no ticket)]"""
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
            losses = [t for t in day_t if (t["R"] or 0) < 0 and t["row"]["result"]["status"] in FILLED]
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
            risk_ps = r.get("risk") or (r["entry"] - r["stop"])
            pos = JR.position(cfg, r["entry"], risk_ps, tr["max_loss"])
            st_c = M.settings(cfg)
            fee_r = M.order_fee_r(st_c, pos["qty"], risk_ps)
            if not pos["qty"]:
                skipped.append((r, "no whole share fits the budget" if pos["budget_binds"] else
                                "one share risks more than the ticket's max loss"))
                continue
            if fee_r and M.cost_r(r["entry"], risk_ps, st_c) + fee_r > float(st_c["max_cost_r"]):
                skipped.append((r, "the broker's fee per order on %d share%s" % (pos["qty"], "" if pos["qty"] == 1 else "s")))
                continue
            t = {"row": r, "max_loss": pos["loss_usd"], "wanted": tr["max_loss"], "factor": tr["factor"],
                 "usd": None, "R": None, "fee_r": 0.0, "qty": pos["qty"], "budget_binds": pos["budget_binds"]}
            day_t.append(t)
            out.append(t)
            st_ = res["status"]
            if st_ in FILLED:
                # its R less the fee per order on these shares (once), and its dollars from that R
                net = M.with_order_fee(res, st_c, pos["qty"], risk_ps)
                t["R"], t["fee_r"] = net["R"], net.get("fee_r", 0.0)
                t["usd"] = round(t["R"] * pos["risk_usd"], 2)
                rs_so_far.append(t["R"])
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
    why = collections.Counter(M.rule_of(r["why_not"])[1] for r in rows if r["why_not"])
    for w, n in why.most_common(10):
        say("  %4d  %s" % (n, w))
    say("")
    for ln in JR.rule_report(rows):
        say(ln)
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
    t = stats([x["R"] for x in filled])
    usd = round(sum(x["usd"] for x in filled), 2)
    out["tickets"] = dict(t, tickets=len(tk), usd=usd)
    say("")
    say("day.py's tickets: %d sent, %d filled: %s; %s at the risk your budget allows (the guide's risk and the "
        "ladder over these tickets, in whole shares the budget can buy)." % (
            len(tk), len(filled), fmt(t), ("+$%.2f" % usd) if usd >= 0 else "-$%.2f" % -usd))
    bound = [x for x in tk if x.get("budget_binds")]
    if bound:
        say("  the budget %s capped %d of %d tickets: they risk %s, not the %s wanted (a tight stop needs more "
            "shares than the budget buys)" % (
                E.money(float(cfg.get("budget") or 0)), len(bound), len(tk),
                "a median %s" % E.money(statistics.median(x["max_loss"] for x in bound)),
                "median %s" % E.money(statistics.median(x["wanted"] for x in bound))))
    out["tickets"]["budget_capped"] = len(bound)
    why = collections.Counter(w for _, w in skipped)
    if why:
        say("  valid setups on trade days that got no ticket: %s" % ", ".join("%s %d" % kv for kv in why.most_common()))
    for x in tk:
        r = x["row"]
        say("  %s %-6s %-16s %s  grade %-2s 1:%.1f  %-9s %+.2fR  %d share%s, risk $%.2f%s%s" % (
            r["date"], r["symbol"], M.NAMES[r["model"]][:16],
            E.et_clock(r["confirm_hm"], datetime.date.fromisoformat(r["date"])), r["grade"], r["rr"],
            r["result"]["status"], r["result"]["R"] if x["R"] is None else x["R"], x["qty"],
            "" if x["qty"] == 1 else "s", x["max_loss"],
            (" of $%.2f (the budget binds)" % x["wanted"]) if x.get("budget_binds") else "",
            ("  %+.2f$" % x["usd"]) if x["usd"] is not None else ""))
    return out


def fetch(symbols, interval, n_fine, save=None, monthly=True):
    say("Reading 5-minute bars (64 sessions), daily bars and extended hours for %d stocks..." % len(symbols))
    r5 = E.chart_many(symbols, "5m", E.MAX_BARS)
    rd = E.chart_many(sorted(r5["ok"]), "1d", 300)
    rx = E.chart_many(sorted(r5["ok"]), "5m", E.MAX_BARS, extended_hours=True)
    MONTHLY.clear()
    if monthly:                                  # the all-time high (not kept by the archive: read it when testing)
        MONTHLY.update((s, x["bars"]) for s, x in E.chart_many(sorted(r5["ok"]), "1mo", 600)["ok"].items())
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
                          ("index", index), ("1mo", MONTHLY)):
            os.makedirs(os.path.join(save, sub), exist_ok=True)
            for s, bars in data.items():
                with open(os.path.join(save, sub, s + ".json"), "w") as fh:
                    json.dump({"symbol": s, "exchange": E.LISTING.get(s), "bars": bars}, fh)
    return five, daily, fine, ext, index


def merge_bars(old, new):
    """Two readings of a stock's bars as one, by the bar's time: a bar in both is taken from the newer reading
    (a reading made during the session ends in a bar that was not finished yet)."""
    by_t = dict((b["t"], b) for b in old or [])
    by_t.update((b["t"], b) for b in new or [])
    return [by_t[t] for t in sorted(by_t)]


def resample(bars, sec):
    """Bars at a coarser step (1-minute to 5-minute: sec=300), each starting on a multiple of the step."""
    out = []
    for b in bars:
        t = b["t"] - b["t"] % sec
        if out and out[-1]["t"] == t:
            o = out[-1]
            o["h"], o["l"], o["c"] = max(o["h"], b["h"]), min(o["l"], b["l"]), b["c"]
            o["v"] = (o.get("v") or 0) + (b.get("v") or 0)
        else:
            out.append({"t": t, "o": b["o"], "h": b["h"], "l": b["l"], "c": b["c"], "v": b.get("v") or 0})
    return out


def folders_of(text):
    """--offline's folders: one, or several comma separated."""
    return [f for f in (text if isinstance(text, (list, tuple)) else str(text or "").split(",")) if f]


def read_saved(folder, interval):
    """The bars of one saved folder, or of several merged by time (see the module's docstring)."""
    folders = folders_of(folder)

    def load(sub):
        out = {}
        for f in folders:
            d = os.path.join(f, sub)
            if not os.path.isdir(d):
                continue
            for name in sorted(os.listdir(d)):
                if not name.endswith((".json", ".json.gz")):
                    continue
                doc = json.loads(E.read_text(os.path.join(d, name)))
                if "bars" not in doc:                     # a raw chart file (the tests' saved days)
                    bars, meta = E.bars_of_chart(doc)
                    sym = E.norm_symbol(meta.get("symbol") or name.split(".")[0])
                else:
                    if doc.get("exchange"):
                        E.LISTING[doc["symbol"]] = doc["exchange"]
                    sym, bars = doc["symbol"], doc["bars"]
                out[sym] = merge_bars(out[sym], bars) if sym in out else bars
        return out
    five, daily = load("5m"), load("1d")
    fine = load("1m" if interval == "1m" else "fine") or dict(five)
    index = load("index")
    MONTHLY.clear()
    MONTHLY.update(load("1mo"))                  # the monthly candles, when the folder keeps them (the all-time high)
    if interval == "5m":     # an archive keeps the index's 1-minute bars: as 5-minute bars for a 5-minute test
        index = dict((s, resample(b, 300)) for s, b in index.items())
    return five, daily, fine, load("ext"), index


def archive(folder, five, daily, fine, ext, index):
    """Add one 1-minute reading to the archive folder: each stock's file (gzip) merged with what it holds, by
    the bar's time. -> the archive's sessions now, from its index bars"""
    for sub, data in (("5m", five), ("1d", daily), ("ext", ext), ("1m", fine), ("index", index)):
        d = os.path.join(folder, sub)
        os.makedirs(d, exist_ok=True)
        for sym, bars in data.items():
            path = os.path.join(d, sym + ".json.gz")
            old = []
            if os.path.exists(path):
                try:
                    old = json.loads(E.read_text(path)).get("bars") or []
                except (ValueError, OSError, EOFError):
                    old = []     # a damaged file: this reading replaces it
            E.write_text(path, json.dumps({"symbol": sym, "exchange": E.LISTING.get(sym),
                                           "bars": merge_bars(old, bars)}, separators=(",", ":")))
    return archive_days(folder)


def archive_days(folder):
    """The sessions an archive holds: the days its index (QQQ, else SPY) has a 09:30 bar. [] when there is none."""
    for sym in ("QQQ", "SPY"):
        path = os.path.join(folder, "index", sym + ".json.gz")
        if os.path.exists(path):
            try:
                bars = json.loads(E.read_text(path)).get("bars") or []
            except (ValueError, OSError, EOFError):
                continue
            return sorted(set(I.et(b).date() for b in bars if I.et(b).time() == E.REG_OPEN))
    return []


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
    ap.add_argument("--offline", metavar="DIR", help="replay saved bars: a folder, or several comma separated")
    ap.add_argument("--archive", metavar="DIR", help="add the 1-minute bars read to an archive folder (gzip, merged "
                                                     "by time): trader-us/bars")
    ap.add_argument("--archive-only", action="store_true", help="with --archive: keep the bars, no backtest")
    ap.add_argument("--since", help="only the sessions from this day (YYYY-MM-DD)")
    ap.add_argument("--write", default=OUT)
    a = ap.parse_args(argv)
    if a.archive and (a.offline or a.interval != "1m"):
        ap.error("--archive keeps a fresh 1-minute reading: not with --offline or --interval 5m")
    if a.archive_only and not a.archive:
        ap.error("--archive-only needs --archive DIR")
    cfg = E.read_json(a.config, {}) or {}
    models = [m for m in a.models.split(",") if m]
    step = 1 if a.interval == "1m" else 5
    if a.offline:
        five, daily, fine, ext, index = read_saved(a.offline, a.interval)
    else:
        syms = [E.norm_symbol(s) for s in a.symbols] or [r["symbol"] for r in P.pool_rows(cfg, a.top)]
        five, daily, fine, ext, index = fetch(syms, a.interval, E.MAX_BARS, a.save, monthly=not a.archive_only)
        if a.archive:
            kept = archive(a.archive, five, daily, fine, ext, index)
            say("Kept %d stocks' bars in %s: %d sessions now%s." % (
                len(fine), a.archive, len(kept), (", %s to %s" % (kept[0], kept[-1])) if kept else ""))
            if a.archive_only:
                return 0
    days = days_of(fine, step)
    if a.since:
        days = [d for d in days if str(d) >= a.since]
    say("%d stocks, %d sessions of %s bars (%s to %s); %d in play a day (opening-range RVOL >= %gx); models: %s." % (
        len(fine), len(days), a.interval, days[0] if days else "-", days[-1] if days else "-", a.watch,
        a.watch_rvol, ", ".join(M.NAMES[m] for m in models)))
    rows = run(five, daily, fine, step, ext, index, cfg, models, a.watch, a.watch_rvol, days,
               progress=lambda d, n: say("  %s: %d setups so far" % (d, n)), monthly=MONTHLY)
    out = report(rows, models, step, cfg)
    out.update({"created_by": "nasdaq-data modeltest.py", "interval": a.interval, "days": [str(d) for d in days],
                "stocks": len(fine), "watch": a.watch, "note": "Past prices only; not financial advice."})
    E.write_json(a.write, dict(out, rows=rows))
    say("")
    say("Wrote %s. Past prices only: %d session%s of one stretch of the market is a small sample, and the past is "
        "not the future. Not financial advice." % (a.write, len(days), "" if len(days) == 1 else "s"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
