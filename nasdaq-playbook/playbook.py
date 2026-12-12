#!/usr/bin/env python3
"""The study guide's rules, your checklist and today's rules, in Cairo time.

    python3 nasdaq-playbook/playbook.py today         # today's rules: study day or not, risk, windows, red flags
    python3 nasdaq-playbook/playbook.py checklist     # ICT's 20 items with what the tool already checked today
    python3 nasdaq-playbook/playbook.py gate          # Werlein's 4 questions before a trade
    python3 nasdaq-playbook/playbook.py rules smt     # every rule in the playbook that mentions a word
    python3 nasdaq-playbook/playbook.py rules         # the whole playbook (PLAYBOOK.md)
    python3 nasdaq-playbook/playbook.py why sweep     # why the rules are what they are (UNDERSTANDING.md)
    python3 nasdaq-playbook/playbook.py --date 2026-12-10 today

Nothing here places an order. Not financial advice.
"""

import argparse
import datetime
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
PACK = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(PACK, "nasdaq-data"))
import us_data as U  # noqa: E402
import newsday as N  # noqa: E402
import official as O  # noqa: E402
import journal as JR  # noqa: E402
import models as M  # noqa: E402

PLAYBOOK = os.path.join(HERE, "PLAYBOOK.md")
UNDERSTANDING = os.path.join(HERE, "UNDERSTANDING.md")

GATE = ["Conviction: do you believe this setup, or are you hoping?",
        "Have you seen it work again and again (in your journal and the backtest)?",
        "Edge or chasing: is the price still at your level, or are you running after it?",
        "Building or breaking habits: does this trade follow every rule you set?"]

CHECKLIST = [
    "New York time zone (the tool prints Cairo first, New York in brackets); [N/A for stocks] Forex.com, JPY, front month.",
    "Red/Orange news only (Gray shown); Yellow ignored; blank days; NFP week ends Wednesday; Friday AM only before a Monday holiday; the fraction rule (actual against forecast: good for USD = stocks down).",
    "Weekly expansion bias and seasonals (never predict the close); the dollar index risk-on/off.",
    "Daily swings, equal highs/lows, unfilled FVGs, breakers; daily order blocks with their 4 levels.",
    "The week's opening gap kept all week.",
    "3-day context (Daily Rebalance, Purge and Revert), outside day/consolidation, mid-range chop, the Rattlesnake Rule.",
    "Overnight exhaustion skips the AM; a run before {07:00} means a deeper pullback and SMT at {09:30}.",
    "The opens marked: the {04:00} pre-market open (the stock's midnight), the {08:30} open and the bellwether.",
    "Session pools: pre-market high/low, swings before {09:30}, equal highs/lows, Three Drives, 15m parent FVGs.",
    "SMT: the stock against its index (QQQ or SPY).",
    "Killzones and news rules; never FOMC/NFP live while learning.",
    "The two triggers (a liquidity raid, an old FVG) and the PM variants.",
    "An energetic MSS + FVG + SMT; the stronger asset for longs; the abandon rule (ICT Ep38).",
    "Cascade 5m to 1m; the Fib on the impulsive leg; longs at or under 50%; the gold standard (FVG + OB + OTE).",
    "The limit at the FVG edge, OTE or Turtle Soup; Two-FVG; heavy-day continuation or flat.",
    "Exact size and a hard stop (no mental stops); never from a phone; 0.25-0.5% while learning, 1% max.",
    "The drawdown ladder; 1-2 trades AM / 1-2 PM; the PM on paper if the AM won; 90 minutes to 2 hours; nothing overnight.",
    "Partials at internal liquidity; the runner to external liquidity or the projection; pyramids only decreasing.",
    "Mechanical trailing (50%/75%); ignore floating P&L; out early if the protecting swing breaks.",
    "Journal: MSS-to-fill time, entry time, duration, max drawdown, IRL/ERL exits; positive notes; weekend review."]


def day_of(a):
    if a.date:
        return datetime.date.fromisoformat(a.date)
    return U.to_et(U.utc_now()).date()


