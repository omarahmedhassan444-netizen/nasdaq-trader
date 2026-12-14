#!/usr/bin/env python3
"""The setup journal, the risk ladder and the per-model edge gate.

    python3 nasdaq-data/journal.py                 # the last 20 setups and each model's record
    python3 nasdaq-data/journal.py week            # this week's review (ICT Ep18, TJR D42/D46, Werlein's Sunday stats)
    python3 nasdaq-data/journal.py gate            # each model's paper record, whether it may go real, the pace
    python3 nasdaq-data/journal.py rules           # what each rule saved or cost: the setups it alone stopped
    python3 nasdaq-data/journal.py ladder          # today's risk: the drawdown ladder and the day's caps
    python3 nasdaq-data/journal.py rate 8 --note "followed every rule; skipped two C setups"
    python3 nasdaq-data/journal.py note --emotion calm --cause "-" --improve "wait for the 5-minute close"

Every setup the models find goes in trader-us/journal-models.json, the ones you were sent as a
ticket and the ones that failed a rule or came on a study day (TJR D45, Werlein: log the skipped
setups too). A trade you log yourself (nasdaq-journal: tradelog.py log) becomes its setup's result,
with the models' playback kept beside it ("played"), so the ladder, the caps, the gate and the
reviews count what you actually did. Each one is played out on the day's bars after the close (models.simulate) with the
measures ICT Ep4 asks for: the minutes from the structure shift to the fill, the fill's clock
time, how long it ran, the most it went against you before it paid (in R), and whether it
reached the internal (TP1) and external (target) liquidity.

The risk ladder (the guide's drawdown rules, on your max_loss_per_trade_usd):
  - after a losing ticket, half risk until half of that loss is won back;
  - after two losses in a row, a quarter (three straight losses then cost 1.75x, not 3x);
  - two losing tickets in a day end the day (Werlein, Powell: stop after two losses);
  - trades_per_day tickets a day (1: TJR D21, D29), and when the AM won, the PM is paper only
    (Caleb in ICT Ep39: demo the PM if the AM won); 3 minutes between trades (Werlein);
  - max_trades_per_week filled trades a week (3: Powell trades about 3 a week; TJR D44: the best
    traders take most days off);
  - three winning tickets in a row: a warning, never more size (TJR D25, Werlein: winning
    streaks are the danger zone);
  - real money goes back to paper after heavy losses (TJR D27): two real losses in a row, or 3R
    lost on real tickets in the last 5 sessions; it comes back when 5 paper tickets after that
    add up to more than zero;
  - your own total-drawdown stop (max_drawdown_usd, off at 0; stricter than the guide, which sets
    none): once your real-money P&L in dollars is that far under its peak, real money stays off
    until you review your trades and set drawdown_from (YYYY-MM-DD) to start the count again;
    before that, what is left caps a real-money day's risk (drawdown).
The guide's risk ("guide_risk", on unless the config says false): a ticket risks your
max_loss_per_trade_usd but never more than the guide allows for its model (ICT 1% of the budget,
TJR 3%, Werlein 2%, Powell 1%; a model's first 30 real trades less: ICT 0.5%, TJR 1%, Werlein 0.5%,
Powell 0.5%), and a day risks at most 3% of the budget (TJR D13) and your max_daily_loss_usd.
The edge gate: a model's tickets stay PAPER until its own record has 30 filled trades over 10
sessions and its average R after costs is positive by more than one standard error; ICT's also needs 6
profitable paper months in a row (Ep13) and TJR's 3 in a row averaging over +10R a month (D27).
Not financial advice.
"""

import argparse
import collections
import datetime
import math
import os
import statistics
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import us_data as U  # noqa: E402

JOURNAL = os.path.join(U.WORK, "journal-models.json")
MIN_TRADES = 30
MIN_DAYS = 10
FILLED = ("win", "loss", "be", "tp1 + be", "flat", "time", "invalid")


def load(path=JOURNAL):
    doc = U.read_json(path, {}) or {}
    doc.setdefault("setups", [])
    doc.setdefault("ratings", [])
    doc.setdefault("notes", [])
    return doc


def store(doc, path=JOURNAL):
    doc["created_by"] = "nasdaq-data journal.py"
    doc["note"] = ("Every setup the models found, ticketed or not, played out on the day's bars (paper). "
                   "R is after costs. Not financial advice.")
    U.write_json(path, doc)


def key(s):
    k = "%s|%s|%s|%s" % (s["date"], s["symbol"], s["model"], s.get("confirm_hm"))
    return k + "|short" if s.get("side") == "short" else k


def add(doc, setups):
    """Add or update setups (by date, symbol, model and confirm time). -> how many were new. A setup you logged
    your own fills for (nasdaq-journal: "yours") keeps them as its result; the models' playback goes to
    "played"."""
    have = dict((key(s), k) for k, s in enumerate(doc["setups"]))
    new = 0
    for s in setups:
        k = key(s)
        if k in have:
            old = doc["setups"][have[k]]
            if old.get("yours") and "result" in s:
                s = dict(s)
                old["played"] = s.pop("result")
                s["ticketed"] = True
            old.update(s)
        else:
            doc["setups"].append(s)
            have[k] = len(doc["setups"]) - 1
            new += 1
    return new


