#!/usr/bin/env python3
"""One command for the whole US trading day: nasdaq-data/day.py.

    python3 nasdaq-data/day.py                 # from the nasdaq-trader folder, before 16:30 Cairo
    python3 nasdaq-data/day.py --study         # journal every setup, no tickets
    python3 nasdaq-data/day.py --models ict2022,powell10
    python3 nasdaq-data/day.py --engine orb    # version 1.1: the opening-range breakout tickets
    python3 nasdaq-data/day.py --offline DIR --now "2026-12-07 09:20"   # replay a saved day (New York time)

Start it before the US open (16:30 Cairo; 15:30 Cairo in the weeks when Cairo is only 6 hours
ahead: us_data.py calendar lists them) and leave the window open. Every time prints in Cairo
time with New York time (ET) in brackets: "16:35 Cairo (09:35 ET)". The default engine, "models",
trades the study guide's four setups (models.py: ICT 2022, TJR, Werlein, Powell 10 AM). It:

  1. keeps the Mac awake (macOS caffeinate) until it ends;
  2. reads the news calendar (newsday.py: Forex Factory's Red/Orange US events, else the shipped
     CPI/PPI/FOMC/NFP dates). CPI, PPI, FOMC and NFP days, US bank holidays, the Wednesday-Friday
     of NFP weeks and the Friday before a Monday holiday are STUDY days: every setup is journaled
     and played out, no tickets (TJR D19, D38; ICT Ep23, Ep35-37). Other Red/Orange releases block
     new entries for 30 minutes (TJR D19);
  3. sets today's risk: your max_loss_per_trade_usd times the drawdown ladder (journal.py: half
     after a loss until half of it is won back, a quarter after two in a row), the news size and
     the daily bias (a counter-trend long is skipped, or half size with counter_trend "half");
  4. before the open reads the whole market: every common stock (and depositary receipt) on
     NASDAQ, NYSE, NYSE American and Cboe over $5 that trades $20 million a day (about 1,700, from
     TradingView's screener), their earnings dates, 16 sessions of 5-minute bars and 40 daily bars
     each, and the market's context: SPY/QQQ/DIA/IWM's daily bias, the dollar index (ICT's
     teeter-totter), NQ/ES overnight (an exhausted overnight skips the AM: ICT Ep9);
  5. at the open, 16:30 Cairo (09:30 ET), pushes GET READY;
  6. at 16:35 Cairo (09:35 ET) ranks the market by the opening range's relative volume (its first
     5 minutes against its own 14 sessions): the 20 highest over 1.5x, green or red, without
     earnings today or a halt (Nasdaq Trader's halt list), are in play. For each: its daily bias
     (bias.py: weekly expansion, the daily break of structure, the framework, premium/discount),
     its map (yesterday's, last week's and the 3-day highs and lows, the pre-market high, low and
     open, the 08:30 open, the opening gaps) and its index (QQQ for NASDAQ stocks, else SPY);
  7. every minute until no_entries_after (15:30 ET) reads their 1-minute bars (and QQQ/SPY for
     SMT) and runs the models. A setup that passes every rule (3+ confluences, the model's reward
     to risk, its time window, no lunch, no news blackout, the bias, a clean chart) becomes a
     ticket when your caps allow it (trades_per_day filled trades, max_trades_per_day tickets, one
     at a time, two losses end the day, 3 minutes after a trade, the PM is paper when the AM won):
     a BUY LIMIT bracket you place 5 minutes later (the heads-up), unless the price came back to
     it in those 5 minutes (then it is skipped, never chased). Then it rings the trade's events:
     PLACE NOW, filled, TP1 (half off, the stop to breakeven), the ladder (the stop 25% closer
     halfway to the target, breakeven at 75%), the stop, the target, the 2-hour limit, flat by;
  8. after the close plays every setup out (taken, skipped or on a study day) into
     trader-us/journal-models.json (journal.py: per-model records and edge gates), journals the
     opening-range breakout as a shadow baseline (paper.py) and pushes the day's summary.

The edge gate: each model's tickets are PAPER until its own journal shows 30 filled trades over 10
sessions with an average R after costs above zero by more than one standard error (journal.py
gate), whatever "paper" says, while "require_paper_edge" is true (the default).

It NEVER places an order and never connects to a broker: you place the ticket in your
broker's app yourself (or don't). A BLOCK from the risk check means no ticket for that
setup. Ctrl + C stops it at any point. Not financial advice.
"""

import argparse
import datetime
import importlib.util
import json
import os
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
PACK = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import us_data as E  # noqa: E402
import rule as R  # noqa: E402
import pool as P  # noqa: E402
import paper  # noqa: E402
import bias as B  # noqa: E402
import models as M  # noqa: E402
import newsday as N  # noqa: E402
import journal as JR  # noqa: E402

PY = sys.executable or "python3"
LEAD_MIN = 5          # minutes of warning before you act; never shortened
SETTLE = 5            # seconds after a bar closes before it is read
RECORD_AFTER = 5      # minutes after the close before the paper journal is written
DOWN_MINUTES = 10     # minutes without a connection before a step gives up
SLEEP_GAP = 180       # a gap this long between two clock readings means the computer slept


