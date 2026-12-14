#!/usr/bin/env python3
"""Trade Log for nasdaq-journal: your own fills, journaled the study guide's way. No network.

Every trade you take (paper or real) gets one row in trader-us/journal.csv once it is closed, and its
setup in trader-us/journal-models.json gets your real result (the models' playback is kept beside it),
so the drawdown ladder, the daily and weekly caps, the edge gate, back-to-paper and the weekend review
count what you actually did, not only what the playback says.

    python3 tradelog.py log --from-plan --exit 100.50x4 --exit 101.20x2 --exit 99.00 \\
        --fill-time 09:57 --exit-time 10:41 --low 98.60 --followed yes \\
        --compliance "I placed the limit at 09:55 and moved the stop to breakeven at TP1" \\
        --emotion calm --improve "I let the runner work" --note "I waited for my price and it came to me"
    python3 tradelog.py log --ticker NET --model ict2022 --entry 99.00 --stop 98.00 --target 102.00 \\
        --shares 9 --exit 98.00 --date 2026-12-07
    python3 tradelog.py week                        # this week, Monday to Sunday (New York dates)
    python3 tradelog.py week --date 2026-12-07 --json
    python3 tradelog.py show --last 10

--from-plan reads trader-us/plan.json (nasdaq-exit, or day.py's ticket): the stock, the model, the
setup, its grade, confluences and daily bias, the entry, stop, TP1, TP2, target, the setup's time
and the limit's window; the share count comes from trader-us/orders.json (nasdaq-budget) when you
give no --shares. Any flag you give wins over the plan.

A row is TJR D46's seven-part journal with ICT Ep4's measures:
  1 the stock          one: your focus stock (TJR D4, D29)
  2 the session        AM or PM (the fill's time, else the setup's)
  3 the risk           dollars at the stop and the percent of your budget (1-3% max: TJR D13)
  4 confluences        the setup's, with its daily bias
  5 plan compliance    --followed yes|no|partly and --compliance, in written sentences
  6 emotions           --emotion and --cause, the root cause (TJR D15: the problem, why, the root
                       emotion, the action that fixes it)
  7 improvements       --improve: audit a win as strictly as a loss (on a win the log asks TJR D21's five
                       questions: the bias aligned, the PD array, the confirmation, the take-profits at
                       liquidity, the stop to breakeven)
  Werlein's 2x2        --followed against the result: good process + profit, + loss (variance), bad
                       process + loss, bad process + profit (the most dangerous trap)
  ICT Ep4              the minutes from the setup (the structure shift) to your fill, the fill's
                       clock time, how long you held, the most it went against you before it paid
                       (--low, in R) and whether it reached the internal liquidity (TP1) and the
                       external (the target): the highest price you saw (--high, else your best exit)
  ICT Ep27             --note: factual and positive, in the first person

The numbers, to the cent (Decimal; $0.0001 under $1):
  exits     --exit PRICExSHARES once per sale (TP1, TP2, the rest); a last --exit PRICE takes the
            shares left. The exit price is the shares-weighted average.
  fees      --fees DOLLARS, what your broker charged; else your config's fee_pct of both sides'
            value and commission_per_share each side (the fills already hold any slippage)
  pnl_usd   (average exit - entry) x shares - fees
  pnl_r     pnl_usd / (shares x (entry - stop)): R after costs, measured on the planned stop.
            -1R is a clean stop-out; under -1.05R the stop filled past its price or was not at the
            broker: a rule broken, not bad luck.
  win       a pnl_r above +0.05R; a loss under -0.05R; between is breakeven (not a win)

The week (week): your trades, win rate, average R, total dollars, the largest loss (from the trade log
the backup's trader-journal kept), then the guide's: each model, plan compliance, the rules broken,
ICT Ep4's medians, internal and external liquidity reached, your emotions, and the losing-week streak
(TJR D41: two losing days are not a losing streak; two or three losing weeks are).

Refused, with the reason: a stop at or above the entry (there is no R without risk), shares or exits
that do not add up, a price that is not above 0, a date that is not YYYY-MM-DD, the same setup logged
twice. Never places, edits or cancels an order. Exit codes: 0 done, 1 refused or an error.
Education and tooling, not financial advice.
"""

import argparse
import csv
import datetime
import json
import os
import re
import statistics
import sys
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "nasdaq-data"))
import us_data as E  # noqa: E402
import journal as JR  # noqa: E402
import models as M  # noqa: E402

LOG = os.path.join(E.WORK, "journal.csv")
PLAN = os.path.join(E.WORK, "plan.json")
ORDERS = os.path.join(E.WORK, "orders.json")
FIELDS = ["date", "ticker", "model", "setup", "grade", "session", "account", "entry", "stop", "tp1", "tp2", "target",
          "shares", "exits", "exit_price", "fees_usd", "pnl_usd", "pnl_r", "result", "reason", "risk_usd", "risk_pct",
          "setup_time", "fill_time", "exit_time", "mss_to_fill_min", "held_min", "mae_r", "irl", "erl",
          "followed", "compliance", "confluences", "bias", "emotion", "cause", "improve", "note"]
CENT = Decimal("0.01")
BE_R = Decimal("0.05")
REASONS = ("target", "tp", "be", "stop", "time", "flat", "invalid", "manual")
NOTE = ("A paper result is not a live result: real fills, slippage and nerves are worse. "
        "Education and tooling, not financial advice.")


class LogError(Exception):
    pass


# ---------------------------------------------------------------- numbers (Decimal)

