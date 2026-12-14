#!/usr/bin/env python3
"""Position sizing for nasdaq-budget: the NASDAQ edition. No network.

Default mode: sizes ONE day trade from trader-us/plan.json (a setup of the
guide's four models: nasdaq-exit's exit.py plan --write, or day.py) to your
budget and your max loss per trade, in US dollars, then writes one order ticket
to trader-us/orders.json. It never places anything: nasdaq-risk checks the
order and nasdaq-broker prints it for you to enter yourself in your broker app.

    python3 size.py                                  # trader-us/plan.json + trader-us/config.json
    python3 size.py --write                          # write trader-us/orders.json
    python3 size.py --now "2026-12-07 09:36" --json  # pin the clock (New York time)

The order is the guide's: a BUY LIMIT at the model's entry (ICT checklist 15:
a limit entry; never a market or stop order that chases the move), with its
stop-loss and take-profit attached as a bracket (a hard stop, never a mental
one: ICT checklist 16). The order carries the rest of the plan for the ticket
and the alerts: when to place it (5 minutes after the setup, the heads-up) and
cancel it, TP1 (sell half, the stop to breakeven), TP2 (half of the rest), the
risk ladder, the 2-hour limit and flat by 15:50.

The max loss is the guide's, the same one day.py gives its own tickets
(nasdaq-data/journal.py ticket_risk): the model's risk per ticket (ICT 1% of
the budget, TJR 3%, Werlein 2%, Powell 1%, never more than your
max_loss_per_trade_usd; a model's first 30 real trades less), times the
drawdown ladder (half after a loss until half of it is won back, a quarter
after two in a row: ICT Ep41), the day's news size (half on a news day or an
unchecked calendar) and the setup's bias size (half for a long against the
daily bias, where models_settings "counter_trend": "half" allows one). A study
day (CPI, PPI, FOMC, NFP; a blank day) gets no order at all. "guide_risk":
false in trader-us/config.json starts from your max_loss_per_trade_usd
instead (the factors still apply). --journal picks the journal the ladder
reads (default trader-us/journal-models.json).

How many shares. Whole shares only ("fractional": false; brokers do not take
fractional shares on stop or bracket orders).

    shares = floor of the smallest of
      max loss       the max loss above / (risk per share + costs)
      position cap   budget x max_position_pct / entry
      max order      max_order_usd / entry
      cash           (budget minus the cash buffer) / entry
                     (and no more than the cash in trader-us/portfolio.json, if you have one)

Costs a share, added to the loss at the stop (buy at the limit, sell at the
stop), counted the way the models count them (models.cost_r):
  fee_pct               regulatory fees as a percent of each side's value
                        (default 0.003: the SEC fee on sales, $20.60 a
                        million, and FINRA's TAF, rounded up)
  slippage_pct          what the stop-loss costs you past its price
                        (default 0.05: a stop becomes a market order when it
                        triggers; the limit entry pays none)
  commission_per_share  your broker's commission a share, each side (default 0;
                        many US brokers charge none, check yours)
  commission_per_order  your broker's flat fee an order, each side (default 0).
                        It does not grow with the shares, so it comes off
                        the max loss before the shares are counted: on a
                        $50 max loss a $1 fee leaves $48 for the stop
Prices: US stocks quote in cents, and in hundredths of a cent under $1.

It sizes at the limit: the model's entry. Zero shares (the stop is too far
away for your max loss) is a plain refusal: no order is written. So is a
reward:risk under min_reward_risk, and a plan that is not a limit plan of the
guide's models.

Weights mode (kept from v1): split a budget across a list of stocks by weight.

    python3 size.py --weights AAPL=40,MSFT=20,NVDA=20,AMZN=20 --budget 20000
    python3 size.py --targets my-weights.json --budget 20000 --write
    python3 size.py --weights ... --whole-shares --prices trader-us/prices.json

  1. cash buffer   budget x cash_buffer_pct stays in cash, never invested
  2. weights       renormalised to 100 over the stocks you keep (blocked
                   tickers are dropped first; --top N keeps the N biggest)
  3. cap           no stock gets more than max_position_pct of the budget;
                   anything over the cap is shared out to the others by
                   weight, again and again until nobody is over
  4. min order     a slice under min_order_usd is dropped and its weight
                   shared out, so you never place a tiny order
  5. rounding      whole dollars by default (--cents for cents); the rounding
                   dollar goes to the biggest position that is not capped
  6. whole shares  with --whole-shares or "fractional": false; needs prices

Money that cannot be invested is reported as "left idle", never hidden.
Not financial advice.
"""

import argparse
import datetime
import json
import math
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "nasdaq-data"))
import us_data as E  # noqa: E402
import journal as JR  # noqa: E402
import newsday as N  # noqa: E402

# The defaults of nasdaq-budget/config.example.json. Missing keys fall back to these.
DEFAULTS = {
    "budget": None,
    "cash_buffer_pct": 10,
    "max_position_pct": 50,
    "max_order_usd": 12500,
    "min_order_usd": 100,
    "max_loss_per_trade_usd": 100,
    "max_daily_loss_usd": 300,
    "max_drawdown_usd": 0,          # yours, off at 0: real money stops this many dollars under its peak (check.py)
    "drawdown_from": None,          # YYYY-MM-DD: the drawdown counts from here, after your review
    "max_trades_per_day": 3,
    "max_orders_per_day": 10,
    "min_reward_risk": 1.0,
    "require_stop": True,
    "no_entries_before": "09:35",
    "no_entries_after": "15:30",
    "flat_by": "15:50",
    "fractional": False,
    "fee_pct": 0.003,
    "slippage_pct": 0.05,
    "commission_per_share": 0.0,
    "commission_per_order": 0.0,
    "broker": "your broker",
    "manual": True,
    "paper": True,
    "blocked": [],
    "allow_options": False,
    "allow_margin": False,
    "allow_short": False,
}
EPS = 1e-9
PLAN_KEYS = ("model", "good_from", "good_until", "tp1", "tp2", "partial_pct", "partial2_pct", "tp1_label",
             "tp2_label", "ladder", "max_hold_min", "grade", "confirm_hm", "bias_size", "bias_notes", "management",
             "be_at_price", "trail", "exit_15m_bos", "chart")


