#!/usr/bin/env python3
"""Exit Planner for nasdaq-exit: the guide's exits for a setup of the four models, set BEFORE you enter,
and where the trade stands while you hold it. Long only. It never places an order: you type the
bracket into your broker app yourself.

    python3 exit.py plan                         # from trader-us/entry.json (entry.py check --write)
    python3 exit.py plan --write                 # save trader-us/plan.json for nasdaq-budget and nasdaq-alerts
    python3 exit.py show                         # the current trader-us/plan.json
    python3 exit.py manage                       # the plan on today's bars so far: what to do now
    python3 exit.py manage --offline data/ --now "2026-12-07 10:40"

The exits are the model's own (nasdaq-data/models.py), never a number you pick:
  the stop        under the swept low (ICT Ep2; TJR D38 adds a 4-tick buffer), the protected SMT swing
                  (Werlein), under the manipulation wick (Powell). A hard stop in the bracket, never a
                  mental one (ICT checklist 16).
  TP1             internal liquidity, at least 1:1 for TJR (D37): sell half and move the stop to
                  breakeven (ICT Ep14; Werlein: breakeven at TP1).
  TP2             the next pool: sell half of what is left (TJR D37: scale out over 3-4 targets).
  the target      external liquidity (ICT Ep6), Werlein's -2 standard deviation of the manipulation
                  leg, Powell's untouched open: the take-profit sells the rest.
  the ladder      halfway to the target the stop moves 25% closer; at 75% to breakeven (ICT Ep41).
  premise broken  a candle that closes under an intermediate low that formed by rebalancing a bullish
                  FVG: sell the rest (ICT Ep12, Ep39).
  time            out after 2 hours in the trade (ICT Ep21: 90 minutes to 2 hours max) and flat by
                  15:50 New York (22:50 Cairo; 12:50 on a 13:00 early close): nothing overnight.
Before the fill: place the limit 5 minutes after the setup (the heads-up), never before; skip it if
the price came back to the entry first (LATE) or ran to the first target (MISSED); cancel it at
good_until. Each step is in the plan, and nasdaq-alerts rings it.

manage replays the plan on today's bars: the fill, the targets, the ladder, and where the stop should
be now. It reads TradingView (real-time for US stocks) or --offline PATH (a saved folder or chart).
Every time prints in Cairo time with New York (ET) in brackets; the plan file keeps New York times.

A setup that broke a rule (its "why_not") gets no plan. A stop is a plan, not a guarantee: a gap, a
fast market or a trading halt (LULD) can fill past it. Not financial advice.
Exit codes: plan 0 = a plan, 1 = refused or an error. show 0 = a plan exists. manage 0 = the trade is
live (to place, placed or filled), 1 = over or never placed.
"""

import argparse
import datetime
import json
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "nasdaq-data"))
import us_data as E  # noqa: E402
import models as M  # noqa: E402
import stock as S  # noqa: E402

NOTE = "A stop is a plan, not a guarantee: a gap, a fast market or a trading halt can fill past it."
DONE = ("win", "loss", "be", "tp1 + be", "flat", "time", "invalid")


class PlanError(Exception):
    pass


def read_json(path, what):
    if not os.path.exists(path):
        raise PlanError("no %s at %s" % (what, path))
    try:
        with open(path) as fh:
            return json.load(fh)
    except ValueError as e:
        raise PlanError("%s is not valid JSON (%s)" % (path, e))


def read_config(path):
    return (E.read_json(path, {}) or {}) if path and os.path.exists(path) else {}


def setup_of(doc):
    """entry.json (entry.py check --write), a plan with its model_setup, or a bare setup -> the setup."""
    if isinstance(doc.get("model_setup"), dict):
        return doc["model_setup"]
    if isinstance(doc.get("setup"), dict):
        return doc["setup"]
    if doc.get("model") in M.MODELS and doc.get("entry") is not None:
        return doc
    raise PlanError("this file holds no setup of the guide's models (make one with nasdaq-entry: entry.py check "
                    "SYMBOL --write)")


