#!/usr/bin/env python3
"""Time Machine for nasdaq-timemachine: the guide's four models (ICT 2022, TJR, Werlein, Powell 10 AM)
on one stock's past sessions, and the weekend review of your journal. Past prices only; nothing is
placed. It is a study tool (ICT Ep4: collect backtesting examples; TJR D42: a static review), never a
forecast.

    python3 timemachine.py run NET                    # every past session NET has 1-minute bars for (~12)
    python3 timemachine.py run NET --interval 5m      # 5-minute bars: ~60 sessions, coarser entries
    python3 timemachine.py run --plan                 # the plan's stock and model (trader-us/plan.json)
    python3 timemachine.py run NET --offline tests/fixtures/day1m --models ict2022,powell10
    python3 timemachine.py review                     # last week's journal: 1-2 setups a day (TJR D42)
    python3 timemachine.py review --week 2026-12-07 --write

run     For each session: was the stock in play (its opening range's RVOL against its own 14
        sessions, as day.py ranks it at 09:35) and its pre-open grade (TJR D44: A, B or skip)? Then the
        models on its bars, exactly as day.py runs them (the daily bias, the day's map, the news rules
        of that day, QQQ or SPY for SMT and Powell's 10 AM correlation), and every setup played out with
        the 5-minute heads-up (models.walk: LATE and MISSED are skipped, never chased; TP1 half off with
        the stop to breakeven, TP2, the ladder, the premise-broken exit, 2 hours, flat by 15:50; fees
        both sides and the slippage of a stop or market exit). For each setup that passed every rule,
        ICT Ep4's five study measures: (1) the minutes from the structure shift to the fill, (2) the
        clock time of the fill, (3) how long it ran, (4) the most it went against you before it paid
        (in R), (5) the internal (TP1) and external (the target) liquidity exits; and a factual,
        positive, first-person note, as if you had anticipated it (ICT Ep27, checklist 20: train your
        eye; no negative self-talk). Then each model's record on this stock, all sessions and the days
        day.py would have had it as FOCUS (in play, graded A or B). Writes trader-us/timemachine.json.

review  TJR D42's weekend "static review": no bar replay, 1-2 setups a day of the week from your
        journal (trader-us/journal-models.json, written by day.py after each close): your tickets first,
        then the best grade that passed every rule. Each with its confluences, ICT Ep4's measures and
        the first-person note. Then the week's numbers per model, TJR D41's streak check (2 losing days
        are not a losing streak; 2-3 losing weeks are: audit, make surgical micro-tweaks, never abandon
        a proven model), your notes and habit rating (journal.py note / rate), and TJR D46's seven-part
        journal to finish in writing (--write saves it as trader-us/review-<Monday>.md).

Data: TradingView, real-time for US stocks: about 12 sessions of 1-minute bars or 60 of 5-minute bars,
300 daily bars, the extended hours (the pre-market levels) and QQQ/SPY. --offline DIR reads a saved
folder (1m/ or 5m/, 1d/, ext/, index/: modeltest.py --save writes one). Every time prints in Cairo
time with New York (ET) in brackets. A dozen sessions is a small sample, and the past is not the
future. Not financial advice. Exit code 0 when it found something to show, 1 when not.
"""

import argparse
import collections
import datetime
import os
import statistics
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "nasdaq-data"))
import us_data as E  # noqa: E402
import rule as R  # noqa: E402
import pool as P  # noqa: E402
import models as M  # noqa: E402
import bias as B  # noqa: E402
import newsday as N  # noqa: E402
import journal as JR  # noqa: E402
import stock as S  # noqa: E402

OUT = os.path.join(E.WORK, "timemachine.json")
GRADES = {"A+": 0, "A": 1, "B": 2, "C": 3}


class TMError(Exception):
    pass


def parse_now(text):
    if not text:
        return E.utc_now()
    try:
        return E.parse_clock(text)
    except ValueError as e:
        raise TMError("--now %s" % e)


# ---------------------------------------------------------------- one stock's history