class SizeError(Exception):
    pass


# ---------------------------------------------------------------- time (New York, through nasdaq-data)

to_local = E.to_et
local_to_utc = E.et_to_utc


def parse_now(text):
    """--now -> naive UTC. "2026-12-07 09:36" (or just "09:36" for today) is New York time,
    "2026-12-07 16:36 Cairo" is Cairo time, ...Z or an offset is absolute. Empty: the real clock."""
    if not text:
        return E.utc_now()
    try:
        return E.parse_clock(text)
    except ValueError as e:
        raise SizeError("--now %s" % e)


def parse_utc(text):
    """"2026-10-19T14:52:13Z" -> naive UTC, or None."""
    if not text:
        return None
    try:
        dt = datetime.datetime.fromisoformat(str(text).strip().replace("Z", "+00:00"))
    except ValueError:
        return None
    if dt.tzinfo is not None:
        dt = (dt - dt.utcoffset()).replace(tzinfo=None)
    return dt


def utc_iso(now_utc=None):
    now_utc = now_utc or datetime.datetime.now(datetime.timezone.utc).replace(tzinfo=None)
    return now_utc.replace(microsecond=0).strftime("%Y-%m-%dT%H:%M:%SZ")


# ---------------------------------------------------------------- inputs

def read_json(path, what):
    try:
        with open(path, encoding="utf-8") as fh:
            return json.load(fh)
    except FileNotFoundError:
        raise SizeError("no %s at %s" % (what, path))
    except json.JSONDecodeError as e:
        raise SizeError("%s is not valid JSON: %s" % (path, e))


def load_config(path):
    cfg = dict(DEFAULTS)
    if path and os.path.exists(path):
        doc = read_json(path, "config")
        if not isinstance(doc, dict):
            raise SizeError("%s is not a JSON object" % path)
        # "_" keys are notes, except day.py's hand-off: its max loss already holds the guide's risk,
        # the ladder, the news and the bias, and must not be cut again
        cfg.update({k: v for k, v in doc.items() if not k.startswith("_") or k == "_day_py"})
    return cfg


def _f(x):
    try:
        return float(x)
    except (TypeError, ValueError):
        return None


def parse_weights(data):
    """Accept a weights file, a {ticker: weight} dict or a list of rows.

    Returns [{"ticker", "name", "weight"}] with weight as a float."""
    if isinstance(data, dict) and "weights" in data:
        data = data["weights"]
    rows = []
    if isinstance(data, dict):
        for t, w in data.items():
            rows.append({"ticker": t, "name": "", "weight": w})
    elif isinstance(data, list):
        for i, r in enumerate(data):
            if not isinstance(r, dict):
                raise SizeError("weights[%d] is not an object" % i)
            t = r.get("ticker") or r.get("symbol")
            w = r.get("weight", r.get("weight_pct", r.get("pct")))
            if not t or w is None:
                raise SizeError("weights[%d] needs a ticker and a weight" % i)
            rows.append({"ticker": t, "name": r.get("name", ""), "weight": w})
    else:
        raise SizeError("weights must be a list or an object")
    out = []
    for r in rows:
        try:
            w = float(r["weight"])
        except (TypeError, ValueError):
            raise SizeError("weight for %s is not a number: %r" % (r["ticker"], r["weight"]))
        out.append({"ticker": str(r["ticker"]).strip().upper(), "name": r["name"] or "", "weight": w})
    return out


def weights_from_arg(text):
    """AAPL=22.04,AXP=17.14 -> {ticker: weight}"""
    out = {}
    for part in text.split(","):
        part = part.strip()
        if not part:
            continue
        if "=" not in part:
            raise SizeError("--weights wants TICKER=WEIGHT pairs, got %r" % part)
        t, w = part.split("=", 1)
        out[t.strip().upper()] = w.strip()
    return out


def load_prices(path):
    if not path:
        return {}
    data = read_json(path, "prices")
    prices = data.get("prices", data) if isinstance(data, dict) else {}
    out = {}
    for t, p in prices.items():
        try:
            out[str(t).upper()] = float(p)
        except (TypeError, ValueError):
            continue
    return out


# ---------------------------------------------------------------- money helpers

def round_cent(x):
    """Round a price to the cent (half up)."""
    return math.floor(float(x) * 100 + 0.5 + EPS) / 100.0


def shares_for(amount, per_share):
    """Whole shares that fit in a dollar amount at per_share, in exact ten-thousandths of a dollar."""
    u, p = int(round(float(amount) * 10000)), int(round(float(per_share) * 10000))
    if p <= 0 or u <= 0:
        return 0
    return u // p


def _price(x, ref=None):
    """86.47 -> "86.47"; under $1, hundredths of a cent: 0.4012 -> "0.4012". With ref, the
    step follows the stock's price (a 2.41 risk on an 86.47 stock is "2.41")."""
    if 0 < float(ref if ref is not None else x) < 1:
        return "%.4f" % round(float(x) + 1e-9, 4)
    return "%.2f" % round_cent(x)


def _num(x):
    """1250 -> "1250", 1118.13 -> "1118.13" (as strings, like the order files)."""
    x = round(float(x), 2)
    if abs(x - round(x)) < 0.005:
        return str(int(round(x)))
    return "%.2f" % x