def D(x, what="a number"):
    try:
        if isinstance(x, float):
            return Decimal(repr(x))
        return Decimal(str(x).strip().lstrip("$").replace(",", ""))
    except (InvalidOperation, ValueError):
        raise LogError("%s is not a number: %r" % (what, x))


def tick(p):
    """US price steps: $0.0001 under $1, else a cent."""
    return Decimal("0.0001") if p < 1 else CENT


def price(x, what):
    v = D(x, what)
    if v <= 0:
        raise LogError("%s must be above 0: %s" % (what, x))
    return v.quantize(tick(v), rounding=ROUND_HALF_UP)


def cents(x):
    return D(x).quantize(CENT, rounding=ROUND_HALF_UP)


def money(x):
    x = D(x).quantize(CENT, rounding=ROUND_HALF_UP)
    return ("-$%s" if x < 0 else "$%s") % format(abs(x), ",f")


def r_text(x):
    return "%+.2fR" % float(x)


def parse_date(text):
    try:
        return datetime.datetime.strptime(str(text).strip()[:10], "%Y-%m-%d").date()
    except ValueError:
        raise LogError("the date must be YYYY-MM-DD: %r" % (text,))


def one_line(text):
    return " ".join(str(text or "").split())


def hhmm(text, day, what):
    """A typed time of day -> "HH:MM" New York ("09:57" is New York, "16:57 Cairo" is converted)."""
    if not text:
        return ""
    try:
        return E.parse_hhmm_et(text, day).strftime("%H:%M")
    except ValueError:
        raise LogError("%s wants a time like 09:57 (New York) or \"16:57 Cairo\", not %r" % (what, text))


def minutes(a, b):
    if not a or not b:
        return None
    t = lambda x: int(x[:2]) * 60 + int(x[3:5])      # noqa: E731
    return t(b) - t(a)


# ---------------------------------------------------------------- the trade

EXIT = re.compile(r"^\s*\$?([0-9][0-9,]*\.?[0-9]*)\s*(?:[x*@]\s*([0-9]+))?\s*$", re.I)


def parse_exits(items, shares):
    """["100.50x4", "101.20x2", "99.00"] -> [(price, shares)]; a last exit without shares takes the rest."""
    if not items:
        raise LogError("give the exit: --exit PRICE, or --exit PRICExSHARES once per sale")
    out, open_ = [], None
    for k, it in enumerate(items):
        m = EXIT.match(str(it))
        if not m:
            raise LogError("--exit wants PRICE or PRICExSHARES (like 100.50x4), not %r" % it)
        p = price(m.group(1), "the exit price")
        if m.group(2):
            n = int(m.group(2))
            if n <= 0:
                raise LogError("an exit sells at least 1 share: %r" % it)
            out.append([p, n])
        elif k == len(items) - 1:
            open_ = p
        else:
            raise LogError("only the last --exit may leave out its shares (it takes the rest): %r" % it)
    sold = sum(n for _, n in out)
    if shares is None:
        if open_ is not None:
            raise LogError("how many shares? Give --shares N (or the shares of every exit)")
        shares = sold
    if open_ is not None:
        if shares - sold <= 0:
            raise LogError("the exits with shares already sell %d of your %d shares: nothing left for %s"
                           % (sold, shares, open_))
        out.append([open_, shares - sold])
    elif sold != shares:
        raise LogError("the exits sell %d shares and you bought %d: every share has to come out "
                       "(no overnight holds)" % (sold, shares))
    return out, shares


def compute(entry, stop, exits, shares, fees=None, cfg=None):
    """One long trade -> {entry, stop, exits, shares, exit_price, fees, pnl_usd, pnl_r, gross_r}."""
    entry, stop = price(entry, "the entry"), price(stop, "the stop")
    if stop >= entry:
        raise LogError("the stop (%s) must be under the entry (%s): there is no R without risk" % (stop, entry))
    try:
        n = int(D(shares, "shares")) if shares is not None else None
    except (ValueError, ArithmeticError):
        raise LogError("shares is not a number: %r" % (shares,))
    if n is not None and (D(shares) != n or n <= 0):
        raise LogError("shares must be a whole number above 0: %s" % shares)
    xs, n = parse_exits(exits, n)
    sold = sum(p * k for p, k in xs)
    avg = (sold / n).quantize(Decimal("0.0001"), rounding=ROUND_HALF_UP)
    if fees is None:
        c = cfg or {}
        fee_pct = D(c.get("fee_pct", 0.003) or 0)
        comm = D(c.get("commission_per_share", 0) or 0)
        fees = fee_pct / 100 * (entry * n + sold) + 2 * comm * n
    fees = cents(fees)
    if fees < 0:
        raise LogError("fees cannot be negative: %s" % fees)
    gross = sold - entry * n
    pnl = cents(gross - fees)
    risk = (entry - stop) * n
    return {"entry": entry, "stop": stop, "exits": xs, "shares": n, "exit_price": avg, "fees": fees, "pnl_usd": pnl,
            "pnl_r": (pnl / risk).quantize(CENT, rounding=ROUND_HALF_UP),
            "gross_r": (gross / risk).quantize(CENT, rounding=ROUND_HALF_UP), "risk_usd": cents(risk),
            "risk_exact": risk, "r_exact": pnl / risk}   # the counters' R: the net dollars over the risk (ASTRA-10)


def exits_text(xs):
    return " ".join("%sx%d" % (p, k) for p, k in xs)