def load(sym, interval, offline=None):
    """-> {"fine": bars at the step, "five": 5m bars (the RVOL), "daily", "ext", "index": {QQQ, SPY at the step},
    "monthly" (the all-time high, bias.all_time; [] when unknown), "step", "source"}"""
    step = 1 if interval == "1m" else 5
    if offline:
        if not os.path.isdir(offline):
            raise TMError("--offline wants a saved folder (1m/ or 5m/, 1d/, ext/, index/): %s" % offline)
        pf = S.find_file(offline, "1m" if step == 1 else "5m", sym)
        if not pf:
            raise TMError("no %s bars of %s in %s" % (interval, sym, offline))
        fine = S.read_bars(pf)[0]
        p5 = S.find_file(offline, "5m", sym)
        five = S.read_bars(p5)[0] if p5 else (fine if step == 5 else [])
        pd = S.find_file(offline, "1d", sym)
        px = S.find_file(offline, "ext", sym)
        index = {}
        for s in S.INDEXES:
            pi = S.find_file(offline, "index", s)
            if pi:
                ib = S.read_bars(pi)[0]
                if len(ib) > 1 and ib[1]["t"] - ib[0]["t"] == 60 * step:
                    index[s] = ib
        pm = S.find_file(offline, "1mo", sym)
        return {"fine": fine, "five": five, "daily": S.read_bars(pd)[0] if pd else [],
                "ext": S.read_bars(px)[0] if px else None, "index": index, "step": step,
                "monthly": S.read_bars(pm)[0] if pm else [], "source": "saved files (%s)" % offline}
    r = E.chart_many([sym] + [s for s in S.INDEXES if s != sym], interval, E.MAX_BARS)
    if sym not in r["ok"]:
        raise TMError("%s: %s" % (sym, r["errors"].get(sym) or "no bars from TradingView"))
    fine = r["ok"][sym]["bars"]
    index = dict((s, r["ok"][s]["bars"]) for s in S.INDEXES if s in r["ok"])
    five = fine if step == 5 else E.chart_one(sym, "5m", E.MAX_BARS)["bars"]
    daily = E.chart_one(sym, "1d", 300)["bars"]
    try:
        ext = E.chart_one(sym, "5m", E.MAX_BARS, extended_hours=True)["bars"]
    except E.USDataError:
        ext = None
    try:
        monthly = E.chart_one(sym, "1mo", 600)["bars"]
    except E.USDataError:
        monthly = []
    return {"fine": fine, "five": five, "daily": daily, "ext": ext, "index": index, "step": step,
            "monthly": monthly, "source": "TradingView"}


def sessions(bars, now):
    """The days with a bar in the regular session whose session has closed by now, oldest first (a quiet stock's
    first trade can come minutes after 09:30: SUN opened at 09:33 on 2026-12-11)."""
    out = set()
    for b in bars:
        t = E.et_of_ts(b["t"])
        if E.REG_OPEN <= t.time() < E.REG_CLOSE:
            out.add(t.date())
    done = []
    for d in sorted(out):
        sess = E.session(d)
        if sess and E.et_to_utc(datetime.datetime.combine(d, sess[1])) <= now:
            done.append(d)
    return done


def in_play(sym, h, d, cfg):
    """How day.py would have seen the stock at 09:35: (rvol or None, in play?, why not)."""
    st_r = R.settings(cfg)
    min_rvol = float(cfg.get("watch_min_rvol") or 1.5)
    at = E.et_to_utc(datetime.datetime.combine(d, datetime.time(9, 35)))
    cands, _, _ = P.rank({sym: h["five"]}, {sym: h["daily"]}, d, st_r, None, at)
    if not cands:
        return None, False, "no opening range in the 5-minute bars"
    c = cands[0]
    if c.get("rvol") is None:
        return None, False, "under 10 sessions of history for its RVOL"
    if P.watchlist(cands, 1, min_rvol):
        return c["rvol"], True, None
    why = c.get("why_not") or ""
    if not why or why.startswith(P.SOFT_WHY):             # a red range is fine for the models: the RVOL decides
        why = "RVOL %.2fx under %gx" % (c["rvol"], min_rvol)
    return c["rvol"], False, why