def money(x):
    x = float(x)
    sign = "-" if x < 0 else ""
    if abs(x - round(x)) < 0.005:
        return sign + "$" + "{:,.0f}".format(abs(round(x)))
    return sign + "$" + "{:,.2f}".format(abs(x))


# ---------------------------------------------------------------- the guide's risk (as day.py sets it)

def guide_risk(plan, cfg, day, journal=None, calendar=None):
    """The max loss for one plan of the guide's models, the way day.py sets it for its own tickets
    (journal.ticket_risk): the model's risk per ticket x the drawdown ladder x the day's news size x the setup's
    bias size. A study day (newsday.verdict: CPI, PPI, FOMC, NFP, a blank day) gets no ticket. day.py's own config
    ("_day_py") is used as it is: day.py has done all this already.
    -> (the config to size with, the line that explains the max loss or None)"""
    model = (plan or {}).get("model")
    if (cfg or {}).get("_day_py"):
        return cfg, ("This ticket may lose %s, as day.py set it: the guide's risk with the ladder, the news and "
                     "the bias already in it." % money(float(cfg.get("max_loss_per_trade_usd") or 0)))
    if model not in JR.GUIDE_RISK:
        return cfg, None
    c = dict(DEFAULTS)
    c.update(cfg or {})
    v = N.verdict(day, N.load(calendar or N.LOCAL), c)
    if not v["trade"]:
        raise SizeError("%s is a study day: %s. The guide's news rules give it no ticket: watch the setup play out "
                        "and journal it" % (day.isoformat(), "; ".join(v["reasons"]) or "no trading"))
    ms = plan.get("model_setup") or {}
    bias = plan.get("bias_size") if plan.get("bias_size") is not None else ms.get("size")
    notes = plan.get("bias_notes") if plan.get("bias_notes") is not None else ms.get("notes")
    tr = JR.ticket_risk(c, model, JR.load(journal or JR.JOURNAL), v, day, bias or 1.0, notes)
    ml = float(c.get("max_loss_per_trade_usd") or 0)
    note = "This ticket may lose %s = %s: the guide's risk, as day.py sets it for its own tickets." % (
        money(tr["max_loss"]), JR.risk_parts(tr))
    if c.get("guide_risk", True) and ml and tr["base"] < ml - 0.005:
        note += " \"guide_risk\": false in your config starts from your %s instead." % money(ml)
    cau = [x.rstrip(".") for x in v.get("cautions") or [] if "half size" not in x]
    if cau:
        note += " News: %s." % "; ".join(cau)
    out = dict(cfg or {})
    out["max_loss_per_trade_usd"] = tr["max_loss"]
    out["_guide_risk"] = JR.risk_text(tr)
    return out, note


# ---------------------------------------------------------------- plan mode (the default)

