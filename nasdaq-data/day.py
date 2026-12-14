#!/usr/bin/env python3
"""One command for the whole US trading day: nasdaq-data/day.py.

    python3 nasdaq-data/day.py                 # from the nasdaq-trader folder, before 16:30 Cairo
    python3 nasdaq-data/day.py --study         # journal every setup, no tickets
    python3 nasdaq-data/day.py --models ict2022,powell10
    python3 nasdaq-data/day.py --offline DIR --now "2026-12-07 09:20"   # replay a saved day (New York time)

It trades ONLY the study guide's four setups (models.py: ICT 2022, TJR's model 4, Werlein's Forever
Model, Powell's 10 AM model), long, with a limit order you place yourself. Start it before the US
open (16:30 Cairo; 15:30 Cairo in the weeks when Cairo is only 6 hours ahead: us_data.py calendar
lists them) and leave the window open. Every time prints in Cairo time with New York time (ET) in
brackets: "16:35 Cairo (09:35 ET)". It:

  1. keeps the Mac awake (macOS caffeinate) until it ends;
  2. reads the news calendar (newsday.py: Forex Factory's Red/Orange US events, else the shipped
     CPI/PPI/FOMC/NFP dates). CPI, PPI, FOMC and NFP days, the day before CPI, PPI and NFP, the
     Thursday and Friday of NFP weeks, US bank holidays, the Friday before a Monday holiday and days
     without Red/Orange news are STUDY days: every setup is journaled and played out, no tickets
     (ICT Ep10, Ep35-37, Ep40; TJR D19, D38, D43; Powell's red flags). Other Red/Orange releases
     block new entries for 30 minutes and halve the size (TJR D19, D39). All session it reads the
     Fed's RSS every 10 minutes (a statement, rate action or the Chair speaking that no calendar listed
     blocks new entries for 30 minutes and is pushed) and the FOCUS stocks' headlines and SEC filings
     every 5 minutes (an important one in the session holds tickets on that stock for 30 minutes);
  3. sets today's risk. With "guide_risk" (on unless the config says false) a ticket risks your
     max_loss_per_trade_usd but never more than the guide allows for its model: ICT 1% of your
     budget (Ep7, Ep41), TJR 3% (D13, D46), Werlein 2% (his learning tier), Powell the guide's 1%
     (he gives no number); on real money a model's first 30 trades start smaller (ICT 0.5%, TJR 1%:
     D27, Werlein 0.5%: $5-$10 on micros, Powell 0.5%). A day risks at most 3% of the budget (TJR
     D13) and your max_daily_loss_usd; two tickets on one day share it (TJR D29). Then the
     drawdown ladder (journal.py: half after a loss until half of it is won back, a quarter after
     two in a row), the news and holiday size and the daily bias. Your own max_drawdown_usd (off at
     0; the guide sets no such limit): what is left under it caps a real-money day's risk, and once
     your real-money P&L is that far under its peak no real-money ticket comes (TOTAL DRAWDOWN STOP)
     until you review your trades and set drawdown_from to start the count again;
  4. before the open reads the whole market: every common stock (and depositary receipt) on
     NASDAQ, NYSE, NYSE American and Cboe over $5 that trades $20 million a day (about 1,700, from
     TradingView's screener), their earnings dates, 16 sessions of 5-minute bars and 40 daily bars
     each, and the market's context: SPY/QQQ/DIA/IWM's daily bias, the dollar index (ICT's
     teeter-totter), NQ/ES overnight (an exhausted overnight skips the AM: ICT Ep9). It grades the
     stocks moving before the open on their daily bias (TJR D44: skip chop, conflicting time
     frames and counter-daily trades);
  5. at the open, 16:30 Cairo (09:30 ET), pushes GET READY;
  6. at 16:35 Cairo (09:35 ET) ranks the market by the opening range's relative volume (its first
     5 minutes against its own 14 sessions): the 20 highest over 1.5x, green or red, without
     earnings today or a halt (Nasdaq Trader's halt list), are in play and watched. For each: its
     daily bias (bias.py), its map (yesterday's, last week's and the 3-day highs and lows, the
     pre-market high, low and open, the 08:30 open, the opening gaps) and its index (QQQ for NASDAQ
     stocks, else SPY). The "focus" (1) highest with a bullish daily bias (or a bearish one: a PAPER
     short, the models on the chart's mirror, a long first at the same grade), no weekly trend against
     it and a 1H chart that is not muddy (ICT Ep19's Rattlesnake rule; a clean 1H first) is today's
     FOCUS, the only stock that can get a ticket (TJR D29: the single-chart rule; "focus": 2 allows
     D4's one or two); the others are watched and journaled;
  7. every minute until no_entries_after (15:30 ET) reads their 1-minute bars (and QQQ/SPY for SMT
     and Powell's 10 AM correlation) and runs the models. A setup that passes every rule (3+
     confluences, the model's reward to risk, its time window, no lunch, no news blackout, the bias,
     a clean chart) becomes a ticket when your caps allow it: trades_per_day filled trades (1: TJR
     D21, D29), max_trades_per_day tickets, max_trades_per_week filled trades (3: Powell trades
     about 3 a week; ICT's model 1 a week while it is learning, Ep1), one at a time, two losses end
     the day, 3 minutes after a trade (Werlein), the PM is paper when the AM won (ICT Ep5, Ep39), the AM
     after a big real win and the rest of a week that made its objective are paper (ICT Ep11, Ep13). The best
     grade goes first. The ticket is a BUY LIMIT bracket (a paper short: a SELL SHORT LIMIT, sized
     here at the same risk; "shorts": "off" leaves them out) you place 5 minutes later (the heads-up),
     unless the price came back to it in those 5 minutes (then it is skipped, never chased). Then it
     rings the trade's events: PLACE NOW, filled, TP1 (half off, the stop to breakeven), TP2 (half of
     the rest), ICT 2022's ladder (the stop 25% closer halfway to the target, breakeven at 75%), each
     model's own management (Powell: breakeven when the leg's high breaks, no partials; Werlein and
     Powell trail behind displacement; TJR out on an opposing 15m break of structure; breakeven or
     cancel on poor index correlation), the premise broken, the stop, the target, the 2-hour limit,
     flat by. Late data (DATA LATE) and no data for
     10 minutes (NO CONNECTION) are pushed to your phone. When most of the market could not be read before
     the open (no internet, or the computer asleep), it tries again every 2 minutes until GET READY, and
     at the pick for up to 20 minutes more if the computer only woke after it;
  8. after the close plays every setup out (taken, skipped or on a study day) into
     trader-us/journal-models.json (journal.py: per-model records, the edge gates, the weekly
     review) and pushes the day's summary. Its R is after costs, the broker's fee per order
     (commission_per_order) included: on a ticket's own shares, else on the shares its ticket would
     have had (result "fee_r" and "qty").

The edge gate: each model's tickets are PAPER until its own journal shows 30 filled trades over 10
sessions with an average R after costs above zero by more than one standard error (journal.py
gate), whatever "paper" says, while "require_paper_edge" is true (the default; Werlein: never fund
an untested setup). Real money goes back to paper after two real losses in a row or 3R lost in 5
sessions, until 5 paper tickets add up to more than zero (TJR D27), and stays off past your
max_drawdown_usd (journal.py drawdown).

It NEVER places an order and never connects to a broker: you place the ticket in your
broker's app yourself (or don't). A BLOCK from the risk check means no ticket for that
setup. Ctrl + C stops it at any point. Not financial advice.
"""

import argparse
import datetime
import os
import re
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
PACK = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import us_data as E  # noqa: E402
import rule as R  # noqa: E402
import pool as P  # noqa: E402
import models as M  # noqa: E402
import newsday as N  # noqa: E402
import official as O  # noqa: E402
import journal as JR  # noqa: E402
import stock as S  # noqa: E402
import ict as I  # noqa: E402
sys.path.insert(1, os.path.join(PACK, "nasdaq-news"))
import news as NW  # noqa: E402   the headlines and SEC filings of the focus stocks

PY = sys.executable or "python3"
LEAD_MIN = 5          # minutes of warning before you act; never shortened
SETTLE = 5            # seconds after a bar closes before it is read
RECORD_AFTER = 5      # minutes after the close before the journal is written
DOWN_MINUTES = 10     # minutes without data before NO CONNECTION is pushed
LATE_SECONDS = 300    # data this late makes every setup LATE: DATA LATE is pushed
SLEEP_GAP = 180       # this many seconds more on the wall clock than on the monotonic one: the computer slept
FED_EVERY = 10        # minutes between two reads of the Fed's RSS feeds during the session
NEWS_EVERY = 5        # minutes between two reads of the focus stocks' headlines and SEC filings
POWER_EVERY = 15      # minutes between two checks of the Mac's charger and lid during the session
BATTERY_OK = 50       # above this % of battery the Mac may run off its charger during the session (your rule)
LOW_BATTERY = 20      # % of battery left that makes the power alert urgent

# The guide's risk per trade, in % of your budget: (a model's first real-money trades, its maximum)
LEARNING_WEEK = JR.LEARNING_WEEK   # ICT: 1 trade a week while learning (the guide's overview; Ep1)
DEAD = ("late", "missed", "no fill")


def tool(folder, name):
    return os.path.join(PACK, folder, name + ".py")


ARCHIVE = os.path.join(E.WORK, "bars")      # the backtest's candles, kept week after week (modeltest.py --archive)


def archive_due(day, folder=ARCHIVE, cal=None):
    """After the close: the week's last session, or the archive is a week behind (a Friday missed: TradingView
    keeps the 1-minute bars for about 12 sessions, so one reading still covers it)."""
    if not E.session(day, cal):
        return False
    nxt = E.next_open(day, cal)
    if not nxt or datetime.date.fromisoformat(nxt[:10]).isocalendar()[:2] != day.isocalendar()[:2]:
        return True
    import modeltest as MT
    kept = MT.archive_days(folder)
    return not kept or (day - kept[-1]).days >= 7


