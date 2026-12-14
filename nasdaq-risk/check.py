#!/usr/bin/env python3
"""Pre-trade risk check for nasdaq-risk: the NASDAQ edition. No network.

Reads the proposed orders (trader-us/orders.json) and checks every one against
your rules (trader-us/config.json), your account (trader-us/portfolio.json),
prices (trader-us/prices.json), earnings dates (trader-us/earnings.json) and
what you entered today (trader-us/state/broker.json). Each order gets PASS or
BLOCK with the reasons. Orders are checked in file order as if each PASS had
filled, so buys that are fine one by one but break a limit together are
caught. Amounts are US dollars.

    python3 check.py                                 # the trader-us/ files, writes trader-us/state/risk.json
    python3 check.py --now "2026-12-07 09:36"        # pin the clock (New York time)
    python3 check.py --orders trader-us/orders.json --json
    python3 check.py --no-write                      # check without recording the verdicts

Entries and exits. An ENTRY opens or adds to a position (a buy). An EXIT only
reduces what you hold. Getting out must always be possible: an exit is checked
for format, asset and short sales only; every other rule turns into a warning.

What blocks an order (every order):

  format        missing symbol or side, both or neither of qty / notional,
                a limit order without a limit price, a stop order without a
                stop price, unknown type; a bracket that is not whole shares,
                not day / gtc, or misses a leg
  asset         options unless "allow_options": true; anything that is not a
                US stock or ETF ticker
  short         selling more than you hold, unless "allow_short": true

What blocks an entry (on top):

  blocked       a ticker on your "blocked" list
  size          under min_order_usd, over max_order_usd
  position      the stock would be over max_position_pct of the account
  cash          the buy would dip into your cash buffer, or need margin
  settled cash  "account_type": "cash" (the default). US trades settle the
                next business day (T+1), and a cash account may only buy with
                settled cash. A day trade's sale pays out tomorrow, so its
                money cannot pay for another trade that you also sell today:
                that is a good-faith violation, and a few of them get a cash
                account restricted for 90 days. Settled cash is
                "settled_cash" in portfolio.json (else all of "cash", with a
                warning) minus what today's entries already used.
  day trades    "account_type": "margin" with "broker_enforces_pdt": true and
                an account under $25,000: a 4th day trade in 5 business days.
                FINRA ended the pattern-day-trader rule on June 4, 2026, but a
                broker may keep it until October 20, 2027.
  earnings      "earnings_blackout": true and the stock reports earnings today
                or before the next open (trader-us/earnings.json, written by
                nasdaq-scanner and day.py). Unknown dates are a warning.
  duplicate     the same symbol and side twice in this batch, or already
                entered today (trader-us/state/broker.json)
  daily limit   max_orders_per_day orders entered today
  chase         a buy that is not a LIMIT: the guide's setups enter with a
                BUY LIMIT at the model's entry, never a market or stop order
                that chases the move (ICT checklist 15)
  expired       the plan is for another day, or its limit was good until a
                time that has passed (cancel it: never chase). Before the
                plan's good_from it passes with a note: place it then, not
                before (the 5-minute heads-up)
  news          the guide's news rules (nasdaq-data newsday.py): a study day
                (CPI, PPI, FOMC, NFP; a blank day) takes no ticket, and no new
                entry inside a news blackout (TJR D19: wait after the release)
  stop          no stop while "require_stop": true; a stop on the wrong side
  loss          qty x (entry - stop + costs) over the ticket's max loss. The
                entry is the limit price. Costs, as the models count them:
                fee_pct of both sides' value, slippage_pct of the stop's side
                (a stop-loss leaves at market; a limit entry pays none) and
                commission_per_share each side, plus commission_per_order
                on the buy and the sell. The max loss is the guide's
                for the plan's model, the same one nasdaq-budget sized it to
                (nasdaq-data journal.py ticket_risk: ICT 1% of the budget,
                TJR 3%, Werlein 2%, Powell 1%, never over your
                max_loss_per_trade_usd, times the drawdown ladder, the news
                size and the bias size); "guide_risk": false starts it from
                your max_loss_per_trade_usd
  reward:risk   (target - entry) / (entry - stop) under min_reward_risk
  daily loss    the max losses at the stops of today's entries plus this one
                over the day's cap: your max_daily_loss_usd, and with
                "guide_risk" at most 3% of the budget (TJR D13) (win or lose,
                each counts in full)
  trades        max_trades_per_day entries already entered today
  one a day     your rule (2026-12-14): an entry when today already has a
                filled trade (a buy filled in state/broker.json, its partial
                fills one trade, or a filled ticket in the setup journal), an
                entry placed and not cancelled (ticket.py cancel), or an entry
                passed earlier in this batch. Powell's Double-Tap included
  the guide's   with the setup journal (trader-us/journal-models.json, where
  caps          day.py and nasdaq-journal put your trades): max_trades_per_week
                filled trades a week (3: Powell trades about 3 a week; TJR
                D44), ICT 2022 once a week while it is learning, two losses
                end the day (Werlein, Powell), and a real-money ticket in the
                PM after the AM won (paper only: Caleb, ICT Ep39)
  focus         a stock that is not one of today's FOCUS stocks in
                trader-us/watchlist.json (nasdaq-scanner inplay; TJR D29: one
                chart; D4: two at most). No focus list for today is a warning
  window        before no_entries_before or after no_entries_after (New York
                time), or the market is closed (a weekend, an NYSE/NASDAQ
                holiday, outside 09:30 to 16:00; on an early-close day the
                window ends earlier by the same amount)

day.py checks its own tickets with its own config (it holds "_day_py"): the
guide's risk, the news and the daily cap are already in it, so they are not
worked out again.

Not financial advice. Exit code 0 when every order passes, 1 when any order
is blocked. The verdicts go to trader-us/state/risk.json with a fingerprint of
each order, so nasdaq-broker only shows an order as ready if THIS exact order
passed today.
"""

import argparse
import datetime
import hashlib
import json
import os
import re
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "nasdaq-data"))
import us_data as E  # noqa: E402
import journal as JR  # noqa: E402
import newsday as N  # noqa: E402
import models as M  # noqa: E402