def replay(sym, h, cfg, models, days, now):
    """The models on each past session. -> [day dict]"""
    st_all = M.settings(cfg)
    cal_doc = N.load(N.LOCAL)
    fomc = N.fomc_days(cal_doc)
    step = h["step"]
    out = []
    for d in days:
        st = M.day_settings(st_all, d)
        bars = M.session_bars(h["fine"], d, step)
        if len(bars) * step < 60:
            continue
        v = N.verdict(d, cal_doc, cfg)
        vm = v if v["trade"] else dict(v, am=True, pm=True)    # a study day: the models see a normal day
        dd = P.before(h["daily"], d)
        if len(dd) < 10:
            continue
        o930 = bars[0]["o"]
        b = B.bias(dd, o930, whipsaw=fomc)
        idx = dict((s, M.session_bars(ib, d, step)) for s, ib in (h["index"] or {}).items())
        mkt = {}
        corr = M.index_corr_10(idx, step)
        if corr is not None:
            mkt["index_corr_10"] = corr
        rvol, playing, why_not_play = in_play(sym, h, d, cfg)
        ath, atl = B.all_time(h.get("monthly"), h["daily"], d) if h.get("monthly") else (None, None)
        c = M.context(sym, d, bars, dd, step, ext=h["ext"], index=idx, index_sym=S.index_of(sym), news=vm, mkt=mkt,
                      catalyst=("opening-range RVOL %.1fx" % rvol) if rvol else None, bias_=b,
                      day_map=S.with_ath(B.day_map(dd, d, h["ext"], o930, h.get("five") or h["fine"]), ath))
        fl = M.flat_index(c, st)
        setups = []
        for s in M.scan(c, st, models):
            res, evs = M.walk(s, bars, st, fl, M.index_bars(c))
            setups.append({"setup": s, "res": res, "ep4": ep4(s, res, step)})
        g = B.preopen_grade(b)
        gs = None
        if st.get("shorts", "paper") != "off":
            # the short side: the same models on the stock's mirror (paper only: models.context_short)
            pv = M.pivot(o930)
            md = M.mirror_bars(M.trim_for(dd, pv), pv)
            bs = B.bias(md, pv - o930, whipsaw=fomc)
            hist = h.get("five") or h["fine"]
            ms = S.with_ath(B.day_map(md, d, M.mirror_bars(M.trim_for(h["ext"], pv), pv) if h["ext"] else None,
                                      pv - o930, M.mirror_bars(M.trim_for(hist, pv), pv)), pv - atl if atl else None)
            gs = B.preopen_grade(bs, ms)
            cs = M.context_short(sym, d, bars, dd, step, pv, index=idx, index_sym=S.index_of(sym), news=vm, mkt=mkt,
                                 catalyst=c.get("catalyst"), bias_=bs, day_map=ms)
            for s in M.scan_short(cs, st, models):
                res, evs = M.walk(s, bars, st, fl, M.index_bars(c))
                setups.append({"setup": s, "res": res, "ep4": ep4(s, res, step)})
            setups.sort(key=lambda x: x["setup"]["confirm_i"])
        out.append({"date": d, "trade_day": v["trade"], "study_why": (v["reasons"] or ["the news rules"])[0], "rvol": rvol,
                    "in_play": playing, "not_in_play": why_not_play, "bias": b["bias"], "grade": g[0],
                    "grade_why": g[1], "short_grade": gs[0] if gs else None, "short_grade_why": gs[1] if gs else None,
                    "focus_ok": playing and (g[0] != "skip" or bool(gs and gs[0] != "skip")), "setups": setups,
                    "st": st})
    return out


# ---------------------------------------------------------------- ICT Ep4's measures and the notes

def ep4(s, res, step):
    """ICT Ep4's five study measures for a played-out setup (None for one that never filled)."""
    if res.get("fill_i") is None:
        return None
    return {"shift_to_fill_min": (res["fill_i"] - s.get("mss_i", s["confirm_i"])) * step,
            "fill_hm": res.get("fill_hm"), "held_min": res.get("held_min"), "mae_r": res.get("mae_r"),
            "irl": bool(res.get("tp1_hit")), "erl": res.get("status") == "win"}