def size_trade(plan, cfg, budget=None, cash=None, today=None):
    """Pure function: one plan of the guide's models (a BUY LIMIT) + your rules -> the sizing (a dict). qty may
    be 0.

    cash   the cash in trader-us/portfolio.json, if there is one
    today  ET date (YYYY-MM-DD); a plan for another day is refused"""
    c = dict(DEFAULTS)
    c.update(cfg or {})
    if not isinstance(plan, dict):
        raise SizeError("the plan is not a JSON object")
    sym = str(plan.get("symbol") or "").strip().upper()
    if not sym:
        raise SizeError("the plan has no symbol (run nasdaq-exit)")
    side = str(plan.get("side") or "buy").strip().lower()
    if side != "buy":
        raise SizeError("this pack sizes long (buy) day trades only; the plan says %r" % side)
    if str(plan.get("order_type") or "") != "limit":
        raise SizeError("the plan's order is %r: the guide's setups enter with a BUY LIMIT at the model's entry, "
                        "never a market or stop order that chases (ICT checklist 15). Make the plan with "
                        "nasdaq-exit: exit.py plan --write" % plan.get("order_type"))
    if today and plan.get("date") and str(plan["date"]) != today:
        raise SizeError("the plan is for %s and today is %s in New York: make a new plan with nasdaq-exit"
                        % (plan["date"], today))
    entry_plan, stop, target = _f(plan.get("entry")), _f(plan.get("stop")), _f(plan.get("target"))
    for name, v in (("entry", entry_plan), ("stop", stop), ("target", target)):
        if v is None or v <= 0:
            raise SizeError("the plan needs a positive %s (run nasdaq-exit); a bracket order needs entry, "
                            "stop and target" % name)
    sc = 10000 if entry_plan < 1 else 100    # US price steps: $0.0001 under $1, else $0.01

    def rt(x):
        return math.floor(float(x) * sc + 0.5 + EPS) / float(sc)
    blocked = {str(b).upper() for b in (c.get("blocked") or [])}
    if sym in blocked:
        raise SizeError("%s is on your blocked list" % sym)

    budget = float(budget if budget is not None else (c.get("budget") or 0))
    if budget <= 0:
        raise SizeError("no budget: pass --budget or set \"budget\" in trader-us/config.json")
    buf_pct = float(c.get("cash_buffer_pct") or 0)
    if not 0 <= buf_pct < 100:
        raise SizeError("cash_buffer_pct must be between 0 and 100")

    ref, ref_from = rt(entry_plan), "limit"
    stop, target = rt(stop), rt(target)
    if stop >= ref:
        raise SizeError("the stop %s is not below the entry %s; a long trade needs its stop underneath"
                        % (_price(stop), _price(ref)))
    if target <= ref:
        raise SizeError("the target %s is not above the entry %s: the move has already happened. "
                        "Skip it or make a new plan with nasdaq-exit" % (_price(target), _price(ref)))
    risk_c = int(round((ref - stop) * sc))
    reward_c = int(round((target - ref) * sc))
    risk = risk_c / float(sc)
    fee_pct = float(c.get("fee_pct") or 0)
    slip_pct = float(c.get("slippage_pct") or 0)
    comm = float(c.get("commission_per_share") or 0)
    cpo = float(c.get("commission_per_order") or 0)
    if not 0 <= fee_pct < 5:
        raise SizeError("fee_pct must be between 0 and 5 (percent of each side's value)")
    if not 0 <= slip_pct < 5:
        raise SizeError("slippage_pct must be between 0 and 5 (percent of each side's value)")
    if not 0 <= comm < 1:
        raise SizeError("commission_per_share must be between 0 and 1 dollar")
    if not 0 <= cpo < 100:
        raise SizeError("commission_per_order must be between 0 and 100 dollars")
    # buy at the limit + sell at the stop: fees and commission both sides, slippage on the stop's side only
    # (the stop-loss leaves at market; a limit entry pays no spread), as models.cost_r counts it
    fee_ps = round(fee_pct / 100.0 * (ref + stop) + slip_pct / 100.0 * stop + 2 * comm, 4)
    loss_ps = risk + fee_ps
    order_fees = round(2 * cpo, 2)     # a flat fee on the buy and on the sell, whatever the shares

    cash_buffer = round(budget * buf_pct / 100.0, 2)
    available = budget - cash_buffer
    cash_note = "budget %s minus the %s cash buffer" % (money(budget), money(cash_buffer))
    if cash is not None and cash - cash_buffer < available - 0.005:
        available = cash - cash_buffer
        cash_note = "cash %s in trader-us/portfolio.json minus the %s buffer" % (money(cash), money(cash_buffer))
    available = max(round(available, 2), 0.0)

    limits = []
    max_loss = _f(c.get("max_loss_per_trade_usd"))
    if max_loss:
        room = max_loss - order_fees
        limits.append({"name": "max loss", "usd": max_loss, "per": loss_ps,
                       "shares": shares_for(room, loss_ps) if room > 0 else 0,
                       "how": "%s max loss%s / %s risk a share%s" % (
                           money(max_loss), (" - %s order fees" % money(order_fees)) if order_fees else "",
                           _price(loss_ps, ref) if not fee_ps else "%.4f" % loss_ps,
                           " (with %s costs)" % _price(fee_ps, ref) if fee_ps else "")})
    cap_pct = _f(c.get("max_position_pct"))
    if cap_pct:
        cap = round(budget * cap_pct / 100.0, 2)
        limits.append({"name": "position cap", "usd": cap, "per": ref, "shares": shares_for(cap, ref),
                       "how": "%s%% of %s = %s / %s" % (_num(cap_pct), money(budget), money(cap), _price(ref))})
    max_order = _f(c.get("max_order_usd"))
    if max_order:
        limits.append({"name": "max order", "usd": max_order, "per": ref, "shares": shares_for(max_order, ref),
                       "how": "%s / %s" % (money(max_order), _price(ref))})
    limits.append({"name": "cash", "usd": available, "per": ref, "shares": shares_for(available, ref),
                   "how": "%s = %s / %s" % (cash_note, money(available), _price(ref))})

    qty = max(0, min(l["shares"] for l in limits))
    bound = [l["name"] for l in limits if l["shares"] == qty]
    for l in limits:
        l["binds"] = l["name"] == bound[0]
    cost = round(qty * ref, 2)
    loss = round(qty * loss_ps + (order_fees if qty else 0), 2)
    refusal = None
    if qty == 0:
        if bound[0] == "max loss" and max_loss and order_fees >= max_loss:
            refusal = ("your broker's %s an order, %s for the buy and the sell, uses up the %s this ticket may "
                       "lose before a single share. No order. Check commission_per_order in "
                       "trader-us/config.json." % (money(cpo), money(order_fees), money(max_loss)))
        elif bound[0] == "max loss":
            refusal = ("one share risks %s with costs (entry %s minus stop %s), more than the %s this ticket may "
                       "lose. No order. Skip this trade: the stop is where the setup is wrong, never move it closer "
                       "to fit (ICT checklist 16)."
                       % (money(loss_ps), _price(ref), _price(stop), money(max_loss)))
        else:
            refusal = ("one share of %s costs %s, more than your %s limit (%s). No order."
                       % (sym, money(ref), bound[0], limits[[l["name"] for l in limits].index(bound[0])]["how"]))
    elif _f(c.get("min_reward_risk")) and reward_c < _f(c["min_reward_risk"]) * risk_c - EPS:
        refusal = ("reward:risk %.2f (target %s, entry %s, stop %s) is under your minimum %s, so nasdaq-risk "
                   "would block it. No order. Skip it, or make a new plan with nasdaq-exit."
                   % (reward_c / float(risk_c), _price(target), _price(ref), _price(stop), _num(c["min_reward_risk"])))
    elif cost < float(c.get("min_order_usd") or 0) - 0.005:
        refusal = ("%d share%s of %s is %s, under your %s minimum order. No order."
                   % (qty, "" if qty == 1 else "s", sym, money(cost), money(c["min_order_usd"])))
    return {
        "symbol": sym, "side": "buy", "setup": plan.get("setup", ""), "date": plan.get("date"),
        "entry_time": plan.get("entry_time", ""), "entry_plan": rt(entry_plan),
        "entry": ref, "entry_from": ref_from, "stop": stop, "target": target,
        "risk_per_share": risk, "reward_risk": round(reward_c / float(risk_c), 2),
        "stop_label": plan.get("stop_label", ""), "target_label": plan.get("target_label", ""),
        "budget": budget, "cash_buffer_pct": buf_pct, "cash_buffer": cash_buffer, "cash_available": available,
        "max_loss_per_trade_usd": max_loss, "limits": limits, "qty": qty, "bound_by": bound[0],
        "cost": cost, "max_loss": loss, "fee_pct": fee_pct, "slippage_pct": slip_pct,
        "commission_per_share": comm, "commission_per_order": cpo,
        "costs_at_stop": round(qty * fee_ps + (order_fees if qty else 0), 2),
        "flat_by": plan.get("flat_by") or c.get("flat_by"),
        "order_type": "limit", "refusal": refusal, "plan_more": dict((k, plan.get(k)) for k in PLAN_KEYS),
        "max_loss_from": "guide" if c.get("_guide_risk") else ("day.py" if c.get("_day_py") else "yours"),
    }