def row(s, res=None, ticketed=False, study=False, size=None):
    """The journal's copy of a setup (models.make) and its played-out result (models.simulate)."""
    keep = ("date", "symbol", "model", "name", "variant", "confirm_hm", "live_hm", "expire_hm", "entry", "stop", "tp1",
            "tp2", "target", "risk", "rr", "rr_tp1", "rr_tp2", "grade", "extras", "setup", "confluences", "why_not",
            "tp1_label", "tp2_label", "target_label", "notes", "session", "focus", "real", "side", "pivot", "fails")
    out = dict((k, s.get(k)) for k in keep)
    out["ticketed"] = bool(ticketed)
    out["study"] = bool(study)
    if size is not None:
        out["size"] = size
    if res:
        out["result"] = dict((k, res.get(k)) for k in ("status", "R", "tp1_hit", "tp2_hit", "mae_r", "wait_min",
                                                        "held_min", "reason", "fill_hm", "exit_hm", "exit", "breakaway",
                                                        "hindsight_r"))
        if res.get("fee_r") is not None:        # R is after the broker's fee per order on these shares (day.py)
            out["result"].update(fee_r=res["fee_r"], qty=res.get("qty"))
    return out


# ---------------------------------------------------------------- the ladder and the day's caps

def on_side(s, side):
    """side None: any; "long": not a paper short (the trades you can place); "short": the paper shorts."""
    return side is None or (s.get("side") == "short") == (side == "short")


def tickets(doc, before=None, side=None):
    """Ticketed setups with a played-out result, oldest first (before: only earlier dates; side: on_side)."""
    out = [s for s in doc["setups"] if s.get("ticketed") and (s.get("result") or {}).get("status")
           and on_side(s, side)]
    if before:
        out = [s for s in out if s["date"] < before]
    return sorted(out, key=lambda s: (s["date"], s.get("confirm_hm") or ""))


def ladder(doc, day=None, today=(), side=None):
    """The drawdown ladder (ICT Ep41) from your ticketed trades, trade by trade: tickets before `day` (all of
    them without one), then `today`, the R of the day's own filled tickets so far, oldest first.
    side "long": the paper shorts left out (a real-money ticket's ladder). -> {"factor", "why", "streak"}"""
    rs = [s["result"]["R"] for s in tickets(doc, before=day.isoformat() if day else None, side=side)
          if s["result"]["status"] in FILLED and s["result"].get("R") is not None]
    rs += [r for r in today if r is not None]
    streak = 0
    for r in reversed(rs):
        if r < 0:
            streak += 1
        else:
            break
    if streak >= 2:
        return {"factor": 0.25, "streak": streak,
                "why": "%d losses in a row: a quarter of your risk until you win again (the drawdown ladder)" % streak}
    # the last loss and what came after it
    last = None
    for k in range(len(rs) - 1, -1, -1):
        if rs[k] < 0:
            last = k
            break
    if last is None:
        return {"factor": 1.0, "streak": 0, "why": "no open drawdown: full risk"}
    back = sum(rs[last + 1:])
    need = 0.5 * abs(rs[last])
    if back >= need:
        return {"factor": 1.0, "streak": streak, "why": "half of the last loss is won back: full risk"}
    return {"factor": 0.5, "streak": streak,
            "why": "after a loss of %.2fR: half risk until %.2fR is won back (%.2fR so far)" % (rs[last], need, back)}


def day_state(doc, day, side=None):
    """Today's tickets so far: count, losses, and whether the AM won (for the PM rule); side: on_side."""
    iso = day.isoformat()
    t = [s for s in doc["setups"] if s.get("ticketed") and s["date"] == iso and on_side(s, side)]
    losses = [s for s in t if (s.get("result") or {}).get("status") == "loss"]
    am_won = any((s.get("result") or {}).get("R", 0) > 0 and (s.get("confirm_hm") or "") < "12:00" for s in t)
    return {"tickets": len(t), "losses": len(losses), "am_won": am_won}


def week_trades(doc, day, model=None, side=None):
    """Filled tickets in `day`'s Monday-to-Friday week before `day` (the weekly cap adds today's own);
    model: only that model's; side "long": the paper shorts left out (a real-money ticket's cap)."""
    mon = (day - datetime.timedelta(days=day.weekday())).isoformat()
    return sum(1 for s in tickets(doc, side=side) if mon <= s["date"] < day.isoformat() and s["result"]["status"] in FILLED
               and (model is None or s["model"] == model))


def real_trades(doc, model):
    """A model's filled real-money tickets (its first ones start at the guide's learning size)."""
    return sum(1 for s in tickets(doc) if s["model"] == model and s.get("real") and s["result"]["status"] in FILLED)


# the guide's risk (day.py and nasdaq-budget's size.py both read it)
GUIDE_RISK = {"ict2022": (0.5, 1.0), "tjr": (1.0, 3.0), "werlein": (0.5, 2.0), "powell10": (0.5, 1.0)}
GUIDE_WHY = {"ict2022": "ICT: 0.25-0.5% while developing, 1% max (Ep7, Ep41)",
             "tjr": "TJR: 1% going live (D27), 1-3% max (D13, D46)",
             "werlein": "Werlein: $5-$10 to start, 1-2% max",
             "powell10": "Powell gives no number: the guide's standard, ICT's 0.5% / 1%"}
GUIDE_DAILY_PCT = 3.0       # TJR D13: a 1-3% daily risk cap
LEARNING_WEEK = {"ict2022": 1}   # ICT: one trade a week while a model is learning (the guide's overview; Ep1)
LEARN_TRADES = 30           # real filled trades of a model before its full size


def per_trade(cfg, model, real, doc):
    """The most one ticket of `model` may lose, before the ladder and the day's size factors.
    -> (dollars, why)"""
    ml = float(cfg.get("max_loss_per_trade_usd") or 0)
    bud = float(cfg.get("budget") or 0)
    if not cfg.get("guide_risk", True) or not bud:
        return ml, "your max_loss_per_trade_usd"
    learn, top = GUIDE_RISK[model]
    first = bool(real) and real_trades(doc, model) < LEARN_TRADES
    pct = learn if first else top
    cap = round(bud * pct / 100.0, 2)
    if ml and ml <= cap + 0.005:
        return ml, "yours; the guide allows %s" % U.money(cap)
    return cap, "%g%% of %s: %s%s" % (pct, U.money(bud), GUIDE_WHY[model],
                                      "; a model's first %d real trades" % LEARN_TRADES if first else "")