def ep4_text(m, s, day):
    if not m:
        return None
    return ("Ep4: structure shift to fill %d minutes; filled at %s; %s; it went %.2fR against me first; internal "
            "liquidity (TP1 %s) %s, external (the target %s) %s." % (
                m["shift_to_fill_min"], E.et_clock(m["fill_hm"], day),
                ("ran %d minutes" % m["held_min"]) if m.get("held_min") is not None else "still open",
                m["mae_r"] or 0, E.px(s["tp1"]) if s.get("tp1") else "-", "reached" if m["irl"] else "not reached",
                E.px(s["target"]), "reached" if m["erl"] else "not reached"))


def story(s, res, day):
    """The setup in the first person, factual and positive, as if you anticipated it (ICT Ep27, checklist 20)."""
    def at(hhmm):
        return E.et_clock(hhmm, day) if hhmm else "-"
    k = res.get("status")
    head = "%s, %s (grade %s): %s." % (s["name"], s["variant"], s.get("grade") or "-",
                                       (s.get("confluences") or ["the model's setup"])[0])
    if s.get("why_not"):
        return head + " It broke a rule (%s), so I stayed out: that is my plan working." % s["why_not"]
    short = s.get("side") == "short"
    plan = " I planned a %s at %s, the stop %s, the target %s (1:%.1f)%s." % (
        "SELL SHORT LIMIT" if short else "BUY LIMIT", E.px(s["entry"]), E.px(s["stop"]), E.px(s["target"]),
        s.get("rr") or 0, " (a paper short)" if short else "")
    fill = " My limit filled at %s." % at(res.get("fill_hm"))
    ex = res.get("exit")
    past_entry = ex is not None and ((ex > s["entry"]) if short else (ex < s["entry"]))   # a gap through the stop
    tail = {
        "late": " The price came back to it during my 5-minute heads-up, so I let it go: I never chase.",
        "missed": " The price ran to the first target without filling my limit: a missed trade costs nothing.%s" % (
            (" I mark it %s." % res["breakaway"]) if res.get("breakaway") else ""),
        "no fill": " It did not fill by %s, so I cancelled it as planned." % at(s.get("expire_hm")),
        "win": fill + "%s The target took the rest at %s: %+.2fR." % (
            (" I %s half at TP1 %s and moved my stop to breakeven." % ("bought back" if short else "sold",
                                                                        E.px(s["tp1"]))) if res.get("tp1_hit") else "",
            at(res.get("exit_hm")), res.get("R") or 0),
        "tp1 + be": fill + " I %s half at TP1 %s, moved my stop to breakeven, and the rest %s at %s: "
                           "%+.3fR after costs%s." % ("bought back" if short else "sold",
                                                      E.px(s["tp1"]) if s.get("tp1") else "-",
                                                      ("opened through it and left at %s, past my entry" %
                                                       E.px(res.get("exit") or 0)) if past_entry else "came back to it",
                                                      at(res.get("exit_hm")), res.get("R") or 0,
                                                      ", a loss" if (res.get("R") or 0) < 0 else ", paid by the plan"),
        "be": fill + (" My ladder moved the stop %s and the price opened through it at %s: out at %s, past my "
                      "entry (%+.3fR after costs)." % ("down" if short else "up", at(res.get("exit_hm")),
                                                        E.px(res.get("exit") or 0), res.get("R") or 0)
                      if past_entry else
                      " My ladder moved the stop %s and the price came back to it at %s: out at breakeven or better "
                      "on the price (%+.3fR after costs)." % ("down" if short else "up", at(res.get("exit_hm")),
                                                             res.get("R") or 0)),
        "loss": fill + " It reached my stop at %s: a planned loss (%+.2fR after costs). My stop did its job." % (
            at(res.get("exit_hm")), res.get("R") or 0),
        "invalid": fill + " The premise broke (%s) and I %s at %s (%+.2fR) before the stop." % (
            res.get("reason") or "a close under the intermediate low, ICT Ep12",
            "bought back" if short else "sold", at(res.get("exit_hm")),
            res.get("R") or 0),
        "time": fill + " After my 2 hours I %s at %s (%+.2fR), as my plan says (ICT Ep21)." % (
            "bought back" if short else "sold", at(res.get("exit_hm")), res.get("R") or 0),
        "flat": fill + " I was flat by %s at %s (%+.2fR): nothing overnight." % (
            at("15:50"), E.px(res.get("exit") or 0), res.get("R") or 0),
    }.get(k, " %s." % (res.get("reason") or k))
    return head + plan + tail