def bracket_order(s):
    """The one proposed order (strings, the ticket you type into your broker app) plus why and plan."""
    if s["refusal"] or s["qty"] <= 0:
        return None
    o = {"symbol": s["symbol"], "side": "buy", "qty": str(int(s["qty"])), "type": "limit",
         "time_in_force": "day", "limit_price": _price(s["entry"])}
    setup = s["setup"] or "day trade"
    whose = {"guide": "the guide's %s max loss for this ticket",
             "day.py": "the guide's %s max loss for this ticket (as day.py set it today)",
             "yours": "your %s max loss per trade"}[s.get("max_loss_from") or "yours"]
    why = ("%s on %s: %d shares, bound by %s (%d x %s = %s at the stop)"
           % (setup, s["symbol"], s["qty"], {"max loss": whose % money(s["max_loss_per_trade_usd"] or 0),
                                             "position cap": "your position cap", "max order": "your max order",
                                             "cash": "your cash after the buffer"}[s["bound_by"]],
              s["qty"], _price(s["risk_per_share"], s["entry"]), money(s["max_loss"])))
    o.update({
        "order_class": "bracket",
        "take_profit_limit_price": _price(s["target"]),
        "stop_loss_stop_price": _price(s["stop"]),
        "why": why,
        "plan": dict({"entry": s["entry"], "stop": s["stop"], "target": s["target"],
                      "risk_per_share": s["risk_per_share"], "max_loss": s["max_loss"], "setup": s["setup"],
                      "entry_time": s["entry_time"], "flat_by": s["flat_by"], "date": s["date"]},
                     **dict((k, v) for k, v in (s.get("plan_more") or {}).items() if v is not None)),
    })
    return o


def plan_report(s, order, notes=()):
    lines = []
    setup = s["setup"] or "setup"
    more = s.get("plan_more") or {}
    day = datetime.date.fromisoformat(str(s["date"])[:10]) if s.get("date") else None
    lines.append("%s buy, %s, BUY LIMIT %s%s" % (s["symbol"], setup, _price(s["entry_plan"]),
                                                (", place it at %s (not before: the 5-minute heads-up)" %
                                                 E.et_clock(more["good_from"], day)) if more.get("good_from") else ""))
    lines.append("Stop %s%s. Target %s%s." % (_price(s["stop"]), (": " + s["stop_label"]) if s["stop_label"] else "",
                                             _price(s["target"]),
                                             (": " + s["target_label"]) if s["target_label"] else ""))
    for n in notes:
        lines.append(n)
    lines.append("Sized at the limit %s (the model's entry). Risk %s a share (entry %s minus stop %s). Reward:risk %.2f."
                 % (_price(s["entry"]), _price(s["risk_per_share"], s["entry"]), _price(s["entry"]), _price(s["stop"]),
                    s["reward_risk"]))
    lines.append("")
    lines.append("Limits (whole shares; the smallest one wins):")
    for l in s["limits"]:
        lines.append("  %-13s %-58s %3d shares%s" % (l["name"], l["how"], l["shares"],
                                                      "  <- binds" if l["binds"] else ""))
    lines.append("")
    if order is None:
        lines.append("No order: " + s["refusal"])
        lines.append("Education and tooling, not financial advice.")
        return "\n".join(lines)
    lines.append("Size: %d shares of %s = %s at %s. Max loss at the stop, with costs: %s."
                 % (s["qty"], s["symbol"], money(s["cost"]), _price(s["entry"]), money(s["max_loss"])))
    if s.get("commission_per_order"):
        lines.append("Your broker's %s an order is in it: %s for the buy and the sell, whatever the shares."
                     % (money(s["commission_per_order"]), money(2 * s["commission_per_order"])))
    want = s.get("max_loss_per_trade_usd")
    if want and s["bound_by"] != "max loss" and s["max_loss"] < 0.8 * want:
        lines.append("Your %s binds, not the max loss: %d shares risk %s at the stop, not the %s allowed. That is "
                     "the right size for this stop: never widen the stop to use the rest (ICT checklist 16)."
                     % ({"cash": "budget", "position cap": "position cap", "max order": "max order"}.get(
                         s["bound_by"], s["bound_by"]), s["qty"], money(s["max_loss"]), money(want)))
    if more.get("tp1"):
        h = int(s["qty"] * float(more.get("partial_pct") or 50) / 100.0)
        lines.append("TP1 %s: sell %d of %d and move the stop to breakeven %s (ICT Ep14).%s" % (
            _price(more["tp1"]), h, s["qty"], _price(s["entry"]),
            (" TP2 %s: sell %d more (TJR D37)." % (_price(more["tp2"]), int((s["qty"] - h) * float(
                more.get("partial2_pct") or 50) / 100.0))) if more.get("tp2") else ""))
    lines.append("A stop is an order, not a promise: in a fast market it can fill below %s." % _price(s["stop"]))
    lines.append("")
    lines.append("Proposed order (you enter it yourself in your broker app; nothing has been placed):")
    lines.append("  buy %s %s, limit %s, day, take-profit %s, stop-loss %s"
                 % (order["qty"], order["symbol"], order["limit_price"], order["take_profit_limit_price"],
                    order["stop_loss_stop_price"]))
    if more.get("good_until"):
        lines.append("Cancel it at %s if it has not filled." % E.et_clock(more["good_until"], day))
    if s["flat_by"]:
        fday = datetime.date.fromisoformat(str(order.get("date") or s.get("date"))[:10]) \
            if (order.get("date") or s.get("date")) else None
        lines.append("Flat by %s: sell anything still open then (nasdaq-alerts warns you 5+ minutes "
                     "before)." % E.et_clock(s["flat_by"], fday))
    lines.append("")
    lines.append("Next: nasdaq-risk checks it, then nasdaq-broker prints the ticket for you to enter by hand.")
    lines.append("Education and tooling, not financial advice.")
    return "\n".join(lines)