BIG_WIN_X = 2.0     # ICT Ep11: a big win is at least twice the model's own minimum reward-to-risk
WEEK_GOAL_R = 5.0   # ICT Ep13: 20% a month at 1% a trade is about +5R a week, the weekly objective


def edge_rest(doc, day, min_rr=None, big_x=BIG_WIN_X, goal=WEEK_GOAL_R, cal=None):
    """ICT's "don't push your edge, you'll dull it": once this week's real-money tickets reach the weekly objective
    (goal R, Ep13) the rest of the week is paper; after a big real-money win in the last session (big_x times the
    model's minimum reward-to-risk, Ep11) this morning is paper. min_rr: {model: R} (models.DEFAULTS'). 0 turns a
    rule off. -> (reason, "week" | "am") or (None, None)"""
    real = [s for s in tickets(doc, before=day.isoformat(), side="long") if s.get("real") and
            s["result"]["status"] in FILLED and s["result"].get("R") is not None]
    mon = (day - datetime.timedelta(days=day.weekday())).isoformat()
    week = sum(s["result"]["R"] for s in real if s["date"] >= mon)
    if goal and week >= goal:
        return ("this week's real-money tickets made %+.1fR, past the weekly objective (%+gR: ICT Ep13's 20%% a month "
                "at 1%% a trade): the rest of the week is paper (Ep13: once the week's objective is hit, demo)" % (
                    week, goal)), "week"
    prev = U.prev_trading_day(day, cal).isoformat()
    for s in real:
        need = big_x * float((min_rr or {}).get(s["model"], 2.0))
        if big_x and s["date"] == prev and s["result"]["R"] >= need:
            return ("a big real-money win last session (%s %+.1fR, %g times the model's minimum): this morning is paper "
                    "(ICT Ep11: don't push your edge, you'll dull it; the demo satisfies the urge to click)" % (
                        s["symbol"], s["result"]["R"], big_x)), "am"
    return None, None


MECHANICAL = ("powell10", "10 AM open")    # Powell's mechanical entry: the limit on the 10:00 open's retest


def mechanism_ok(doc, day, weeks=2):
    """Powell (October 2026): keep the strategy, adapt the entry mechanism. His mechanical 10 AM open limit went
    through variance after September 2026; trust it again only after 1-2 weeks in a row of clean setups. Here: each
    of the last `weeks` (2) whole weeks before `day` played out at least one of them (taken or not) and they made
    money. Until then its tickets are paper (his 5-minute rejection blocks are not affected). -> (ok, why)"""
    model, variant = MECHANICAL
    rows = [s for s in record(doc, model) if s.get("variant") == variant]
    mon = day - datetime.timedelta(days=day.weekday())
    got = []
    for w in range(1, weeks + 1):
        a, b = (mon - datetime.timedelta(days=7 * w)).isoformat(), (mon - datetime.timedelta(days=7 * (w - 1))).isoformat()
        rs = [s["result"]["R"] for s in rows if a <= s["date"] < b]
        got.append((a, len(rs), sum(rs)))
    ok = all(n and r > 0 for _, n, r in got)
    why = "Powell's mechanical 10 AM open limit %s (October 2026: %d clean weeks in a row before trusting a " \
          "mechanical entry again; %s)" % ("trusted" if ok else "stays paper", weeks, "; ".join(
              "the week of %s: %s" % (a, ("%d played, %+.1fR" % (n, r)) if n else "none played") for a, n, r in got))
    return ok, why


def real_money(cfg, doc, model, day):
    """Whether a ticket of `model` is real money on `day`, the way day.py decides it: "paper": false, the model's
    own paper record proven (the edge gate; "require_paper_edge": false skips it), and not sent back to paper
    (TJR D27), and not resting after the week's objective (ICT Ep13). day.py also keeps the PM on paper when the AM
    won (Caleb, ICT Ep5, Ep39) and the AM after a big win (ICT Ep11: edge_rest)."""
    if cfg.get("paper", True):
        return False
    if cfg.get("require_paper_edge", True) and not gate(doc, model, day)["open"]:
        return False
    if edge_rest(doc, day, goal=float(cfg.get("weekly_goal_r", WEEK_GOAL_R) or 0))[1] == "week":
        return False
    if (drawdown(doc, cfg, day) or {}).get("hit"):          # your own total-drawdown stop
        return False
    return not back_to_paper(doc, day)


def ticket_risk(cfg, model, doc, verdict, day, bias_size=1.0, bias_notes=(), today=(), real=None):
    """One ticket's max loss, the way day.py sets it: the model's risk per ticket (per_trade) x the drawdown
    ladder (ICT Ep41) x the day's news size (newsday.verdict) x the setup's bias size (models.bias_check).
    today: the R of the day's filled tickets so far; real: None decides it with real_money.
    -> {"max_loss", "base", "how", "factor", "why": [reasons for the factor], "real", "ladder"}"""
    if real is None:
        real = real_money(cfg, doc, model, day)
    base, how = per_trade(cfg, model, real, doc)
    lad = ladder(doc, day, today, side="long" if real else None)     # a paper short never sizes a real ticket
    news = float(verdict.get("size", 1.0)) if verdict.get("trade", True) else 1.0
    bias = float(bias_size or 1.0)
    f = lad["factor"] * news * bias
    why = ([lad["why"]] if lad["factor"] != 1 else []) + (["the news size x%g" % news] if news != 1 else []) + \
        (list(bias_notes or []) if bias != 1 else [])
    return {"max_loss": round(base * f, 2), "base": base, "how": how, "factor": round(f, 4), "why": why,
            "real": bool(real), "ladder": lad}