def read_plan(path):
    if not os.path.exists(path):
        raise LogError("no plan at %s: give --ticker, --entry and --stop instead (or --plan PATH)" % path)
    try:
        with open(path, encoding="utf-8") as fh:
            doc = json.load(fh)
    except ValueError as e:
        raise LogError("%s is not valid JSON: %s" % (path, e))
    if not isinstance(doc, dict):
        raise LogError("%s holds no plan" % path)
    return doc


def plan_shares(path, sym):
    """The share count nasdaq-budget sized for this stock (trader-us/orders.json), or None."""
    doc = E.read_json(path, {}) or {}
    for o in doc.get("orders") or []:
        if str(o.get("symbol", "")).upper() == sym and str(o.get("side", "buy")).lower() == "buy":
            try:
                return int(D(o.get("qty")))
            except (LogError, ValueError, ArithmeticError):
                return None
    return None


def build(a, cfg):
    """The flags (and the plan) -> (the CSV row, the result for the setup journal, the plan, warnings)."""
    plan = read_plan(a.plan) if a.from_plan else {}
    ms = plan.get("model_setup") or {}
    sym = str(a.ticker or plan.get("symbol") or "").strip().upper()
    if not sym:
        raise LogError("missing --ticker (or --from-plan with a trader-us/plan.json)")
    model = a.model or plan.get("model") or ""
    if model and model not in M.MODELS:
        raise LogError("--model is one of %s, not %r" % (", ".join(M.MODELS), model))
    entry = a.entry if a.entry is not None else plan.get("entry")
    stop = a.stop if a.stop is not None else plan.get("stop")
    for name, v in (("--entry", entry), ("--stop", stop)):
        if v in (None, ""):
            raise LogError("missing %s (or --from-plan with a trader-us/plan.json)" % name)
    target = a.target if a.target is not None else plan.get("target")
    tp1 = a.tp1 if a.tp1 is not None else plan.get("tp1")
    tp2 = plan.get("tp2")
    day = parse_date(a.date or plan.get("date") or E.to_et(E.utc_now()).date().isoformat())
    shares = a.shares
    if shares is None and not any(x and EXIT.match(str(x)) and EXIT.match(str(x)).group(2) for x in a.exit[-1:]):
        shares = plan_shares(a.orders, sym) if a.from_plan else None
    t = compute(entry, stop, a.exit, shares, D(a.fees, "--fees") if a.fees is not None else None, cfg)
    fill = hhmm(a.fill_time, day, "--fill-time")
    out_t = hhmm(a.exit_time, day, "--exit-time")
    setup_t = plan.get("confirm_hm") or ms.get("confirm_hm") or ""
    warns = []
    if fill and out_t and minutes(fill, out_t) < 0:
        raise LogError("the exit time %s is before the fill time %s" % (out_t, fill))
    session = "AM" if (fill or setup_t or "12:00") < "12:00" else "PM"
    if not (fill or setup_t):
        session = ""
    hi = max([p for p, _ in t["exits"]] + ([price(a.high, "--high")] if a.high else []))
    risk_ps = t["entry"] - t["stop"]
    mae = None
    if a.low:
        low = price(a.low, "--low")
        if low > t["entry"]:
            warns.append("--low %s is above your entry %s: it went straight your way (0R against you)"
                         % (low, t["entry"]))
        mae = max(Decimal(0), (t["entry"] - low) / risk_ps).quantize(CENT, rounding=ROUND_HALF_UP)
    tp1d = price(tp1, "TP1") if tp1 not in (None, "") else None
    tgt = price(target, "the target") if target not in (None, "") else None
    irl = "" if tp1d is None else ("yes" if hi >= tp1d else "no")
    erl = "" if tgt is None else ("yes" if hi >= tgt else "no")
    r = t["pnl_r"]
    result = "win" if r > BE_R else ("loss" if r < -BE_R else "be")
    reason = (a.reason or "").lower()
    if reason and reason not in REASONS:
        raise LogError("--reason is one of %s" % ", ".join(REASONS))
    bud = D(cfg.get("budget") or 0)
    risk_pct = (t["risk_usd"] / bud * 100).quantize(CENT, rounding=ROUND_HALF_UP) if bud > 0 else None
    conf = plan.get("confluences") or ms.get("confluences") or []
    bias = "; ".join([x for x in conf if str(x).startswith("daily bias")][:1] +
                     list(plan.get("bias_notes") or ms.get("notes") or []))
    account = "real" if a.real else ("paper" if a.paper or cfg.get("paper", True) else "real")
    row = {
        "date": day.isoformat(), "ticker": sym, "model": model,
        "setup": plan.get("setup") or (M.NAMES.get(model, "") if model else ""), "grade": plan.get("grade") or "",
        "session": session, "account": account, "entry": str(t["entry"]), "stop": str(t["stop"]),
        "tp1": str(tp1d) if tp1d is not None else "", "tp2": str(price(tp2, "TP2")) if tp2 not in (None, "") else "",
        "target": str(tgt) if tgt is not None else "", "shares": str(t["shares"]), "exits": exits_text(t["exits"]),
        "exit_price": str(t["exit_price"]), "fees_usd": str(t["fees"]), "pnl_usd": str(t["pnl_usd"]),
        "pnl_r": str(r), "result": result, "reason": reason, "risk_usd": str(t["risk_usd"]),
        "risk_pct": str(risk_pct) if risk_pct is not None else "", "setup_time": setup_t, "fill_time": fill,
        "exit_time": out_t, "mss_to_fill_min": "" if minutes(setup_t, fill) is None else str(minutes(setup_t, fill)),
        "held_min": "" if minutes(fill, out_t) is None else str(minutes(fill, out_t)),
        "mae_r": str(mae) if mae is not None else "", "irl": irl, "erl": erl, "followed": a.followed or "",
        "compliance": one_line(a.compliance), "confluences": one_line("; ".join(conf)), "bias": one_line(bias),
        "emotion": one_line(a.emotion), "cause": one_line(a.cause), "improve": one_line(a.improve),
        "note": one_line(a.note)}
    res = {"status": result, "R": float(r), "tp1_hit": irl == "yes", "tp2_hit": bool(tp2) and hi >= price(tp2, "TP2"),
           "mae_r": float(mae) if mae is not None else None,
           "wait_min": minutes(setup_t, fill), "held_min": minutes(fill, out_t),
           "reason": "your fills%s: %s" % ((" (%s)" % reason) if reason else "", exits_text(t["exits"])),
           "fill_hm": fill or None, "exit_hm": out_t or None, "exit": float(t["exit_price"]),
           # the money at full precision (your rule, 2026-12-14; ASTRA-10): pnl_r above is rounded for the screen
           "r_full": float(t["r_exact"]), "outcome": outcome_of(t["pnl_usd"]),
           "pnl_usd": str(t["pnl_usd"]), "risk_usd": str(t["risk_exact"])}
    warns += checks(row, plan, cfg, a.models_journal)
    return row, res, plan, warns