def build_plan(setup, cfg, status=None, force=False):
    """A setup -> the plan (models.plan_of) with the setup kept for manage."""
    if str(setup.get("side") or "long") not in ("long", "buy"):
        raise PlanError("this pack is long only")
    if setup.get("why_not"):
        raise PlanError("this setup broke a rule: %s. No plan, no ticket." % setup["why_not"])
    if status in ("late", "missed", "no fill", "done") and not force:
        raise PlanError("this setup is over (%s): nothing to plan. Never chase; wait for the next one." % status)
    if status == "study" and not force:
        raise PlanError("today is a study day (the guide's news rules): watch this setup play out and journal it, "
                        "no ticket. --force plans it anyway, to study it")
    day = datetime.date.fromisoformat(setup["date"])
    st = M.day_settings(M.settings(cfg), day)
    plan = M.plan_of(setup, st)
    plan["model_setup"] = dict((k, v) for k, v in setup.items() if k not in ("res", "events", "result"))
    plan["status_when_planned"] = status
    return plan


def describe(plan):
    """The plan as you read it: every exit, in the order it can happen."""
    day = datetime.date.fromisoformat(plan["date"])
    s = plan.get("model_setup") or {}
    e, st_, tg = plan["entry"], plan["stop"], plan["target"]
    risk = e - st_
    out = ["%s, %s (grade %s), %s." % (plan["symbol"], plan["setup"], plan.get("grade") or "-", day.isoformat())]
    out.append("Entry: BUY LIMIT at %s. Place it at %s, not before (the 5-minute heads-up), unless the price has "
               "come back to it by then (then skip it, never chase); cancel it at %s if it has not filled." % (
                   E.px(e), E.et_clock(plan["good_from"], day), E.et_clock(plan["good_until"], day)))
    out.append("Stop: %s (%s): risk %s a share. A hard stop in the bracket (ICT checklist 16)." % (
        E.px(st_), plan.get("stop_label") or "the model's stop", E.px(risk)))
    if plan.get("tp1"):
        out.append("TP1: %s (%s), 1:%.1f: sell %d%% and move the stop to breakeven %s (ICT Ep14)." % (
            E.px(plan["tp1"]), plan.get("tp1_label") or "internal liquidity", (plan["tp1"] - e) / risk,
            plan.get("partial_pct") or 50, E.px(e)))
    if plan.get("tp2"):
        out.append("TP2: %s (%s), 1:%.1f: sell %d%% of what is left (TJR D37)." % (
            E.px(plan["tp2"]), plan.get("tp2_label") or "the next liquidity", (plan["tp2"] - e) / risk,
            plan.get("partial2_pct") or 50))
    out.append("Target: %s (%s), 1:%.1f: the take-profit sells the rest." % (
        E.px(tg), plan.get("target_label") or "external liquidity", plan.get("reward_risk") or (tg - e) / risk))
    lad = plan.get("ladder") or {}
    if lad:
        out.append("The ladder: at %s (halfway) move the stop up to %s; at %s (75%%) to breakeven (ICT Ep41)." % (
            E.px(lad["50"]), E.px(lad["stop_at_50"]), E.px(lad["75"])))
    out.append("Premise broken: a close under an intermediate low that formed by rebalancing a bullish FVG: sell the "
               "rest (ICT Ep12, Ep39).")
    for m in plan.get("management") or M.management(s):
        out.append("This model: %s." % m)
    out.append("Time: sell the rest after %d minutes in the trade (ICT Ep21) and by %s at the latest, nothing "
               "overnight." % (int(plan.get("max_hold_min") or 120), E.et_clock(plan.get("flat_by") or "15:50", day)))
    if s.get("confluences"):
        out.append("Why (%d confluences): %s." % (len(s["confluences"]), "; ".join(s["confluences"])))
    out.append("Chart: %s (1-minute candles; with nasdaq-playbook/guide.pine on it you see the guide's windows, "
               "opens, levels and gaps; its Ticket box: %s)." % (
                   plan.get("chart") or E.chart_url(plan["symbol"]),
                   E.pine_ticket(e, st_, tg, plan.get("tp1"), plan.get("tp2"))))
    out.append(NOTE + " Not financial advice.")
    return out