def keep_candles(day, cfg_path, folder=ARCHIVE):
    """Add the week's 1-minute bars of the 300 most traded stocks to the archive, after the close, so the backtest
    can test more than the dozen sessions TradingView keeps (a few minutes; nothing else waits on it)."""
    if not archive_due(day, folder):
        return
    say("Keeping this week's candles for the backtest in %s (a few minutes; then the day is done)..."
        % show_path(folder))
    code, out = run([tool("nasdaq-data", "modeltest"), "--archive", folder, "--archive-only", "--top", "300",
                     "--config", cfg_path], "the week's candles", show=False)
    lines = [ln.strip() for ln in out.splitlines() if ln.strip()]
    if code == 0 and lines:
        say(lines[-1] + " The backtest on all of them: python3 nasdaq-data/modeltest.py --offline %s"
            % show_path(folder))
    else:
        say("note: the week's candles were not kept (%s). Run it yourself: python3 nasdaq-data/modeltest.py "
            "--archive %s --archive-only" % (lines[-1] if lines else "no output", show_path(folder)))


def say(msg):
    print(msg, flush=True)


def show_path(p):
    """A path as you would type it: relative to the nasdaq-trader folder when it is inside it."""
    rel = os.path.relpath(os.path.abspath(p), PACK)
    return p if rel.startswith("..") else rel


def at(utc):
    """"16:35 Cairo (09:35 ET)"."""
    return E.cairo_et(utc)


def stamp(utc):
    """The log's time: "16:35 Cairo"."""
    return E.to_cairo(utc).strftime("%H:%M ") + E.CAIRO


def fed_key(h):
    return h.get("link") or "%s|%s" % (h.get("utc"), h.get("title"))


def fed_update(v, day, seen, wait, close_hm="16:00", read=None):
    """Read the Fed's RSS feeds again (official.py) and find what is new today. A Red one (a policy statement, the
    minutes, a rate or emergency action, the Chair speaking: official.fed_red) inside the session gets the blackout of
    a Red release (newsday.add_release). read() -> (official doc, errors); tests pass their own.
    -> ([(item, red, blackout or None)], error or None)"""
    try:
        doc, errs = read() if read else O.refresh(only=("fedrss",))
    except Exception as e:                      # the last copy still applies; try again next time
        return [], "the Fed's RSS feeds: %s" % e
    out = []
    for h in sorted(doc.get("headlines") or [], key=lambda x: x.get("utc") or ""):
        k = fed_key(h)
        if k in seen:
            continue
        seen.add(k)
        try:
            et = E.to_et(datetime.datetime.strptime(h["utc"], "%Y-%m-%dT%H:%M:%SZ"))
        except (KeyError, ValueError):
            continue
        if et.date() != day:
            continue
        red = O.fed_red(h, doc.get("chair"))
        bo = N.add_release(v, et.strftime("%H:%M"), wait, "the Fed: %s (%s) at %s: wait %d minutes (TJR D19)" % (
            h.get("title"), h.get("category") or "the Fed", N._at(day, et.strftime("%H:%M")), wait),
            close_hm) if red else None
        out.append((h, red, bo))
    return out, (errs[0] if errs else None)


def stock_news(syms, now, seen, fetcher, first_hours=18):
    """The new headlines (TradingView) and SEC filings of these stocks (nasdaq-news news.py). The first read goes back
    first_hours (last night's and this morning's news: the catalyst); later reads bring only what is new.
    -> (items, errors): items newest last, each with "time" (aware UTC or None), "important" and "touches"."""
    errors = []
    watch = dict((x, None) for x in syms)
    items = NW.dedupe(NW.tag(NW.collect(fetcher, watch, sec=True, errors=errors), watch))
    since = now - datetime.timedelta(hours=first_hours)
    out = []
    for it in items:
        if not it.get("touches"):
            continue
        fp = NW.fingerprint(it)
        if fp in seen:
            continue
        seen.add(fp)
        t = NW.naive(it["time"]) if it.get("time") else None
        if t is None or t < since or t > now + datetime.timedelta(minutes=10):
            continue
        out.append(it)
    out.sort(key=lambda i: NW.naive(i["time"]))
    return out, errors


# ---------------------------------------------------------------- the clock

class Clock(object):
    """Real time, or a replay clock that only moves when it sleeps."""

    def __init__(self, start=None):
        self.sim = start
        self.prev = None
        self.prev_m = None          # time.monotonic() then: it stops while the computer sleeps (macOS, Linux)
        self.slept = []
        self.on_sleep = None        # called (asleep from, awake at) when a sleep gap is found

    def now(self):
        t = self.sim if self.sim is not None else E.utc_now()
        m = time.monotonic()
        # asleep = the wall clock ran on while the monotonic clock stood still; a long task (reading 1,700
        # stocks takes minutes) moves both, so it is never taken for sleep
        if self.prev is not None and self.sim is None and \
                (t - self.prev).total_seconds() - (m - self.prev_m) > SLEEP_GAP:
            self.slept.append((stamp(self.prev), stamp(t)))
            say("%s  the computer was asleep from %s to %s: nothing was checked then." % (stamp(t), stamp(self.prev),
                                                                                       stamp(t)))
            if self.on_sleep:
                self.on_sleep(self.prev, t)
        self.prev, self.prev_m = t, m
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


def lateness(series, now):
    """How late the data is, in seconds: TradingView's own delay, or how old the newest QQQ/SPY minute
    is (they trade every minute of the session)."""
    late = max([ser.get("delay_seconds") or 0 for ser in series.values()] or [0])
    ages = []
    for s in ("QQQ", "SPY"):
        bars = (series.get(s) or {}).get("bars")
        if bars:
            ages.append(E.ts_of(now) - (bars[-1]["t"] + 60))
    if ages:
        late = max(late, min(ages))
    return max(0, int(late))


def run(args, label, show=True):
    """Run one tool, print its output, return (exit code, output)."""
    p = subprocess.run([PY] + args, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, universal_newlines=True)
    out = p.stdout or ""
    if show:
        say("---- %s" % label)
        say(out.rstrip())
    return p.returncode, out


def power_state(batt, lid=""):
    """The Mac's power from `pmset -g batt` and `ioreg -r -k AppleClamshellState -d 4`.
    -> {"ac": True/False/None, "pct": int or None, "lid_closed": True/False/None}"""
    batt = batt or ""
    ac = True if "AC Power" in batt else (False if "Battery Power" in batt else None)
    m = re.search(r"(\d+)%", batt)
    lc = re.search(r'"AppleClamshellState"\s*=\s*(Yes|No)', lid or "")
    return {"ac": ac, "pct": int(m.group(1)) if m else None, "lid_closed": (lc.group(1) == "Yes") if lc else None}


def battery_low(ps):
    """Off the charger at BATTERY_OK% or less, or at a level pmset does not show: it needs the charger."""
    return bool(ps) and ps.get("ac") is False and (ps.get("pct") is None or ps["pct"] <= BATTERY_OK)


def power_warning(ps):
    """What to do about the Mac's power before and during the session, or None when it is fine: plugged in,
    or on battery above BATTERY_OK%, with the lid open. -> (text, urgent) or None"""
    if not ps:
        return None
    bits = []
    if battery_low(ps):
        bits.append("The Mac is on battery%s: plug the charger in."
                    % (" at %d%%" % ps["pct"] if ps.get("pct") is not None else ""))
    if ps.get("lid_closed"):
        bits.append("%s lid is closed: open it." % ("Its" if bits else "The Mac's"))
    if not bits:
        return None
    urgent = bool(ps.get("lid_closed")) or (ps.get("pct") is not None and ps["pct"] <= LOW_BATTERY)
    return ("%s A Mac that runs out of battery or has its lid closed goes to sleep, and asleep it reads no "
            "prices, so no ticket and no alert can come until it wakes." % " ".join(bits)), urgent


def power_key(ps, w):
    """What the phone was last told about the power: a change in any part rings it again."""
    return battery_low(ps), bool((ps or {}).get("lid_closed")), bool(w and w[1])


def power_ok_text(ps):
    """The Mac's power in one line when nothing is wrong with it."""
    if (ps or {}).get("ac") is False and ps.get("pct") is not None:
        return ("on battery at %d%% with the lid open: fine above %d%%; your phone rings when it is down to %d%%."
                % (ps["pct"], BATTERY_OK, BATTERY_OK))
    return "plugged in with the lid open now."


def power_now():
    """The Mac's power right now (macOS only), or None."""
    if sys.platform != "darwin":
        return None
    try:
        b = subprocess.run(["pmset", "-g", "batt"], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                           universal_newlines=True, timeout=15).stdout
        lid = subprocess.run(["ioreg", "-r", "-k", "AppleClamshellState", "-d", "4"], stdout=subprocess.PIPE,
                             stderr=subprocess.DEVNULL, universal_newlines=True, timeout=15).stdout
    except (OSError, subprocess.SubprocessError):
        return None
    return power_state(b, lid)


def keep_awake():
    if sys.platform == "darwin":
        try:
            return subprocess.Popen(["caffeinate", "-dimsw", str(os.getpid())])
        except OSError:
            return None
    return None


# ---------------------------------------------------------------- the day's risk

per_trade = JR.per_trade      # the guide's risk per ticket and per day (journal.py: shared with nasdaq-budget)
daily_cap = JR.daily_cap