def cmd_today(a):
    day = day_of(a)
    cfg = U.read_config(fallback=True)[0] or {}
    v = N.verdict(day, N.load(N.LOCAL), cfg)
    for ln in N.lines(v, day):
        print(ln)
    sess = U.session(day)
    if not sess:
        return 0
    st = M.day_settings(M.settings(cfg), day)
    print("")
    print("Windows (Cairo, New York in brackets):")
    for name, w in (("ICT AM, TJR (the first 1.5 hours), Werlein", st["am_window"]),
                    ("Powell's 10 AM model", st["powell_window"]), ("lunch: no new entries", st["lunch"]),
                    ("ICT PM", None if st.get("early_close") else st["pm_window"])):
        if not w:
            print("  %-42s none today (early close)" % name)
            continue
        x, y = (s.strip() for s in w.split("-"))
        print("  %-42s %s to %s" % (name, U.et_clock(x, day), U.et_clock(y, day)))
    print("  %-42s %s" % ("no new entries after", U.et_clock(st["no_entries_after"], day)))
    print("  %-42s %s" % ("flat by", U.et_clock(st["flat_by"], day)))
    j = JR.load()
    lad = JR.ladder(j, day)
    print("")
    print("Drawdown ladder (ICT Ep41): x%g, %s." % (lad["factor"], lad["why"]))
    if v["trade"] and (cfg.get("max_loss_per_trade_usd") or cfg.get("budget")):
        print("Risk a ticket today (the guide's, as day.py and nasdaq-budget set it; a long against the daily bias "
              "gets no ticket, or half of it with models_settings \"counter_trend\": \"half\"):")
        for m in M.MODELS:
            tr = JR.ticket_risk(cfg, m, j, v, day)
            print("  %-22s %s%s" % (M.NAMES[m], JR.risk_text(tr), "" if tr["real"] else ", paper"))
        dc, dwhy = JR.daily_cap(cfg)
        if dc:
            print("  %-22s %s (%s); the day's tickets share it (TJR D29)" % ("the whole day", U.money(dc), dwhy))
        if cfg.get("guide_risk", True):
            print("  \"guide_risk\": false in your config starts every ticket from your max_loss_per_trade_usd.")
    print("Caps: %s filled trade(s) a day, %s tickets at most, %s a week, two losses end the day, 3 minutes between "
          "trades, the PM on paper when the AM won, 1-2 focus stocks (TJR D29)." % (
              cfg.get("trades_per_day") or 1, cfg.get("max_trades_per_day") or 3,
              cfg.get("max_trades_per_week", 3) or "no cap on trades"))
    return 0


def cmd_checklist(a):
    day = day_of(a)
    cfg = U.read_config(fallback=True)[0] or {}
    v = N.verdict(day, N.load(N.LOCAL), cfg)
    st = M.settings(cfg)
    fr = O.fraction_line(v.get("fraction"))
    auto = {2: ("TRADE day" if v["trade"] else "STUDY day") + ("; " + "; ".join(v["reasons"]) if v["reasons"] else "") +
            "; the Red/Orange calendar is Forex Factory's, with the Fed's, the BEA's and the Census Bureau's own dates "
            "(official.py)" + ("; the numbers so far: " + fr if fr else ""),
            3: "the dollar gate (dxy_filter %s): no long while the dollar index rises%s" % (
                st.get("dxy_filter"), "; a flat dollar needs the indexes risk-on" if st.get("dxy_filter") == "strict"
                else ""),
            6: "every setup: the Rattlesnake Rule, Seek & Destroy, the 3-day flags (models.py)",
            7: "day.py reads the overnight NQ/ES range and the run before 07:00 (an AM long then needs SMT and the OTE)",
            8: "the 04:00 and 08:30 opens are on every stock's map; an ICT AM raid must come under one of them",
            11: "blackouts: " + (", ".join("%s to %s" % (U.et_clock(x, day), U.et_clock(y, day))
                                           for x, y, _ in v["blackouts"]) or "none"),
            13: "the abandon rule runs on every scan (models.bias_flip): after the flip, no longs today",
            14: "ICT 2022 runs the 5m-to-1m cascade, the second stage of a two-stage leg, FOMC wicks cut to bodies",
            15: "the FVG edge limit, the OTE, the two-FVG stop are the tool's; Turtle Soup is yours",
            16: "day.py sizes each ticket to your max loss and attaches the stop",
            17: "day.py enforces the drawdown ladder and the caps",
            19: "ICT 2022 tickets carry the 50%/75% ladder; every trade is closed when its premise breaks (Ep12, Ep39)",
            20: "day.py journals every setup after the close (journal.py week)"}
    print("ICT's 20-item checklist for %s (the tool's answer where it has one):" % day.strftime("%a %Y-%m-%d"))
    for k, item in enumerate(CHECKLIST, 1):
        # the guide's New York times, as you read them: "{08:30}" -> "15:30 Cairo (08:30 ET)" on that day
        print("%2d. [ ] %s" % (k, re.sub(r"\{(\d\d:\d\d)\}", lambda m: U.et_clock(m.group(1), day), item)))
        if k in auto:
            print("        tool: %s" % auto[k])
    print("")
    print("Then Werlein's gate: python3 nasdaq-playbook/playbook.py gate")
    return 0