def _load(folder, name):
    spec = importlib.util.spec_from_file_location("day_" + name, os.path.join(PACK, folder, name + ".py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


entry = _load("nasdaq-entry", "entry")


def tool(folder, name):
    return os.path.join(PACK, folder, name + ".py")


def say(msg):
    print(msg, flush=True)


def at(utc):
    """"16:35 Cairo (09:35 ET)"."""
    return E.cairo_et(utc)


def stamp(utc):
    """The log's time: "16:35 Cairo"."""
    return E.to_cairo(utc).strftime("%H:%M ") + E.CAIRO


# ---------------------------------------------------------------- the clock

class Clock(object):
    """Real time, or a replay clock that only moves when it sleeps."""

    def __init__(self, start=None):
        self.sim = start
        self.prev = None
        self.slept = []

    def now(self):
        t = self.sim if self.sim is not None else E.utc_now()
        if self.prev is not None and (t - self.prev).total_seconds() > SLEEP_GAP and self.sim is None:
            self.slept.append((stamp(self.prev), stamp(t)))
            say("%s  the computer was asleep from %s to %s: nothing was checked then." % (stamp(t), stamp(self.prev),
                                                                                       stamp(t)))
        self.prev = t
        return t

    def sleep(self, seconds):
        seconds = max(1, int(round(seconds)))
        if self.sim is not None:
            self.sim += datetime.timedelta(seconds=seconds)
        else:
            time.sleep(seconds)

    def until(self, target):
        """Sleep until `target` (naive UTC), in steps of at most a minute so a sleeping computer catches up."""
        while True:
            left = (target - self.now()).total_seconds()
            if left <= 0:
                return
            self.sleep(min(60, left))


# ---------------------------------------------------------------- data

def merge(old, new):
    """Two lists of bars -> one, by start time; the newer bar wins (a forming bar grows)."""
    by_t = dict((b["t"], b) for b in old)
    for b in new:
        by_t[b["t"]] = b
    return [by_t[t] for t in sorted(by_t)]


def refresh(intraday, symbols, n_bars, say_fail=True):
    """Today's newest bars for `symbols` (TradingView, ~50 a connection), merged into intraday.
    -> {SYMBOL: reason} for the ones that failed."""
    r = E.chart_many(symbols, "5m", n_bars)
    for s, ser in r["ok"].items():
        intraday[s] = merge(intraday.get(s, []), ser["bars"])
    if say_fail:
        for s, e in sorted(r["errors"].items())[:5]:
            say("  note: %s: %s" % (s, e))
        if len(r["errors"]) > 5:
            say("  note: %d more tickers failed (%s)" % (len(r["errors"]) - 5, ", ".join(sorted(r["errors"])[5:])))
    return r["errors"]


def chart_for(sym, bars, now, live):
    """The entry tool's chart for one stock. A replay gets closed bars only (no peeking at the bar still
    forming); live data keeps the forming bar, whose high so far is real (the buy stop fills on a touch)."""
    use = bars if live else P.closed_only(bars, now)
    series = {"symbol": sym, "interval": "5m", "bars": use, "delay_seconds": 0 if live else None,
              "exchange": E.LISTING.get(sym, E.HOME_LISTING)}
    return entry.parse_chart(json.dumps(E.to_chart_json(series, now if live else None)), sym)


def before_day(bars, day):
    return [b for b in bars or [] if E.et_of_ts(b["t"]).date() < day]


# ---------------------------------------------------------------- the trade steps

def run(args, label, show=True):
    """Run one tool, print its output, return (exit code, output)."""
    p = subprocess.run([PY] + args, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, universal_newlines=True)
    out = p.stdout or ""
    if show:
        say("---- %s" % label)
        say(out.rstrip())
    return p.returncode, out


def trade_steps(sym, res, now, cfg_path, target, td, now_text=None, replay=True, offline=None, budget=None):
    """Plan, replay, size and check one buy stop. -> (passed, summary, order or None)"""
    entry_path, plan_path, orders_path = (os.path.join(td, n) for n in ("entry.json", "plan.json", "orders.json"))
    entry.write_json(entry_path, entry.entry_doc(res, now))
    nowarg = ["--now", now_text] if now_text else []
    code, _ = run([tool("nasdaq-exit", "exit"), "plan", "--from", entry_path, "--target", target,
                   "--config", cfg_path, "--write", plan_path] + nowarg, "stop and target")
    if code:
        return False, "the exit plan was refused (see above)", None
    plan = E.read_json(plan_path, {}) or {}
    verdict = ""
    if replay:
        off = []
        if offline:
            p = entry.offline_file(offline, sym, "5m")
            off = ["--offline", p]
        code, out = run([tool("nasdaq-timemachine", "timemachine"), "run", "--plan", plan_path,
                         "--until", plan.get("flat_by") or "15:50"] + nowarg + off, "the odds (Time Machine)")
        for line in out.splitlines():
            if line.startswith(("Close to", "Leans", "Strongly", "No replay")):
                verdict = line.strip()
    code, _ = run([tool("nasdaq-budget", "size"), "--plan", plan_path, "--config", cfg_path,
                   "--write", orders_path] + nowarg + (["--budget", str(budget)] if budget else []), "size")
    if code:
        return False, "no ticket: the size was refused (see above)", None
    code, out = run([tool("nasdaq-risk", "check"), "--orders", orders_path, "--config", cfg_path,
                     "--earnings", os.path.join(td, "earnings.json")] + nowarg, "risk check")
    if code:
        reasons = [ln.strip() for ln in out.splitlines() if ln.strip().startswith(("BLOCK", "-"))]
        return False, "BLOCKED by your limits: " + " ".join(reasons[:3]), None
    run([tool("nasdaq-broker", "ticket"), "show", "--orders", orders_path, "--config", cfg_path] + nowarg,
        "your ticket")
    o = (E.read_json(orders_path, {}) or {}).get("orders", [None])[0]
    if not o:
        return False, "no order in %s" % orders_path, None
    pl = o.get("plan") or {}
    day = E.to_et(now).date()
    summary = ("BUY STOP %s %s at %s, stop %s, target %s, good until %s, flat by %s. At the stop you lose "
               "about %s.%s" % (o["qty"], sym, o.get("stop_price") or o.get("limit_price") or "market",
                                o["stop_loss_stop_price"], o["take_profit_limit_price"],
                                E.et_clock((res.get("order") or {}).get("good_until") or "15:30", day),
                                E.et_clock(plan.get("flat_by") or "15:50", day),
                                E.money(pl.get("max_loss") or 0), (" " + verdict) if verdict else ""))
    return True, summary, o


def alerts_add(cfg_path, td, day):
    run([tool("nasdaq-alerts", "alerts"), "add", "--from-plan", "--plan", os.path.join(td, "plan.json"),
         "--config", cfg_path, "--date", day.isoformat()], "trade alerts set")


def alerts_check(now, cfg_path, offline=None):
    args = [tool("nasdaq-alerts", "alerts"), "check", "--config", cfg_path, "--now",
            E.to_et(now).strftime("%Y-%m-%d %H:%M")]
    if offline:
        args += ["--offline", offline]
    _, out = run(args, "alerts", show=False)
    for line in out.splitlines():
        if line.startswith(("ALERT", "note:", "error:")):
            say("%s  %s" % (stamp(now), line))


# ---------------------------------------------------------------- the day

def gate_config(cfg, cfg_path, td, gate):
    """The config the tools read. With the gate shut, a copy that says paper: true."""
    if cfg.get("paper", True) or gate["open"]:
        return cfg_path
    path = os.path.join(td, "state", "day-config.json")
    E.write_json(path, dict(cfg, paper=True, _day_py="paper forced: the edge gate is shut (paper.py gate)"))
    return path


def pick(top, intraday, daily, now, cfg, live, log):
    """In-play stocks in RVOL order with the entry tool's verdict; a stock already through its buy stop,
    or within the chase distance, is skipped. -> [(symbol, result)] still placeable."""
    out = []
    ecfg = dict(entry.DEFAULTS)
    for k in entry.DEFAULTS:
        if cfg.get(k):
            ecfg[k] = cfg[k]
    for c in top:
        sym = c["symbol"]
        day = E.to_et(now).date()
        res = entry.evaluate_sip(chart_for(sym, intraday[sym], now, live), now, ecfg,
                                 before_day(daily.get(sym), day), rule_cfg=cfg)
        if res["status"] == "triggered":
            log.append(("late", sym))
            say("  %-6s SKIP: it already reached its buy stop %s in the %s bar, before a ticket could be placed. "
                "Don't chase." % (sym, E.px(res["level"]), res["trigger"]["bar_start"]))
        elif res["status"] == "ready" and res.get("chase"):
            log.append(("chase", sym))
            say("  %-6s SKIP: the price %s is within %.1f%% of the buy stop %s: no time to place it. Don't chase."
                % (sym, E.px(res["last"]["close"]), entry.CHASE_PCT, E.px(res["level"])))
        elif res["status"] != "ready":
            log.append(("skip", sym))
            say("  %-6s SKIP: %s" % (sym, res.get("reason")))
        else:
            out.append((sym, res))
    return out


def record_paper(intraday, daily, day, st, earnings, ticketed, journal, offline, top, now):
    """After the close: today's in-play stocks played out, journaled. -> (rows, line)"""
    if not offline and top:
        refresh(intraday, [c["symbol"] for c in top], R.SESSION_BARS + 2)
    rows, info = paper.play_day(intraday, daily, day, st, earnings, ticketed, picked=top or None)
    paper.store(rows, info, day, journal, "offline" if offline else "tradingview", now)
    f = [t for t in rows if t["R"] is not None]
    line = "Paper today: %d in play, %d filled%s" % (
        len(rows), len(f), (", average %+.2fR after costs" % (sum(t["R"] for t in f) / len(f))) if f else "")
    mine = [t for t in rows if t["ticketed"]]
    if mine:
        line += "; your ticket%s: %s" % ("s" if len(mine) > 1 else "", ", ".join(
            "%s %s" % (t["symbol"], ("%+.2fR" % t["R"]) if t["R"] is not None else t["status"]) for t in mine))
    return rows, line


def summary(log, clock, gate, real, paper_line):
    def names(kind):
        xs = [s for k, s in log if k == kind]
        return ("%d (%s)" % (len(xs), ", ".join(xs))) if xs else "0"
    parts = ["Tickets %s" % names("ticket"), "skipped as already through %s" % names("late"),
             "too close to chase %s" % names("chase"), "blocked %s" % names("blocked")]
    if clock.slept:
        parts.append("asleep %s" % ", ".join("%s to %s" % g for g in clock.slept))
    elif not getattr(clock, "sim", False):
        parts.append("the computer stayed awake")
    if paper_line:
        parts.append(paper_line)
    parts.append("Edge gate: %s" % gate["why"])
    return ". ".join(parts) + ". " + ("REAL MONEY mode." if real else "Paper mode.")


def keep_awake():
    if sys.platform == "darwin":
        try:
            return subprocess.Popen(["caffeinate", "-dimsw", str(os.getpid())])
        except OSError:
            return None
    return None


def orb_day(a, cfg, clock, live, now_text, notify, td):
    """The opening-range breakout day (engine "orb"): the tickets of version 1.1."""
    awake = keep_awake() if live else None
    log, started, stopped = [], False, False
    gate, real, paper_line = {"why": "not checked", "open": False}, False, None
    try:
        now = clock.now()
        local = E.to_et(now)
        day = local.date()
        sess = E.session(day)
        if not sess:
            say("The US market is closed today, %s (%s). Next session: %s." % (
                day.strftime("%a %Y-%m-%d"), E.trading_day(day)[1], E.et_clock(E.next_open(day), date=True)))
            return 0
        st = R.settings(cfg)
        target = a.target or ("%gR" % st["target_r"] if st["target_r"] else "3R")
        first, last_entry, flat_slot = R.slots_for(day, st)
        open_et = datetime.datetime.combine(day, sess[0])
        close_et = datetime.datetime.combine(day, sess[1])
        picks_et = open_et + datetime.timedelta(minutes=st["range_minutes"])
        cutoff_et, flat_et = R.slot_time(day, last_entry), R.slot_time(day, flat_slot)
        gate = paper.gate(cfg, a.journal)
        real = (not cfg.get("paper", True)) and gate["open"]
        tool_cfg = gate_config(cfg, a.config, td, gate)
        say("NASDAQ day.py  %s  %s  %s" % (E.to_cairo(now).strftime("%a %Y-%m-%d"), at(now),
                                          "REAL MONEY: you place the tickets yourself" if real else "PAPER"))
        say("Session %s to %s%s (Cairo is %d hours ahead of New York today); picks at %s, no new entries after "
            "%s, flat by %s. Data: TradingView, %s." % (
                at(E.et_to_utc(open_et)), at(E.et_to_utc(close_et)),
                " (EARLY CLOSE)" if sess[1] != E.REG_CLOSE else "", E.cairo_gap(now),
                at(E.et_to_utc(picks_et)), at(E.et_to_utc(cutoff_et)), at(E.et_to_utc(flat_et)),
                "saved files (replay)" if a.offline else "real-time for US stocks (Cboe One)"))
        if not cfg.get("paper", True) and not gate["open"]:
            say("Your config says paper: false, but the edge gate is SHUT: %s. Every ticket today is PAPER." % gate["why"])
        else:
            say("Edge gate: %s." % gate["why"])
        if local >= cutoff_et:
            say("It is past %s, the last time for a new entry today. Nothing to do; paper.py record journals the "
                "day after the close." % at(E.et_to_utc(cutoff_et)))
            return 0

        # 1. the pool, the movers, the earnings dates
        if a.offline:
            symbols = sorted(P.read_saved(a.offline)[0])[:a.limit]
            emap = ((E.read_json(os.path.join(a.offline, "earnings.json"), {}) or {}).get("earnings")
                    or (E.read_json(os.path.join(td, "earnings.json"), {}) or {}).get("earnings") or {})
            say("Pool: %d stocks from the saved files in %s." % (len(symbols), a.offline))
        else:
            rows = P.pool_rows(cfg, a.limit)
            symbols = [r["symbol"] for r in rows]
            emap = P.earnings_map(rows)
            P.save_earnings(os.path.join(td, "earnings.json"), emap, now)
            movers = P.premarket(rows)
            say("Pool: the %d most traded %s stocks over $%g (TradingView's screener)." % (
                len(symbols), "/".join(cfg.get("exchanges") or E.EXCHANGES), st["min_price"]))
            if movers:
                say("Moving before the open: %s." % ", ".join(
                    "%s %+.1f%%" % (m["symbol"], m["premarket_gap"]) for m in movers[:8]))
        earnings = P.earnings_today(emap, day) if cfg.get("earnings_blackout", True) else {}
        if earnings:
            say("Earnings today or before the next open (left out): %s." % ", ".join(sorted(earnings)))

        # 2. the history, before the open
        say("Reading %d sessions of 5-minute bars and %d daily bars for %d stocks..." % (
            P.SESSIONS, P.DAILY_BARS, len(symbols)))
        intraday, daily, failed = P.history(symbols, P.SESSIONS, a.offline)
        say("Read %d of %d.%s" % (len(intraday), len(symbols), (" Failed: %s." % ", ".join(
            "%s (%s)" % (s, e) for s, e in sorted(failed.items())[:5])) if failed else ""))
        started = True
        notify("NASDAQ started", "%d stocks in the pool. The picks come at %s, a GET READY 5 minutes before. %s "
               "Keep the computer awake until %s." % (len(intraday), at(E.et_to_utc(picks_et)),
                                                     "REAL MONEY tickets." if real else "Paper tickets.",
                                                     at(E.et_to_utc(close_et))))

        # 3. GET READY, 5 minutes before the picks (never less: a late start moves the tickets later)
        heads_up = max(clock.now(), E.et_to_utc(picks_et) - datetime.timedelta(minutes=LEAD_MIN))
        clock.until(heads_up)
        msg = ("At %s the stocks in play are picked and your ticket follows. Open your broker app and check your "
               "settled cash. The ticket is a BUY STOP you place right away, before the price gets there."
               % at(E.et_to_utc(picks_et)))
        say("%s  GET READY  %s" % (stamp(clock.now()), msg))
        notify("NASDAQ GET READY", msg, False)
        tickets_from = heads_up + datetime.timedelta(minutes=LEAD_MIN)

        # 4. the picks
        clock.until(max(E.et_to_utc(picks_et) + datetime.timedelta(seconds=SETTLE), tickets_from))
        now = clock.now()
        if live:
            n_today = int((E.to_et(now) - open_et).total_seconds() // 300) + 2
            say("%s  reading today's bars for %d stocks..." % (stamp(now), len(intraday)))
            refresh(intraday, sorted(intraday), max(2, n_today))
            now = clock.now()
        cands, top, skipped = P.rank(intraday, daily, day, st, earnings, now)
        say("%s  %d of %d stocks had a complete range; %d in play (RVOL >= %gx, green, top %d):" % (
            stamp(now), len(cands), len(intraday), len(top), st["min_rvol"], st["top_n"]))
        for c in top:
            lv = c["levels"]
            say("  %-6s RVOL %6.2fx  gap %+6.2f%%  buy stop %10s  stop %10s  target %10s" % (
                c["symbol"], c["rvol"], c.get("gap_pct") or 0, E.px(lv["entry"]), E.px(lv["stop"]),
                E.px(lv["target"]) if lv["target"] else "-"))
        if not top:
            say("Nothing in play today. No ticket.")
            notify("NASDAQ no trade", "Nothing in play at %s: no ticket today." % stamp(now), False)

        # 5. the tickets
        trades = a.trades or int(cfg.get("trades_per_day") or 1)
        cap = int(cfg.get("max_trades_per_day") or 0)
        if cap and trades > cap:
            say("trades_per_day %d is over max_trades_per_day %d: using %d." % (trades, cap, cap))
            trades = cap
        budget = round(float(cfg["budget"]) / trades, 2) if trades > 1 and cfg.get("budget") else None
        if budget:
            say("Up to %d tickets: each sized on %s (your budget / %d)." % (trades, E.money(budget), trades))
        done, ticketed = 0, []
        placeable = pick(top, intraday, daily, now, cfg, live, log) if top else []
        for sym, res in placeable:
            if done >= trades:
                break
            now = clock.now()
            say("%s  %s: in play, RVOL %.2fx. Building the ticket..." % (stamp(now), sym, res["candidate"]["rvol"]))
            ok, text, order = trade_steps(sym, res, now, tool_cfg, target, td, now_text(), not a.no_replay,
                                          a.offline, budget)
            if not ok:
                log.append(("blocked", sym))
                say("%s: %s. Next stock." % (sym, text))
                continue
            done += 1
            ticketed.append(sym)
            log.append(("ticket", sym))
            say(("TICKET %d of %d  " % (done, trades) if trades > 1 else "TICKET  ") + text)
            notify("NASDAQ TICKET %s" % sym, text + (" Place it in your broker app now, or skip it: your call. "
                                                     "Not financial advice." if real else
                                                     " PAPER: do not place it."), True)
            alerts_add(tool_cfg, td, day)
        if top and not done:
            say("No ticket today: every stock in play was skipped or blocked. Nothing was placed.")
            notify("NASDAQ no trade", "No ticket today: every stock in play was skipped or blocked.", False)

        # 6. the alerts, every minute until flat_by
        if done:
            if a.offline and not a.alerts_offline:
                say("(replay: the alerts are not checked without --alerts-offline)")
            else:
                say("%s  watching the alerts every minute until %s." % (stamp(clock.now()),
                                                                        at(E.et_to_utc(flat_et))))
                end = E.et_to_utc(flat_et) + datetime.timedelta(minutes=1)
                while clock.now() < end:
                    alerts_check(clock.now(), tool_cfg, a.alerts_offline)
                    clock.sleep(60)
                say("%s  the trading part is over. Record your fills: nasdaq-broker ticket.py fill." %
                    stamp(clock.now()))

        # 7. after the close: the paper journal
        if not a.no_paper and top:
            clock.until(E.et_to_utc(close_et) + datetime.timedelta(minutes=RECORD_AFTER))
            try:
                _, paper_line = record_paper(intraday, daily, day, st, earnings, ticketed, a.journal, a.offline,
                                             top, clock.now())
                say(paper_line)
                gate = paper.gate(cfg, a.journal)
            except (E.USDataError, P.PoolError, OSError) as e:
                say("note: the paper journal was not written (%s). Run paper.py record after the close." % e)
        return 0
    except KeyboardInterrupt:
        stopped = True
        say("Stopped. Nothing was placed.")
        return 1
    except (E.USDataError, P.PoolError, R.RuleError) as e:
        say("day.py: %s" % e)
        notify("NASDAQ TOOL STOPPED", "day.py stopped: %s. No more alerts today." % e, True)
        return 1
    except Exception as e:   # anything unexpected: say so on the phone instead of going silent
        import traceback
        traceback.print_exc()
        say("day.py stopped: %s: %s" % (type(e).__name__, e))
        notify("NASDAQ TOOL STOPPED", "day.py crashed (%s: %s). No more alerts today." % (type(e).__name__, e),
               True)
        return 1
    finally:
        if started and not stopped:
            msg = summary(log, clock, gate, real, paper_line)
            say("SUMMARY  " + msg)
            notify("NASDAQ day summary", msg, False)
        if awake is not None:
            awake.terminate()




# ---------------------------------------------------------------- the guide's models (engine "models")

def minus_hm(hhmm, minutes):
    t = datetime.datetime.strptime(hhmm, "%H:%M") - datetime.timedelta(minutes=minutes)
    return t.strftime("%H:%M")


def day_settings(st, day):
    """The models' settings for one day: on an early-close day (13:00) no_entries_after and flat_by move up
    with the close and there is no PM session."""
    sess = E.session(day)
    if not sess or sess[1] >= E.REG_CLOSE:
        return st
    shift = (E.REG_CLOSE.hour * 60 + E.REG_CLOSE.minute) - (sess[1].hour * 60 + sess[1].minute)
    st = dict(st)
    for k in ("no_entries_after", "flat_by"):
        st[k] = minus_hm(st[k], shift)
    st["pm_window"] = "00:00-00:00"
    return st


def market_context(day, cfg, live):
    """SPY/QQQ/DIA/IWM daily bias, the dollar index and NQ/ES overnight (bias.market). -> (context, notes)"""
    notes = []
    if not live:
        return None, notes
    idx, dxy, fut = {}, None, {}
    try:
        r = E.chart_many(["SPY", "QQQ", "DIA", "IWM"], "1d", 60)
        idx = dict((s, before_day(ser["bars"], day)) for s, ser in r["ok"].items())
        for s, e in r["errors"].items():
            notes.append("%s daily bars: %s" % (s, e))
    except E.USDataError as e:
        notes.append("index daily bars: %s" % e)
    try:
        ok, err = E._chart_once(["DXY"], {"DXY": "TVC:DXY"}, "1d", 60, False)
        dxy = before_day(ok["DXY"]["bars"], day) if "DXY" in ok else None
        notes += ["the dollar index: %s" % e for e in err.values()]
    except E.USDataError as e:
        notes.append("the dollar index: %s" % e)
    try:
        ok, err = E._chart_once(["NQ", "ES"], {"NQ": "CME_MINI:NQ1!", "ES": "CME_MINI:ES1!"}, "5m", 400, True)
        fut = dict((s, ser["bars"]) for s, ser in ok.items())
        notes += ["%s futures: %s" % (s, e) for s, e in err.items()]
    except E.USDataError as e:
        notes.append("NQ/ES futures: %s" % e)
    return B.market(idx, dxy, fut, day, cfg), notes


def market_lines(mkt):
    if not mkt:
        return []
    out = []
    ib = ", ".join("%s %s" % (s, v["bias"]) for s, v in sorted(mkt["indexes"].items()))
    if ib:
        out.append("Indexes (daily bias): %s; risk %s." % (ib, mkt["risk"]))
    if mkt.get("dxy"):
        out.append("Dollar index: %s, %+.2f%% over 5 days." % (mkt["dxy"]["bias"], mkt["dxy"]["change_5d_pct"]))
    for s, o in sorted(mkt.get("overnight", {}).items()):
        out.append("%s overnight: range %.2f%%%s." % (s, o["range_pct"], (", %+.2f%% before 07:00 New York" %
                                                                           o["pre7_run_pct"]) if
                                                     o.get("pre7_run_pct") is not None else ""))
    for f in mkt.get("flags", []):
        out.append("! " + f)
    return out


def risk_lines(cfg, lad, v, study):
    """The day's risk as you read it, with the guide's ranges next to your setting."""
    out = []
    ml = float(cfg.get("max_loss_per_trade_usd") or 0)
    bud = float(cfg.get("budget") or 0)
    f = lad["factor"] * (v["size"] if v.get("trade") else 1.0)
    if ml:
        out.append("Risk a trade today: %s x%g = %s (%s%s)." % (
            E.money(ml), round(f, 3), E.money(round(ml * f, 2)), lad["why"],
            "; news size x%g" % v["size"] if v.get("trade") and v["size"] != 1 else ""))
        if bud:
            pct = 100.0 * ml / bud
            if pct > 1.0:
                out.append("Note: %s is %.1f%% of your %s budget: inside TJR's 1-3%% (D13), above ICT's 1%% "
                           "maximum (0.25-0.5%% while learning, Ep7) and Werlein's 1-2%%. For 1%% set "
                           "max_loss_per_trade_usd to %s." % (E.money(ml), pct, E.money(bud), E.money(bud / 100.0)))
    if study:
        out.append("Study day: every setup is journaled and played out on paper; no tickets.")
    return out


class Ticket(object):
    def __init__(self, s, qty, order, real, factor):
        self.s, self.qty, self.order, self.real, self.factor = s, qty, order, real, factor
        self.rung = set()
        self.res = None

    @property
    def key(self):
        return skey(self.s)


def skey(s):
    return "%s|%s|%s" % (s["symbol"], s["model"], s["confirm_hm"])


def model_ticket(s, st, cfg, cfg_path, td, factor, real, now_text):
    """Plan, size, check and print one limit ticket. -> (ok, text, order)"""
    plan_path, orders_path = os.path.join(td, "plan.json"), os.path.join(td, "orders.json")
    E.write_json(plan_path, M.plan_of(s, st))
    dcfg = dict(cfg)
    base = float(cfg.get("max_loss_per_trade_usd") or 0)
    if base:
        dcfg["max_loss_per_trade_usd"] = round(base * factor, 2)
    if not real:
        dcfg["paper"] = True
    dcfg["_day_py"] = "today's config: max loss x%g (the ladder, the news, the bias)%s" % (
        round(factor, 3), "; paper" if not real else "")
    dpath = os.path.join(td, "state", "day-config.json")
    E.write_json(dpath, dcfg)
    nowarg = ["--now", now_text] if now_text else []
    code, _ = run([tool("nasdaq-budget", "size"), "--plan", plan_path, "--limit", "plan", "--config", dpath,
                   "--write", orders_path] + nowarg, "size")
    if code:
        return False, "the size was refused (see above)", None
    code, out = run([tool("nasdaq-risk", "check"), "--orders", orders_path, "--config", dpath,
                     "--earnings", os.path.join(td, "earnings.json")] + nowarg, "risk check")
    if code:
        reasons = [ln.strip() for ln in out.splitlines() if ln.strip().startswith(("BLOCK", "-"))]
        return False, "BLOCKED by your limits: " + " ".join(reasons[:3]), None
    run([tool("nasdaq-broker", "ticket"), "show", "--orders", orders_path, "--config", dpath] + nowarg, "your ticket")
    o = (E.read_json(orders_path, {}) or {}).get("orders", [None])[0]
    if not o:
        return False, "no order in %s" % orders_path, None
    return True, "", o


def ticket_text(s, o, factor, real, day):
    qty = int(o["qty"])
    tp1 = (" TP1 %s (%s): sell half (%d) there and move the stop to %s." % (
        E.px(s["tp1"]), s.get("tp1_label") or "internal liquidity", qty // 2, E.px(s["entry"]))) if s.get("tp1") else ""
    return ("%s %s: BUY LIMIT %d %s at %s, bracket stop %s, take-profit %s (%s), 1:%.1f.%s Place it at %s, not "
            "before (the 5-minute heads-up), unless %s has come back to %s by then: then skip it, never chase. "
            "Cancel it at %s if it has not filled. At the stop you lose about %s%s. Grade %s, %d confluences: %s."
            % (s["name"], s["variant"], qty, s["symbol"], E.px(s["entry"]), E.px(s["stop"]), E.px(s["target"]),
               s.get("target_label") or "the target", s["rr"], tp1, E.et_clock(s["live_hm"], day), s["symbol"],
               E.px(s["entry"]), E.et_clock(s["expire_hm"], day),
               E.money(float((o.get("plan") or {}).get("max_loss") or 0)),
               (" (x%g of your max loss)" % round(factor, 3)) if factor != 1 else "", s["grade"],
               len(s["confluences"]), "; ".join(s["confluences"])))


def models_day(a, cfg, clock, live, now_text, notify, td):
    """The guide's four models (models.py) on the stocks in play, every minute. See the module's docstring."""
    awake = keep_awake() if live else None
    started, stopped = False, False
    log = {"setups": 0, "valid": 0, "tickets": [], "skipped": [], "study": 0}
    summary_bits = []
    real_any = False
    try:
        now = clock.now()
        local = E.to_et(now)
        day = local.date()
        sess = E.session(day)
        if not sess:
            say("The US market is closed today, %s (%s). Next session: %s." % (
                day.strftime("%a %Y-%m-%d"), E.trading_day(day)[1], E.et_clock(E.next_open(day), date=True)))
            return 0
        st_r = R.settings(cfg)
        st = day_settings(M.settings(cfg), day)
        models = [m.strip() for m in (a.models or cfg.get("models") or ",".join(M.MODELS)).split(",") if m.strip()]
        bad = [m for m in models if m not in M.MODELS]
        if bad:
            say("Unknown model %s: the models are %s." % (", ".join(bad), ", ".join(M.MODELS)))
            return 2
        open_et = datetime.datetime.combine(day, sess[0])
        close_et = datetime.datetime.combine(day, sess[1])
        picks_et = open_et + datetime.timedelta(minutes=st_r["range_minutes"])
        cutoff_et = datetime.datetime.combine(day, datetime.datetime.strptime(st["no_entries_after"], "%H:%M").time())
        flat_et = datetime.datetime.combine(day, datetime.datetime.strptime(st["flat_by"], "%H:%M").time())

        # the news verdict (Forex Factory's Red/Orange US events; CPI/PPI/FOMC/NFP days are study days)
        if live:
            src, errs = N.refresh(N.LOCAL, now)
            for e in errs[:2]:
                say("note: %s" % e)
        cal_doc = N.load(N.LOCAL)
        v = N.verdict(day, cal_doc, cfg)
        study = not v["trade"] or a.study
        J = JR.load(a.models_journal)
        lad = JR.ladder(J)
        gates = dict((m, JR.gate(J, m)) for m in models)
        paper_cfg = cfg.get("paper", True)
        need_edge = cfg.get("require_paper_edge", True)
        real_any = (not paper_cfg) and any(g["open"] or not need_edge for g in gates.values()) and not study
        say("NASDAQ day.py  %s  %s  %s" % (E.to_cairo(now).strftime("%a %Y-%m-%d"), at(now),
                                          "STUDY DAY: no tickets" if study else
                                          ("REAL MONEY: you place the tickets yourself" if real_any else "PAPER")))
        say("Session %s to %s%s (Cairo is %d hours ahead of New York today); the stocks in play at %s; no new "
            "entries after %s, flat by %s. Models: %s. Data: TradingView, %s." % (
                at(E.et_to_utc(open_et)), at(E.et_to_utc(close_et)),
                " (EARLY CLOSE)" if sess[1] != E.REG_CLOSE else "", E.cairo_gap(now), at(E.et_to_utc(picks_et)),
                at(E.et_to_utc(cutoff_et)), at(E.et_to_utc(flat_et)), ", ".join(M.NAMES[m] for m in models),
                "saved files (replay)" if a.offline else
                "real-time for US stocks; the NQ/ES futures 10 minutes late"))
        for ln in N.lines(v, day):
            say("News: " + ln)
        for ln in risk_lines(cfg, lad, v, study):
            say(ln)
        for m in models:
            g = gates[m]
            say("Edge gate %s: %s." % (M.NAMES[m], ("open" if g["open"] else "shut, PAPER") + ": " + g["why"]))
        if local >= cutoff_et:
            say("It is past %s, the last time for a new entry today. Nothing to do; journal.py shows the record."
                % at(E.et_to_utc(cutoff_et)))
            return 0

        # 1. the whole market, its earnings dates, today's halts
        if a.offline:
            symbols = sorted(P.read_saved(a.offline)[0])[:a.limit]
            emap = ((E.read_json(os.path.join(a.offline, "earnings.json"), {}) or {}).get("earnings")
                    or (E.read_json(os.path.join(td, "earnings.json"), {}) or {}).get("earnings") or {})
            rows = []
            say("Market: %d stocks from the saved files in %s." % (len(symbols), a.offline))
        else:
            rows = P.pool_rows(cfg, a.limit)
            symbols = [r["symbol"] for r in rows]
            emap = P.earnings_map(rows)
            P.save_earnings(os.path.join(td, "earnings.json"), emap, now)
            movers = P.premarket(rows)
            say("Market: %d stocks you can day trade (common stocks on %s over $%g trading $%.0f million a day "
                "or more; TradingView's screener)." % (
                    len(symbols), "/".join(cfg.get("exchanges") or E.EXCHANGES), st_r["min_price"],
                    float(cfg.get("min_dollar_volume") or st_r["min_dollar_volume"]) / 1e6))
            if movers:
                say("Moving before the open: %s." % ", ".join(
                    "%s %+.1f%%" % (m["symbol"], m["premarket_gap"]) for m in movers[:10]))
        gaps = dict((r["symbol"], r.get("premarket_gap")) for r in rows)
        earnings = P.earnings_today(emap, day) if cfg.get("earnings_blackout", True) else {}
        if earnings:
            say("Earnings today or before the next open (left out): %d stocks%s." % (
                len(earnings), (": " + ", ".join(sorted(earnings)[:15])) if earnings else ""))

        # 2. the history before the open, and the market's context
        say("Reading %d sessions of 5-minute bars and %d daily bars for %d stocks..." % (
            P.SESSIONS, P.DAILY_BARS, len(symbols)))
        intraday, daily, failed = P.history(symbols, P.SESSIONS, a.offline)
        say("Read %d of %d.%s" % (len(intraday), len(symbols), (" Failed: %d (%s)." % (len(failed), ", ".join(
            "%s" % s for s in sorted(failed)[:8]))) if failed else ""))
        mkt, notes = market_context(day, cfg, live)
        for ln in market_lines(mkt):
            say("Market: " + ln)
        for n_ in notes[:3]:
            say("note: " + n_)
        started = True
        notify("NASDAQ started", "%s. %d stocks read. The stocks in play come at %s; the models watch them every "
                                 "minute until %s. %s" % (
                                     "STUDY DAY (%s): no tickets" % "; ".join(v["reasons"])[:120] if study else
                                     ("Real-money tickets possible" if real_any else "Paper tickets"),
                                     len(intraday), at(E.et_to_utc(picks_et)), at(E.et_to_utc(cutoff_et)),
                                     "Keep the computer awake." if live else ""))

        # 3. GET READY, 5 minutes before the stocks in play
        heads_up = max(clock.now(), E.et_to_utc(picks_et) - datetime.timedelta(minutes=LEAD_MIN))
        clock.until(heads_up)
        msg = ("At %s the stocks in play are picked and the models start watching them. %s" % (
            at(E.et_to_utc(picks_et)), "Study day: watch and learn, no tickets." if study else
            "A ticket is a BUY LIMIT you place 5 minutes after it comes, so open your broker app and check your "
            "settled cash."))
        say("%s  GET READY  %s" % (stamp(clock.now()), msg))
        notify("NASDAQ GET READY", msg, False)

        # 4. the stocks in play
        clock.until(E.et_to_utc(picks_et) + datetime.timedelta(seconds=SETTLE))
        now = clock.now()
        if live:
            n_today = int((E.to_et(now) - open_et).total_seconds() // 300) + 2
            say("%s  reading today's bars for %d stocks..." % (stamp(now), len(intraday)))
            refresh(intraday, sorted(intraday), max(2, n_today), say_fail=False)
            now = clock.now()
        halts = {}
        if live:
            try:
                halts = E.halts_today(now)
            except E.USDataError as e:
                say("note: today's halts were not read (%s)" % e)
        halted = set(s for s, h in halts.items() if E.halted_now(h))
        cands, top, _ = P.rank(intraday, daily, day, st_r, earnings, now)
        wl = P.watchlist(cands, a.watch or int(cfg.get("watch_n") or 20),
                       a.watch_rvol if a.watch_rvol is not None else float(cfg.get("watch_min_rvol") or 1.5),
                       halted, earnings)
        watch = [c["symbol"] for c in wl]
        say("%s  %d stocks had a complete opening range; %d in play for the models (opening-range RVOL >= %gx, "
            "highest first%s):" % (stamp(now), len(cands), len(watch),
                                   a.watch_rvol if a.watch_rvol is not None else float(cfg.get("watch_min_rvol") or 1.5),
                                   ", %d halted left out" % len(halted) if halted else ""))
        info = {}
        if live and watch:
            ext = E.chart_many(watch, "5m", 250, extended_hours=True)["ok"]
        else:
            ext = {}
        for c in wl:
            sym = c["symbol"]
            dd = before_day(daily.get(sym), day)
            o930 = (c.get("range") or {}).get("open")
            ex = (ext.get(sym) or {}).get("bars")
            gap = gaps.get(sym)
            info[sym] = {"daily": dd, "bias": B.bias(dd, o930), "map": B.day_map(dd, day, ex, o930),
                         "index_sym": "QQQ" if E.LISTING.get(sym, E.HOME_LISTING) == "NASDAQ" else "SPY",
                         "catalyst": "opening-range RVOL %.1fx%s" % (
                             c["rvol"], (", a %+.1f%% pre-market gap" % gap) if gap and abs(gap) >= 2 else "")}
            say("  %-6s RVOL %6.2fx  %-5s range  daily bias %-8s %s" % (
                sym, c["rvol"], "green" if c.get("green") else "red", info[sym]["bias"]["bias"],
                "; ".join(info[sym]["bias"]["why"][:2])[:90]))
        if not watch:
            say("Nothing in play for the models today.")

        # 5. every bar until flat_by: the models, the tickets, their events
        step = 5 if a.offline else 1
        bars1, idx_bars = {}, {}
        seen, tickets = {}, []
        trades = a.trades or int(cfg.get("trades_per_day") or 1)
        cap = int(cfg.get("max_trades_per_day") or 3)
        cool_until = None
        stopped_day = None
        say("%s  watching %d stocks %s until %s; tickets until %s." % (
            stamp(clock.now()), len(watch), "every minute" if step == 1 else "every 5 minutes (replay)",
            at(E.et_to_utc(flat_et)), at(E.et_to_utc(cutoff_et))))
        k = int((E.to_et(clock.now()) - open_et).total_seconds() // (60 * step)) + 1
        while watch:
            bound = open_et + datetime.timedelta(minutes=step * k)
            if bound > flat_et + datetime.timedelta(minutes=step) or bound > close_et:
                break
            if bound > cutoff_et and not any(t.res is None or t.res["status"] in ("open", "pending")
                                             for t in tickets):
                break
            clock.until(E.et_to_utc(bound) + datetime.timedelta(seconds=SETTLE))
            now = clock.now()
            if live:
                n1 = int((E.to_et(now) - open_et).total_seconds() // 60) + 3
                try:
                    r = E.chart_many(watch + ["QQQ", "SPY"], "1m", max(5, n1))
                    for s_, ser in r["ok"].items():
                        (idx_bars if s_ in ("QQQ", "SPY") else bars1)[s_] = ser["bars"]
                except E.USDataError as e:
                    say("%s  note: no bars this minute (%s)" % (stamp(now), e))
                    k += 1
                    continue
            src = intraday if a.offline else bars1
            index = {}
            for s_ in ("QQQ", "SPY"):
                if s_ in idx_bars:
                    index[s_] = M.session_bars(P.closed_only(idx_bars[s_], now, 60 * step), day, step)
            entries_open = bound <= cutoff_et and not study
            for sym in watch:
                bars = M.session_bars(P.closed_only(src.get(sym) or [], now, 60 * step), day, step)
                if len(bars) < 3:
                    continue
                inf = info[sym]
                c = M.context(sym, day, bars, inf["daily"], step, index=index, index_sym=inf["index_sym"], news=v,
                              mkt=mkt, catalyst=inf["catalyst"], bias_=inf["bias"], day_map=inf["map"])
                if bound <= cutoff_et:
                    for s in M.scan(c, st, models):
                        kk = skey(s)
                        if kk in seen:
                            continue
                        seen[kk] = s
                        log["setups"] += 1
                        if s["why_not"]:
                            say("%s  . %-6s %-15s %s: %s" % (stamp(now), sym, s["name"], s["variant"][:30],
                                                            s["why_not"][:110]))
                            continue
                        log["valid"] += 1
                        n_closed = len(bars)
                        lead = max(1, int(round(float(st["lead_min"]) / step)))
                        live_i = max(s["live_i"], n_closed + lead)
                        line = "%s %s %s: entry %s, stop %s, target %s (1:%.1f), grade %s" % (
                            sym, s["name"], s["variant"], E.px(s["entry"]), E.px(s["stop"]), E.px(s["target"]),
                            s["rr"], s["grade"])
                        if study:
                            log["study"] += 1
                            say("%s  STUDY  %s. Journaled, no ticket (%s)." % (stamp(now), line, "; ".join(
                                v["reasons"])[:80] or "study mode"))
                            continue
                        why = None
                        open_t = [t for t in tickets if t.res is None or t.res["status"] in ("open", "pending")]
                        filled = [t for t in tickets if t.res and t.res.get("fill_i") is not None]
                        losses = [t for t in tickets if t.res and t.res["status"] == "loss"]
                        am_won = any(t.res and t.res["R"] > 0 and t.s["confirm_hm"] < "12:00" for t in tickets)
                        if not entries_open:
                            why = "past the last entry time"
                        elif stopped_day:
                            why = stopped_day
                        elif open_t:
                            why = "a ticket is still live (%s): one trade at a time" % open_t[0].s["symbol"]
                        elif len(filled) >= trades:
                            why = "%d trade%s today already (trades_per_day; TJR D21: 1 a day)" % (
                                len(filled), "" if len(filled) == 1 else "s")
                        elif len(tickets) >= cap:
                            why = "%d tickets today: max_trades_per_day" % len(tickets)
                        elif len(losses) >= 2:
                            why = "two losses today: done for the day (Werlein, Powell)"
                        elif cool_until and now < cool_until:
                            why = "the 3-minute cooling-off after a trade (Werlein)"
                        elif live_i > s["expire_i"]:
                            why = "no time left to give you the 5-minute heads-up before it expires"
                        elif sym in halted:
                            why = "%s is halted" % sym
                        if why:
                            log["skipped"].append(sym)
                            say("%s  SETUP  %s. No ticket: %s." % (stamp(now), line, why))
                            continue
                        s = dict(s, live_i=live_i, notes=list(s.get("notes") or []))
                        s["live_hm"] = (open_et + datetime.timedelta(minutes=step * live_i)).strftime("%H:%M")
                        seen[kk] = s
                        pm = s["confirm_hm"] >= "12:00"
                        real = ((not paper_cfg) and (gates[s["model"]]["open"] or not need_edge)
                                and not (pm and am_won))
                        factor = lad["factor"] * v["size"] * s["size"]
                        say("%s  SETUP  %s. Building the ticket..." % (stamp(now), line))
                        ok, text, o = model_ticket(s, st, cfg, a.config, td, factor, real, now_text())
                        if not ok:
                            log["skipped"].append(sym)
                            say("%s: %s. Next setup." % (sym, text))
                            continue
                        t = Ticket(s, int(o["qty"]), o, real, factor)
                        tickets.append(t)
                        log["tickets"].append(sym)
                        msg = ticket_text(s, o, factor, real, day)
                        say("TICKET  " + msg + ("" if real else " PAPER: do not place it."))
                        notify("NASDAQ TICKET %s" % sym, msg + (" Your call: place it in your broker app or skip it. "
                                                                "Not financial advice." if real else
                                                                " PAPER: do not place it."), True)
                for t in tickets:
                    if t.s["symbol"] != sym:
                        continue
                    res, evs = M.walk(t.s, bars, st, M.flat_index(c, st))
                    t.res = res
                    for e in evs:
                        name = e["kind"]
                        if name in t.rung:
                            continue
                        t.rung.add(name)
                        title, body, urgent = M.event_text(t.s, e, t.qty, day)
                        say("%s  ALERT  %s" % (stamp(now), body))
                        notify("NASDAQ %s" % title, body + ("" if t.real else " (paper)"), urgent)
                        if name in ("stop", "be", "target", "time", "flat"):
                            cool_until = now + datetime.timedelta(minutes=3)
                    if res["status"] == "loss" and sum(1 for x in tickets if x.res and x.res["status"] == "loss") >= 2:
                        stopped_day = "two losses today: done for the day (Werlein, Powell)"
            k += 1

        # 6. after the close: every setup played out and journaled; the ORB shadow
        if not a.no_paper and watch:
            clock.until(E.et_to_utc(close_et) + datetime.timedelta(minutes=RECORD_AFTER))
            now = clock.now()
            if live:
                try:
                    r = E.chart_many(watch + ["QQQ", "SPY"], "1m", 420)
                    for s_, ser in r["ok"].items():
                        (idx_bars if s_ in ("QQQ", "SPY") else bars1)[s_] = ser["bars"]
                except E.USDataError as e:
                    say("note: the day's last bars were not read (%s)" % e)
            src = intraday if a.offline else bars1
            index = dict((s_, M.session_bars(b, day, step)) for s_, b in idx_bars.items())
            by_key = dict((t.key, t) for t in tickets)
            rows_j = []
            for sym in watch:
                bars = M.session_bars(P.closed_only(src.get(sym) or [], now, 60 * step), day, step)
                if len(bars) < 3:
                    continue
                inf = info[sym]
                c = M.context(sym, day, bars, inf["daily"], step, index=index, index_sym=inf["index_sym"], news=v,
                              mkt=mkt, catalyst=inf["catalyst"], bias_=inf["bias"], day_map=inf["map"])
                found = dict((skey(s), s) for s in M.scan(c, st, models))
                for kk, s in seen.items():
                    if s["symbol"] == sym:
                        found[kk] = s
                for kk, s in sorted(found.items(), key=lambda x: x[1]["confirm_i"]):
                    t = by_key.get(kk)
                    res = M.walk(t.s if t else s, bars, st, M.flat_index(c, st))[0]
                    rows_j.append(JR.row(t.s if t else s, res, ticketed=bool(t), study=study,
                                         size=round(t.factor, 3) if t else None))
            J = JR.load(a.models_journal)
            new = JR.add(J, rows_j)
            JR.store(J, a.models_journal)
            done = [x for x in rows_j if not x["why_not"] and (x.get("result") or {}).get("status") in JR.FILLED]
            summary_bits.append("Models today: %d setups (%d passed the rules), %d played out to a fill%s" % (
                len(rows_j), sum(1 for x in rows_j if not x["why_not"]), len(done),
                (", average %+.2fR after costs" % (sum(x["result"]["R"] for x in done) / len(done))) if done else ""))
            for m in models:
                g = JR.gate(J, m)
                summary_bits.append("%s: %s" % (M.NAMES[m], JR.stats(JR.record(J, m))))
            say("Journaled %d setups (%d new) in %s." % (len(rows_j), new, a.models_journal))
            if top:
                try:
                    _, pl = record_paper(intraday, daily, day, st_r, earnings, [], a.journal, a.offline, top, now)
                    summary_bits.append("ORB shadow: " + pl)
                except (E.USDataError, P.PoolError, OSError) as e:
                    say("note: the ORB paper journal was not written (%s)." % e)
        return 0
    except KeyboardInterrupt:
        stopped = True
        say("Stopped. Nothing was placed.")
        return 1
    except (E.USDataError, P.PoolError, R.RuleError) as e:
        say("day.py: %s" % e)
        notify("NASDAQ TOOL STOPPED", "day.py stopped: %s. No more alerts today." % e, True)
        return 1
    except Exception as e:   # anything unexpected: say so on the phone instead of going silent
        import traceback
        traceback.print_exc()
        say("day.py stopped: %s: %s" % (type(e).__name__, e))
        notify("NASDAQ TOOL STOPPED", "day.py crashed (%s: %s). No more alerts today." % (type(e).__name__, e),
               True)
        return 1
    finally:
        if started and not stopped:
            parts = ["Tickets: %d%s" % (len(log["tickets"]), (" (%s)" % ", ".join(log["tickets"])) if log["tickets"]
                                         else ""),
                     "setups seen live %d (%d passed the rules%s)" % (
                         log["setups"], log["valid"], ", %d on a study day" % log["study"] if log["study"] else "")]
            if log["skipped"]:
                parts.append("not ticketed %d" % len(log["skipped"]))
            if clock.slept:
                parts.append("asleep %s" % ", ".join("%s to %s" % g for g in clock.slept))
            elif not getattr(clock, "sim", False):
                parts.append("the computer stayed awake")
            msg = ". ".join(parts + summary_bits) + ". " + ("REAL MONEY mode." if real_any else "Paper mode.")
            say("SUMMARY  " + msg)
            notify("NASDAQ day summary", msg[:900], False)
        if awake is not None:
            awake.terminate()


def main(argv=None):
    ap = argparse.ArgumentParser(description="The whole US trading day in one command (never places orders).")
    ap.add_argument("--engine", choices=["models", "orb"],
                    help="models: the guide's four setups (default, or the config's \"engine\"); orb: version 1.1's "
                         "opening-range breakout tickets")
    ap.add_argument("--models", help="the models to run, comma separated: %s (default: all, or the config's "
                                     "\"models\")" % ",".join(M.MODELS))
    ap.add_argument("--study", action="store_true", help="journal every setup, no tickets, whatever the calendar says")
    ap.add_argument("--watch", type=int, help="stocks in play the models watch (default: watch_n, 20)")
    ap.add_argument("--watch-rvol", type=float, help="the opening-range RVOL a stock needs to be watched (default 1.5)")
    ap.add_argument("--models-journal", default=JR.JOURNAL)
    ap.add_argument("--trades", type=int, help="filled trades a day (default: trades_per_day, else 1)")
    ap.add_argument("--target", help="orb: the target: 3R (default: the rule's target_r), 2R, price:X")
    ap.add_argument("--limit", type=int, default=P.POOL, help="the market: the N most traded stocks (default: all, "
                                                             "%d)" % P.POOL)
    ap.add_argument("--config", default=E.CONFIG)
    ap.add_argument("--journal", default=paper.JOURNAL, help="the opening-range breakout's paper journal")
    ap.add_argument("--no-replay", action="store_true", help="orb: skip the Time Machine")
    ap.add_argument("--no-paper", action="store_true", help="do not journal the day after the close")
    ap.add_argument("--offline", metavar="DIR", help="replay a saved day (tests): DIR/5m and DIR/1d chart files")
    ap.add_argument("--alerts-offline", metavar="DIR", help="orb: saved quotes for the alerts (tests)")
    ap.add_argument("--now", help='start the clock here for a replay: "2026-12-07 09:20" (New York) or '
                                  '"2026-12-07 16:20 Cairo"')
    ap.add_argument("--notify", action="store_true", help="with --offline: push the notifications anyway")
    a = ap.parse_args(argv)

    td = E.WORK
    if os.path.exists(a.config):
        cfg = E.read_json(a.config, {}) or {}
    elif a.offline:
        cfg = {k: v for k, v in (E.read_json(E.EXAMPLE_CONFIG, {}) or {}).items() if not k.startswith("_")}
        a.config = os.path.join(td, "state", "replay-config.json")
        E.write_json(a.config, cfg)
    else:
        say("No %s. Make it first: python3 nasdaq-data/us_data.py setup (a copy of the example: paper, "
            "safe limits), set your budget and max loss in it, then run this from the nasdaq-trader folder."
            % a.config)
        return 1
    clock = Clock(entry.parse_now(a.now) if a.now else None)
    live = not a.offline
    now_text = (lambda: E.to_et(clock.now()).strftime("%Y-%m-%d %H:%M")) if a.now else (lambda: None)

    def notify(title, body, urgent=False):
        if a.offline and not a.notify:
            return
        _, errs = E.notify(title, body, cfg, urgent=urgent)
        for e in errs:
            say("note: " + e)

    engine = a.engine or cfg.get("engine") or "models"
    if engine == "orb":
        return orb_day(a, cfg, clock, live, now_text, notify, td)
    return models_day(a, cfg, clock, live, now_text, notify, td)


if __name__ == "__main__":
    sys.exit(main())