DEFAULTS = {
    "budget": None, "cash_buffer_pct": 10, "max_position_pct": 50, "max_order_usd": 12500,
    "min_order_usd": 100, "max_loss_per_trade_usd": 100, "max_daily_loss_usd": 300, "max_trades_per_day": 3,
    "max_orders_per_day": 10, "min_reward_risk": 1.0, "require_stop": True,
    "no_entries_before": "09:35", "no_entries_after": "15:30", "flat_by": "15:50",
    "fee_pct": 0.003, "slippage_pct": 0.05, "commission_per_share": 0.0, "commission_per_order": 0.0,
    "account_type": "cash", "broker_enforces_pdt": False, "earnings_blackout": True,
    "paper": True, "blocked": [], "allow_options": False, "allow_margin": False,
    "allow_short": False,
}
PDT_EQUITY = 25000.0         # the old FINRA line, for brokers that still keep it
PDT_TRADES = 3               # day trades allowed in 5 business days under it
ORDER_FIELDS = ("symbol", "side", "qty", "notional", "type", "time_in_force", "limit_price",
                 "stop_price", "trail_price", "trail_percent", "extended_hours", "client_order_id",
                 "order_class", "take_profit_limit_price", "stop_loss_stop_price",
                 "stop_loss_limit_price", "advanced_instructions")
PRICE_FIELDS = ("qty", "notional", "limit_price", "stop_price", "take_profit_limit_price",
                "stop_loss_stop_price", "stop_loss_limit_price")
TYPES = {"market", "limit", "stop", "stop_limit", "trailing_stop"}
TIFS = {"day", "gtc", "opg", "cls", "ioc", "fok"}
OCC = re.compile(r"^[A-Z]{1,6}\d{6}[CP]\d{8}$")
TICKER = re.compile(r"^[A-Z][A-Z0-9]{0,5}([.\-][A-Z]{1,2})?$")
HHMM = re.compile(r"^([01]?\d|2[0-3]):([0-5]\d)$")
CENT = 0.005
FRESH_MINUTES = 5
REF_WORDS = {"plan": "the plan's entry", "price": "the latest price", "limit": "the limit price",
             "stop price": "the stop price", "stale price": "an old price"}

OPEN = E.REG_OPEN
CLOSE = E.REG_CLOSE


class RiskError(Exception):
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
        raise RiskError("--now %s" % e)


def parse_utc(text):
    if not text:
        return None
    try:
        dt = datetime.datetime.fromisoformat(str(text).strip().replace("Z", "+00:00"))
    except ValueError:
        return None
    if dt.tzinfo is not None:
        dt = (dt - dt.utcoffset()).replace(tzinfo=None)
    return dt


def trading_day(d):
    """(is_trading_day, reason): Monday to Friday, minus NYSE/NASDAQ holidays."""
    return E.trading_day(d)


def hhmm(value, key):
    """"09:45" -> time(9, 45); None or "" -> None (that bound is off)."""
    if value in (None, "", False):
        return None
    m = HHMM.match(str(value).strip())
    if not m:
        raise RiskError("%s must be a New York time like \"09:35\", got %r" % (key, value))
    return datetime.time(int(m.group(1)), int(m.group(2)))


def _shift(t, hours):
    dt = datetime.datetime.combine(datetime.date(2000, 1, 1), t) - datetime.timedelta(hours=hours)
    return dt.time()


def window_check(now_et, c):
    """Reasons an entry cannot be placed now (ET time). Empty when the window is off."""
    before = hhmm(c.get("no_entries_before"), "no_entries_before")
    after = hhmm(c.get("no_entries_after"), "no_entries_after")
    if before is None and after is None:
        return [], []
    warns = []
    d, t = now_et.date(), now_et.time().replace(second=0, microsecond=0)
    if not E.calendar_known(d):
        warns.append("the holiday list does not cover %s yet: run us_data.py calendar --refresh"
                     % d.isoformat())
    ok, why = trading_day(d)
    stamp = E.cairo_et(E.et_to_utc(now_et), date=True)
    if not ok:
        return ["window: the US market is closed today (%s, %s)" % (why, stamp)], warns
    open_t, close = E.session(d)
    if t < open_t or now_et.time() >= close:
        return ["window: the market is closed (%s; the session is %s to %s)"
                % (stamp, E.et_clock(open_t, d), E.et_clock(close, d))], warns
    if close < CLOSE and after is not None:
        moved = (datetime.datetime.combine(d, after) - (datetime.datetime.combine(d, CLOSE) -
                                                          datetime.datetime.combine(d, close))).time()
        after = moved
        warns.append("early close today (the market closes %s): no new entries after %s"
                     % (E.et_clock(close, d), E.et_clock(after, d)))
    if before is not None and t < before:
        return ["window: no new entries before %s (it is %s)" % (E.et_clock(before, d),
                                                                    E.et_clock(t, d))], warns
    if after is not None and t > after:
        return ["window: no new entries after %s (it is %s)" % (E.et_clock(after, d),
                                                                   E.et_clock(t, d))], warns
    return [], warns


def business_days(today, n=5):
    """The last n trading days up to and including today, newest first."""
    out, d = [], today
    for _ in range(40):
        if trading_day(d)[0]:
            out.append(d.isoformat())
            if len(out) == n:
                break
        d -= datetime.timedelta(days=1)
    return out


# ---------------------------------------------------------------- files and helpers

def read_json(path, what, required=True):
    if not path or not os.path.exists(path):
        if required:
            raise RiskError("no %s at %s" % (what, path))
        return None
    try:
        with open(path, encoding="utf-8") as fh:
            return json.load(fh)
    except json.JSONDecodeError as e:
        raise RiskError("%s is not valid JSON: %s" % (path, e))