# ---------------------------------------------------------------- records

def record(rows):
    """[(setup, res)] that passed every rule -> the numbers."""
    filled = [r for s, r in rows if r.get("status") in JR.FILLED]
    st = collections.Counter(r.get("status") for _, r in rows)
    rs = [r["R"] for r in filled]
    out = {"valid": len(rows), "status": dict(st), "filled": len(rs)}
    if rs:
        wins = [x for x in rs if x > 0]
        gl = -sum(x for x in rs if x < 0)
        out.update(win_rate=round(100.0 * len(wins) / len(rs), 1), avg_r=round(statistics.mean(rs), 3),
                   total_r=round(sum(rs), 2), pf=round(sum(wins) / gl, 2) if gl else None)
    return out


def record_text(r):
    st = ", ".join("%s %d" % kv for kv in sorted(r["status"].items(), key=lambda kv: -kv[1])) or "-"
    if not r["filled"]:
        return "%d passed the rules (%s); none filled" % (r["valid"], st)
    return "%d passed the rules (%s); %d filled: win %.0f%%, average %+.2fR, total %+.1fR, profit factor %s" % (
        r["valid"], st, r["filled"], r["win_rate"], r["avg_r"], r["total_r"], r["pf"] if r["pf"] is not None else "-")


def ep4_summary(items):
    """Medians of ICT Ep4's measures over filled setups: [(setup, res, ep4)]."""
    m = [e for _, _, e in items if e]
    if not m:
        return None
    out = ["shift to fill: median %d minutes" % statistics.median(x["shift_to_fill_min"] for x in m)]
    held = [x["held_min"] for x in m if x.get("held_min") is not None]
    if held:
        out.append("in the trade: median %d minutes" % statistics.median(held))
    out.append("against you first: median %.2fR" % statistics.median((x["mae_r"] or 0) for x in m))
    out.append("TP1 (internal) %d of %d, the target (external) %d of %d" % (
        sum(1 for x in m if x["irl"]), len(m), sum(1 for x in m if x["erl"]), len(m)))
    return "; ".join(out)


# ---------------------------------------------------------------- commands