# ---------------------------------------------------------------- weights mode (v1)

def normalise(rows, blocked=(), top=None):
    """Drop blocked and non-positive weights, keep the top N, renormalise to 100."""
    blocked = {str(b).upper() for b in (blocked or [])}
    dropped, keep, seen = [], [], set()
    for r in rows:
        if r["ticker"] in seen:
            raise SizeError("%s is listed twice in the weights" % r["ticker"])
        seen.add(r["ticker"])
        if r["ticker"] in blocked:
            dropped.append({"ticker": r["ticker"], "reason": "on your blocked list"})
        elif r["weight"] <= 0:
            dropped.append({"ticker": r["ticker"], "reason": "weight is zero or negative"})
        else:
            keep.append(dict(r))
    keep.sort(key=lambda r: -r["weight"])
    if top:
        for r in keep[top:]:
            dropped.append({"ticker": r["ticker"], "reason": "outside the top %d" % top})
        keep = keep[:top]
    total = sum(r["weight"] for r in keep)
    for r in keep:
        r["source_weight"] = r["weight"]
        r["weight"] = 100.0 * r["weight"] / total if total else 0.0
    return keep, dropped


def allocate(rows, investable, cap):
    """Exact (unrounded) dollars per ticker with the cap enforced.

    Proportional to weight; any stock over the cap is pinned at the cap and
    the rest of the money is shared over the others, repeated until no stock
    is over. Returns ({ticker: dollars}, set of capped tickers)."""
    alloc, capped = {}, set()
    active = [r for r in rows]
    money_left = investable
    while active:
        wsum = sum(r["weight"] for r in active)
        trial = {r["ticker"]: money_left * r["weight"] / wsum for r in active}
        over = [r for r in active if trial[r["ticker"]] > cap + EPS]
        if not over:
            alloc.update(trial)
            break
        for r in over:
            alloc[r["ticker"]] = cap
            capped.add(r["ticker"])
            money_left -= cap
        active = [r for r in active if r["ticker"] not in capped]
        if money_left <= EPS:
            for r in active:
                alloc[r["ticker"]] = 0.0
            break
    return alloc, capped


def round_to_unit(exact, capped, order, cap, unit):
    """Round to whole dollars (unit 1) or cents (unit 0.01) and keep the total.

    The total placed is the exact total rounded DOWN to the unit, so it never
    spends money you do not have. Each slice is rounded to the nearest unit,
    then the difference (usually one unit) goes to the biggest stock that is
    not capped, then the next, never pushing anyone over the cap."""
    def units(x):
        return int(math.floor(x / unit + EPS))

    cap_u = units(cap)
    total_u = units(sum(exact.values()))
    out = {}
    for t, v in exact.items():
        out[t] = cap_u if t in capped else int(math.floor(v / unit + 0.5 + EPS))
    diff = total_u - sum(out.values())
    takers = [t for t in order if t not in capped]
    guard = 0
    while diff != 0 and takers and guard < 100000:
        moved = False
        for t in takers:
            if diff == 0:
                break
            if diff > 0 and out[t] + 1 <= cap_u:
                out[t] += 1
                diff -= 1
                moved = True
            elif diff < 0 and out[t] > 0:
                out[t] -= 1
                diff += 1
                moved = True
        if not moved:
            break
        guard += 1
    return {t: round(u * unit, 2) for t, u in out.items()}


def whole_shares(dollars, prices, order, cap, cash):
    """Whole shares: floor each slice, then buy one more share at a time for the
    stock furthest below its slice while cash lasts and the cap holds."""
    shares = {}
    for t in order:
        shares[t] = int(math.floor(dollars[t] / prices[t] + EPS)) if dollars[t] > 0 else 0
    spent = sum(shares[t] * prices[t] for t in order)
    left = cash - spent
    while True:
        best, gap = None, None
        for t in order:
            p = prices[t]
            if p > left + EPS or (shares[t] + 1) * p > cap + EPS:
                continue
            g = dollars[t] - shares[t] * p
            if best is None or g > gap + EPS:
                best, gap = t, g
        if best is None:
            break
        shares[best] += 1
        left -= prices[best]
    return shares