def checks(row, plan, cfg, journal=None):
    """The guide's rules the trade broke, said plainly."""
    out = []
    r = D(row["pnl_r"])
    if r < Decimal("-1.05"):
        out.append("%s: worse than -1R. The stop filled past its price, or it was not at the broker: a hard stop, "
                   "never a mental one (ICT checklist 16)" % r_text(r))
    if row["followed"] in ("no", "partly"):
        out.append("you did not follow the plan%s: write the one thing you will do next time (--improve)"
                   % (" all the way" if row["followed"] == "partly" else ""))
    if row["held_min"] and int(row["held_min"]) > int(plan.get("max_hold_min") or 120):
        out.append("held %s minutes: past the %s-minute limit (ICT Ep21: 90 minutes to 2 hours, never more)"
                   % (row["held_min"], plan.get("max_hold_min") or 120))
    flat = plan.get("flat_by") or cfg.get("flat_by") or "15:50"
    if row["exit_time"] and row["exit_time"] > flat:
        out.append("out at %s, after flat by %s: no overnight holds, flat before the close"
                   % (row["exit_time"], flat))
    gf, gu = plan.get("good_from"), plan.get("good_until")
    if row["fill_time"] and gf and row["fill_time"] < gf:
        out.append("filled at %s, before %s: the limit went in before the 5-minute heads-up" % (row["fill_time"], gf))
    if row["fill_time"] and gu and row["fill_time"] > gu:
        out.append("filled at %s, after %s: the limit should have been cancelled then (never chase)"
                   % (row["fill_time"], gu))
    if row["risk_pct"] and D(row["risk_pct"]) > 3:
        out.append("%s%% of your budget at the stop: over TJR's 3%% maximum (D13)" % row["risk_pct"])
    if row["model"] in JR.GUIDE_RISK and cfg.get("budget"):
        cap, how = JR.per_trade(cfg, row["model"], row["account"] == "real", JR.load(journal or JR.JOURNAL))
        if cap and D(row["risk_usd"]) > D(cap) * Decimal("1.02") + CENT:
            out.append("%s at the stop, over the guide's %s for %s (%s)" % (
                money(row["risk_usd"]), money(cap), M.NAMES[row["model"]], how))
    if not row["model"]:
        out.append("no model: this is not one of the guide's setups, so it is kept in your trade log only "
                   "(the guide's setups are the only ones this pack trades)")
    note = row["note"]
    if note and not re.search(r"\b(I|I'm|I've|I'll|my|me)\b", note):
        out.append("write the note in the first person, factual and positive (ICT Ep27): \"I waited for my price\"")
    return out


# ---------------------------------------------------------------- the files