def cmd_run(a):
    now = parse_now(a.now)
    cfg = E.read_json(a.config, {}) or {}
    models = [m for m in (a.models or ",".join(M.MODELS)).split(",") if m]
    bad = [m for m in models if m not in M.MODELS]
    if bad:
        raise TMError("unknown model %s (the four: %s)" % (", ".join(bad), ", ".join(M.MODELS)))
    sym = a.symbol
    plan_day = None
    if a.plan:
        plan = E.read_json(a.plan_path, None)
        if not plan or not plan.get("symbol"):
            raise TMError("no plan at %s (exit.py plan --write makes one)" % a.plan_path)
        sym = sym or plan["symbol"]
        if plan.get("model") in M.MODELS and not a.models:
            models = [plan["model"]]
        plan_day = plan.get("date")
    if not sym:
        raise TMError("which stock? timemachine.py run SYMBOL (or --plan)")
    sym = E.norm_symbol(sym)
    h = load(sym, a.interval, a.offline)
    days = [d for d in sessions(h["fine"], now) if d.isoformat() != plan_day]
    if a.days:
        days = days[-a.days:]
    if not days:
        raise TMError("no finished session of %s in the %s bars" % (sym, a.interval))
    out = replay(sym, h, cfg, models, days, now)
    if not out:
        raise TMError("no session of %s had enough bars and 10 daily bars before it" % sym)
    print("Time machine: %s, %d sessions of %s bars (%s to %s), %s; models: %s." % (
        sym, len(out), a.interval, out[0]["date"], out[-1]["date"], h["source"], ", ".join(M.NAMES[m] for m in models)))
    print("Each setup played out with the 5-minute heads-up, the guide's exits and costs; ICT Ep4's measures for "
          "the ones that filled.")
    rows, focus_rows, why = collections.defaultdict(list), collections.defaultdict(list), collections.Counter()
    for dy in out:
        d = dy["date"]
        valid = [x for x in dy["setups"] if not x["setup"]["why_not"]]
        for x in dy["setups"]:
            if x["setup"]["why_not"]:
                why[x["setup"]["why_not"].split(":")[0].split("(")[0].strip()[:60]] += 1
        play = ("in play, RVOL %.1fx" % dy["rvol"]) if dy["in_play"] else ("not in play: %s" % dy["not_in_play"])
        print("")
        print("%s  %s; daily bias %s, pre-open grade %s%s%s%s. %d setup%s, %d passed the rules." % (
            d.strftime("%a %Y-%m-%d"), play, dy["bias"], dy["grade"],
            (" (short: %s, paper)" % dy["short_grade"]) if dy.get("short_grade") not in (None, "skip") else "",
            ": FOCUS for day.py" if dy["focus_ok"] else "", "" if dy["trade_day"] else
            "; STUDY DAY (%s)" % dy["study_why"], len(dy["setups"]), "" if len(dy["setups"]) == 1 else "s",
            len(valid)))
        shown = dy["setups"] if a.all else valid
        for x in shown:
            s, res = x["setup"], x["res"]
            print("  %s %s  %s" % (E.et_clock(s["confirm_hm"], d), M.NAMES[s["model"]],
                                   res["status"].upper() if not s["why_not"] else "SKIPPED"))
            print("    " + story(s, res, d))
            t = ep4_text(x["ep4"], s, d) if not s["why_not"] else None
            if t:
                print("    " + t)
        for x in valid:
            rows[x["setup"]["model"]].append((x["setup"], x["res"], x["ep4"]))
            if dy["focus_ok"]:
                focus_rows[x["setup"]["model"]].append((x["setup"], x["res"], x["ep4"]))
    print("")
    print("%s's record here (setups that passed every rule):" % sym)
    summary = {}
    for m in models:
        r = record([(s, res) for s, res, _ in rows[m]])
        rf = record([(s, res) for s, res, _ in focus_rows[m]])
        summary[m] = {"all": r, "focus_days": rf}
        print("  %-16s %s." % (M.NAMES[m], record_text(r)))
        e = ep4_summary(rows[m])
        if e:
            print("  %-16s ICT Ep4: %s." % ("", e))
        print("  %-16s on the days day.py would have had %s as FOCUS: %s." % ("", sym, record_text(rf)))
    if why:
        print("Rules that stopped the rest: %s." % "; ".join("%s %d" % kv for kv in why.most_common(5)))
    doc = {"created_by": "nasdaq-timemachine timemachine.py", "symbol": sym, "interval": a.interval,
           "source": h["source"], "models": models, "summary": summary,
           "days": [{"date": dy["date"].isoformat(), "in_play": dy["in_play"], "rvol": dy["rvol"], "bias": dy["bias"],
                     "grade": dy["grade"], "focus_ok": dy["focus_ok"], "trade_day": dy["trade_day"],
                     "setups": [dict(JR.row(x["setup"], x["res"], study=not dy["trade_day"]), ep4=x["ep4"])
                                for x in dy["setups"]]} for dy in out],
           "note": "Past prices only; not financial advice."}
    if not a.no_write:
        E.write_json(a.write, doc)
        print("Wrote %s." % a.write)
    print("A dozen sessions is a small sample and the past is not the future: the edge gate (journal.py gate) "
          "counts only your own forward record. Not financial advice.")
    return 0 if any(rows.values()) else 1


def week_of(text, now):
    """The Monday of the week to review: --week's week, else the week just ended (the weekend's review)."""
    if text:
        d = datetime.date.fromisoformat(text)
    else:
        d = E.to_et(now).date()
        if d.weekday() < 5:
            d -= datetime.timedelta(days=7)
    return d - datetime.timedelta(days=d.weekday())


def pick(day_rows, n):
    """TJR D42: 1-2 setups a day: your tickets first, then the best grade that passed every rule."""
    tick = [s for s in day_rows if s.get("ticketed")]
    valid = sorted((s for s in day_rows if not s.get("why_not") and not s.get("ticketed")),
                   key=lambda s: (GRADES.get(s.get("grade"), 9), s.get("confirm_hm") or ""))
    return (tick + valid)[:n]