def position(cfg, entry, risk, max_loss):
    """Whole shares for a long ticket the way nasdaq-budget sizes it: the max loss, less the broker's fee per order
    on the buy and the sell, over the risk a share with its costs (fee_pct both sides, slippage_pct on the stop,
    commission_per_share both sides), but never more than the budget allows (the cash buffer, max_position_pct,
    max_order_usd). A small budget with a tight stop risks far less than the max loss: the budget binds.
    -> {"qty", "risk_usd" (qty x risk: what R is counted in), "loss_usd" (the loss at the stop with every cost,
    as nasdaq-budget prints it), "budget_binds"}"""
    cfg = cfg or {}
    entry, risk = float(entry), float(risk)
    if risk <= 0 or entry <= 0:
        return {"qty": 0, "risk_usd": 0.0, "loss_usd": 0.0, "budget_binds": False}
    stop = entry - risk
    fee_ps = ((float(cfg.get("fee_pct") or 0) * (entry + stop) + float(cfg.get("slippage_pct") or 0) * stop) / 100.0
              + 2 * float(cfg.get("commission_per_share") or 0))
    fees = 2 * float(cfg.get("commission_per_order") or 0)
    room_loss = float(max_loss or 0) - fees
    want = int(room_loss // (risk + fee_ps)) if room_loss > 0 else 0
    budget = float(cfg.get("budget") or 0)
    caps = []
    if budget:
        caps.append(budget * (1 - float(cfg.get("cash_buffer_pct") or 0) / 100.0))
        if cfg.get("max_position_pct"):
            caps.append(budget * float(cfg["max_position_pct"]) / 100.0)
    if cfg.get("max_order_usd"):
        caps.append(float(cfg["max_order_usd"]))
    room = int(min(caps) // entry) if caps else want
    qty = max(0, min(want, room))
    return {"qty": qty, "risk_usd": round(qty * risk, 2),
            "loss_usd": round(qty * (risk + fee_ps) + (fees if qty else 0), 2), "budget_binds": room < want}


def risk_parts(r):
    """How ticket_risk got there: "$20.00 (1% of $2,000.00: ...) x0.5 (the news size x0.5)"."""
    out = "%s (%s)" % (U.money(r["base"]), r["how"])
    if r["factor"] != 1:
        out += " x%g (%s)" % (round(r["factor"], 3), "; ".join(r["why"]))
    return out


def risk_text(r):
    """ticket_risk as one line: "risk $10.00 = $20.00 (1% of $2,000.00: ...) x0.5 (the news size x0.5)"."""
    return "risk %s = %s" % (U.money(r["max_loss"]), risk_parts(r))


def daily_cap(cfg):
    """The most a day may risk. -> (dollars or 0, why)"""
    d = float(cfg.get("max_daily_loss_usd") or 0)
    bud = float(cfg.get("budget") or 0)
    if not cfg.get("guide_risk", True) or not bud:
        return d, "your max_daily_loss_usd"
    g = round(bud * GUIDE_DAILY_PCT / 100.0, 2)
    if d and d <= g:
        return d, "your max_daily_loss_usd"
    return g, "TJR D13: %g%% of your %s budget%s" % (GUIDE_DAILY_PCT, U.money(bud),
                                                     "; your max_daily_loss_usd is %s" % U.money(d) if d else "")


def win_streak(doc):
    """Winning tickets in a row, newest back."""
    n = 0
    for s in reversed([x for x in tickets(doc) if x["result"]["status"] in FILLED]):
        if (s["result"].get("R") or 0) > 0:
            n += 1
        else:
            break
    return n


def back_to_paper(doc, day):
    """TJR D27: drop straight back to paper after heavy losses. -> reason or None"""
    t = [s for s in tickets(doc, before=day.isoformat()) if s["result"]["status"] in FILLED]
    real = [s for s in t if s.get("real")]
    if not real:
        return None
    since = None
    if len(real) >= 2 and all((s["result"].get("R") or 0) < 0 for s in real[-2:]):
        since = real[-1]["date"]
        why = "two real-money losses in a row"
    else:
        dates = sorted(set(s["date"] for s in t))[-5:]
        lost = sum(s["result"]["R"] for s in real if s["date"] in dates and (s["result"].get("R") or 0) < 0)
        if lost <= -3:
            since = real[-1]["date"]
            why = "%.1fR lost on real-money tickets in the last 5 sessions" % lost
    if not since:
        return None
    after = [s for s in t if s["date"] > since and not s.get("real") and on_side(s, "long")]  # paper longs
    if len(after) >= 5 and sum(s["result"]["R"] for s in after[:5]) > 0:
        return None
    return ("%s: back to paper (TJR D27: drop straight back to demo after heavy losses) until 5 paper long "
            "tickets add up to more than zero (%d so far)" % (why, len(after)))


def drawdown(doc, cfg, day=None):
    """Your own total-drawdown stop on real money (max_drawdown_usd: yours, stricter than the guide, which sets no
    such limit). Your real-money P&L in dollars, trade by trade in date order (before `day`; from drawdown_from,
    YYYY-MM-DD, when you set it after a review: the count starts again there), its high-water mark (from $0) and how
    far under it you are now. A trade you logged (nasdaq-journal: "yours") counts its pnl_usd, fees included. A real
    ticket with no logged result counts its playback only when it lost, never a gain, so no loss is left out: its R
    x its shares x its risk a share (the shares are kept with a fee per order), else its R x the most a ticket of
    its model may lose (per_trade). -> None when off (max_drawdown_usd 0 or not set), else {"limit", "since",
    "trades", "unlogged", "pnl", "peak", "drawdown", "room", "hit", "note"}"""
    limit = float(cfg.get("max_drawdown_usd") or 0)
    if limit <= 0:
        return None
    since, note = str(cfg.get("drawdown_from") or "").strip() or None, None
    if since:
        try:
            since = datetime.date.fromisoformat(since).isoformat()
        except ValueError:          # never a fresh start by mistake: the count runs from the first trade
            since, note = None, ("drawdown_from %r is not a YYYY-MM-DD date, so the count runs from your first "
                                 "real-money trade" % cfg.get("drawdown_from"))
    rows, unlogged = [], 0
    for s in doc["setups"]:
        if not (s.get("ticketed") and s.get("real") and on_side(s, "long")) or (since and s["date"] < since) or \
                (day and s["date"] >= day.isoformat()):
            continue
        r, y = s.get("result") or {}, s.get("yours") or {}
        if y.get("pnl_usd") is not None:
            usd = float(y["pnl_usd"])
        elif r.get("status") in FILLED and r.get("R") is not None:
            unlogged += 1
            if r["R"] >= 0:
                usd = 0.0           # a gain waits for your log
            elif r.get("qty") and s.get("entry") is not None and s.get("stop") is not None:
                usd = r["R"] * int(r["qty"]) * abs(float(s["entry"]) - float(s["stop"]))
            else:
                usd = r["R"] * (per_trade(cfg, s["model"], False, doc)[0] if s.get("model") in GUIDE_RISK else
                                float(cfg.get("max_loss_per_trade_usd") or 0))
        else:
            continue
        rows.append(((s["date"], r.get("exit_hm") or s.get("confirm_hm") or ""), usd))
    pnl = peak = 0.0
    for _, usd in sorted(rows, key=lambda x: x[0]):
        pnl += usd
        peak = max(peak, pnl)
    dd = round(peak - pnl, 2)
    return {"limit": limit, "since": since, "trades": len(rows), "unlogged": unlogged, "pnl": round(pnl, 2),
            "peak": round(peak, 2), "drawdown": dd, "room": round(max(0.0, limit - dd), 2),
            "hit": dd >= limit - 0.005, "note": note}


def drawdown_stop(dd):
    """The total-drawdown stop in words, with its numbers."""
    return ("TOTAL DRAWDOWN STOP: %s lost from your peak, your limit is %s: real money stays off until you review "
            "your trades and set drawdown_from in your config to start again" % (U.money(dd["drawdown"]),
                                                                                  U.money(dd["limit"])))


def drawdown_text(dd):
    """Where your total drawdown stands, for the risk lines before the open."""
    out = ("Total drawdown (your max_drawdown_usd, real money only; the guide sets none): %s lost from your peak of "
           "%s (%d real-money trade%s%s), %s of your %s left: a real-money day risks no more than that" % (
               U.money(dd["drawdown"]), U.money(dd["peak"]), dd["trades"], "" if dd["trades"] == 1 else "s",
               " since %s" % dd["since"] if dd["since"] else "", U.money(dd["room"]), U.money(dd["limit"])))
    if dd["unlogged"]:
        out += ("; %d real ticket%s no logged result: a loss in its playback is counted, a gain waits for your log "
                "(nasdaq-journal: tradelog.py log)" % (dd["unlogged"], " has" if dd["unlogged"] == 1 else "s have"))
    return out + ("; " + dd["note"] if dd["note"] else "")


# ---------------------------------------------------------------- the per-model gate

def record(doc, model, include_study=True, side="long"):
    """A model's played-out trades (valid setups only, ticketed or not, study days included). side "long" (the
    edge gate's: the trades you can place), "short" (the paper shorts, a record of their own) or None (both)."""
    out = []
    for s in doc["setups"]:
        r = s.get("result") or {}
        if (model is not None and s["model"] != model) or s.get("why_not") or r.get("status") not in FILLED or \
                r.get("R") is None or not on_side(s, side):
            continue
        if s.get("study") and not include_study:
            continue
        out.append(s)
    return out


# the educators' own proof before real money, on top of the edge: (months in a row, R a month on average, why)
MONTH_GATE = {"ict2022": (6, 0.0, "ICT Ep13: 6 profitable paper months in a row before real money"),
              "tjr": (3, 10.0, "TJR D27: 3 profitable paper months in a row averaging over +10R a month (10% a "
                               "month at 1% a trade, 1 trade a day)")}


def month_rule(doc, model, day=None):
    """ICT Ep13 and TJR D27: real money only after profitable paper months in a row, counted back from the last
    whole month before `day` (the journal's last day when None); a month with no filled trade is not a profitable
    one. -> None for a model with no such rule, else {"need", "streak", "avg", "ok", "why"}"""
    rule = MONTH_GATE.get(model)
    if not rule:
        return None
    need, avg, src = rule
    tot, cnt = collections.defaultdict(float), collections.Counter()
    for s in record(doc, model):
        tot[s["date"][:7]] += s["result"]["R"]
        cnt[s["date"][:7]] += 1
    if day is None:
        dates = [s["date"] for s in doc.get("setups") or []]
        day = datetime.date.fromisoformat(max(dates)) if dates else datetime.date.today()
    y, m = day.year, day.month
    got = []
    while len(got) < need:
        y, m = (y - 1, 12) if m == 1 else (y, m - 1)
        key = "%04d-%02d" % (y, m)
        if not cnt[key] or tot[key] <= 0:
            break
        got.append(tot[key])
    mean = sum(got) / len(got) if got else 0.0
    ok = len(got) >= need and mean > avg
    if ok:
        why = "%s: done (%+.1fR a month)" % (src, mean)
    elif len(got) >= need:
        why = "%s: %+.1fR a month on average, not over %+gR" % (src, mean, avg)
    else:
        why = "%s: %d of %d so far" % (src, len(got), need)
    return {"need": need, "streak": len(got), "avg": round(mean, 2), "ok": ok, "why": why}


def gate(doc, model, day=None):
    """Paper until 30 filled trades over 10 sessions with mean R - 1 standard error > 0 ("edge"), and for ICT and
    TJR their own months of paper profit (month_rule). The long trades only: the paper shorts are never placed, so
    they neither open nor shut it (they have a record of their own)."""
    rs = record(doc, model)
    days = len(set(s["date"] for s in rs))
    n = len(rs)
    mean = statistics.mean([s["result"]["R"] for s in rs]) if rs else None
    se = (statistics.stdev([s["result"]["R"] for s in rs]) / math.sqrt(n)) if n >= 2 else None
    if n < MIN_TRADES or days < MIN_DAYS:
        ok = False
        why = "%d filled trades over %d sessions (needs %d over %d)" % (n, days, MIN_TRADES, MIN_DAYS)
    else:
        ok = mean - se > 0
        why = "average %+.3fR, standard error %.3fR over %d trades: %s" % (
            mean, se, n, "an edge after costs" if ok else "no edge yet after costs")
    mr = month_rule(doc, model, day)
    out = {"model": model, "open": ok, "edge": ok, "n": n, "days": days, "mean": mean, "se": se, "why": why,
           "months": mr}
    if mr and not mr["ok"]:
        out["open"] = False
        out["why"] = why + "; " + mr["why"]
    if out["open"] and model == "tjr":
        out["why"] += ("; TJR D27's next stage: 3 months on a small live account (his $100 at 1%%: $1 a trade); the "
                       "tool's first %d real TJR tickets risk 1%% of your budget" % LEARN_TRADES)
    return out


def shorts_text(doc, model=None):
    """The paper shorts' own record (all models, or one): "Paper shorts: ..." or None when there are none."""
    rs = record(doc, model, side="short")
    return ("Paper shorts%s: %s (never placed; not in the edge gate)" % (
        "" if model is None else " (%s)" % model, stats(rs))) if rs else None


def stats(rows):
    rs = [s["result"]["R"] for s in rows]
    if not rs:
        return "no filled trades"
    wins = [r for r in rs if r > 0]
    gross_w, gross_l = sum(wins), -sum(r for r in rs if r < 0)
    return "%d trade%s, win rate %.0f%%, average %+.2fR, total %+.1fR, profit factor %s" % (
        len(rs), "" if len(rs) == 1 else "s", 100.0 * len(wins) / len(rs), statistics.mean(rs), sum(rs),
        ("%.2f" % (gross_w / gross_l)) if gross_l else "-")


def rule_report(rows):
    """What each rule saved or cost: for every rule, the setups it ALONE stopped (no other rule broken, so without
    it they would have been tickets), played out the way a ticket would have been (the 5-minute heads-up, the
    limit, the stop, the targets, the costs). Their trades that would have filled are what the rule kept you out
    of: a loss there is money the rule saved, a win is money it cost. -> list of lines (empty with no blocked setup)"""
    import models as M
    blocked = [s for s in rows if s.get("why_not")]
    if not blocked:
        return []
    known = [s for s in blocked if isinstance(s.get("fails"), list) and s["fails"]]
    alone = collections.defaultdict(list)
    first = collections.Counter()
    for s in blocked:
        first[M.rule_of(s["why_not"])[0]] += 1
    for s in known:
        if len(s["fails"]) == 1:
            alone[s["fails"][0]].append(s)
    out = ["What each rule saved or cost (the setups it alone stopped, played out as tickets with the 5-minute "
           "heads-up; a would-be loss is money it saved, a would-be win money it cost):"]
    keys = sorted(set(first) | set(alone), key=lambda k: (-len(alone.get(k, [])), -first[k], k))
    total, all_r = 0.0, []
    for k in keys:
        a = alone.get(k, [])
        fills = [s for s in a if (s.get("result") or {}).get("status") in FILLED and s["result"].get("R") is not None]
        st = collections.Counter((s.get("result") or {}).get("status") or "-" for s in a)
        rs = [s["result"]["R"] for s in fills]
        r = sum(rs)
        total += r
        all_r += rs
        wins = sum(1 for x in rs if x > 0)
        verdict = ("" if not fills else "  -> it %s %.1fR%s" % ("saved" if r < 0 else "cost", abs(r), noise(rs)[0])
                   if r else "  -> even")
        rest = ", ".join("%s %d" % (w, n) for w, n in st.most_common() if w not in FILLED)
        out.append("  %-52s first rule broken %4d; alone %4d: %s%s%s" % (
            U.clip(M.RULE_LABEL.get(k, k), 52), first[k], len(a),
            ("%d would have filled (%d won, %d lost: %+.1fR)" % (len(fills), wins, len(fills) - wins, r))
            if fills else "none would have filled", (" [%s]" % rest) if rest else "", verdict))
    multi = sum(1 for s in known if len(s["fails"]) > 1)
    if known:
        text, settled = noise(all_r)
        out.append("  In all, the setups stopped by one rule alone would have made %+.1fR%s: %s. %d more broke two or "
                   "more rules (any one of them was enough)." % (
                       total, text, "no verdict on the rules yet: keep them all" if not settled else
                       "the rules kept you out of losers" if total < 0 else
                       "the rules kept you out of winners: look closer before changing one, weeks of data first"
                       if total > 0 else "even", multi))
    old = len(blocked) - len(known)
    if old:
        out.append("  %d older setups recorded only the first rule they broke: counted above as 'first rule broken', "
                   "not in 'alone'." % old)
    out.append("  A few weeks are a small sample: change a rule only on weeks of this, never on a day (TJR D41).")
    return out


END_WORDS = {"missed": "missed (ran to the target before the 5-minute heads-up ended: costs nothing)",
             "late": "late (back at the limit inside the heads-up: skipped, never chased)",
             "no fill": "no fill (never came back to the limit)"}


def day_story(rows):
    """The day in two sentences, after the close: the setups the models found, the chapters most often missing
    (the rules that stopped them first) and how the ones that passed every rule ended. -> text ("" with none)"""
    import models as M
    if not rows:
        return ""
    stopped = collections.Counter(M.rule_of(s["why_not"])[0] for s in rows if s.get("why_not"))
    ok = [s for s in rows if not s.get("why_not")]
    top = ", ".join("%s %d" % (M.RULE_LABEL.get(k, k), n) for k, n in stopped.most_common(3))
    text = "The day's story: %d setup%s%s." % (len(rows), "" if len(rows) == 1 else "s",
                                               ("; the chapters most often missing: " + top) if top else "")
    if not ok:
        return text + " None had the whole story, so no ticket: the rules waited."
    ends = collections.Counter((s.get("result") or {}).get("status") or "-" for s in ok)
    return text + " %d had all of it: %s." % (len(ok), ", ".join(
        "%s %d" % (END_WORDS.get(k, k), n) for k, n in ends.most_common()))


FEW = 10   # under this many filled trades, a rule's record says nothing yet


def noise(rs):
    """What a list of R results can say, as (text, settled). Under FEW trades: " (3 trades: too few to tell)".
    Else the average with its give-or-take (the standard error): " (-0.07R a trade, give or take 0.24: inside
    the noise)" when the average is within two give-or-takes of nothing, where luck alone lands it about 19
    times in 20; else " (-0.40R a trade, give or take 0.10)", and settled is True. ("", False) with none."""
    if not rs:
        return "", False
    if len(rs) < FEW:
        return " (%d trade%s: too few to tell)" % (len(rs), "" if len(rs) == 1 else "s"), False
    m = statistics.mean(rs)
    se = statistics.stdev(rs) / math.sqrt(len(rs))
    inside = abs(m) < 2 * se
    return " (%+.2fR a trade, give or take %.2f%s)" % (m, se, ": inside the noise" if inside else ""), not inside


def pace(n, sessions, need=MIN_TRADES):
    """How long, at the pace so far, until `need` filled trades. -> text"""
    if n >= need:
        return "%d filled trades: enough to judge" % n
    if not sessions:
        return "no sessions journaled yet"
    if not n:
        return "no filled trade in %d session%s yet: no pace to measure" % (sessions, "" if sessions == 1 else "s")
    left = (need - n) * float(sessions) / n
    return "%d filled in %d sessions: at that pace %d more need about %d more sessions (%s)" % (
        n, sessions, need - n, round(left), ("about %.1f years" % (left / 252.0)) if left >= 252 else
        "about %d months" % max(1, round(left / 21.0)))


def ict_measures(rows):
    """ICT Ep4's journal: structure shift to fill, entry clock time, duration, drawdown before the
    expansion, the range available in hindsight, internal and external liquidity exits."""
    f = [s for s in rows if (s.get("result") or {}).get("status") in FILLED]
    if not f:
        return []
    w = [s["result"]["wait_min"] for s in f if s["result"].get("wait_min") is not None]
    h = [s["result"]["held_min"] for s in f if s["result"].get("held_min") is not None]
    m = [s["result"]["mae_r"] for s in f if s["result"].get("mae_r") is not None]
    out = []
    if w:
        out.append("structure shift to fill: median %d minutes" % statistics.median(w))
    if h:
        out.append("entry to exit: median %d minutes" % statistics.median(h))
    if m:
        out.append("most it went against you before paying: median %.2fR" % statistics.median(m))
    hs = [s["result"]["hindsight_r"] for s in f if s["result"].get("hindsight_r") is not None]
    if hs:
        out.append("the range in hindsight (fill to flat by, Ep4): median %.2fR, against %.2fR taken" % (
            statistics.median(hs), statistics.median([s["result"]["R"] for s in f if s["result"].get("hindsight_r")
                                                      is not None])))
    out.append("reached TP1 (internal liquidity) %d of %d; the target (external) %d of %d" % (
        sum(1 for s in f if s["result"].get("tp1_hit")), len(f),
        sum(1 for s in f if s["result"]["status"] == "win"), len(f)))
    return out


# ---------------------------------------------------------------- printing

def line(s):
    r = s.get("result") or {}
    tag = "TICKET" if s.get("ticketed") else ("study" if s.get("study") else ("skip" if s.get("why_not") else "shadow"))
    return "%s %-6s %-15s %s %-6s entry %s stop %s target %s 1:%.1f %-2s %-7s %s" % (
        s["date"], s["symbol"], s.get("name") or s["model"], U.et_clock(s.get("confirm_hm") or "09:30",
                                                                      datetime.date.fromisoformat(s["date"])),
        tag, U.px(s["entry"]), U.px(s["stop"]), U.px(s["target"]), s.get("rr") or 0, s.get("grade") or "",
        r.get("status") or "-", ("%+.2fR" % r["R"]) if r.get("R") is not None and r.get("status") in FILLED else
        U.clip(s.get("why_not") or r.get("reason") or "", 70))


def cmd_show(doc, a):
    rows = sorted(doc["setups"], key=lambda s: (s["date"], s.get("confirm_hm") or ""))[-a.last:]
    if not rows:
        print("No setups journaled yet: day.py writes them after the close.")
    for s in rows:
        print(line(s))
    print()
    import models as M
    for m in M.MODELS:
        g = gate(doc, m)
        print("%-16s %s. %s" % (M.NAMES[m], stats(record(doc, m)), "REAL allowed" if g["open"] else "PAPER: " + g["why"]))
    sh = shorts_text(doc)
    if sh:
        print(sh + ".")
    return 0


def cmd_week(doc, a):
    import models as M
    today = U.to_et(U.utc_now()).date() if not a.date else datetime.date.fromisoformat(a.date)
    mon = today - datetime.timedelta(days=today.weekday())
    sun = mon + datetime.timedelta(days=6)
    rows = [s for s in doc["setups"] if mon.isoformat() <= s["date"] <= sun.isoformat()]
    print("Week of %s (ICT Ep18: review against the daily and weekly charts every weekend; TJR D42: a static "
          "review of 1-2 setups a day, no bar replay)" % mon.isoformat())
    print("Setups found: %d (%d ticketed, %d on study days, %d failed a rule: %s)" % (
        len(rows), sum(1 for s in rows if s.get("ticketed")), sum(1 for s in rows if s.get("study")),
        sum(1 for s in rows if s.get("why_not")),
        U.clip(", ".join(sorted(set(U.clip(s.get("why_not"), 40) for s in rows if s.get("why_not")))), 300) or "-"))
    for m in M.MODELS:
        mr = [s for s in rows if s["model"] == m and not s.get("why_not") and on_side(s, "long") and
              (s.get("result") or {}).get("status") in FILLED]
        print("  %-16s %s" % (M.NAMES[m], stats(mr)))
        for x in ict_measures(mr):
            print("                   " + x)
    sr = [s for s in rows if not s.get("why_not") and on_side(s, "short") and
          (s.get("result") or {}).get("status") in FILLED]
    if sr:
        print("  %-16s %s (never placed; not in the edge gate)" % ("Paper shorts", stats(sr)))
    t = [s for s in rows if s.get("ticketed")]
    if t:
        print("Your tickets: %s" % stats([s for s in t if (s.get("result") or {}).get("status") in FILLED]))
    for ln in rule_report(rows):
        print(ln)
    rat = [r for r in doc["ratings"] if mon.isoformat() <= r["date"] <= sun.isoformat()]
    if rat:
        print("Habit rating: %s" % "; ".join("%s %d/10 %s" % (r["date"], r["rating"], r.get("note", "")) for r in rat))
    else:
        print("No habit rating this week: journal.py rate N (1-10, Werlein's Sunday rating)")
    print("Werlein's milestones: 90%% rule-following in weeks 3-4, 100 journaled trades in months 1-3. Journaled "
          "so far: %d setups." % len(doc["setups"]))
    return 0


def cmd_gate(doc, a):
    import models as M
    sessions = len(set(s["date"] for s in doc["setups"]))
    for m in M.MODELS:
        g = gate(doc, m)
        print("%-16s %s: %s" % (M.NAMES[m], "OPEN (real tickets allowed)" if g["open"] else "SHUT (paper)", g["why"]))
        if not g["open"]:
            print("%-16s %s." % ("", pace(g["n"], sessions)))
    allr = record(doc, None)
    print("All four together (information only: each model keeps its own gate): %s; %s." % (
        stats(allr), pace(len(allr), sessions)))
    print("The gate counts the long trades only: the paper shorts are never placed.")
    return 0


def cmd_rules(doc, a):
    rows = doc["setups"]
    if a.date:
        rows = [s for s in rows if s["date"] >= a.date]
    lines = rule_report(rows)
    if not lines:
        print("No setup has been stopped by a rule yet: day.py journals them after the close.")
    for ln in lines:
        print(ln)
    return 0


def cmd_ladder(doc, a):
    day = U.to_et(U.utc_now()).date()
    lad = ladder(doc, side="long")          # the trades you can place: the paper shorts left out
    st = day_state(doc, day, side="long")
    print("Risk today: x%g of your max loss per trade (%s)." % (lad["factor"], lad["why"]))
    print("Today: %d ticket(s), %d loss(es)%s." % (st["tickets"], st["losses"],
                                                  ", the AM won: the PM is paper only" if st["am_won"] else ""))
    return 0


def cmd_rate(doc, a):
    if not 1 <= a.rating <= 10:
        print("a rating from 1 to 10")
        return 2
    doc["ratings"].append({"date": U.to_et(U.utc_now()).date().isoformat(), "rating": a.rating, "note": a.note or ""})
    store(doc, a.journal)
    print("Saved: %d/10." % a.rating)
    return 0


def cmd_note(doc, a):
    """TJR D46's journal: emotions and their root cause, plan compliance, improvements."""
    doc["notes"].append({"date": U.to_et(U.utc_now()).date().isoformat(), "emotion": a.emotion or "",
                         "cause": a.cause or "", "followed_plan": a.followed, "improve": a.improve or "",
                         "text": a.text or ""})
    store(doc, a.journal)
    print("Saved. Positive, first-person notes (ICT Ep16): what you did right, then the one thing to improve.")
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(description="The setup journal, the risk ladder and the per-model gate.")
    ap.add_argument("cmd", nargs="?", default="show", choices=["show", "week", "gate", "rules", "ladder", "rate", "note"])
    ap.add_argument("rating", nargs="?", type=int)
    ap.add_argument("--journal", default=JOURNAL)
    ap.add_argument("--last", type=int, default=20)
    ap.add_argument("--date", help="week: any day of the week to review; rules: from this day on (YYYY-MM-DD)")
    ap.add_argument("--note")
    ap.add_argument("--emotion")
    ap.add_argument("--cause")
    ap.add_argument("--improve")
    ap.add_argument("--text")
    ap.add_argument("--followed", choices=["yes", "no", "partly"])
    a = ap.parse_args(argv)
    doc = load(a.journal)
    if a.cmd == "rate" and a.rating is None:
        print("journal.py rate N --note \"...\" (N from 1 to 10)")
        return 2
    return {"show": cmd_show, "week": cmd_week, "gate": cmd_gate, "rules": cmd_rules, "ladder": cmd_ladder,
            "rate": cmd_rate, "note": cmd_note}[a.cmd](doc, a)


if __name__ == "__main__":
    sys.exit(main())