def read_rows(path):
    if not os.path.exists(path):
        return []
    with open(path, newline="", encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


def append_row(path, row):
    d = os.path.dirname(path)
    if d:
        os.makedirs(d, exist_ok=True)
    new = not os.path.exists(path) or os.path.getsize(path) == 0
    if not new:
        with open(path, newline="", encoding="utf-8") as fh:
            head = next(csv.reader(fh), [])
        if head != FIELDS:
            raise LogError("%s has other columns (%s...): move it aside and log again; this tool writes %s"
                           % (path, ",".join(head[:4]), ",".join(FIELDS[:4])))
    with open(path, "a", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=FIELDS)
        if new:
            w.writeheader()
        w.writerow(row)


def setup_of(plan, row):
    """The setup journal's row for this trade (the plan's setup, else what the plan says)."""
    ms = dict(plan.get("model_setup") or {})
    name = M.NAMES.get(row["model"], row["model"])
    variant = str(plan.get("setup") or "").split(": ", 1)[-1] if plan.get("setup") else "logged by hand"
    base = {"date": row["date"], "symbol": row["ticker"], "model": row["model"], "name": name, "variant": variant,
            "confirm_hm": plan.get("confirm_hm") or row["fill_time"] or None, "live_hm": plan.get("good_from"),
            "expire_hm": plan.get("good_until"), "entry": float(row["entry"]), "stop": float(row["stop"]),
            "tp1": plan.get("tp1"), "tp2": plan.get("tp2"), "target": plan.get("target"),
            "risk": plan.get("risk_per_share"), "rr": plan.get("reward_risk"), "grade": plan.get("grade"),
            "extras": plan.get("extras") or [], "setup": plan.get("setup_parts") or [],
            "confluences": plan.get("confluences") or [], "why_not": None, "tp1_label": plan.get("tp1_label"),
            "tp2_label": plan.get("tp2_label"), "target_label": plan.get("target_label"),
            "notes": plan.get("bias_notes") or [], "session": row["session"] or None, "focus": None,
            "real": row["account"] == "real"}
    for k, v in base.items():
        if ms.get(k) is None:
            ms[k] = v
    return JR.row(ms, None, ticketed=True)


def to_models_journal(row, res, plan, path):
    """Your result becomes the setup's result in the setup journal. -> what happened, in words."""
    if not row["model"]:
        return None
    doc = JR.load(path)
    k = "%s|%s|%s|%s" % (row["date"], row["ticker"], row["model"], plan.get("confirm_hm") or row["fill_time"] or None)
    yours = dict(res, pnl_usd=float(row["pnl_usd"]), shares=int(row["shares"]), exits=row["exits"],
                 fees_usd=float(row["fees_usd"]), account=row["account"],
                 logged=E.utc_now().strftime("%Y-%m-%dT%H:%M:%SZ"))
    for s in doc["setups"]:
        if JR.key(s) == k:
            if s.get("yours"):
                raise LogError("this setup (%s %s %s at %s) is already logged (%s): fix a mistake by hand in %s and "
                               "%s" % (row["ticker"], M.NAMES[row["model"]], row["date"], s.get("confirm_hm"),
                                       s["yours"].get("logged"), path, "trader-us/journal.csv"))
            if s.get("result") is not None:
                s["played"] = s["result"]
            s.update(result=res, yours=yours, ticketed=True, real=row["account"] == "real")
            JR.store(doc, path)
            return "the setup day.py journaled now has your result (its playback said %s)" % (
                ("%s %+.2fR" % (s["played"].get("status"), s["played"].get("R") or 0)) if s.get("played") else "-")
    new = setup_of(plan, row)
    new.update(result=res, yours=yours, manual=True)
    doc["setups"].append(new)
    JR.store(doc, path)
    return "added to the setup journal as a ticket of %s" % M.NAMES[row["model"]]


# ---------------------------------------------------------------- the week

def matrix(followed, result):
    """Werlein's 2x2 (Trade School Ep1): the process (you followed the plan: yes; no or partly: not) against the
    outcome. -> (key, plain words) or (None, None) when you did not say whether you followed it."""
    if followed not in ("yes", "no", "partly"):
        return None, None
    good = followed == "yes"
    if result == "win":
        return ("good+profit", "good process + profit: sustainable success") if good else \
            ("bad+profit", "bad process + profit: the most dangerous trap, a fairy-dust profit that builds false "
                           "conviction (a friend of his made $300,000 in a year and lost it all in a week)")
    if result == "loss":
        return ("good+loss", "good process + loss: normal variance, another day at the office") if good else \
            ("bad+loss", "bad process + loss: the expected consequence")
    return ("good+be", "good process, breakeven: the plan protected you") if good else \
        ("bad+be", "bad process, breakeven: luck, not a result")


def win_audit(row, plan):
    """TJR D21: audit a win aloud or in writing. -> lines (the five questions, with what the plan says)."""
    ms = plan.get("model_setup") or {}
    setup = ms.get("setup") if isinstance(ms.get("setup"), list) else []
    conf = [x for x in setup if any(w in str(x) for w in ("MSS", "BOS", "break of structure", "CISD", "iFVG",
                                                           "closes back above", "1-minute closes"))]
    pd_ = [x for x in setup if any(w in str(x) for w in ("FVG", "order block", "rejection block", "50%",
                                                          "equilibrium", "OTE", "the 10:00 open"))]
    return ["TJR D21's win audit (answer each in writing; a win is audited as strictly as a loss):",
            "  1 weekly, daily and lower time frame bias aligned?  %s" % (row["bias"] or "-"),
            "  2 price at the EQ, an FVG or an order block?         %s" % ("; ".join(pd_[:1]) or row["setup"] or "-"),
            "  3 a market structure shift or break confirmed it?    %s" % ("; ".join(conf[:1]) or "-"),
            "  4 the take-profits anchored to liquidity?            TP1 %s, target %s" % (
                plan.get("tp1_label") or ms.get("tp1_label") or "-", plan.get("target_label") or
                ms.get("target_label") or "-"),
            "  5 the stop moved to breakeven properly?               TP1 %s%s" % (
                {"yes": "reached", "no": "not reached"}.get(row["irl"], "-"),
                ("; you said: " + row["compliance"]) if row["compliance"] else "")]


def week_of(day):
    mon = day - datetime.timedelta(days=day.weekday())
    return mon, mon + datetime.timedelta(days=6)


def in_week(rows, day):
    mon, sun = week_of(day)
    out = []
    for r in rows:
        try:
            d = parse_date(r["date"])
        except (LogError, KeyError):
            continue
        if mon <= d <= sun:
            out.append(r)
    return out


def outcome_of(pnl):
    """A trade's outcome from its net dollars after fees: "loss" under zero, "gain" over, "even" at zero."""
    return "loss" if pnl < 0 else ("gain" if pnl > 0 else "even")


def row_r(r):
    """A trade-log row's R at full precision: its net dollars over its risk when both are there and the risk is
    above zero (ASTRA-10), else its pnl_r as it was rounded when it was logged."""
    try:
        pnl, risk = Decimal(str(r.get("pnl_usd"))), Decimal(str(r.get("risk_usd")))
        if pnl.is_finite() and risk.is_finite() and risk > 0:
            return pnl / risk
    except (ArithmeticError, ValueError, TypeError):
        pass
    return D(r["pnl_r"], "pnl_r")


def losing_weeks(rows, day):
    """Weeks in a row, back from `day`'s week, whose trades add up to less than 0R (weeks with no trade are
    skipped, not counted)."""
    by = {}
    for r in rows:
        try:
            mon = week_of(parse_date(r["date"]))[0]
            by.setdefault(mon, []).append(row_r(r))
        except (LogError, KeyError):
            continue
    n = 0
    for mon in sorted((m for m in by if m <= week_of(day)[0]), reverse=True):
        if sum(by[mon]) < 0:
            n += 1
        else:
            break
    return n


def summarize(rows, day):
    mon, sun = week_of(day)
    week = in_week(rows, day)
    out = {"week_start": mon.isoformat(), "week_end": sun.isoformat(), "trades": len(week), "wins": 0,
           "win_rate_pct": None, "average_r": None, "total_r": None, "total_usd": "0.00", "largest_loss": None,
           "models": {}, "followed": None, "broken": [], "ict_ep4": {}, "emotions": {}, "matrix": {},
           "losing_weeks": losing_weeks(rows, day)}
    if not week:
        return out
    pnls = [D(r["pnl_usd"], "pnl_usd") for r in week]
    rs = [row_r(r) for r in week]
    wins = sum(1 for r in rs if r > BE_R)
    out["wins"] = wins
    out["win_rate_pct"] = float((Decimal(wins) * 100 / len(week)).quantize(Decimal("0.1"), rounding=ROUND_HALF_UP))
    out["average_r"] = float((sum(rs) / len(rs)).quantize(CENT, rounding=ROUND_HALF_UP))
    out["total_r"] = float(sum(rs).quantize(CENT, rounding=ROUND_HALF_UP))   # display; the sums run exact
    out["total_usd"] = str(cents(sum(pnls)))
    losers = [(p, r) for p, r in zip(pnls, week) if p < 0]
    if losers:
        p, r = min(losers, key=lambda x: x[0])
        out["largest_loss"] = {"pnl_usd": str(p), "pnl_r": r["pnl_r"], "ticker": r["ticker"], "date": r["date"]}
    for m in sorted(set(r.get("model") or "" for r in week)):
        mr = [row_r(r) for r in week if (r.get("model") or "") == m]
        out["models"][m or "none"] = {"n": len(mr), "average_r": float((sum(mr) / len(mr)).quantize(CENT)),
                                      "total_r": float(sum(mr).quantize(CENT, rounding=ROUND_HALF_UP))}
    told = [r for r in week if r.get("followed")]
    if told:
        out["followed"] = {"yes": sum(1 for r in told if r["followed"] == "yes"), "of": len(told)}
    for r in week:
        why = []
        if D(r["pnl_r"]) < Decimal("-1.05"):
            why.append("worse than -1R")
        if r.get("followed") in ("no", "partly"):
            why.append("plan %s followed" % ("not" if r["followed"] == "no" else "partly"))
        if r.get("held_min") and int(r["held_min"]) > 120:
            why.append("held %s minutes" % r["held_min"])
        if why:
            out["broken"].append({"date": r["date"], "ticker": r["ticker"], "why": why})
    ints = lambda k: [int(r[k]) for r in week if str(r.get(k) or "").lstrip("-").isdigit()]   # noqa: E731
    if ints("mss_to_fill_min"):
        out["ict_ep4"]["mss_to_fill_min"] = statistics.median(ints("mss_to_fill_min"))
    if ints("held_min"):
        out["ict_ep4"]["held_min"] = statistics.median(ints("held_min"))
    maes = [float(r["mae_r"]) for r in week if r.get("mae_r")]
    if maes:
        out["ict_ep4"]["mae_r"] = round(statistics.median(maes), 2)
    fills = sorted(r["fill_time"] for r in week if r.get("fill_time"))
    if fills:
        out["ict_ep4"]["fill_times"] = fills
    for k in ("irl", "erl"):
        told_k = [r for r in week if r.get(k) in ("yes", "no")]
        if told_k:
            out["ict_ep4"][k] = {"yes": sum(1 for r in told_k if r[k] == "yes"), "of": len(told_k)}
    for r in week:
        if r.get("emotion"):
            out["emotions"][r["emotion"]] = out["emotions"].get(r["emotion"], 0) + 1
        key = matrix(r.get("followed"), r.get("result"))[0]
        if key:
            out["matrix"][key] = out["matrix"].get(key, 0) + 1
    return out


def describe_week(s):
    lines = ["Week of %s to %s (New York dates)" % (s["week_start"], s["week_end"])]
    if not s["trades"]:
        lines.append("  No trades logged this week. A week without a trade is fine: the best traders take most "
                     "days off (TJR D44).")
        if s["losing_weeks"]:
            lines.append("  Losing weeks in a row before it: %d." % s["losing_weeks"])
        return lines
    lines += [
        "  Trades        %d" % s["trades"],
        "  Win rate      %.1f%% (%d of %d; breakeven is not a win)" % (s["win_rate_pct"], s["wins"], s["trades"]),
        "  Average R     %s after costs (total %s)" % (r_text(s["average_r"]), r_text(s["total_r"])),
        "  Total         %s" % money(s["total_usd"]),
    ]
    big = s["largest_loss"]
    lines.append(("  Largest loss  %s (%s) %s on %s" % (money(big["pnl_usd"]), r_text(D(big["pnl_r"])), big["ticker"],
                                                       big["date"])) if big else "  Largest loss  none: no losing trades")
    for m, x in sorted(s["models"].items()):
        lines.append("  %-13s %d trade%s, average %s, total %s" % (
            M.NAMES.get(m, "no model")[:13], x["n"], "" if x["n"] == 1 else "s", r_text(x["average_r"]),
            r_text(x["total_r"])))
    if s["followed"]:
        lines.append("  Plan followed %d of %d (Werlein: 90%% rule-following by weeks 3-4)" % (
            s["followed"]["yes"], s["followed"]["of"]))
    for b in s["broken"]:
        lines.append("  Rule broken   %s %s: %s" % (b["date"], b["ticker"], ", ".join(b["why"])))
    e = s["ict_ep4"]
    bits = []
    if "mss_to_fill_min" in e:
        bits.append("setup to fill %s min" % e["mss_to_fill_min"])
    if "held_min" in e:
        bits.append("held %s min" % e["held_min"])
    if "mae_r" in e:
        bits.append("against you before it paid %.2fR" % e["mae_r"])
    if bits:
        lines.append("  ICT Ep4       medians: %s" % ", ".join(bits))
    if e.get("fill_times"):
        lines.append("  Fill times    %s (New York)" % ", ".join(e["fill_times"]))
    for k, name in (("irl", "internal liquidity (TP1)"), ("erl", "external liquidity (the target)")):
        if k in e:
            lines.append("  Reached       %s %d of %d" % (name, e[k]["yes"], e[k]["of"]))
    if s["emotions"]:
        lines.append("  Emotions      %s" % ", ".join("%s %d" % kv for kv in sorted(s["emotions"].items())))
    mx = s.get("matrix") or {}
    if mx:
        order = ("good+profit", "good+loss", "good+be", "bad+loss", "bad+profit", "bad+be")
        lines.append("  Process       %s (Werlein's 2x2: process against outcome)" % ", ".join(
            "%s %d" % (k.replace("+", " + "), mx[k]) for k in order if mx.get(k)))
        if mx.get("bad+profit"):
            lines.append("  %d profit%s from a broken plan: the most dangerous trap (Werlein). They build false "
                         "conviction; log them as rule breaks, not as wins." % (
                             mx["bad+profit"], "" if mx["bad+profit"] == 1 else "s"))
    n = s["losing_weeks"]
    if n >= 2:
        lines.append("  %d losing weeks in a row: that IS a losing streak (TJR D41). Never abandon a proven model; "
                     "audit every trade, make one small tweak, and go back to paper until it is fixed (TJR D27)." % n)
    elif n == 1:
        lines.append("  A losing week. One is not a streak (TJR D41: two or three losing weeks are); audit wins and "
                     "losses alike.")
    return lines


# ---------------------------------------------------------------- commands

def cmd_log(a):
    cfg = E.read_config(a.config, fallback=True)[0] or {}
    row, res, plan, warns = build(a, cfg)
    for r in read_rows(a.journal):
        if all(r.get(k) == row[k] for k in ("date", "ticker", "entry", "stop", "exits")):
            raise LogError("this trade is already in %s (%s %s, exits %s): fix a mistake by editing the file"
                           % (a.journal, row["date"], row["ticker"], row["exits"]))
    linked = None if a.no_models else to_models_journal(row, res, plan, a.models_journal)
    append_row(a.journal, row)
    if a.json:
        print(json.dumps(dict(row, warnings=warns, setup_journal=linked), indent=2))
        return 0
    day = parse_date(row["date"])
    print("Logged %s %s%s: %s shares, entry %s, stop %s, exits %s (average %s)" % (
        row["date"], row["ticker"], (" " + (row["setup"] or M.NAMES.get(row["model"], ""))) if row["model"] else "",
        row["shares"], row["entry"], row["stop"], row["exits"], row["exit_price"]))
    print("  P&L %s after %s fees (%s; %s before costs), %s%s" % (
        money(row["pnl_usd"]), money(row["fees_usd"]), r_text(D(row["pnl_r"])),
        r_text((D(row["exit_price"]) - D(row["entry"])) / (D(row["entry"]) - D(row["stop"]))),
        row["result"].upper(), ", paper" if row["account"] == "paper" else ", real money"))
    seven = [("1 the stock", row["ticker"]), ("2 the session", row["session"] or "-"),
             ("3 the risk", "%s at the stop%s" % (money(row["risk_usd"]),
                                                 (", %s%% of your budget" % row["risk_pct"]) if row["risk_pct"] else "")),
             ("4 confluences", (row["confluences"][:150] + ("; daily bias " + row["bias"] if row["bias"] else ""))
              or "-"),
             ("5 the plan", ("followed: %s. %s" % (row["followed"], row["compliance"])).strip() if row["followed"]
              or row["compliance"] else "-  (ask yourself: did I follow every rule?)"),
             ("6 emotions", ("%s; root cause: %s" % (row["emotion"] or "-", row["cause"] or "-"))
              if row["emotion"] or row["cause"] else "-"),
             ("7 improve", row["improve"] or "-  (audit a win as strictly as a loss)")]
    for k, v in seven:
        print("  %-14s %s" % (k, v))
    quad = matrix(row["followed"], row["result"])[1]
    if quad:
        print("  Werlein's 2x2  " + quad)
    if row["result"] == "win":
        for line in win_audit(row, plan):
            print("  " + line)
    ep4 = []
    if row["fill_time"]:
        ep4.append("filled %s" % E.et_clock(row["fill_time"], day))
    if row["mss_to_fill_min"]:
        ep4.append("%s min after the setup" % row["mss_to_fill_min"])
    if row["held_min"]:
        ep4.append("held %s min" % row["held_min"])
    if row["mae_r"]:
        ep4.append("%sR against you before it paid" % row["mae_r"])
    if row["irl"]:
        ep4.append("TP1 (internal liquidity) %s" % ("reached" if row["irl"] == "yes" else "not reached"))
    if row["erl"]:
        ep4.append("the target (external) %s" % ("reached" if row["erl"] == "yes" else "not reached"))
    if ep4:
        print("  ICT Ep4        " + "; ".join(ep4))
    if row["note"]:
        print("  note           " + row["note"])
    for w in warns:
        print("Rule: " + w)
    if linked:
        print("Setup journal: %s (%s)." % (linked, a.models_journal))
        lad = JR.ladder(JR.load(a.models_journal))
        print("Your next ticket: x%g of the guide's risk: %s (ICT Ep41)." % (lad["factor"], lad["why"]))
    print("Wrote %s." % a.journal)
    return 0


def cmd_week(a):
    day = parse_date(a.date) if a.date else E.to_et(E.utc_now()).date()
    s = summarize(read_rows(a.journal), day)
    if a.json:
        print(json.dumps(s, indent=2))
        return 0
    for line in describe_week(s):
        print(line)
    print("The models' side of the week (every setup, taken and skipped): nasdaq-data/journal.py week; the weekend "
          "review: nasdaq-timemachine timemachine.py review.")
    if s["trades"]:
        print(NOTE)
    return 0


def cmd_show(a):
    rows = read_rows(a.journal)[-a.last:]
    if not rows:
        print("No trades in %s yet." % a.journal)
        return 0
    for r in rows:
        print("%s %-6s %-16s %-4s entry %-9s stop %-9s exits %-24s %9s %7s %s" % (
            r["date"], r["ticker"], M.NAMES.get(r.get("model") or "", "-")[:16], r.get("session") or "-", r["entry"],
            r["stop"], r["exits"], money(r["pnl_usd"]), r_text(D(r["pnl_r"])), r.get("account", "")))
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(description="Trade Log (nasdaq-journal): your fills, journaled the guide's way.")
    sub = ap.add_subparsers(dest="cmd")
    p = sub.add_parser("log", help="log one closed trade")
    p.add_argument("--from-plan", action="store_true", help="fill the rest from trader-us/plan.json")
    p.add_argument("--plan", default=PLAN)
    p.add_argument("--orders", default=ORDERS, help="where --from-plan finds the share count")
    p.add_argument("--ticker")
    p.add_argument("--model", help="ict2022, tjr, werlein or powell10")
    p.add_argument("--entry", help="your fill price (the limit)")
    p.add_argument("--stop", help="the planned stop (sets 1R); never the one you moved it to")
    p.add_argument("--tp1")
    p.add_argument("--target")
    p.add_argument("--shares", type=int)
    p.add_argument("--exit", action="append", default=[], help="PRICExSHARES per sale; a last PRICE takes the rest")
    p.add_argument("--fees", help="the dollars your broker charged (default: your config's fee_pct and commission)")
    p.add_argument("--date", help="YYYY-MM-DD, New York (default: the plan's date, else today)")
    p.add_argument("--fill-time", help="when the limit filled: 09:57 (New York) or \"16:57 Cairo\"")
    p.add_argument("--exit-time", help="when the last share was sold")
    p.add_argument("--low", help="the lowest price while you held it (the most it went against you)")
    p.add_argument("--high", help="the highest price while you held it (default: your best exit)")
    p.add_argument("--reason", help="how it ended: target, tp, be, stop, time, flat, invalid or manual")
    p.add_argument("--followed", choices=["yes", "no", "partly"], help="did you follow the plan?")
    p.add_argument("--compliance", help="the plan, in written sentences: what you did")
    p.add_argument("--emotion", help="how you felt")
    p.add_argument("--cause", help="the root cause (TJR D15)")
    p.add_argument("--improve", help="the one thing to do better")
    p.add_argument("--note", default="", help="first person, factual, positive (ICT Ep27)")
    g = p.add_mutually_exclusive_group()
    g.add_argument("--paper", action="store_true", help="a paper trade (the default while \"paper\": true)")
    g.add_argument("--real", action="store_true", help="a real-money trade")
    p.add_argument("--config", default=E.CONFIG)
    p.add_argument("--journal", default=LOG, help="the trade log (default trader-us/journal.csv)")
    p.add_argument("--models-journal", default=JR.JOURNAL, help="the setup journal (default "
                   "trader-us/journal-models.json)")
    p.add_argument("--no-models", action="store_true", help="the trade log only; leave the setup journal alone")
    p.add_argument("--json", action="store_true")
    p = sub.add_parser("week", help="the week: your trades, the guide's review")
    p.add_argument("--date", help="any day in the week, YYYY-MM-DD (default: today in New York)")
    p.add_argument("--journal", default=LOG)
    p.add_argument("--json", action="store_true")
    p = sub.add_parser("show", help="the last trades")
    p.add_argument("--last", type=int, default=10)
    p.add_argument("--journal", default=LOG)
    a = ap.parse_args(argv)
    if not a.cmd:
        ap.print_help()
        return 1
    try:
        return {"log": cmd_log, "week": cmd_week, "show": cmd_show}[a.cmd](a)
    except (LogError, E.USDataError) as e:
        print("tradelog.py: %s" % e, file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