def risk_lines(cfg, lad, v, study, models, doc, real_of, cfg_path=None, dd=None):
    """The day's risk as you read it (dd: your total drawdown, journal.drawdown, when max_drawdown_usd is set)."""
    out = []
    parts = []
    for m in models:
        d, how = per_trade(cfg, m, real_of(m), doc)
        parts.append("%s %s (%s)" % (M.NAMES[m], E.money(d), how))
    f = lad["factor"] * (v["size"] if v.get("trade") else 1.0)
    out.append("Risk a ticket: %s." % "; ".join(parts))
    out.append("Today x%g: %s%s." % (round(f, 3), lad["why"], "; news size x%g" % v["size"]
                                    if v.get("trade") and v["size"] != 1 else ""))
    dc, dwhy = daily_cap(cfg)
    if dc:
        out.append("A day risks at most %s (%s); two tickets share it (TJR D29)." % (E.money(dc), dwhy))
    if dd and not dd["hit"]:
        out.append(JR.drawdown_text(dd) + ".")
    ml = float(cfg.get("max_loss_per_trade_usd") or 0)
    if cfg.get("guide_risk", True) and float(cfg.get("budget") or 0) and ml and any(
            per_trade(cfg, m, real_of(m), doc)[0] < ml - 0.005 for m in models):
        out.append("The guide's caps are under your %s for some models: \"guide_risk\": false in %s uses %s on "
                   "every model." % (E.money(ml), show_path(cfg_path or E.CONFIG), E.money(ml)))
    if study:
        out.append("Study day: every setup is journaled and played out on paper; no tickets.")
    return out


# ---------------------------------------------------------------- tickets

class Ticket(object):
    def __init__(self, s, qty, order, real, factor, max_loss):
        self.s, self.qty, self.order, self.real, self.factor = s, qty, order, real, factor
        self.max_loss = max_loss
        self.rung = set()
        self.res = None
        self.cool_until = None      # Werlein's 3 minutes after this ticket's trade ends

    @property
    def key(self):
        return skey(self.s)

    def status(self):
        return (self.res or {}).get("status")


def day_counts(tickets, now, real_long=False):
    """What today's tickets count against the caps. real_long: a real-money long's view: the paper shorts left
    out, because they are never placed, so they never block one (or halve it). Everything paper: all of them.
    -> {"pool", "open", "filled", "losses", "am_won", "used", "cooling", "rs"}"""
    pool = [t for t in tickets if t.s.get("side") != "short"] if real_long else list(tickets)
    return {"pool": pool,
            "open": [t for t in pool if t.status() in (None, "open", "pending")],
            "filled": [t for t in pool if t.res and t.res.get("fill_i") is not None],
            "losses": [t for t in pool if t.status() == "loss"],
            "am_won": any((t.res or {}).get("R") is not None and t.res["R"] > 0 and t.s["confirm_hm"] < "12:00"
                          for t in pool),
            "used": sum(t.max_loss for t in pool if t.status() not in DEAD),
            "cooling": any(t.cool_until and now < t.cool_until for t in pool),
            "rs": [t.res["R"] for t in pool if t.status() in JR.FILLED and t.res.get("R") is not None]}