def size(rows, cfg, budget=None, prices=None, whole=None, cents=False, top=None):
    """Weights mode. Pure function: weights + rules -> the full sizing result (a dict)."""
    budget = float(budget if budget is not None else (cfg.get("budget") or 0))
    if budget <= 0:
        raise SizeError("no budget: pass --budget or set \"budget\" in trader-us/config.json")
    buf_pct = float(cfg.get("cash_buffer_pct", 10))
    cap_pct = float(cfg.get("max_position_pct", 25))
    min_order = float(cfg.get("min_order_usd", 5) or 0)
    if not 0 <= buf_pct < 100:
        raise SizeError("cash_buffer_pct must be between 0 and 100")
    if not 0 < cap_pct <= 100:
        raise SizeError("max_position_pct must be above 0 and at most 100")
    if whole is None:
        whole = not cfg.get("fractional", True)
    prices = prices or {}

    keep, dropped = normalise(rows, cfg.get("blocked"), top)
    if not keep:
        raise SizeError("nothing to size: no weights left after the blocked list")

    cash_buffer = round(budget * buf_pct / 100.0, 2)
    investable = round(budget - cash_buffer, 2)
    cap = round(budget * cap_pct / 100.0, 2)
    unit = 0.01 if (cents or whole) else 1.0

    if whole:
        missing = [r["ticker"] for r in keep if not prices.get(r["ticker"])]
        if missing:
            raise SizeError("whole shares need a price for: %s (add them to trader-us/prices.json, "
                            "e.g. with nasdaq-alerts: alerts.py quote %s --write)"
                            % (", ".join(missing), " ".join(missing)))

    while True:
        live = [dict(r) for r in keep]
        tot = sum(r["source_weight"] for r in live)
        for r in live:
            r["weight"] = 100.0 * r["source_weight"] / tot
        exact, capped = allocate(live, investable, cap)
        order = [r["ticker"] for r in sorted(live, key=lambda r: -exact[r["ticker"]])]
        dollars = round_to_unit(exact, capped, order, cap, unit)
        shares = None
        if whole:
            shares = whole_shares(dollars, prices, order, cap, sum(dollars.values()))
            dollars = {t: round(shares[t] * prices[t], 2) for t in order}
        small = [r for r in live if dollars[r["ticker"]] < min_order - EPS]
        if not small:
            break
        worst = min(small, key=lambda r: (r["source_weight"], r["ticker"]))
        if whole and shares is not None and shares[worst["ticker"]] == 0 and prices.get(worst["ticker"], 0) > 0:
            reason = ("one share costs %s, more than its slice; it cannot be bought in whole shares"
                      % money(prices[worst["ticker"]]))
        else:
            reason = "its slice (%s) is under your %s minimum order" % (
                money(dollars[worst["ticker"]]), money(min_order))
        dropped.append({"ticker": worst["ticker"], "reason": reason})
        keep = [r for r in keep if r["ticker"] != worst["ticker"]]
        if not keep:
            raise SizeError("every slice is under your minimum order; raise the budget or hold fewer stocks")

    positions = []
    for r in sorted(live, key=lambda r: -r["weight"]):
        t = r["ticker"]
        p = {"ticker": t, "name": r["name"], "weight": round(r["weight"], 2),
             "source_weight": r["source_weight"], "usd": dollars[t],
             "capped": t in capped}
        if prices.get(t):
            p["price"] = prices[t]
            p["shares"] = shares[t] if whole else round(dollars[t] / prices[t], 4)
        positions.append(p)
    invested = round(sum(p["usd"] for p in positions), 2)
    return {
        "budget": budget, "cash_buffer_pct": buf_pct, "cash_buffer": cash_buffer,
        "investable": investable, "max_position_pct": cap_pct, "cap": cap,
        "min_order_usd": min_order, "whole_shares": bool(whole),
        "positions": positions, "invested": invested,
        "idle": round(investable - invested, 2), "dropped": dropped,
    }


def orders_from(result, source=""):
    """Weights mode: proposed buy orders, one per position, in the order-file shape."""
    out = []
    for p in result["positions"]:
        if p["usd"] <= 0:
            continue
        why = "%.2f%% of the split" % p["weight"]
        if source:
            why = "%s, weights from %s" % (why, source)
        if p["capped"]:
            why += "; capped at %s%% of the %s budget" % (_num(result["max_position_pct"]), money(result["budget"]))
        o = {"symbol": p["ticker"], "side": "buy"}
        if result["whole_shares"]:
            o["qty"] = str(int(p["shares"]))
        else:
            o["notional"] = _num(p["usd"])
        o.update({"type": "market", "time_in_force": "day", "why": why})
        out.append(o)
    return out


def report(result, orders, source=""):
    """Weights mode table."""
    r = result
    lines = []
    if source:
        lines.append("Weights from: %s" % source)
    lines.append("Budget %s, cash buffer %s%% = %s, investing %s, cap %s%% = %s per stock"
                 % (money(r["budget"]), _num(r["cash_buffer_pct"]), money(r["cash_buffer"]),
                    money(r["investable"]), _num(r["max_position_pct"]), money(r["cap"])))
    lines.append("")
    has_price = any("price" in p for p in r["positions"])
    head = "%-7s %-22s %8s %11s" % ("ticker", "name", "weight", "USD")
    if has_price:
        head += " %10s %10s" % ("price", "shares")
    lines.append(head + "  note")
    for p in r["positions"]:
        row = "%-7s %-22s %7.2f%% %11s" % (p["ticker"], (p["name"] or "")[:22], p["weight"], money(p["usd"]))
        if has_price:
            row += " %10s %10s" % (money(p["price"]) if "price" in p else "", p.get("shares", ""))
        if p["capped"]:
            row += "  capped at %s%%" % _num(r["max_position_pct"])
        lines.append(row)
    lines.append("%-7s %-22s %8s %11s" % ("", "invested", "", money(r["invested"])))
    lines.append("%-7s %-22s %8s %11s" % ("", "cash buffer", "", money(r["cash_buffer"])))
    lines.append("%-7s %-22s %8s %11s" % ("", "left idle", "", money(r["idle"])))
    if r["idle"] >= 1:
        lines.append("")
        lines.append("Left idle %s: %s" % (money(r["idle"]), (
            "whole shares do not divide evenly" if r["whole_shares"]
            else "every stock is at its cap; add stocks or raise max_position_pct")))
    for d in r["dropped"]:
        lines.append("Dropped %s: %s" % (d["ticker"], d["reason"]))
    lines.append("")
    lines.append("Proposed orders (you enter them yourself in your broker app; nothing has been placed):")
    for o in orders:
        amount = ("notional \"%s\"" % o["notional"]) if "notional" in o else ("qty \"%s\"" % o["qty"])
        lines.append("  %s %s %s, %s, %s" % (o["side"], o["symbol"], amount, o["type"], o["time_in_force"]))
    lines.append("")
    lines.append("These buys have no stop. nasdaq-risk blocks them while \"require_stop\" is true and applies "
                 "your day-trade limits to every buy.")
    lines.append("Next: nasdaq-risk checks every order, then nasdaq-broker asks you yes or no for each one.")
    lines.append("Education and tooling, not financial advice.")
    return "\n".join(lines)