def cmd_gate(a):
    print("Werlein's pre-trade gate: four yes answers, or no trade.")
    for k, q in enumerate(GATE, 1):
        print("  %d. %s" % (k, q))
    print("A no is a skipped setup: journal it (journal.py note --text \"...\"). Not financial advice.")
    return 0


def cmd_rules(a):
    text = U.read_text(PLAYBOOK)
    if not a.word:
        print(text)
        return 0
    pat = re.compile(re.escape(" ".join(a.word)), re.I)
    section, hits = None, 0
    for ln in text.splitlines():
        if ln.startswith("#"):
            section = ln.lstrip("# ").strip()
            continue
        if pat.search(ln):
            if section:
                print("== %s" % section)
                section = None
            print(ln)
            hits += 1
    if not hits:
        print("Nothing in the playbook mentions %r." % " ".join(a.word))
    return 0


def cmd_why(a):
    """UNDERSTANDING.md, or each paragraph (and table) of it that mentions a word, under its headings; a
    heading that mentions it brings its whole section. A paragraph that ends in ":" goes with the list or
    table after it."""
    text = U.read_text(UNDERSTANDING)
    if not a.word:
        print(text)
        return 0
    pat = re.compile(re.escape(" ".join(a.word)), re.I)
    blocks = []
    for block in re.split(r"\n\s*\n", text.strip()):
        if blocks and blocks[-1].rstrip().endswith(":") and not blocks[-1].startswith("#"):
            blocks[-1] += "\n\n" + block
        else:
            blocks.append(block)
    path, printed, hits = [], [], 0
    for block in blocks:
        m = re.match(r"(#+) (.*)", block)
        if m and "\n" not in block.strip():
            lvl = len(m.group(1))
            path = [h for h in path if h[0] < lvl] + [(lvl, m.group(2).strip())]
            continue
        if not (pat.search(block) or any(h[0] > 1 and pat.search(h[1]) for h in path)):
            continue
        for k, h in enumerate(path):
            if h[0] > 1 and printed[:k + 1] != path[:k + 1]:
                print("%s %s" % ("=" * h[0], h[1]))
        printed = list(path)
        print(block.strip("\n"))
        print()
        hits += 1
    if not hits:
        print("Nothing in UNDERSTANDING.md mentions %r: try `playbook.py rules %s`." % (" ".join(a.word),
                                                                                   " ".join(a.word)))
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(description="The study guide's rules, your checklist and today's rules.")
    ap.add_argument("cmd", nargs="?", default="today", choices=["today", "checklist", "gate", "rules", "why"])
    ap.add_argument("word", nargs="*")
    ap.add_argument("--date", help="a New York date, YYYY-MM-DD (default: today)")
    a = ap.parse_args(argv)
    try:
        return {"today": cmd_today, "checklist": cmd_checklist, "gate": cmd_gate, "rules": cmd_rules,
                "why": cmd_why}[a.cmd](a)
    except BrokenPipeError:          # piped into head
        return 0


if __name__ == "__main__":
    sys.exit(main())