def stop_now(plan, events):
    """Where the stop is after the events so far: the plan's, raised by TP1, TP2 and the ladder."""
    stop = float(plan["stop"])
    for e in events:
        if e["kind"] in ("lunch", "tp1", "tp2", "lad50", "lad75", "be-corr", "be-move", "trail", "trail-ob",
                         "smt", "smt-trim") and e.get("stop") is not None:
            stop = max(stop, float(e["stop"]))
    return stop


def manage_lines(plan, res, events, bars, n, day, st):
    s = plan["model_setup"]
    step = int(s.get("step") or 1)
    out = []
    for e in events:
        t = bar_close(bars, e["at"] - 1, step)
        _, body, _ = M.event_text(s, e, None, day, st)
        out.append("%s  %s" % (E.et_clock(t, day) if t else "-", body))
    k = res["status"]
    last = bars[n - 1]["c"] if n else None
    if k == "pending":
        if n < s["live_i"]:
            now = "the heads-up: place the BUY LIMIT %s at %s, not before, unless the price comes back to it first" % (
                E.px(plan["entry"]), E.et_clock(plan["good_from"], day))
        else:
            now = "the limit %s is live; cancel it at %s if it has not filled" % (
                E.px(plan["entry"]), E.et_clock(plan["good_until"], day))
    elif k == "open":
        held = (n - res["fill_i"]) * step
        stop = stop_now(plan, events)
        nxt = [("TP1", plan.get("tp1"), res.get("tp1_hit")), ("TP2", plan.get("tp2"), res.get("tp2_hit")),
               ("the target", plan.get("target"), False)]
        nxt = ["%s %s" % (w, E.px(p)) for w, p, hit in nxt if p and not hit]
        now = ("in the trade since %s: last %s, %+.2fR open after costs. Your stop should be at %s%s. Next: %s. "
               "Held %d of %d minutes; flat by %s at the latest" % (
                   E.et_clock(res["fill_hm"], day), E.px(last), res.get("R") or 0, E.px(stop),
                   " (breakeven)" if abs(stop - plan["entry"]) < 1e-9 else "", ", ".join(nxt) or "-", held,
                   int(plan.get("max_hold_min") or 120), E.et_clock(st["flat_by"], day)))
    elif k in DONE:
        now = "out: %s at %s, %+.2fR after costs%s" % (k, E.et_clock(res.get("exit_hm") or "", day), res["R"],
                                                       (" (%s)" % res["reason"]) if res.get("reason") else "")
    else:
        now = "%s: %s" % (k.upper(), res.get("reason") or "")
    out.append("Now: %s." % now)
    return out


def bar_close(bars, i, step):
    """New York "HH:MM" when bar i closes."""
    if i < 0 or i >= len(bars):
        return None
    return (E.et_of_ts(bars[i]["t"]) + datetime.timedelta(minutes=step)).strftime("%H:%M")


# ---------------------------------------------------------------- commands

def cmd_plan(a):
    cfg = read_config(a.config)
    doc = read_json(a.source, "setup (entry.py check SYMBOL --write makes trader-us/entry.json)")
    plan = build_plan(setup_of(doc), cfg, doc.get("status"), a.force)
    for ln in describe(plan):
        print(ln)
    if a.write:
        E.write_json(a.write, plan)
        print("Wrote %s. Next: nasdaq-budget (size.py --plan) sizes it, nasdaq-risk checks it, nasdaq-alerts "
              "(alerts.py add --from-plan) rings each step." % a.write)
    return 0


def cmd_show(a):
    plan = read_json(a.plan, "plan (exit.py plan --write makes trader-us/plan.json)")
    if not plan.get("model_setup"):
        raise PlanError("%s is not a plan of the guide's models: make one with exit.py plan --write" % a.plan)
    for ln in describe(plan):
        print(ln)
    return 0