# ---------------------------------------------------------------- orders file

def write_orders(path, orders, cfg, source="", now_utc=None):
    d = os.path.dirname(path)
    if d:
        os.makedirs(d, exist_ok=True)
    doc = {
        "created_by": "nasdaq-budget",
        "created_at": utc_iso(now_utc),
        "status": "proposed",
        "paper": bool(cfg.get("paper", True)),
        "note": ("Proposals only. Nothing is placed: once nasdaq-risk passes an order, you enter it "
                 "yourself in your broker app."),
        "source": source,
        "orders": orders,
    }
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump(doc, fh, indent=2)
        fh.write("\n")
    os.replace(tmp, path)


# ---------------------------------------------------------------- main

def run_plan(a, cfg):
    now = parse_now(a.now)
    today = to_local(now).date().isoformat()
    plan = read_json(a.plan, "plan (exit.py plan --write makes one, or use --weights for a split)")
    cash = None
    if a.portfolio and os.path.exists(a.portfolio):
        pf = read_json(a.portfolio, "portfolio")
        cash = _f(pf.get("cash")) if isinstance(pf, dict) else None
    base = dict(cfg, budget=a.budget) if a.budget is not None else cfg
    pday = to_local(now).date()
    if isinstance(plan, dict) and plan.get("date"):
        try:
            pday = datetime.date.fromisoformat(str(plan["date"])[:10])
        except ValueError:
            pass
    cfg2, risk_note = guide_risk(plan, base, pday, a.journal) if isinstance(plan, dict) else (base, None)
    s = size_trade(plan, cfg2, a.budget, cash, today)
    s["risk_note"] = risk_note
    order = bracket_order(s)
    if order and a.write:
        src = "%s (%s %s %s)" % (a.plan, s["symbol"], s["setup"] or "plan", s["date"] or today)
        write_orders(a.write, [order], cfg, src, now)
    if a.json:
        print(json.dumps({"sizing": s, "orders": [order] if order else []}, indent=2))
    else:
        print(plan_report(s, order, [risk_note] if risk_note else ()))
        if order and a.write:
            print("Wrote 1 proposed bracket order to %s" % a.write)
    return 0 if order else 1


def run_weights(a, cfg):
    source = ""
    if a.weights:
        rows = parse_weights(weights_from_arg(a.weights))
    else:
        data = read_json(a.targets, "weights file")
        rows = parse_weights(data)
        if isinstance(data, dict):
            source = data.get("source", "")
    prices = load_prices(a.prices)
    if not prices and os.path.exists(os.path.join(E.WORK, "prices.json")) and not a.prices:
        prices = load_prices(os.path.join(E.WORK, "prices.json"))
    whole = True if a.whole_shares else None
    result = size(rows, cfg, a.budget, prices, whole, a.cents, a.top)
    orders = orders_from(result, source)
    if a.write:
        write_orders(a.write, orders, cfg, source, parse_now(a.now))
    if a.json:
        print(json.dumps({"result": result, "orders": orders}, indent=2))
    else:
        print(report(result, orders, source))
        if a.write:
            print("Wrote %d proposed orders to %s" % (len(orders), a.write))
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(description="Size a day trade to your budget and max loss (nasdaq-budget).")
    ap.add_argument("--plan", default=os.path.join(E.WORK, "plan.json"), help="the trade plan (default trader-us/plan.json)")
    ap.add_argument("--config", default=E.CONFIG, help="rules (default trader-us/config.json)")
    ap.add_argument("--budget", type=float, help="override the budget in the config")
    ap.add_argument("--journal", default=JR.JOURNAL, help="the setup journal the drawdown ladder reads "
                    "(default trader-us/journal-models.json)")
    ap.add_argument("--prices", help="weights mode: prices JSON (default trader-us/prices.json if it exists)")
    ap.add_argument("--portfolio", default=os.path.join(E.WORK, "portfolio.json"),
                    help="your account; its cash caps the size if it exists")
    ap.add_argument("--now", help="pretend it is this time: \"2026-12-07 09:36\" (New York) or \"... 16:36 Cairo\"")
    ap.add_argument("--write", nargs="?", const=os.path.join(E.WORK, "orders.json"), metavar="PATH",
                    help="write the proposed order (default trader-us/orders.json)")
    ap.add_argument("--json", action="store_true", help="print JSON instead of the report")
    g = ap.add_argument_group("weights mode (split a budget across a list)")
    g.add_argument("--weights", help="inline weights: AAPL=40,MSFT=20")
    g.add_argument("--targets", help="a weights file: {\"weights\": [{\"ticker\", \"weight\"}]}")
    g.add_argument("--top", type=int, help="keep only the N biggest weights")
    g.add_argument("--whole-shares", action="store_true", help="whole shares only (needs --prices)")
    g.add_argument("--cents", action="store_true", help="size to the cent instead of whole dollars")
    a = ap.parse_args(argv)
    try:
        cfg = load_config(a.config)
        if a.weights or a.targets:
            return run_weights(a, cfg)
        if a.top or a.whole_shares or a.cents:
            raise SizeError("--top, --whole-shares and --cents work with --weights or --targets")
        return run_plan(a, cfg)
    except SizeError as e:
        print("size.py: %s" % e, file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