def outage(failed, symbols):
    """True when most of the market could not be read: no internet (or the computer asleep), not a few
    tickers TradingView does not know."""
    return len(failed) > max(20, len(symbols) // 2)


def reread(intraday, daily, failed, offline=None):
    """Read again the stocks whose history failed, into intraday, daily and failed. -> how many came back"""
    if not failed:
        return 0
    i2, d2, f2 = P.history(sorted(failed), P.SESSIONS, offline)
    intraday.update(i2)
    daily.update(d2)
    failed.clear()
    failed.update(f2)
    return len(i2)


def skey(s):
    k = "%s|%s|%s" % (s["symbol"], s["model"], s["confirm_hm"])
    return k + "|short" if s.get("side") == "short" else k


def fee_check(s, st, qty):
    """None, or why the broker's fee per order (commission_per_order, on the buy and the sell) makes this many
    shares start too far underwater: with the setup's own costs (cost_r) over max_cost_r (ICT Ep24). A flat fee
    weighs most on a small position, so it is checked once the shares are known."""
    fee_r = M.order_fee_r(st, qty, abs(s["stop"] - s["entry"]))
    cap = float(st.get("max_cost_r") or 0)
    base = float(s.get("cost_r") or 0)
    if not fee_r or not cap or base + fee_r <= cap:
        return None
    return ("your broker's %s an order, on the buy and the sell, is %.2fR on %d share%s: with the other costs "
            "(%.2fR) the trade starts %.2fR underwater, over the %gR allowed (ICT Ep24). No ticket"
            % (E.money(float(st["commission_per_order"])), fee_r, qty, "" if qty == 1 else "s", base, base + fee_r,
               cap))


def drawdown_left(dd, tickets):
    """What a real-money ticket may still risk under your total drawdown (max_drawdown_usd; journal.drawdown):
    today's real tickets share what is left under it, as they share the day's risk, each at its max loss, win or
    lose. -> (dollars left or None when off, "" or why this ticket is paper: nothing is left)"""
    if not dd:
        return None, ""
    used = sum(t.max_loss for t in tickets if t.real and t.status() not in DEAD)
    left = round(dd["room"] - used, 2)
    if left < 0.5:
        return None, ("; PAPER: today's real tickets already risk %s, all that is left under your max_drawdown_usd "
                      "%s (%s lost from your peak)" % (E.money(used), E.money(dd["limit"]), E.money(dd["drawdown"])))
    return left, ""


def short_qty(s, cfg, max_loss):
    """A paper short's whole shares: max_loss less the broker's fee per order (the sell and the buy back) over the
    risk a share, capped by the budget. 0 when the stop is not above the entry."""
    risk = s["stop"] - s["entry"]
    if risk <= 0:
        return 0
    fees = 2 * float(cfg.get("commission_per_order") or 0)
    qty = int(max(0.0, max_loss - fees) // risk)
    budget = float(cfg.get("budget") or 0)
    if budget:
        qty = min(qty, int(budget // s["entry"]))
    return qty


def short_ticket(s, cfg, max_loss, st=None):
    """A paper short's ticket, sized here (nasdaq-budget, nasdaq-risk and nasdaq-broker are long-only, as a cash
    account is): whole shares at the guide's risk, less the broker's fee per order, the position capped by the
    budget. -> (ok, why, order)"""
    risk = s["stop"] - s["entry"]
    if risk <= 0:
        return False, "the stop is not above the entry", None
    fees = 2 * float(cfg.get("commission_per_order") or 0)
    qty = short_qty(s, cfg, max_loss)
    if qty < 1:
        return False, "one share risks %s, more than the %s allowed%s" % (
            E.money(risk), E.money(max_loss), (" after %s of order fees" % E.money(fees)) if fees else ""), None
    why = fee_check(s, st, qty) if st else None
    if why:
        return False, why, None
    return True, "", {"qty": qty, "side": "sell_short", "plan": {"max_loss": round(qty * risk + fees, 2)}}


def sized_result(s, res, st, cfg, doc, verdict, day, qty=None, real=False, today=()):
    """A journal row's result with its R after the broker's fee per order on its shares (models.with_order_fee,
    once): a ticket's own shares (qty), else the shares its ticket would have had, sized as the backtest sizes one
    (journal.ticket_risk, then journal.position; a paper short as short_ticket sizes it; today: the R of the day's
    tickets closed before it, for the ladder). No fee per order, no fill or no whole share: the walk's R as it is."""
    if not float(st.get("commission_per_order") or 0) or res.get("fill_i") is None:
        return res
    risk = abs(s["stop"] - s["entry"])
    if qty is None:
        tr = JR.ticket_risk(cfg, s["model"], doc, verdict, day, s.get("size") or 1.0, s.get("notes"), today, real)
        qty = short_qty(s, cfg, tr["max_loss"]) if s.get("side") == "short" else \
            JR.position(cfg, s["entry"], risk, tr["max_loss"])["qty"]
    return M.with_order_fee(res, st, qty, risk)


def model_ticket(s, st, cfg, td, max_loss, daily, real, now_text):
    """Plan, size, check and print one limit ticket. -> (ok, text, order)"""
    plan_path, orders_path = os.path.join(td, "plan.json"), os.path.join(td, "orders.json")
    E.write_json(plan_path, M.plan_of(s, st))
    dcfg = dict(cfg)
    dcfg["max_loss_per_trade_usd"] = round(max_loss, 2)
    if daily:
        dcfg["max_daily_loss_usd"] = round(daily, 2)
    if not real:
        dcfg["paper"] = True
    dcfg["_day_py"] = "today's config: max loss %s (the guide's risk, the ladder, the news, the bias)%s" % (
        E.money(max_loss), "; paper" if not real else "")
    dpath = os.path.join(td, "state", "day-config.json")
    E.write_json(dpath, dcfg)
    nowarg = ["--now", now_text] if now_text else []
    code, _ = run([tool("nasdaq-budget", "size"), "--plan", plan_path, "--config", dpath, "--write", orders_path]
                  + nowarg, "size")
    if code:
        return False, "the size was refused (see above)", None
    o = ((E.read_json(orders_path, {}) or {}).get("orders") or [None])[0]
    why = fee_check(s, st, int(o["qty"])) if o else None
    if why:
        return False, why, None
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


def focus_story(sym, inf):
    """A FOCUS stock's story before its setups, in one line: where it is going (the daily bias and its draw on
    liquidity), what it must take first (the stops a raid takes under the opens: ICT PO3's manipulation) and what
    would make it wrong (the daily structure breaking the other way). From its daily bias and its day map."""
    b, m = inf.get("bias") or {}, inf.get("map") or {}
    side = b.get("bias")
    if side not in ("bullish", "bearish"):
        return "%s: no daily bias, so no story to trade (ICT Ep40; TJR D44)." % sym
    up = side == "bullish"
    bos = b.get("daily_bos")
    parts = ["%s: daily bias %s%s" % (sym, side, (" (the last daily break of structure was %s through %s on %s)" % (
        "UP" if bos["dir"] == "up" else "DOWN", E.px(bos["level"]), bos["date"])) if bos else "")]
    if b.get("dol"):
        parts.append("the draw: %s at %s, where a %s aims (ICT Ep2)" % (b["dol"][1], E.px(b["dol"][0]),
                                                                         "long" if up else "short"))
    lv = m.get("levels") or {}
    names = ((("PDL", "yesterday's low"), ("PML", "the pre-market low"), ("PWL", "last week's low")) if up else
             (("PDH", "yesterday's high"), ("PMH", "the pre-market high"), ("PWH", "last week's high")))
    pools = ["%s %s" % (n, E.px(lv[k])) for k, n in names if lv.get(k) is not None]
    if pools:
        parts.append("first, the %s a raid takes %s the opens (ICT PO3: no raid, no trade): %s" % (
            "sell stops" if up else "buy stops", "under" if up else "over", ", ".join(pools)))
    sw = [x for x in I.swings(inf.get("daily") or []) if x["side"] == ("low" if up else "high")]
    if sw:
        parts.append("wrong if a daily close goes %s %s, the last daily swing %s: the structure breaks %s and the bias "
                     "is gone (TJR D34)" % ("under" if up else "over", E.px(sw[-1]["price"]), "low" if up else "high",
                                            "DOWN" if up else "UP"))
    return "; ".join(parts) + "."


def budget_note(s, o, cfg, max_loss):
    """When the ticket risks under 80% of its max loss, why: the budget buys too few shares for a tight stop, or
    whole shares round it down. "" otherwise. A smaller risk is right for the stop: never widen it to fill the max
    loss (ICT checklist 16)."""
    qty = int(o["qty"])
    real_loss = float((o.get("plan") or {}).get("max_loss") or max_loss)
    if not max_loss or real_loss >= 0.8 * max_loss:
        return ""
    if JR.position(cfg, s["entry"], abs(s["stop"] - s["entry"]), max_loss)["budget_binds"]:
        return ("; your budget binds, not the risk: %d share%s at %s is all your %s buys, so you risk %s, not the "
                "%s allowed. That is the right size for this stop: never widen it to use the rest (ICT checklist 16)"
                % (qty, "" if qty == 1 else "s", E.px(s["entry"]), E.money(float(cfg.get("budget") or 0)),
                   E.money(real_loss), E.money(max_loss)))
    return "; whole shares: %d share%s risk %s of the %s allowed" % (
        qty, "" if qty == 1 else "s", E.money(real_loss), E.money(max_loss))


def spread_note(s, st):
    """The live bid and ask on a ticket, for information: the spread in R of this stop, and a caution when half
    of it is more than the slippage the costs assume (the stop-loss leaves at market; a limit entry pays none).
    "" when the quote is not read."""
    sym = s["symbol"]
    try:
        q = (E.quote([sym]).get("ok") or {}).get(sym) or {}
        bid, ask = float(q.get("bid") or 0), float(q.get("ask") or 0)
    except (E.USDataError, ValueError, TypeError, OSError):
        return ""
    risk = abs(s["stop"] - s["entry"])
    if not (0 < bid < ask) or risk <= 0:
        return ""
    wide = ask - bid
    slip = float(st.get("slippage_pct") or 0) / 100.0 * s["stop"]

    def cents(x):
        return ("$%.2f" % x) if x >= 0.01 else ("$%.4f" % x)
    return (" The spread now: bid %s, ask %s, %s wide (%.2fR of this stop).%s" % (
        E.px(bid), E.px(ask), cents(wide), wide / risk,
        (" Half of it is more than the %s slippage the costs assume: the stop-loss can cost more than the ticket "
         "says." % cents(slip)) if wide / 2 > slip else ""))


def ticket_text(s, o, st, day, how, record, counts):
    """The ticket as you read it and as it goes to your phone."""
    qty = int(o["qty"])
    short = s.get("side") == "short"
    w = M.SHORT_WORDS if short else M.LONG_WORDS
    half = int(qty * float(st["partial_pct"]) / 100.0)
    rest2 = int((qty - half) * float(st.get("partial2_pct", 50)) / 100.0)
    lad = M.plan_of(s, st)["ladder"]
    tp1 = (" TP1 %s (%s): %s and move the stop to breakeven %s." % (
        E.px(s["tp1"]), s.get("tp1_label") or "internal liquidity",
        ("%s %d" % (w["sell"], half)) if half else "%d share%s, nothing to split: keep %s" % (
            qty, "" if qty == 1 else "s", "it" if qty == 1 else "them"),
        E.px(s["entry"]))) if s.get("tp1") else ""
    tp2 = (" TP2 %s (%s): %s %d more." % (E.px(s["tp2"]), s.get("tp2_label") or "the next liquidity", w["sell"],
                                           rest2)) if s.get("tp2") and rest2 else ""
    max_loss = float((o.get("plan") or {}).get("max_loss") or 0)
    ladder = (" Halfway (%s) move the stop %s to %s; at 75%% (%s) to breakeven." % (
        E.px(lad["50"]), w["up"], E.px(lad["stop_at_50"]), E.px(lad["75"]))) if lad else ""
    mgmt = "".join(" %s%s." % (m[0].upper(), m[1:]) for m in M.management(s))
    drv = (" Why it moves (Werlein's four reasons): %s." % "; ".join(s["drivers"])) if s.get("drivers") else ""
    ctx = (" Context: %s." % "; ".join(s["context"])) if s.get("context") else ""
    fmt = ("%s: %s: " + w["LIMIT"] + " %d %s at %s, bracket stop %s, take-profit %s (%s), 1:%.1f.%s%s%s%s Place it "
           "at %s, not before (the 5-minute heads-up), unless %s has come back to %s by then: then skip it, never "
           "chase. Cancel it at %s if it has not filled. At the stop you lose about %s; %s. Grade %s: %s.%s%s "
           "Werlein's 4 questions before you place it: conviction? (grade %s, %d confluences) seen it work? (%s in "
           "your journal: %s) your edge or chasing? (a limit in " + ("premium" if short else "discount") +
           ", 5 minutes after the setup, never chased) building habits? (ticket %d of %d today, trade %d of %s this "
           "week)." + w["paper"].replace("%", "%%"))
    return (fmt
            % (s["name"], s["variant"], qty, s["symbol"], E.px(s["entry"]), E.px(s["stop"]), E.px(s["target"]),
               s.get("target_label") or "the target", s["rr"], tp1, tp2, ladder, mgmt, E.et_clock(s["live_hm"], day),
               s["symbol"], E.px(s["entry"]), E.et_clock(s["expire_hm"], day), E.money(max_loss), how, s["grade"],
               "; ".join(s["confluences"]), drv, ctx, s["grade"], len(s["confluences"]), s["name"], record, counts[0],
               counts[1], counts[2], counts[3] or "no cap"))


def short_setups(sym, inf, day, bars, step, index, vm, mkt, st, models):
    """The paper short setups of a stock in play: the models on its mirror (pool.in_play_info_short)."""
    sh = inf.get("short")
    if not sh or st.get("shorts", "paper") == "off":
        return []
    c = M.context_short(sym, day, bars, inf["daily"], step, sh["pivot"], index=index, index_sym=inf["index_sym"],
                        news=vm, mkt=mkt, catalyst=inf["catalyst"], bias_=sh["bias"], day_map=sh["map"])
    return M.scan_short(c, st, models)


# ---------------------------------------------------------------- the day

def models_day(a, cfg, clock, live, now_text, notify, td):
    """The guide's four models (models.py) on the stocks in play, every minute. See the module's docstring."""
    awake = keep_awake() if live else None
    power = {"key": None, "at": None, "slept": False}

    def power_check(now, when, remind=False):
        """Say and push what to do about the Mac's power when it changes, or again (remind) while it is wrong
        (live on a Mac only)."""
        if not live:
            return
        power["at"] = now
        ps = power_now()
        w = power_warning(ps)
        key = power_key(ps, w)
        if w and (key != power["key"] or remind):
            say("%s  POWER  %s" % (stamp(now), w[0]))
            notify("NASDAQ PLUG IN THE MAC" if key[0] else "NASDAQ OPEN THE MAC LID", "%s %s" % (when, w[0]), w[1])
        elif not w and ps and (any((power["key"] or ())[:2]) or (power["key"] is None and ps.get("ac") is False)):
            say("%s  power: %s" % (stamp(now), power_ok_text(ps)))      # fixed now, or on battery from the start
        if ps:
            power["key"] = key

    def slept(t0, t1):
        if live and not power["slept"]:
            power["slept"] = True
            notify("NASDAQ THE MAC SLEPT", "The Mac was asleep from %s to %s: no prices were read and no alert could "
                   "come then. Keep its lid open until the session ends, plugged in or above %d%% battery."
                   % (stamp(t0), stamp(t1), BATTERY_OK), True)
    clock.on_sleep = slept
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
        st = M.day_settings(M.settings(cfg), day)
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
            errs += O.ensure(now)                   # the Fed's, the BEA's and the Census Bureau's own calendars
            err = O.refresh_actuals(day, now)[1]    # the numbers already out (TJR D19's fraction rule)
            for e in (errs + ([err] if err else []))[:3]:
                say("note: %s" % e)
        cal_doc = N.load(N.LOCAL)
        v = N.verdict(day, cal_doc, cfg)
        study = not v["trade"] or a.study
        vm = dict(v, am=True, pm=True) if study else v      # a study day: the models see a normal day
        J = JR.load(a.models_journal)
        lad = JR.ladder(J, day)            # trade by trade: today's own results join it below (ICT Ep41)
        gates = dict((m, JR.gate(J, m, day)) for m in models)
        paper_cfg = cfg.get("paper", True)
        need_edge = cfg.get("require_paper_edge", True)
        btp = JR.back_to_paper(J, day) if not paper_cfg else None
        # ICT Ep11 and Ep13: don't push your edge (the AM after a big win, the week after its objective)
        rest, rest_kind = JR.edge_rest(J, day, st["min_rr"], float(cfg.get("big_win_x", JR.BIG_WIN_X) or 0),
                                       float(cfg.get("weekly_goal_r", JR.WEEK_GOAL_R) or 0)) \
            if not paper_cfg else (None, None)

        mech_ok, mech_why = JR.mechanism_ok(J, day)       # Powell, October 2026: the mechanical 10 AM limit
        # your own total-drawdown stop on real money (max_drawdown_usd): past it, no real-money ticket at all;
        # before it, what is left caps a real-money day's risk (journal.drawdown)
        dd = JR.drawdown(J, cfg, day)
        dd_stop = JR.drawdown_stop(dd) if dd and dd["hit"] else None

        def real_of(m):
            return (not paper_cfg) and (gates[m]["open"] or not need_edge) and not btp and rest_kind != "week" and \
                not dd_stop

        real_any = any(real_of(m) for m in models) and not study
        week_cap = int(cfg.get("max_trades_per_week", 3) or 0)
        week_before = JR.week_trades(J, day)
        week_long = JR.week_trades(J, day, side="long")      # a real-money long's weekly cap: no paper shorts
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
        power_check(now, "Before the open:")
        for ln in N.lines(v, day):
            say("News: " + ln)
        for ln in risk_lines(cfg, lad, v, study, models, J, real_of, a.config, dd):
            say(ln)
        for m in models:
            g = gates[m]
            say("Edge gate %s: %s." % (M.NAMES[m], ("open" if g["open"] else "shut, PAPER") + ": " + g["why"]))
        if dd_stop:
            say("%s." % dd_stop)
        if btp:
            say("BACK TO PAPER: %s." % btp)
        if rest:
            say("DON'T PUSH YOUR EDGE: %s." % rest)
        if JR.MECHANICAL[0] in models and real_of(JR.MECHANICAL[0]) and not mech_ok:
            say("%s." % mech_why)
        say("This week: %d filled ticket%s before today%s." % (
            week_before, "" if week_before == 1 else "s", (" of %d (max_trades_per_week; Powell trades about 3 a "
                                                          "week)" % week_cap) if week_cap else ""))
        streak = JR.win_streak(J)
        if streak >= 3:
            say("%d winning tickets in a row: the danger zone (TJR D25; Werlein). The same size and the same rules, "
                "no more." % streak)
        if local >= cutoff_et:
            say("It is past %s, the last time for a new entry today. Nothing to do; journal.py shows the record."
                % at(E.et_to_utc(cutoff_et)))
            return 0

        # 1. the whole market, its earnings dates, today's halts
        movers = []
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
        gaps = dict((r["symbol"], r.get("premarket_gap")) for r in rows)
        earnings = P.earnings_today(emap, day) if cfg.get("earnings_blackout", True) else {}
        if earnings:
            say("Earnings today or before the next open (left out): %d stocks%s." % (
                len(earnings), (": " + ", ".join(sorted(earnings)[:15])) if earnings else ""))

        # 2. the history before the open, the market's context, the pre-open grade
        say("Reading %d sessions of 5-minute bars and %d daily bars for %d stocks..." % (
            P.SESSIONS, P.DAILY_BARS, len(symbols)))
        intraday, daily, failed = P.history(symbols, P.SESSIONS, a.offline)
        say("Read %d of %d.%s" % (len(intraday), len(symbols), (" Failed: %d (%s)." % (len(failed), ", ".join(
            "%s" % s for s in sorted(failed)[:8]))) if failed else ""))
        mkt, notes = S.market_context(day, cfg, live)
        for ln in S.market_lines(mkt):
            say("Market: " + ln)
        for n_ in notes[:3]:
            say("note: " + n_)
        if movers:
            say("Moving before the open, graded on the daily bias (TJR D44: grade 30 minutes before the open; "
                "skip chop, conflicting time frames and counter-daily trades):")
            for m in movers[:10]:
                gr = P.premarket_grade(m, daily.get(m["symbol"]), day)
                if gr:
                    say("  %-6s %+6.1f%%  %-4s %s" % (m["symbol"], m.get("premarket_gap") or 0, gr[0], gr[1]))
        started = True
        notify("NASDAQ started", "%s. %d stocks read. The stocks in play come at %s; the models watch them every "
                                 "minute until %s. %s" % (
                                     "STUDY DAY (%s): no tickets" % E.clip("; ".join(v["reasons"]), 120) if study else
                                     ("Real-money tickets possible" if real_any else "Paper tickets"),
                                     len(intraday), at(E.et_to_utc(picks_et)), at(E.et_to_utc(cutoff_et)),
                                     "Keep the computer awake." if live else ""))

        # 3. GET READY, 5 minutes before the stocks in play
        heads_up = max(clock.now(), E.et_to_utc(picks_et) - datetime.timedelta(minutes=LEAD_MIN))
        if live and outage(failed, symbols):
            msg = ("%d of %d stocks could not be read (no internet, or the computer was asleep): trying again every "
                   "2 minutes until %s." % (len(failed), len(symbols), at(heads_up)))
            say("%s  NO CONNECTION  %s" % (stamp(clock.now()), msg))
            notify("NASDAQ NO CONNECTION", msg, False)
            while outage(failed, symbols) and clock.now() + datetime.timedelta(minutes=2) < heads_up:
                clock.sleep(120)
                if reread(intraday, daily, failed):
                    say("%s  read again: %d of %d stocks now." % (stamp(clock.now()), len(intraday), len(symbols)))
            if not (mkt or {}).get("indexes") and not outage(failed, symbols):
                mkt, notes = S.market_context(day, cfg, live)
                for ln in S.market_lines(mkt):
                    say("Market: " + ln)
        clock.until(heads_up)
        power_check(clock.now(), "GET READY:", remind=True)
        msg = ("At %s the stocks in play are picked and the models start watching them. %s" % (
            at(E.et_to_utc(picks_et)), "Study day: watch and learn, no tickets." if study else
            "A ticket is a BUY LIMIT you place 5 minutes after it comes, from your computer, so open your broker and "
            "check your settled cash. Trade only rested and calm (Werlein: never emotionally compromised or "
            "sleep-deprived; if you are, make it a study day), with the phone away: it only gets the alerts "
            "(ICT Ep27)."))
        say("%s  GET READY  %s" % (stamp(clock.now()), msg))
        notify("NASDAQ GET READY", msg, False)

        # 4. the stocks in play and today's focus
        clock.until(E.et_to_utc(picks_et) + datetime.timedelta(seconds=SETTLE))
        now = clock.now()
        if live and outage(failed, symbols):
            # the computer woke (or the internet came back) after the pre-open retries: read the market now,
            # every 2 minutes for up to 20 (the models' windows run to 11:00 ET: a late pick still has its setups)
            say("%s  %d of %d stocks were not read before the open: reading them again (every 2 minutes, for up to "
                "20)..." % (stamp(now), len(failed), len(symbols)))
            give_up = now + datetime.timedelta(minutes=20)
            while True:
                reread(intraday, daily, failed)
                if not outage(failed, symbols) or clock.now() >= give_up:
                    break
                clock.sleep(120)
            say("%s  read %d of %d.%s" % (stamp(clock.now()), len(intraday), len(symbols),
                                          " Still no connection: the models watch what was read." if
                                          outage(failed, symbols) else ""))
            if not (mkt or {}).get("indexes"):
                mkt, notes = S.market_context(day, cfg, live)
                for ln in S.market_lines(mkt):
                    say("Market: " + ln)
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
        cands, _, _ = P.rank(intraday, daily, day, st_r, earnings, now)
        watch_rvol = a.watch_rvol if a.watch_rvol is not None else float(cfg.get("watch_min_rvol") or 1.5)
        wl = P.watchlist(cands, a.watch or int(cfg.get("watch_n") or 20), watch_rvol, halted, earnings)
        watch = [c["symbol"] for c in wl]
        info = {}
        ext = S.extended(watch, None if live else a.offline)
        xt = S.extremes(watch, day, daily, None if live else a.offline)   # the all-time high and low
        for c in wl:
            sym = c["symbol"]
            hi_lo = xt.get(sym) or (None, None)
            info[sym] = P.in_play_info(c, daily.get(sym), day, ext.get(sym), gaps.get(sym), hist=intraday.get(sym),
                                       ath=hi_lo[0])
            info[sym]["index_sym"] = S.index_of(sym)
            if st.get("shorts", "paper") != "off":         # the paper short: the models on the stock's mirror
                info[sym]["short"] = P.in_play_info_short(c, daily.get(sym), day, ext.get(sym), gaps.get(sym),
                                                          hist=intraday.get(sym), atl=hi_lo[1])
        focus_n = int(st.get("focus") or 0)
        focus_list = P.focus(watch, info, focus_n)
        focus = set(focus_list)
        say("%s  %d stocks had a complete opening range; %d in play for the models (opening-range RVOL >= %gx, "
            "highest first%s):" % (stamp(now), len(cands), len(watch), watch_rvol,
                                   ", %d halted left out" % len(halted) if halted else ""))
        for c in wl:
            sym = c["symbol"]
            side, gr = P.side_of(info[sym])
            say("  %-6s RVOL %6.2fx  %-5s range  %-5s  daily bias %-8s %s%s" % (
                sym, c["rvol"], "green" if c.get("green") else "red", "FOCUS" if sym in focus else "watch",
                info[sym]["bias"]["bias"], "SHORT (paper) %s: " % gr[0] if side == "short" else "", E.clip(gr[1], 90)))
        if not watch:
            say("Nothing in play for the models today.")
        elif focus_n:
            fl = focus_list
            say("Focus: %s (TJR D29: one chart; D4: two at most, never thirty). The others are watched and journaled, "
                "no tickets." % ((", ".join(fl) + (": the only stock that can get a ticket today" if len(fl) == 1 else
                                                   ": the only stocks that can get a ticket today")) if fl else
                                 "none: no stock in play has a clear daily bias, so no tickets today"))
        stories = [focus_story(sym, info[sym]) for sym in focus_list] if focus_n else []
        for t_ in stories:
            say("  story  " + t_)
        if stories:
            notify("NASDAQ FOCUS", " ".join(stories) + " The setups come only from this story: wait for it.", False)
        chart_syms = (focus_list if focus_n else watch)[:3]
        for sym in chart_syms:
            say("  chart %-6s %s" % (sym, E.chart_url(sym)))
            say("         the three panes (ICT: daily, 1H, 15m): %s  %s  %s" % (
                E.chart_url(sym, "D"), E.chart_url(sym, "60"), E.chart_url(sym, "15")))
        if chart_syms:
            news_t = N.pine_times(v)
            say("  (1-minute candles on TradingView. Add nasdaq-playbook/guide.pine once and the guide's windows, "
                "opens, levels and gaps are drawn on them. Its News times box for today: %s)" % (
                    news_t or "leave it empty, no Red or Orange release today"))
            if N.pine_early_close(day):
                say("  (Early close box: %s)" % N.pine_early_close(day))

        # 5. every bar until flat_by: the models, the tickets, their events
        step = 1 if (live or os.path.isdir(os.path.join(a.offline, "1m"))) else 5
        bars1, idx_bars = {}, {}
        if a.offline and step == 1:                        # a saved day with 1-minute bars: replay it minute by minute
            for sym in watch:
                pth = S.find_file(a.offline, "1m", sym)
                bars1[sym] = S.read_bars(pth)[0] if pth else []
            for s_ in ("QQQ", "SPY"):
                pth = S.find_file(a.offline, "index", s_)
                if pth:
                    idx_bars[s_] = S.read_bars(pth)[0]
        seen, tickets = {}, []
        ideas, again = {}, set()
        trades = a.trades or int(cfg.get("trades_per_day") or 1)
        cap = int(cfg.get("max_trades_per_day") or 3)
        daily_risk, daily_why = daily_cap(cfg)
        stopped_day = None
        said = set()
        down_since = None
        act_done, act_at = set(), None          # the release minutes whose numbers are in (or no longer awaited)
        heard = set((r["time"], r["title"]) for r in v["readings"] if r.get("actual") is not None)
        # the news all session: the Fed's RSS every FED_EVERY minutes, the focus stocks' own news every NEWS_EVERY
        wait = int(cfg.get("news_wait_min") or N.DEFAULTS["news_wait_min"])
        close_hm = close_et.strftime("%H:%M")
        fed_seen = set(fed_key(h) for h in O._read(O.OFFICIAL).get("headlines") or [])
        fed_at = news_at = None
        news_seen, stock_wait, news_first = set(), {}, True
        news_fetch = NW.Fetcher(cfg=cfg) if live else None
        say("%s  watching %d stocks %s until %s; tickets until %s." % (
            stamp(clock.now()), len(watch), "every minute" if step == 1 else "every 5 minutes (a replay of 5-minute bars)",
            at(E.et_to_utc(flat_et)), at(E.et_to_utc(cutoff_et))))
        k = int((E.to_et(clock.now()) - open_et).total_seconds() // (60 * step)) + 1
        while watch:
            bound = open_et + datetime.timedelta(minutes=step * k)
            if bound > flat_et + datetime.timedelta(minutes=step) or bound > close_et:
                break
            if bound > cutoff_et and not any(t.status() in (None, "open", "pending") for t in tickets):
                break
            clock.until(E.et_to_utc(bound) + datetime.timedelta(seconds=SETTLE))
            now = clock.now()
            if live:
                n1 = int((E.to_et(now) - open_et).total_seconds() // 60) + 3
                err, r = None, None
                try:
                    r = E.chart_many(watch + ["QQQ", "SPY"], "1m", max(5, n1))
                except E.USDataError as e:
                    err = str(e)
                if r is None or not r["ok"]:
                    down_since = down_since or now
                    if (now - down_since).total_seconds() >= DOWN_MINUTES * 60 and "down" not in said:
                        said.add("down")
                        msg = ("No market data since %s: the models cannot see the prices, so no ticket and no alert "
                               "can come. Check the Mac's internet connection; day.py keeps trying every minute.%s"
                               % (stamp(down_since), " A live ticket's bracket stop and take-profit still work at "
                                  "your broker." if any(t.status() in (None, "open", "pending") for t in tickets)
                                  else ""))
                        say("%s  NO CONNECTION: %s" % (stamp(now), msg))
                        notify("NASDAQ NO CONNECTION", msg, True)
                    say("%s  note: no bars this minute (%s)" % (stamp(now), err or "nothing came back"))
                    k += 1
                    continue
                if down_since is not None:
                    say("%s  the connection is back." % stamp(now))
                    if "down" in said:
                        said.discard("down")
                        notify("NASDAQ connection back", "Market data is back at %s." % stamp(now), False)
                    down_since = None
                for s_, ser in r["ok"].items():
                    (idx_bars if s_ in ("QQQ", "SPY") else bars1)[s_] = ser["bars"]
                late_by = lateness(r["ok"], min(now, E.et_to_utc(close_et)))   # after the close: no new bars
                if late_by >= LATE_SECONDS and "late" not in said:
                    said.add("late")
                    msg = ("The prices are %d minutes late, so every setup would reach you after its 5-minute heads-up "
                           "and be skipped as LATE. TradingView sends US stocks in real time without a login: check "
                           "the Mac's internet connection and run  python3 nasdaq-data/us_data.py status"
                           % (late_by // 60))
                    say("%s  DATA LATE: %s" % (stamp(now), msg))
                    notify("NASDAQ DATA %d MIN LATE" % (late_by // 60), msg, True)
            if live:
                now_hm = E.to_et(now).strftime("%H:%M")
                due = O.due(N.release_times(v), now_hm, act_done)
                if due and (act_at is None or (now - act_at).total_seconds() >= 55):
                    act_at = now
                    rs, err = O.refresh_actuals(day, now)
                    if err and "actuals" not in said:
                        said.add("actuals")
                        say("%s  note: %s" % (stamp(now), err))
                    N.with_readings(v, rs)
                    if vm is not v:
                        N.with_readings(vm, rs)
                    new = [r for r in v["readings"] if r.get("actual") is not None and (r["time"], r["title"])
                           not in heard]
                    for r in new:
                        heard.add((r["time"], r["title"]))
                        say("%s  released: %s (TJR D19's fraction rule)" % (stamp(now), O.reading_text(r)))
                    ln = O.fraction_line(v["fraction"])
                    if new and ln:
                        say("%s  the news: %s." % (stamp(now), ln))
                    for t in due:
                        late = (datetime.datetime.combine(day, datetime.datetime.strptime(now_hm, "%H:%M").time()) -
                                datetime.datetime.combine(day, datetime.datetime.strptime(t, "%H:%M").time()))
                        if any(r["time"] == t and r.get("actual") is not None for r in rs) or \
                                late.total_seconds() >= O.WAIT_ACTUAL_MIN * 60:
                            act_done.add(t)
            if live and (power["at"] is None or (now - power["at"]).total_seconds() >= POWER_EVERY * 60 - 5):
                power_check(now, "During the session:")
            if live and (fed_at is None or (now - fed_at).total_seconds() >= FED_EVERY * 60 - 5):
                fed_at = now
                got, err = fed_update(v, day, fed_seen, wait, close_hm)
                if err and "fedrss" not in said:
                    said.add("fedrss")
                    say("%s  note: %s (the last copy still applies)" % (stamp(now), err))
                for h, red, bo in got:
                    t = datetime.datetime.strptime(h["utc"], "%Y-%m-%dT%H:%M:%SZ")
                    if red:
                        msg = ("The Fed at %s: %s (%s). %s" % (
                            at(t), h.get("title"), h.get("category") or "", "No new entry until %s (TJR D19: wait %d "
                            "minutes; price action over the headline). An unfilled limit: cancel it." % (
                                N._at(day, bo[1]), wait) if bo else "Outside the session: no blackout."))
                        say("%s  FED NEWS  %s" % (stamp(now), msg))
                        notify("NASDAQ FED NEWS", msg, True, click=h.get("link"))
                    else:
                        say("%s  the Fed: %s (%s) at %s." % (stamp(now), h.get("title"), h.get("category") or "",
                                                             at(t)))
            news_syms = sorted(set(focus) | set(t.s["symbol"] for t in tickets
                                                if t.status() in (None, "open", "pending")))
            if live and news_syms and (news_at is None or (now - news_at).total_seconds() >= NEWS_EVERY * 60 - 5):
                news_at = now
                items, errs = stock_news(news_syms, now, news_seen, news_fetch, 18 if news_first else 1)
                news_first = news_first and bool(errs)      # until one read works: last night's news too
                for e in errs:
                    key = "news:" + e.split(":")[0]
                    if key not in said:
                        said.add(key)
                        say("%s  note: %s" % (stamp(now), e))
                for it in items:
                    t = NW.naive(it["time"])
                    t_hm = E.to_et(t).strftime("%H:%M")
                    who = ",".join(it["touches"])
                    head = "%s %s: %s (%s, %s)" % ("!" if it["important"] else " ", who, it["title"], it["source"],
                                                   at(t))
                    if not it["important"]:
                        say("%s  news  %s" % (stamp(now), head.strip()))
                        continue
                    msg = "%s: %s (%s, %s)." % (who, it["title"], it["source"], at(t))
                    if E.to_et(t).date() == day and "09:30" <= t_hm < close_hm:
                        end = E.to_et(t) + datetime.timedelta(minutes=wait)
                        why = ("its own news at %s: %s; wait %d minutes, price action over the headline (TJR D19)"
                               % (N._at(day, t_hm), E.clip(it["title"], 80), wait))
                        for sym_ in it["touches"]:
                            stock_wait[sym_] = (end.strftime("%H:%M"), why)
                        msg += " No new ticket on %s until %s (TJR D19: wait %d minutes)." % (
                            who, N._at(day, end.strftime("%H:%M")), wait)
                        if any(t_.s["symbol"] in it["touches"] and t_.status() in (None, "open", "pending")
                               for t_ in tickets):
                            msg += " Your ticket on it: check the chart; an unfilled limit can be cancelled."
                    else:
                        msg += " Before the open: the catalyst (a headline is a lead, not a fact)."
                    say("%s  NEWS  %s" % (stamp(now), msg))
                    notify("NASDAQ NEWS %s" % who, msg, False, click=it.get("link"))
            src = bars1 if step == 1 else intraday
            index = {}
            for s_ in ("QQQ", "SPY"):
                if s_ in idx_bars:
                    index[s_] = M.session_bars(P.closed_only(idx_bars[s_], now, 60 * step), day, step)
            if "index_corr_10" not in mkt and bound.strftime("%H:%M") >= "10:00":
                corr = M.index_corr_10(index, step)
                if corr is not None:
                    mkt["index_corr_10"] = corr
                    if corr < float(st["min_index_corr"]):
                        say("%s  QQQ and SPY moved apart into 10:00 New York (correlation %.2f): Powell's red flag, "
                            "no more AM setups today; an open position goes to breakeven, an unfilled limit is "
                            "cancelled." % (stamp(now), corr))
                        for t in tickets:
                            if t.status() in (None, "open", "pending") and t.s["confirm_hm"] < "10:00":
                                t.s["be_at_i"] = int(30 / step)
            entries_open = bound <= cutoff_et and not study
            ctx, fresh = {}, []
            for sym in watch:
                bars = M.session_bars(P.closed_only(src.get(sym) or [], now, 60 * step), day, step)
                if len(bars) < 3:
                    continue
                inf = info[sym]
                c = M.context(sym, day, bars, inf["daily"], step, index=index, index_sym=inf["index_sym"], news=vm,
                              mkt=mkt, catalyst=inf["catalyst"], bias_=inf["bias"], day_map=inf["map"])
                ctx[sym] = (c, bars)
                if bound > cutoff_et:
                    continue
                for s in M.scan(c, st, models) + short_setups(sym, inf, day, bars, step, index, vm, mkt, st, models):
                    kk = skey(s)
                    if kk in seen or kk in again:
                        continue
                    ik = M.idea(s)
                    if ideas.get(ik) == "valid" or (ideas.get(ik) == "invalid" and s["why_not"]):
                        again.add(kk)                       # the same trade found again a bar later
                        continue
                    ideas[ik] = "invalid" if s["why_not"] else "valid"
                    s = dict(s, focus=sym in focus)
                    s.setdefault("session", "AM" if s["confirm_hm"] < "12:00" else "PM")
                    seen[kk] = s
                    log["setups"] += 1
                    if s["why_not"]:
                        say("%s  . %-6s %s: %s: %s" % (stamp(now), sym, s["name"], s["variant"], s["why_not"]))
                        continue
                    log["valid"] += 1
                    fresh.append((s, len(bars)))
            # the best grade first (A+, A, B, C), then the better reward to risk
            fresh.sort(key=lambda x: (M.GRADES.index(x[0]["grade"]) if x[0]["grade"] in M.GRADES else 9,
                                      -(x[0]["rr"] or 0)))
            for s, n_closed in fresh:
                sym, kk = s["symbol"], skey(s)
                lead = max(1, int(round(float(st["lead_min"]) / step)))
                live_i = max(s["live_i"], n_closed + lead)
                line = "%s %s: %s: entry %s, stop %s, target %s (1:%.1f), grade %s" % (
                    sym, s["name"], s["variant"], E.px(s["entry"]), E.px(s["stop"]), E.px(s["target"]),
                    s["rr"], s["grade"])
                if study:
                    log["study"] += 1
                    say("%s  STUDY  %s. Journaled, no ticket (%s)." % (stamp(now), line, E.clip("; ".join(
                        v["reasons"]), 80) or "study mode"))
                    continue
                why = None
                m = s["model"]
                # a real-money long counts only the trades you can place: a paper short never blocks it
                real_long = real_of(m) and s.get("side") != "short"
                dc = day_counts(tickets, now, real_long)
                open_t, filled, losses, am_won, used = dc["open"], dc["filled"], dc["losses"], dc["am_won"], dc["used"]
                week_n = (week_long if real_long else week_before) + len(filled)
                learning_cap = LEARNING_WEEK.get(m) if not gates[m]["open"] else None
                model_week = JR.week_trades(J, day, m, side="long" if real_long else None) + sum(
                    1 for t in filled if t.s["model"] == m)
                if not entries_open:
                    why = "past the last entry time"
                elif stopped_day and not real_long:     # a real long: the two losses are counted below, its own
                    why = stopped_day
                elif open_t:
                    why = "a ticket is still live (%s): one trade at a time" % open_t[0].s["symbol"]
                elif len(filled) >= trades and not (
                        s.get("double_tap") and filled and filled[-1].s["model"] == "powell10" and
                        filled[-1].s["symbol"] == sym and filled[-1].status() == "loss" and len(filled) == trades):
                    # Powell's Double-Tap is the same idea's second and last entry (never flip the bias): it may
                    # follow the stopped first tap; the two-losses rule still ends the day after it
                    why = "%d trade%s today already (trades_per_day; TJR D21: 1 a day)" % (
                        len(filled), "" if len(filled) == 1 else "s")
                elif len(dc["pool"]) >= cap:
                    why = "%d tickets today: max_trades_per_day" % len(dc["pool"])
                elif week_cap and week_n >= week_cap:
                    why = ("%d trades this week: max_trades_per_week (Powell trades about 3 a week; TJR D44: the best "
                           "traders take most days off)" % week_n)
                elif learning_cap and model_week >= learning_cap:
                    why = ("%s has had its %d trade%s this week: ICT's one a week while a model is learning (Ep1)"
                           % (M.NAMES[m], model_week, "" if model_week == 1 else "s"))
                elif len(losses) >= 2:
                    why = "two losses today: done for the day (Werlein, Powell)"
                elif dc["cooling"]:
                    why = "the 3-minute cooling-off after a trade (Werlein)"
                elif not s["focus"]:
                    why = "not one of today's focus stocks (TJR D29: the single-chart rule)"
                elif not M.grade_ok(s["grade"], st.get("min_grade")):
                    why = "grade %s, under your min_grade %s" % (s["grade"], st.get("min_grade"))
                elif daily_risk and used >= daily_risk - 0.5:
                    why = "the day's risk is used up (%s of %s: %s)" % (E.money(used), E.money(daily_risk), daily_why)
                elif live_i > s["expire_i"]:
                    why = "no time left to give you the 5-minute heads-up before it expires"
                elif sym in halted:
                    why = "%s is halted" % sym
                elif sym in stock_wait and E.to_et(now).strftime("%H:%M") < stock_wait[sym][0]:
                    why = stock_wait[sym][1]
                if why:
                    log["skipped"].append(sym)
                    say("%s  SETUP  %s. No ticket: %s." % (stamp(now), line, why))
                    continue
                s = dict(s, live_i=live_i, notes=list(s.get("notes") or []))
                s["live_hm"] = (open_et + datetime.timedelta(minutes=step * live_i)).strftime("%H:%M")
                pm = s["confirm_hm"] >= "12:00"
                real = real_long and not (pm and am_won) and not (rest_kind == "am" and not pm) and not (
                    (m, s.get("variant")) == JR.MECHANICAL and not mech_ok)
                # your total drawdown (max_drawdown_usd): today's real tickets share what is left under it
                dd_left, dd_paper = drawdown_left(dd, tickets) if real else (None, "")
                real = real and not dd_paper
                s["real"] = bool(real)
                seen[kk] = s
                tr = JR.ticket_risk(cfg, m, J, v, day, s["size"], s.get("notes"), dc["rs"], real)
                factor, max_loss = tr["factor"], tr["max_loss"]
                how = JR.risk_text(tr)
                if daily_risk and used + max_loss > daily_risk:
                    max_loss = round(daily_risk - used, 2)
                    how += ", cut to %s: what is left of the day's %s (TJR D29: tickets share one day's risk)" % (
                        E.money(max_loss), E.money(daily_risk))
                if dd_left is not None and max_loss > dd_left:
                    max_loss = dd_left
                    how += (", cut to %s: what is left under your max_drawdown_usd %s (%s lost from your peak; "
                            "today's real tickets share it)" % (E.money(max_loss), E.money(dd["limit"]),
                                                                 E.money(dd["drawdown"])))
                how += dd_paper
                say("%s  SETUP  %s. Building the ticket..." % (stamp(now), line))
                if s.get("side") == "short":
                    ok, text, o = short_ticket(s, cfg, max_loss, st)
                else:
                    ok, text, o = model_ticket(s, st, cfg, td, max_loss, daily_risk, real, now_text())
                if not ok:
                    log["skipped"].append(sym)
                    say("%s: %s. Next setup." % (sym, text))
                    continue
                t = Ticket(s, int(o["qty"]), o, real, factor,
                           float((o.get("plan") or {}).get("max_loss") or max_loss))
                how += budget_note(s, o, cfg, max_loss)
                tickets.append(t)
                log["tickets"].append("%s %s" % (sym, s["name"]))
                rec = ("paper shorts: " + JR.stats(JR.record(J, m, side="short"))) if s.get("side") == "short" \
                    else JR.stats(JR.record(J, m))
                msg = ticket_text(s, o, st, day, how, rec, (len(dc["pool"]) + 1, cap, week_n + 1, week_cap))
                if live:
                    msg += spread_note(s, st)
                chart = E.chart_url(sym)
                say("TICKET  " + msg + ("" if real else " PAPER: do not place it.") +
                    " Chart: %s (guide.pine Ticket box: %s)" % (chart, E.pine_ticket(
                        s["entry"], s["stop"], s["target"], s.get("tp1"), s.get("tp2"))))
                notify("NASDAQ TICKET %s" % sym, msg + (" Your call: place it in your broker app or skip it. "
                                                        "Not financial advice." if real else
                                                        " PAPER: do not place it."), True, click=chart)
            for t in tickets:
                cb = ctx.get(t.s["symbol"])
                if not cb:
                    continue
                c, bars = cb
                res, evs = M.walk(t.s, bars, st, M.flat_index(c, st), M.index_bars(c))
                t.res = M.with_order_fee(res, st, t.qty, abs(t.s["stop"] - t.s["entry"]))   # R after the fee
                for e in evs:
                    name = e["kind"]
                    key = "%s@%s" % (name, e.get("stop")) if name in ("trail", "trail-ob") else name
                    if key in t.rung:
                        continue
                    t.rung.add(key)
                    title, body, urgent = M.event_text(t.s, e, t.qty, day, st)
                    say("%s  ALERT  %s" % (stamp(now), body))
                    notify("NASDAQ %s" % title, body + ("" if t.real else " (paper)"), urgent,
                           click=E.chart_url(t.s["symbol"]))
                    if name in ("stop", "be", "target", "time", "flat", "invalid"):
                        t.cool_until = now + datetime.timedelta(minutes=3)
                if t.status() == "loss" and sum(1 for x in tickets if x.status() == "loss") >= 2:
                    stopped_day = "two losses today: done for the day (Werlein, Powell)"
            k += 1

        # 6. after the close: every setup played out and journaled
        if not a.no_journal and watch:
            clock.until(E.et_to_utc(close_et) + datetime.timedelta(minutes=RECORD_AFTER))
            now = clock.now()
            if live:
                try:
                    r = E.chart_many(watch + ["QQQ", "SPY"], "1m", 420)
                    for s_, ser in r["ok"].items():
                        (idx_bars if s_ in ("QQQ", "SPY") else bars1)[s_] = ser["bars"]
                except E.USDataError as e:
                    say("note: the day's last bars were not read (%s)" % e)
            src = bars1 if step == 1 else intraday
            index = dict((s_, M.session_bars(b, day, step)) for s_, b in idx_bars.items())
            by_key = dict((t.key, t) for t in tickets)
            rows_j = []
            for sym in watch:
                bars = M.session_bars(P.closed_only(src.get(sym) or [], now, 60 * step), day, step)
                if len(bars) < 3:
                    continue
                inf = info[sym]
                c = M.context(sym, day, bars, inf["daily"], step, index=index, index_sym=inf["index_sym"], news=vm,
                              mkt=mkt, catalyst=inf["catalyst"], bias_=inf["bias"], day_map=inf["map"])
                found, by_idea = {}, {}
                for s in M.scan(c, st, models) + short_setups(sym, inf, day, bars, step, index, vm, mkt, st, models):
                    s = dict(s, focus=sym in focus)
                    s.setdefault("session", "AM" if s["confirm_hm"] < "12:00" else "PM")
                    found[skey(s)] = s
                    by_idea[M.idea(s)] = skey(s)
                live_seen = sorted(((kk, s) for kk, s in seen.items() if s["symbol"] == sym),
                                   key=lambda x: (x[0] not in by_key, bool(x[1]["why_not"]), x[1]["confirm_i"]))
                kept = set()
                for kk, s in live_seen:                     # what you were told live wins: one row per trade idea
                    ik = M.idea(s)
                    if ik in kept:
                        continue
                    kept.add(ik)
                    old_k = by_idea.get(ik)
                    if old_k and old_k != kk:
                        found.pop(old_k, None)
                    found[kk] = s
                for kk, s in sorted(found.items(), key=lambda x: x[1]["confirm_i"]):
                    t = by_key.get(kk)
                    s = t.s if t else s
                    res = M.walk(s, bars, st, M.flat_index(c, st), M.index_bars(c))[0]
                    # R after the fee per order: a ticket's own shares, else the shares its ticket would have had
                    real = bool(real_of(s["model"])) and s.get("side") != "short" and not study
                    before = [x.res["R"] for x in tickets if x.status() in JR.FILLED and x.res.get("R") is not None
                              and (x.res.get("exit_hm") or "") <= s["confirm_hm"]
                              and not (real and x.s.get("side") == "short")]
                    res = sized_result(s, res, st, cfg, J, v, day, t.qty if t else None, real, before)
                    rows_j.append(JR.row(s, res, ticketed=bool(t), study=study,
                                         size=round(t.factor, 3) if t else None))
            J = JR.load(a.models_journal)
            new = JR.add(J, rows_j)
            JR.store(J, a.models_journal)
            done = [x for x in rows_j if not x["why_not"] and (x.get("result") or {}).get("status") in JR.FILLED]
            summary_bits.append("Models today: %d setups (%d passed the rules), %d played out to a fill%s" % (
                len(rows_j), sum(1 for x in rows_j if not x["why_not"]), len(done),
                (", average %+.2fR after costs" % (sum(x["result"]["R"] for x in done) / len(done))) if done else ""))
            story = JR.day_story(rows_j)
            if story:
                say(story)
                summary_bits.append(story)
            mine = [x for x in rows_j if x["ticketed"]]
            if mine:
                summary_bits.append("Your ticket%s: %s" % ("s" if len(mine) > 1 else "", ", ".join(
                    "%s %s %s" % (x["symbol"], x["name"], ("%s %+.2fR" % (x["result"]["status"], x["result"]["R"]))
                                  if (x.get("result") or {}).get("status") in JR.FILLED else
                                  (x.get("result") or {}).get("status") or "-") for x in mine)))
            for m in models:
                summary_bits.append("%s: %s" % (M.NAMES[m], JR.stats(JR.record(J, m))))
            sh = JR.shorts_text(J)
            if sh:
                summary_bits.append(sh)
            wk = JR.week_trades(J, day + datetime.timedelta(days=1))
            wk_short = wk - JR.week_trades(J, day + datetime.timedelta(days=1), side="long")
            summary_bits.append("This week: %d filled ticket%s%s%s" % (
                wk, "" if wk == 1 else "s", " of %d" % week_cap if week_cap else "",
                " (%d a paper short: never counted against a real-money long)" % wk_short if wk_short else ""))
            say("Journaled %d setups (%d new) in %s. The weekly review: python3 nasdaq-data/journal.py week."
                % (len(rows_j), new, a.models_journal))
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
    ap = argparse.ArgumentParser(description="The whole US trading day in one command, the study guide's four setups "
                                             "only (never places orders).")
    ap.add_argument("--models", help="the models to run, comma separated: %s (default: all, or the config's "
                                     "\"models\")" % ",".join(M.MODELS))
    ap.add_argument("--study", action="store_true", help="journal every setup, no tickets, whatever the calendar says")
    ap.add_argument("--watch", type=int, help="stocks in play the models watch (default: watch_n, 20)")
    ap.add_argument("--watch-rvol", type=float, help="the opening-range RVOL a stock needs to be watched (default 1.5)")
    ap.add_argument("--models-journal", default=JR.JOURNAL)
    ap.add_argument("--trades", type=int, help="filled trades a day (default: trades_per_day, else 1)")
    ap.add_argument("--limit", type=int, default=P.POOL, help="the market: the N most traded stocks (default: all, "
                                                             "%d)" % P.POOL)
    ap.add_argument("--config", default=E.CONFIG)
    ap.add_argument("--no-journal", "--no-paper", dest="no_journal", action="store_true",
                    help="do not journal the day after the close")
    ap.add_argument("--offline", metavar="DIR", help="replay a saved day (tests): DIR/5m and DIR/1d chart files")
    ap.add_argument("--now", help='start the clock here for a replay: "2026-12-07 09:20" (New York) or '
                                  '"2026-12-07 16:20 Cairo"')
    ap.add_argument("--notify", action="store_true", help="with --offline: push the notifications anyway")
    ap.add_argument("--no-archive", action="store_true", help="do not keep the week's candles after the close "
                                                              "(%s)" % ARCHIVE)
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
    try:
        start = E.parse_clock(a.now) if a.now else None
    except ValueError as e:
        say("--now %s" % e)
        return 2
    clock = Clock(start)
    live = not a.offline
    now_text = (lambda: E.to_et(clock.now()).strftime("%Y-%m-%d %H:%M")) if a.now else (lambda: None)

    def notify(title, body, urgent=False, click=None):
        if a.offline and not a.notify:
            return
        _, errs = E.notify(title, body, cfg, urgent=urgent, click=click)
        for e in errs:
            say("note: " + e)

    code = models_day(a, cfg, clock, live, now_text, notify, td)
    if code == 0 and live and not a.no_archive and cfg.get("keep_candles", True):
        try:
            keep_candles(E.to_et(clock.now()).date(), a.config)
        except (OSError, ValueError, E.USDataError) as e:
            say("note: the week's candles were not kept (%s)" % e)
    return code


if __name__ == "__main__":
    sys.exit(main())