def cmd_manage(a):
    cfg = read_config(a.config)
    plan = read_json(a.plan, "plan (exit.py plan --write makes trader-us/plan.json)")
    s = plan.get("model_setup")
    if not s:
        raise PlanError("%s is not a plan of the guide's models: make one with exit.py plan --write" % a.plan)
    day = datetime.date.fromisoformat(plan["date"])
    now = E.parse_clock(a.now) if a.now else E.utc_now()
    if E.to_et(now).date() < day:
        raise PlanError("the plan is for %s; it is %s" % (day, E.cairo_et(now, date=True)))
    close = E.et_to_utc(datetime.datetime.combine(day, E.REG_CLOSE))
    if now > close:
        now = close                                       # a past day: the whole session
    step = int(s.get("step") or 1)
    d = S.load(plan["symbol"], now, a.offline, "1m" if step == 1 else "5m", market=False, cfg=cfg)
    if d["step"] != step:
        raise PlanError("the plan was made on %d-minute bars; the data has %d-minute bars" % (step, d["step"]))
    st = M.day_settings(M.settings(cfg), day)
    bars = M.session_bars(S.closed(d["bars"], now, step), day, step)
    if not bars:
        print("%s at %s: no bar of today's session has closed yet. %s" % (
            plan["symbol"], E.cairo_et(now), "Place the limit at %s, not before." % E.et_clock(plan["good_from"], day)))
        return 0
    flat_i = M.index_at({"bars": bars, "step": step}, st["flat_by"]) - 1
    idx_raw = (d.get("index") or {}).get(s.get("index_sym") or S.index_of(plan["symbol"]))
    idx = M.session_bars(S.closed(idx_raw, now, step), day, step) if idx_raw else None
    res, evs = M.walk(s, bars, st, flat_i, idx)
    n = len(bars)
    evs = [e for e in evs if e["at"] <= n]
    print("%s %s, %s (%s)." % (plan["symbol"], plan["setup"], E.cairo_et(now, date=True), d["source"]))
    for ln in manage_lines(plan, res, evs, bars, n, day, st):
        print(ln)
    print(NOTE + " Not financial advice.")
    return 0 if res["status"] in ("pending", "open") else 1


def main(argv=None):
    ap = argparse.ArgumentParser(description="The guide's exits for a setup of the four models (never places orders).")
    sub = ap.add_subparsers(dest="cmd")
    p = sub.add_parser("plan", help="the setup's exits, before you enter")
    p.add_argument("--from", dest="source", default=os.path.join(E.WORK, "entry.json"),
                   help="the setup (default trader-us/entry.json, from entry.py check --write)")
    p.add_argument("--write", nargs="?", const=os.path.join(E.WORK, "plan.json"), metavar="PATH",
                   help="save the plan (default trader-us/plan.json)")
    p.add_argument("--force", action="store_true", help="plan a setup that is over anyway (to study it)")
    p.add_argument("--config", default=E.CONFIG)
    p = sub.add_parser("show", help="print the current plan")
    p.add_argument("--plan", default=os.path.join(E.WORK, "plan.json"))
    p = sub.add_parser("manage", help="the plan on today's bars so far: what to do now")
    p.add_argument("--plan", default=os.path.join(E.WORK, "plan.json"))
    p.add_argument("--now", help='pretend it is this time: "2026-12-07 10:40" (New York) or "... 17:40 Cairo"')
    p.add_argument("--offline", metavar="PATH", help="a saved folder (1m/ or 5m/) or one chart file")
    p.add_argument("--config", default=E.CONFIG)
    a = ap.parse_args(argv)
    if not a.cmd:
        ap.print_help()
        return 1
    try:
        return {"plan": cmd_plan, "show": cmd_show, "manage": cmd_manage}[a.cmd](a)
    except (PlanError, S.StockError, E.USDataError, ValueError, KeyError) as e:
        print("exit.py: %s" % e)
        return 1


if __name__ == "__main__":
    sys.exit(main())