def fingerprint(order):
    """Same function in nasdaq-broker/ticket.py: the exact order that was checked."""
    core = {k: order[k] for k in ORDER_FIELDS if k in order and order[k] is not None}
    blob = json.dumps(core, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(blob.encode("utf-8")).hexdigest()[:16]


def _f(x):
    try:
        return float(x)
    except (TypeError, ValueError):
        return None


def money(x):
    x = float(x)
    return ("-" if x < 0 else "") + "$" + "{:,.2f}".format(abs(x)).replace(".00", "")


def _cent(x):
    """A price to the US step, half up: 86.475 -> 86.48; under $1 to the hundredth of a cent."""
    sc = 10000 if 0 < float(x) < 1 else 100
    return int(float(x) * sc + 0.5 + 1e-9) / float(sc)


def _p(x, ref=None):
    """A price for people; with ref, the step follows the stock's price (2.41 risk on 86.47)."""
    base = float(ref if ref is not None else x)
    return ("%.4f" if 0 < abs(base) < 1 else "%.2f") % float(x)


def account(cfg, portfolio, prices):
    """Starting account: cash and position values. No portfolio = a fresh
    account funded with the budget."""
    warnings = []
    if portfolio is None:
        budget = _f(cfg.get("budget"))
        if not budget:
            raise RiskError("no trader-us/portfolio.json and no budget in the config: "
                            "nothing to check the orders against")
        return {"cash": budget, "shares": {}, "values": {}}, warnings
    cash = _f(portfolio.get("cash"))
    if cash is None:
        raise RiskError("portfolio.json needs a \"cash\" number")
    shares, values = {}, {}
    for p in portfolio.get("positions", []):
        t = str(p.get("ticker") or p.get("symbol") or "").upper()
        if not t:
            continue
        n = _f(p.get("shares", p.get("qty")))
        if n is None:
            n = sum(_f(l.get("shares")) or 0 for l in p.get("lots", []))
        shares[t] = shares.get(t, 0) + n
        if prices.get(t):
            values[t] = shares[t] * prices[t]
        else:
            basis = sum(_f(l.get("cost")) or 0 for l in p.get("lots", []))
            values[t] = basis
            warnings.append("no price for %s: valued at its cost basis %s" % (t, money(basis)))
    return {"cash": cash, "shares": shares, "values": values}, warnings


def rec_day(rec):
    return str(rec.get("date") or str(rec.get("at", ""))[:10])


def rec_is_entry(rec):
    """nasdaq-broker logs the kind nasdaq-risk gave; older records: a buy is an entry."""
    k = rec.get("kind")
    if k:
        return k == "entry"
    return str(rec.get("side", "")).lower() == "buy"


ONE_TRADE_A_DAY = 1   # your rule (2026-12-14): one filled trade a day at most, by hand or from day.py, Double-Tap included


def trades_today(state, today):
    """What your one-trade-a-day rule counts from what you recorded today (trader-us/state/broker.json):
    each stock with a buy filled today (the partial fills of one trade are one trade), and each entry placed
    today that you have not recorded as cancelled since (ticket.py cancel): a live limit can still fill, so a
    second one beside it could make two trades. A cancelled entry that never filled is not a trade.
    -> sorted ["SYM filled", "SYM live"]"""
    recs = [r for r in (state or {}).get("orders", []) if rec_day(r) == today]
    filled = {str(r.get("symbol", "")).upper() for r in recs if r.get("status") == "filled" and rec_is_entry(r)}
    last = {}                                       # each placed entry's latest word: placed or cancelled
    for k, r in enumerate(recs):
        if r.get("status") in ("placed", "cancelled") and rec_is_entry(r):
            last[r.get("fingerprint") or ("#%d" % k)] = r
    live = {str(r.get("symbol", "")).upper() for r in last.values() if r.get("status") == "placed"} - filled
    return sorted(["%s filled" % s for s in filled] + ["%s live" % s for s in live])


def placed_today(state, today):
    """Orders recorded as placed today by nasdaq-broker."""
    out = []
    for rec in (state or {}).get("orders", []):
        if rec.get("status") == "placed" and rec_day(rec) == today:
            out.append(rec)
    return out


def day_trades(state, today):
    """Day trades in the last 5 business days: a (day, symbol) with both a buy
    and a sell placed or filled that day. An entry placed today counts too: it
    is meant to be flat by the close. Returns (count, sorted list of "day SYM")."""
    days = set(business_days(datetime.date.fromisoformat(today)))
    sides = {}
    for rec in (state or {}).get("orders", []):
        if rec.get("status") not in ("placed", "filled"):
            continue
        d = rec_day(rec)
        if d not in days:
            continue
        key = (d, str(rec.get("symbol", "")).upper())
        sides.setdefault(key, set()).add(str(rec.get("side", "")).lower())
        if d == today and rec.get("status") == "placed" and rec_is_entry(rec):
            sides[key].add("pending")
    hits = sorted("%s %s" % k for k, s in sides.items()
                  if ("buy" in s and "sell" in s) or (k[0] == today and "pending" in s))
    return len(hits), hits


# ---------------------------------------------------------------- the check

def check(orders, cfg, portfolio=None, prices=None, state=None, today=None, now=None, price_times=None,
          earnings=None, guide=None):
    """Pure function. Returns {"results": [...], "pass": n, "block": n, "warnings": [...]}.

    now          naive UTC (default: the real clock); its ET date is "today"
    price_times  {SYM: naive UTC time of that price}; None = every price counts as fresh
    earnings     {SYM: "YYYY-MM-DD HH:MM" New York time of the next earnings report}, or None
    guide        the guide's rules for today (guide_rules()), or None: {"verdict": the news verdict or None,
                 "caps": {model: {"max_loss", "text"}}, "daily": (dollars, why) or None, "week": {"before",
                 "cap", "models": {model: filled this week}, "learning": {model: cap}}, "day": journal.day_state,
                 "focus": [symbols] or None}"""
    c = dict(DEFAULTS)
    c.update({k: v for k, v in (cfg or {}).items() if not str(k).startswith("_")})
    prices = {str(k).upper(): float(v) for k, v in (prices or {}).items() if _f(v)}
    now_utc = now or parse_now(None)
    now_et = to_local(now_utc)
    today = today or now_et.date().isoformat()
    acct, top_warn = account(c, portfolio, prices)
    blocked = {str(b).upper() for b in c.get("blocked") or []}
    done_today = placed_today(state, today)
    count_today = len(done_today)
    entries_today = [r for r in done_today if rec_is_entry(r)]
    taken_today = trades_today(state, today)
    journal_filled = int(((guide or {}).get("week") or {}).get("today") or 0)   # day.py's and the trade log's
    loss_today = 0.0
    for r in entries_today:
        ml = _f(r.get("max_loss"))
        if ml is None:
            top_warn.append("an entry placed today (%s %s) has no max loss in the log; not counted in "
                            "the daily loss" % (r.get("side"), r.get("symbol")))
        else:
            loss_today += ml
    placed_keys = {(str(r.get("symbol", "")).upper(), r.get("side")) for r in done_today}
    win_reasons, win_warns = window_check(now_et, c)
    acct_type = str(c.get("account_type") or "cash").lower()
    if acct_type not in ("cash", "margin"):
        raise RiskError("account_type is cash or margin, got %r" % c.get("account_type"))
    settled = None
    if acct_type == "cash":
        if portfolio is not None and _f(portfolio.get("settled_cash")) is not None:
            settled = _f(portfolio["settled_cash"])
            for u in portfolio.get("unsettled") or []:     # sale money whose settlement day has come
                if str(u.get("settles", "")) <= today and _f(u.get("amount")):
                    settled += _f(u["amount"])
        else:
            settled = acct["cash"]
            top_warn.append("cash account: no \"settled_cash\" in portfolio.json, so all %s of cash counts as "
                            "settled. Copy the settled cash from your broker app (US trades settle the next "
                            "business day)" % money(settled))
        used = 0.0
        for r in entries_today:
            v = _f(r.get("value"))
            if v is None:
                top_warn.append("an entry placed today (%s %s) has no value in the log: it is not taken off "
                                "your settled cash" % (r.get("side"), r.get("symbol")))
            else:
                used += v
        settled -= used
    pdt = None
    if acct_type == "margin" and c.get("broker_enforces_pdt"):
        equity = acct["cash"] + sum(acct["values"].values())
        if equity < PDT_EQUITY - CENT:
            n_dt, which = day_trades(state, today)
            pdt = {"equity": equity, "count": n_dt, "which": which}
    next_day = E.add_trading_days(now_et.date(), 1)
    earn_until = datetime.datetime.combine(next_day, OPEN)
    earn_from = datetime.datetime.combine(now_et.date(), datetime.time(0, 0))
    seen = set()
    results = []
    batch_entries, batch_loss = 0, 0.0
    if not c.get("paper", True):
        top_warn.append("LIVE account (\"paper\": false): these orders use real money")
    top_warn.extend(win_warns)
    guide = guide or {}
    news = guide.get("verdict")
    daily, daily_why = (guide["daily"] if guide.get("daily") else
                        (_f(c.get("max_daily_loss_usd")), "your max_daily_loss_usd"))
    hm_now = now_et.strftime("%H:%M")

    def fresh(sym):
        if sym not in prices:
            return None
        if price_times is None:
            return prices[sym]
        t = price_times.get(sym)
        if t is None:
            return None
        age = (now_utc - t).total_seconds()
        return prices[sym] if -60 <= age <= FRESH_MINUTES * 60 else None

    for i, o in enumerate(orders, 1):
        reasons, warns, info = [], [], []
        later = []                       # entry-only reasons, turned into warnings for an exit
        sym = str(o.get("symbol", "")).strip().upper()
        side = str(o.get("side", "")).strip().lower()
        typ = str(o.get("type", "market")).strip().lower()
        tif = str(o.get("time_in_force", "day")).strip().lower()
        qty, notional = o.get("qty"), o.get("notional")
        plan = o.get("plan") if isinstance(o.get("plan"), dict) else {}
        oc = str(o.get("order_class") or "").strip().lower()
        legs = o.get("take_profit_limit_price") is not None or o.get("stop_loss_stop_price") is not None
        bracket = oc == "bracket" or (not oc and legs)
        value = None

        # format
        if not sym:
            reasons.append("format: no symbol")
        if side not in ("buy", "sell"):
            reasons.append("format: side must be buy or sell, got %r" % o.get("side"))
        if (qty is None) == (notional is None):
            reasons.append("format: give exactly one of qty or notional")
        for k in PRICE_FIELDS:
            if o.get(k) is not None:
                v = _f(o.get(k))
                if v is None or v <= 0:
                    reasons.append("format: %s must be a positive number, got %r" % (k, o.get(k)))
                elif not isinstance(o.get(k), str):
                    warns.append("write %s as a string (\"%s\"), the way the order files carry it"
                                 % (k, o.get(k)))
        if typ not in TYPES:
            reasons.append("format: unknown order type %r" % typ)
        if tif not in TIFS:
            reasons.append("format: unknown time_in_force %r" % tif)
        if notional is not None and (typ != "market" or tif != "day"):
            reasons.append("format: a notional (dollar) order must be a market order with time_in_force day")
        if typ in ("limit", "stop_limit") and o.get("limit_price") is None:
            reasons.append("format: a %s order needs a limit_price" % typ)
        if typ in ("stop", "stop_limit") and o.get("stop_price") is None:
            reasons.append("format: a %s order needs a stop_price" % typ)
        if o.get("extended_hours") and not (typ == "limit" and tif in ("day", "gtc")):
            reasons.append("format: extended hours needs a limit order with time_in_force day or gtc")
        if o.get("stop_loss_limit_price") is not None and o.get("stop_loss_stop_price") is None:
            reasons.append("format: stop_loss_limit_price needs a stop_loss_stop_price")
        if bracket:
            if notional is not None:
                reasons.append("format: a bracket order needs a whole-share qty, not a notional amount")
            elif _f(qty) is not None and abs(_f(qty) - round(_f(qty))) > 1e-9:
                reasons.append("format: a bracket order takes whole shares only, got qty %r" % qty)
            if tif not in ("day", "gtc"):
                reasons.append("format: a bracket order needs time_in_force day or gtc, got %r" % tif)
            if o.get("take_profit_limit_price") is None or o.get("stop_loss_stop_price") is None:
                reasons.append("format: a bracket order needs both take_profit_limit_price and "
                               "stop_loss_stop_price")
        elif oc or o.get("advanced_instructions"):
            warns.append("advanced order (%s): check every leg before you say yes"
                         % (oc or "advanced_instructions"))

        # asset
        if sym and OCC.match(sym.replace(" ", "")):
            if not c.get("allow_options"):
                reasons.append("asset: %s is an option contract; options are off "
                               "(\"allow_options\": false)" % sym)
            else:
                warns.append("option order: options can lose 100%% of what you pay")
        elif sym and ("/" in sym or not TICKER.match(sym)):
            reasons.append("asset: %s does not look like a US stock or ETF ticker; "
                           "this pack trades stocks and ETFs only" % sym)

        # the reference price: what one share costs to get in
        plan_entry = _f(plan.get("entry"))
        live = fresh(sym)
        ref, ref_from = None, None
        if typ in ("limit", "stop_limit"):
            ref, ref_from = _f(o.get("limit_price")), "limit"
        elif typ == "stop":
            ref, ref_from = _f(o.get("stop_price")), "stop price"
        if ref is None:
            cands = [(p, w) for p, w in ((plan_entry, "plan"), (live, "price")) if p]
            if cands:
                ref, ref_from = max(cands, key=lambda x: x[0])
                ref = _cent(ref)
                if live and ref_from == "price" and plan_entry and live > plan_entry + CENT:
                    info.append("%s last %s is above the plan's entry %s: the risk is measured from %s"
                                % (sym, _p(ref), _p(plan_entry), _p(ref)))
            elif sym in prices:
                ref, ref_from = prices[sym], "stale price"
        if plan_entry and live is None and sym in prices and price_times is not None and typ == "market":
            warns.append("the %s price in trader-us/prices.json is older than %d minutes: not used"
                         % (sym, FRESH_MINUTES))
        q = _f(qty)
        if notional is not None and _f(notional):
            value = _f(notional)
        elif q:
            if ref:
                value = q * ref

        # entry or exit
        held = acct["shares"].get(sym, 0.0)
        held_value = acct["values"].get(sym, 0.0)
        exiting = False
        if side == "sell" and held > 1e-9:
            if q is not None:
                exiting = q <= held + 1e-9
            elif value is not None:
                exiting = value <= held_value + CENT
        elif side == "buy" and held < -1e-9 and q is not None:
            exiting = q <= -held + 1e-9
        kind = "exit" if exiting else "entry"
        if kind == "entry" and value is None and q:
            later.append("price: no price for %s to size a %s-share order; add it to "
                         "trader-us/prices.json (nasdaq-alerts: alerts.py quote %s --write)" % (sym, qty, sym))

        # blocked list and size
        if sym in blocked:
            later.append("blocked: %s is on your blocked list" % sym)
        if value is not None:
            if value < float(c.get("min_order_usd") or 0) - CENT:
                later.append("size: %s is under your %s minimum order"
                             % (money(value), money(c["min_order_usd"])))
            if c.get("max_order_usd") and value > float(c["max_order_usd"]) + CENT:
                later.append("size: %s is over your %s max order"
                             % (money(value), money(c["max_order_usd"])))

        # the guide's entry: a limit at the model's price, in its window, on a trade day
        if kind == "entry" and side == "buy":
            if typ != "limit":
                later.append("chase: a %s buy chases the move; the guide's setups enter with a BUY LIMIT at the "
                             "model's entry (ICT checklist 15). Make the order with nasdaq-budget" % typ.replace("_", " "))
            pday = str(plan.get("date") or "")[:10]
            if pday and pday != today:
                later.append("expired: the plan is for %s and today is %s in New York: never chase an old setup"
                             % (pday, today))
            elif plan.get("good_until") and HHMM.match(str(plan["good_until"])) and \
                    hm_now >= str(plan["good_until"]).zfill(5):
                later.append("expired: the limit was good until %s; cancel it, never chase (wait for the next setup)"
                             % E.et_clock(plan["good_until"], now_et.date()))
            elif plan.get("good_from") and HHMM.match(str(plan["good_from"])) and \
                    hm_now < str(plan["good_from"]).zfill(5):
                info.append("place it at %s, not before (the 5-minute heads-up); skip it if %s is back at %s by then"
                            % (E.et_clock(plan["good_from"], now_et.date()), sym,
                               _p(_f(plan.get("entry")) or 0) if plan.get("entry") else "the entry"))
            wk = guide.get("week")
            if wk:
                n_week = wk["before"] + max(len(entries_today), wk.get("today", 0)) + batch_entries
                if wk["cap"] and n_week >= wk["cap"]:
                    later.append("week: %d trades this week already, max_trades_per_week %d (Powell trades about 3 a "
                                 "week; TJR D44: the best traders take most days off)" % (n_week, wk["cap"]))
                m = plan.get("model")
                lc = (wk.get("learning") or {}).get(m)
                if lc and (wk.get("models") or {}).get(m, 0) >= lc:
                    later.append("week: %s has had its %d trade%s this week: ICT's one a week while a model is "
                                 "learning (Ep1)" % (M.NAMES.get(m, m), lc, "" if lc == 1 else "s"))
            dst = guide.get("day")
            if dst:
                if dst.get("losses", 0) >= 2:
                    later.append("day: two losses today: done for the day (Werlein, Powell)")
                if dst.get("am_won") and hm_now >= "12:00":
                    if c.get("paper", True):
                        info.append("the AM won today: the PM is paper only (Caleb, ICT Ep39)")
                    else:
                        later.append("day: the AM won today, so the PM is paper only (Caleb, ICT Ep39)")
            fl = guide.get("focus")
            if fl is not None and sym not in fl:
                later.append("focus: %s is not one of today's focus stocks (%s; TJR D29: one chart; D4: two "
                             "at most, never thirty)" % (sym, ", ".join(fl) or "none today"))
            elif fl is None and guide:
                warns.append("no focus list for today: nasdaq-scanner scan.py inplay picks the one stock (two at most) to "
                             "trade (TJR D4, D29)")
            if news is not None:
                if not news.get("trade", True):
                    later.append("news: a study day (%s): watch and journal, no ticket"
                                 % ("; ".join(news.get("reasons") or []) or "the guide's news rules"))
                else:
                    bl = N.blocked_at(news, hm_now)
                    if bl:
                        later.append("news: %s; no new entry inside the blackout" % bl)

        # account effects, simulated in order
        cash = acct["cash"]
        total = cash + sum(acct["values"].values())
        buffer_usd = total * float(c.get("cash_buffer_pct") or 0) / 100.0
        if value is not None and side == "buy" and kind == "entry":
            after_cash = cash - value
            if after_cash < -CENT and not c.get("allow_margin"):
                later.append("cash: needs %s but only %s cash; that would be margin (borrowed money)"
                             % (money(value), money(cash)))
            elif after_cash < buffer_usd - CENT:
                later.append("cash: leaves %s cash, under your %s%% buffer of %s"
                             % (money(max(after_cash, 0)), _pct(c["cash_buffer_pct"]), money(buffer_usd)))
            if settled is not None and value > settled + CENT:
                later.append("settled cash: this buy needs %s of settled cash and %s is left today. In a cash "
                             "account a stock bought with unsettled money and sold the same day is a good-faith "
                             "violation (US trades settle T+1: a sale today pays out tomorrow)"
                             % (money(value), money(max(settled, 0))))
            pos_after = held_value + value
            limit = total * float(c.get("max_position_pct") or 100) / 100.0
            if total > 0 and pos_after > limit + CENT:
                later.append("position: %s would be %s, %.1f%% of the %s account, over your %s%% cap"
                             % (sym, money(pos_after), 100.0 * pos_after / total, money(total),
                                _pct(c["max_position_pct"])))
        if side == "sell" and sym and kind == "entry":
            if q is not None:
                over = q > held + 1e-9
            elif value is not None:
                over = value > held_value + CENT
            else:
                over = held <= 0
            if over and not c.get("allow_short"):
                reasons.append("short: selling more %s than you hold (%s shares); short selling is off. "
                               "If you bought it, record the fill first (ticket.py fill)" % (sym, _num(held)))

        # day-trade checks: stop, loss, reward:risk, daily loss, trades, window, PDT, earnings
        max_loss = risk_ps = rr = stop = target = None
        if kind == "entry" and side in ("buy", "sell"):
            long = side == "buy"
            leg_stop, plan_stop = _f(o.get("stop_loss_stop_price")), _f(plan.get("stop"))
            stop = leg_stop if leg_stop else plan_stop
            target = _f(o.get("take_profit_limit_price")) or _f(plan.get("target"))
            if leg_stop and plan_stop and abs(leg_stop - plan_stop) > CENT:
                warns.append("the bracket stop %s differs from the plan's stop %s: the bracket's is the one "
                             "the broker uses" % (_p(leg_stop), _p(plan_stop)))
            if stop and not leg_stop:
                warns.append("the stop %s is in the plan only, not at the broker: set a stop alert "
                             "(nasdaq-alerts: alerts.py add --from-plan)" % _p(stop))
            if not stop:
                if c.get("require_stop", True):
                    later.append("stop: no stop. Every entry needs one (\"require_stop\": true): a "
                                 "stop_loss_stop_price, from nasdaq-exit and nasdaq-budget")
                else:
                    warns.append("no stop: the max loss is not capped, so it is not counted in the daily loss")
            elif ref:
                if (long and stop >= ref - CENT) or (not long and stop <= ref + CENT):
                    later.append("stop: the stop %s must be %s the entry %s for a %s"
                                 % (_p(stop), "below" if long else "above", _p(ref), side))
                else:
                    sc = 10000 if ref < 1 else 100     # US steps: $0.0001 under $1
                    risk_c = int(round(abs(ref - stop) * sc))
                    risk_ps = risk_c / float(sc)
                    # as models.cost_r counts it: fees both sides, slippage where an order leaves at market (the
                    # stop-loss; the entry too unless it is a limit), commission both sides
                    slip_on = stop if typ == "limit" else ref + stop
                    cost_ps = round(float(c.get("fee_pct") or 0) / 100.0 * (ref + stop)
                                    + float(c.get("slippage_pct") or 0) / 100.0 * slip_on
                                    + 2 * float(c.get("commission_per_share") or 0), 4)
                    shares = q if q is not None else ((value or 0) / ref)
                    order_fees = 2 * float(c.get("commission_per_order") or 0) if shares else 0.0
                    max_loss = round(shares * (risk_ps + cost_ps) + order_fees, 2)
                    cap = _f(c.get("max_loss_per_trade_usd"))
                    gcap = (guide.get("caps") or {}).get(plan.get("model"))
                    if gcap and (not cap or gcap["max_loss"] < cap):
                        cap, cap_text = gcap["max_loss"], "the guide's %s for this ticket: %s" % (
                            money(gcap["max_loss"]), gcap["text"])
                    else:
                        cap_text = "your %s max loss per trade" % money(cap or 0)
                    if cap and max_loss > cap + CENT:
                        later.append("loss: %s shares x (%s risk + %.4f costs) a share%s = %s at the stop, over %s"
                                     % (_num(shares), _p(risk_ps, ref), cost_ps,
                                        (" + %s order fees" % money(order_fees)) if order_fees else "",
                                        money(max_loss), cap_text))
                    min_rr = _f(c.get("min_reward_risk"))
                    if target:
                        if (long and target <= ref + CENT) or (not long and target >= ref - CENT):
                            later.append("target: the target %s must be %s the entry %s"
                                         % (_p(target), "above" if long else "below", _p(ref)))
                        else:
                            rr = round(int(round(abs(target - ref) * sc)) / float(risk_c), 2)
                            if min_rr and rr < min_rr - 1e-9:
                                later.append("reward:risk: %.2f (target %s, entry %s, stop %s) is under your "
                                             "minimum %s" % (rr, _p(target), _p(ref), _p(stop), _num(min_rr)))
                    elif min_rr:
                        later.append("reward:risk: no target to measure it against (min_reward_risk %s)"
                                     % _num(min_rr))
            if daily and max_loss is not None:
                used = loss_today + batch_loss
                if used + max_loss > daily + CENT:
                    later.append("daily loss: %s already at risk today plus %s for this one = %s, over the day's %s "
                                 "(%s; TJR D29: the day's tickets share it)"
                                 % (money(used), money(max_loss), money(used + max_loss), money(daily), daily_why))
            taken = taken_today + (["%d filled ticket%s in the setup journal" % (
                journal_filled, "" if journal_filled == 1 else "s")] if journal_filled else []) + (
                ["%d entr%s passed earlier in this batch" % (batch_entries, "y" if batch_entries == 1 else "ies")]
                if batch_entries else [])
            if taken and len(taken_today) + journal_filled + batch_entries >= ONE_TRADE_A_DAY:
                later.append("one trade a day: today already has %s (your rule, 2026-12-14: one filled trade a day "
                             "at most, by hand or from day.py, Powell's Double-Tap included; cancel a live entry "
                             "that never filled with ticket.py cancel)" % "; ".join(taken))
            cap_t = int(c.get("max_trades_per_day") or 0)
            if cap_t and len(entries_today) + batch_entries >= cap_t:
                later.append("trades: %d entries placed today plus %d passed earlier in this batch, your limit "
                             "is %d a day" % (len(entries_today), batch_entries, cap_t))
            later.extend(win_reasons)
            if pdt is not None:
                if pdt["count"] >= PDT_TRADES:
                    later.append("day trades: %d day trades in the last 5 business days (%s) and a %s margin "
                                 "account, under $25,000: your broker keeps the pattern-day-trader rule "
                                 "(\"broker_enforces_pdt\": true), so a 4th would flag the account"
                                 % (pdt["count"], ", ".join(pdt["which"]), money(pdt["equity"])))
                else:
                    info.append("day trades in the last 5 business days: %d of %d (pattern-day-trader rule on)"
                                % (pdt["count"], PDT_TRADES))
            if c.get("earnings_blackout"):
                ew = (earnings or {}).get(sym)
                when = None
                if ew:
                    try:
                        when = datetime.datetime.strptime(str(ew)[:16], "%Y-%m-%d %H:%M")
                    except ValueError:
                        try:
                            when = datetime.datetime.combine(datetime.date.fromisoformat(str(ew)[:10]),
                                                             datetime.time(12, 0))
                        except ValueError:
                            when = None
                if when is not None and earn_from <= when < earn_until:
                    later.append("earnings: %s reports earnings %s, before the next open "
                                 "(\"earnings_blackout\": true)" % (sym, E.et_clock(when, date=True)))
                elif when is None:
                    warns.append("earnings: no earnings date for %s in trader-us/earnings.json; check that it "
                                 "does not report today (nasdaq-scanner writes the dates)" % sym)
            if stop and ref and risk_ps:
                info.append("entry %s (%s), stop %s, target %s: risk %s a share"
                            % (_p(ref), REF_WORDS.get(ref_from, ref_from), _p(stop),
                               _p(target) if target else "none", _p(risk_ps, ref)))
                info.append("max loss %s%s, reward:risk %s%s"
                            % (money(max_loss), (" (limit %s)" % money(cap)) if cap else "",
                               ("%.2f" % rr) if rr is not None else "n/a",
                               (" (min %s)" % _num(c["min_reward_risk"])) if _f(c.get("min_reward_risk")) else ""))
            if daily or cap_t:
                info.append("today before this: %d of %s trades, %s of %s daily loss"
                            % (len(entries_today) + batch_entries, cap_t or "unlimited",
                               money(loss_today + batch_loss), money(daily) if daily else "no limit on"))

        # duplicates and the daily order limit
        key = (sym, side)
        if key in seen:
            later.append("duplicate: a second %s %s in this batch" % (side, sym))
        if key in placed_keys:
            later.append("duplicate: a %s %s was already placed today" % (side, sym))
        passed_so_far = sum(1 for r in results if r["verdict"] == "PASS")
        cap_n = int(c.get("max_orders_per_day") or 0)
        if cap_n and count_today + passed_so_far >= cap_n:
            later.append("daily limit: %d placed today plus %d passed earlier in this batch, "
                         "your limit is %d a day" % (count_today, passed_so_far, cap_n))
        seen.add(key)

        if kind == "entry":
            reasons.extend(later)
        else:
            warns.extend("exit, not blocked: " + x for x in later)

        verdict = "BLOCK" if reasons else "PASS"
        if verdict == "PASS":
            if kind == "entry" and side in ("buy", "sell"):
                batch_entries += 1
                batch_loss += max_loss or 0.0
                if settled is not None and side == "buy" and value is not None:
                    settled -= value
                if pdt is not None:
                    pdt["count"] += 1
                    pdt["which"] = pdt["which"] + ["%s %s (this batch)" % (today, sym)]
            if side == "buy":
                if value is not None:
                    acct["cash"] -= value
                    acct["values"][sym] = acct["values"].get(sym, 0.0) + value
                if q is not None:
                    acct["shares"][sym] = held + q
                elif ref and value is not None:
                    acct["shares"][sym] = held + value / ref
            elif side == "sell":
                if value is not None:
                    acct["cash"] += value
                    acct["values"][sym] = max(acct["values"].get(sym, 0.0) - value, 0.0)
                if q is not None:
                    acct["shares"][sym] = held - q
                elif ref and value is not None:
                    acct["shares"][sym] = held - value / ref
        results.append({
            "index": i, "symbol": sym, "side": side, "kind": kind,
            "amount": money(_f(notional) or 0) if notional is not None else ("%s shares" % qty),
            "value_usd": round(value, 2) if value is not None else None,
            "entry_ref": round(ref, 2) if ref else None, "entry_ref_from": ref_from,
            "stop": stop, "target": target, "risk_per_share": risk_ps, "max_loss": max_loss,
            "reward_risk": rr, "fingerprint": fingerprint(o), "verdict": verdict,
            "reasons": reasons, "warnings": warns, "info": info,
        })

    return {
        "date": today,
        "now_new_york": now_et.strftime("%Y-%m-%d %H:%M"),
        "now_cairo": E.et_to_cairo(now_et).strftime("%Y-%m-%d %H:%M"),
        "paper": bool(c.get("paper", True)),
        "results": results,
        "pass": sum(1 for r in results if r["verdict"] == "PASS"),
        "block": sum(1 for r in results if r["verdict"] == "BLOCK"),
        "warnings": top_warn,
        "cash_after": round(acct["cash"], 2),
        "today": {"orders_placed": count_today, "entries_placed": len(entries_today),
                  "loss_at_risk": round(loss_today, 2)},
        "account_type": acct_type,
        "settled_cash_after": round(settled, 2) if settled is not None else None,
    }


def _pct(x):
    x = float(x)
    return str(int(x)) if x == int(x) else ("%.2f" % x)


def _num(x):
    x = float(x)
    return str(int(x)) if x == int(x) else ("%.4f" % x).rstrip("0")


def report(res):
    lines = []
    for w in res["warnings"]:
        lines.append("WARNING: " + w)
    if res["warnings"]:
        lines.append("")
    for r in res["results"]:
        lines.append("%-5s #%d %s %s %s, %s" % (r["verdict"], r["index"], r["side"], r["symbol"], r["amount"],
                                                r["kind"]))
        for x in r.get("info", []):
            lines.append("          " + x)
        for x in r["reasons"]:
            lines.append("        - " + x)
        for x in r["warnings"]:
            lines.append("        ~ " + x)
    lines.append("")
    lines.append("%d passed, %d blocked at %s. Cash after the passed orders: %s%s (%s, %s account)."
                 % (res["pass"], res["block"], E.et_clock(res["now_new_york"], date=True), money(res["cash_after"]),
                    (", settled %s" % money(res["settled_cash_after"])) if res.get("settled_cash_after") is not None
                    else "", "paper" if res["paper"] else "LIVE", res.get("account_type", "cash")))
    if res["block"]:
        lines.append("Blocked orders do not go to the broker. Fix the order or your rules, then check again.")
    else:
        lines.append("Every order passed. nasdaq-broker prints each ticket; you enter it yourself in your broker app.")
    lines.append("Education and tooling, not financial advice.")
    return "\n".join(lines)


def load_prices(pdoc):
    """prices.json -> ({SYM: price}, {SYM: price time as naive UTC or None}).

    The price time is the quote's own time (detail.time), else when it was fetched
    (detail.fetched), else the file's as_of."""
    if not isinstance(pdoc, dict):
        return {}, {}
    prices = pdoc.get("prices", pdoc)
    if not isinstance(prices, dict):
        return {}, {}
    out, times = {}, {}
    as_of = parse_utc(pdoc.get("as_of"))
    detail = pdoc.get("detail") or {}
    for s, p in prices.items():
        if _f(p) is None:
            continue
        s = str(s).upper()
        out[s] = float(p)
        d = detail.get(s) or {}
        times[s] = parse_utc(d.get("time")) or parse_utc(d.get("fetched")) or as_of
    return out, times


def guide_rules(orders, cfg, day, journal=None, calendar=None, watchlist=None):
    """The guide's rules for today's orders: the news verdict, each model's max loss per ticket (the same
    journal.ticket_risk nasdaq-budget sized it with) and the day's risk cap. None for day.py's own config
    ("_day_py"): day.py has worked them out already."""
    if (cfg or {}).get("_day_py"):
        return None
    c = dict(DEFAULTS)
    c.update({k: v for k, v in (cfg or {}).items() if not str(k).startswith("_")})
    c.setdefault("max_trades_per_week", 3)
    v = N.verdict(day, N.load(calendar or N.LOCAL), c)
    doc = JR.load(journal or JR.JOURNAL)
    caps = {}
    for o in orders:
        plan = o.get("plan") if isinstance(o, dict) and isinstance(o.get("plan"), dict) else {}
        m = plan.get("model")
        if m in JR.GUIDE_RISK and v.get("trade"):
            tr = JR.ticket_risk(c, m, doc, v, day, plan.get("bias_size") or 1.0, plan.get("bias_notes"))
            if m not in caps or tr["max_loss"] < caps[m]["max_loss"]:
                caps[m] = {"max_loss": tr["max_loss"], "text": JR.risk_parts(tr)}
    focus = None
    wl = E.read_json(watchlist or os.path.join(E.WORK, "watchlist.json"), {}) or {}
    if isinstance(wl, dict) and wl.get("mode") == "inplay" and wl.get("date") == day.isoformat():
        focus = [str(x).upper() for x in wl.get("focus") or []]
    learning = dict((m, n) for m, n in JR.LEARNING_WEEK.items() if not JR.gate(doc, m)["open"])
    # the orders you place are longs: day.py's paper shorts never count against them
    today = [s for s in doc["setups"] if s.get("ticketed") and s["date"] == day.isoformat() and JR.on_side(s, "long")
             and (s.get("result") or {}).get("status") in JR.FILLED]
    week = {"before": JR.week_trades(doc, day, side="long"), "today": len(today),
            "cap": int(c.get("max_trades_per_week", 3) or 0),
            "models": dict((m, JR.week_trades(doc, day, m, side="long") + sum(
                1 for s in today if s["model"] == m)) for m in JR.GUIDE_RISK),
            "learning": learning}
    return {"verdict": v, "caps": caps, "daily": JR.daily_cap(c), "week": week,
            "day": JR.day_state(doc, day, side="long"), "focus": focus}


def main(argv=None):
    ap = argparse.ArgumentParser(description="Check proposed orders against your limits (nasdaq-risk).")
    w = E.WORK
    ap.add_argument("--orders", default=os.path.join(w, "orders.json"))
    ap.add_argument("--config", default=E.CONFIG)
    ap.add_argument("--portfolio", default=os.path.join(w, "portfolio.json"),
                    help="your account; if missing, a fresh account funded with the budget")
    ap.add_argument("--prices", default=os.path.join(w, "prices.json"))
    ap.add_argument("--earnings", default=os.path.join(w, "earnings.json"), help="next earnings dates")
    ap.add_argument("--state", default=os.path.join(w, "state", "broker.json"), help="what nasdaq-broker placed today")
    ap.add_argument("--now", help="pretend it is this time: \"2026-12-07 09:36\" (New York) or \"... 16:36 Cairo\"")
    ap.add_argument("--today", help="YYYY-MM-DD (default: today in New York)")
    ap.add_argument("--journal", default=JR.JOURNAL, help="the setup journal the drawdown ladder reads "
                    "(default trader-us/journal-models.json)")
    ap.add_argument("--watchlist", default=os.path.join(w, "watchlist.json"),
                    help="today's focus stocks (nasdaq-scanner scan.py inplay)")
    ap.add_argument("--out", default=os.path.join(w, "state", "risk.json"), help="where the verdicts are recorded")
    ap.add_argument("--no-write", action="store_true", help="do not record the verdicts")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)
    try:
        now = parse_now(a.now)
        if a.today and not re.match(r"^\d{4}-\d{2}-\d{2}$", a.today):
            raise RiskError("--today wants a date like 2026-12-07")
        doc = read_json(a.orders, "orders file (run nasdaq-budget first)")
        orders = doc.get("orders", doc) if isinstance(doc, dict) else doc
        if not isinstance(orders, list) or not orders:
            raise RiskError("no orders in %s" % a.orders)
        cfg = read_json(a.config, "config", required=False) or {}
        portfolio = read_json(a.portfolio, "portfolio", required=False)
        pdoc = read_json(a.prices, "prices", required=False) or {}
        prices, times = load_prices(pdoc)
        state = read_json(a.state, "broker state", required=False)
        edoc = read_json(a.earnings, "earnings dates", required=False) or {}
        earnings = {str(k).upper(): v for k, v in (edoc.get("earnings", edoc) if isinstance(edoc, dict) else {}).items()
                    if isinstance(v, str)}
        day = datetime.date.fromisoformat(a.today) if a.today else to_local(now).date()
        guide = guide_rules(orders, cfg, day, a.journal, watchlist=a.watchlist)
        res = check(orders, cfg, portfolio, prices, state, a.today, now, times, earnings, guide)
        if pdoc.get("as_of"):
            res["prices_as_of"] = pdoc["as_of"]
        if not a.no_write:
            d = os.path.dirname(a.out)
            if d:
                os.makedirs(d, exist_ok=True)
            rec = dict(res)
            rec["checked_at"] = datetime.datetime.now(datetime.timezone.utc).replace(
                microsecond=0, tzinfo=None).strftime("%Y-%m-%dT%H:%M:%SZ")
            rec["orders_file"] = a.orders
            tmp = a.out + ".tmp"
            with open(tmp, "w", encoding="utf-8") as fh:
                json.dump(rec, fh, indent=2)
                fh.write("\n")
            os.replace(tmp, a.out)
    except RiskError as e:
        print("check.py: %s" % e, file=sys.stderr)
        return 1
    print(json.dumps(res, indent=2) if a.json else report(res))
    return 1 if res["block"] else 0


if __name__ == "__main__":
    sys.exit(main())