def week_r(doc, mon):
    """The total R of your tickets that filled in the week of Monday `mon`."""
    sun = mon + datetime.timedelta(days=6)
    return sum((s.get("result") or {}).get("R") or 0 for s in doc["setups"]
               if s.get("ticketed") and mon.isoformat() <= s["date"] <= sun.isoformat() and
               (s.get("result") or {}).get("status") in JR.FILLED)


def cmd_review(a):
    now = parse_now(a.now)
    doc = JR.load(a.journal)
    mon = week_of(a.week, now)
    fri = mon + datetime.timedelta(days=4)
    rows = [s for s in doc["setups"] if mon.isoformat() <= s["date"] <= (mon + datetime.timedelta(days=6)).isoformat()]
    lines = ["# Weekend review, week of %s" % mon.isoformat(), "",
             "TJR D42: a static review, no bar replay: 1-2 setups a day. ICT Ep4's measures; first-person, factual, "
             "positive notes (ICT Ep27). Journal: %s." % a.journal, ""]
    found = False
    for k in range(5):
        d = mon + datetime.timedelta(days=k)
        dr = [s for s in rows if s["date"] == d.isoformat()]
        head = "## %s" % d.strftime("%a %Y-%m-%d")
        if not E.session(d):
            lines += [head, "The market was closed.", ""]
            continue
        chosen = pick(dr, a.per_day)
        if not dr:
            lines += [head, "Nothing journaled (day.py did not run, or no stock in play had a setup).", ""]
            continue
        lines.append(head)
        lines.append("%d setups seen, %d passed the rules, %d ticketed." % (
            len(dr), sum(1 for s in dr if not s.get("why_not")), sum(1 for s in dr if s.get("ticketed"))))
        if not chosen:
            best = sorted(dr, key=lambda s: (GRADES.get(s.get("grade"), 9), s.get("confirm_hm") or ""))[0]
            lines.append("No setup passed the rules: a day without a trade is part of the plan (TJR D44: try not to "
                         "trade). The closest: %s %s %s: %s." % (best["symbol"], best.get("name") or best["model"],
                                                                  E.et_clock(best.get("confirm_hm") or "09:30", d),
                                                                  best.get("why_not")))
            lines.append("")
            continue
        found = True
        for s in chosen:
            res = s.get("result") or {}
            tag = "YOUR TICKET" if s.get("ticketed") else ("study day" if s.get("study") else "passed the rules")
            lines.append("- **%s %s %s** (%s, %s): %s" % (
                s["symbol"], s.get("name") or s["model"], E.et_clock(s.get("confirm_hm") or "09:30", d), tag,
                (res.get("status") or "-"), story(s, res, d)))
            m = None
            if res.get("fill_hm"):
                m = {"shift_to_fill_min": res.get("wait_min") or 0, "fill_hm": res["fill_hm"],
                     "held_min": res.get("held_min"), "mae_r": res.get("mae_r"), "irl": bool(res.get("tp1_hit")),
                     "erl": res.get("status") == "win"}
            t = ep4_text(m, s, d)
            if t:
                lines.append("  - " + t)
            if s.get("confluences"):
                lines.append("  - Confluences: %s." % "; ".join(s["confluences"]))
        lines.append("")
    lines.append("## The week's numbers")
    for m in M.MODELS:
        mr = [s for s in rows if s["model"] == m and not s.get("why_not") and
              (s.get("result") or {}).get("status") in JR.FILLED]
        lines.append("- %s: %s%s" % (M.NAMES[m], JR.stats(mr), (" (" + "; ".join(JR.ict_measures(mr)) + ")")
                                     if mr else ""))
    t = [s for s in rows if s.get("ticketed") and (s.get("result") or {}).get("status") in JR.FILLED]
    lines.append("- Your tickets: %s" % JR.stats(t))
    weeks = [week_r(doc, mon - datetime.timedelta(days=7 * k)) for k in range(3)]
    losing_days = sorted(set(s["date"] for s in t if (s.get("result") or {}).get("R", 0) < 0))
    if weeks[0] < 0 and weeks[1] < 0:
        lines.append("- %d losing weeks in a row: that is a losing streak (TJR D41). Audit every win and loss, make "
                     "a surgical micro-tweak, never abandon a proven model." % (3 if weeks[2] < 0 else 2))
    elif losing_days:
        lines.append("- %d losing day%s: two losing days are not a losing streak; two or three losing weeks are "
                     "(TJR D41)." % (len(losing_days), "" if len(losing_days) == 1 else "s"))
    notes = [x for x in doc.get("notes") or [] if mon.isoformat() <= x["date"] <= fri.isoformat()]
    rat = [x for x in doc.get("ratings") or [] if mon.isoformat() <= x["date"] <= (mon + datetime.timedelta(
        days=6)).isoformat()]
    if notes:
        lines.append("- Your notes: %s" % "; ".join("%s %s%s%s" % (
            x["date"], x.get("emotion") or "", (" because " + x["cause"]) if x.get("cause") else "",
            (", improve: " + x["improve"]) if x.get("improve") else "") for x in notes))
    lines.append("- Habit rating: %s" % ("; ".join("%s %d/10 %s" % (x["date"], x["rating"], x.get("note") or "")
                                                   for x in rat) if rat else
                                         "none yet: journal.py rate N (1-10, the Sunday rating)"))
    lines += ["", "## TJR D46: the seven-part journal (write it in sentences)",
              "1. The stock: %s (one chart at a time: TJR D29)." % (
                  ", ".join(sorted(set(s["symbol"] for s in rows if s.get("ticketed")))) or "no ticket this week"),
              "2. The session: %s." % (", ".join(sorted(set((s.get("session") or "AM") for s in rows
                                                            if s.get("ticketed")))) or "-"),
              "3. The risk: what part of your budget each ticket risked (1%-3% max; journal.py ladder).",
              "4. The confluences and the higher-time-frame structure: above, for each setup.",
              "5. Plan compliance: did you follow every rule? Write the sentences: ...",
              "6. Emotions and their root cause: ...",
              "7. Improvements (audit your wins as strictly as your losses): ...",
              "", "Not financial advice."]
    for ln in lines:
        print(ln)
    if a.write:
        path = a.write if a.write != "-" else os.path.join(E.WORK, "review-%s.md" % mon.isoformat())
        os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
        with open(path, "w", encoding="utf-8") as fh:
            fh.write("\n".join(lines) + "\n")
        print("Wrote %s: finish parts 5-7 in it." % path)
    return 0 if found else 1


def main(argv=None):
    ap = argparse.ArgumentParser(description="The guide's four models on one stock's past sessions, and the "
                                             "weekend review (never places orders).")
    sub = ap.add_subparsers(dest="cmd")
    p = sub.add_parser("run", help="the models on one stock's past sessions, with ICT Ep4's measures")
    p.add_argument("symbol", nargs="?")
    p.add_argument("--plan", action="store_true", help="the stock and model of trader-us/plan.json")
    p.add_argument("--plan-path", default=os.path.join(E.WORK, "plan.json"))
    p.add_argument("--interval", choices=["1m", "5m"], default="1m")
    p.add_argument("--days", type=int, help="only the last N sessions")
    p.add_argument("--models", help="comma-separated: %s" % ",".join(M.MODELS))
    p.add_argument("--all", action="store_true", help="also show the setups that broke a rule")
    p.add_argument("--offline", metavar="DIR")
    p.add_argument("--now")
    p.add_argument("--config", default=E.CONFIG)
    p.add_argument("--write", default=OUT)
    p.add_argument("--no-write", action="store_true")
    p = sub.add_parser("review", help="the weekend review of your journal (TJR D42)")
    p.add_argument("--week", help="any day of the week to review (YYYY-MM-DD; default: the week just ended)")
    p.add_argument("--per-day", type=int, default=2, help="setups a day (TJR D42: 1-2)")
    p.add_argument("--journal", default=JR.JOURNAL)
    p.add_argument("--write", nargs="?", const="-", metavar="PATH",
                   help="save it (default trader-us/review-<Monday>.md)")
    p.add_argument("--now")
    a = ap.parse_args(argv)
    if not a.cmd:
        ap.print_help()
        return 1
    try:
        return {"run": cmd_run, "review": cmd_review}[a.cmd](a)
    except (TMError, S.StockError, P.PoolError, E.USDataError, ValueError) as e:
        print("timemachine.py: %s" % e, file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
