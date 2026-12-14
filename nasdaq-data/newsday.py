#!/usr/bin/env python3
"""The news-day rules: which days, and which minutes, the guide says to stay out.

    python3 nasdaq-data/newsday.py                  # today's verdict
    python3 nasdaq-data/newsday.py day 2026-12-10   # any day
    python3 nasdaq-data/newsday.py week             # this week, day by day
    python3 nasdaq-data/newsday.py refresh          # read the live calendar into trader-us/econ.json

The calendar: Red (high) and Orange (medium) US events only; Yellow (low) is ignored (ICT Ep10,
Ep40; TJR D19: uncheck Yellow, keep Red, Orange and Gray). Live from Forex Factory's weekly file,
else TradingView's economic calendar, kept in trader-us/econ.json; the four banned releases are
also shipped in nasdaq-data/econ.json (checked against the Fed and the BLS) so a day is never judged
without them. The official calendars (official.py: the Federal Reserve, the BEA, the Census Bureau, the BLS)
fill what the live calendar is missing and every day past its two weeks; a Gray (non-economic) event
is shown, with no rule of its own; the Fed's holidays with the stock market open are bank holidays.
Each released number against its forecast (TradingView) gives TJR D19's fraction rule: good for USD
= stocks down, bad for USD = stocks up (models.py: a confluence for a long, or context against it).

The rules, each named where it comes from:
  - CPI, PPI, NFP (the jobs report) and FOMC decision days: no trading. TJR D19 bans all four;
    ICT Ep23 never trades FOMC live while learning and Ep37 makes NFP Friday a study day;
    Powell skips the AM session on FOMC days. These days are STUDY days: the tool still finds
    and journals the setups (TJR D48: mock-trade banned days), it prints no ticket.
  - The Fed Chair's speech and testimony days: no trading, a study day (TJR D25: winning on a Chair speech by
    luck is worse than losing). The Vice Chair and the governors are only a blackout at their minute.
  - NFP week: trade Monday to Wednesday only (ICT Ep36, Ep37: finish by Wednesday); never the day
    before the jobs report, CPI or PPI (Powell's third no-trade red flag: pre-CPI/PPI/NFP).
  - Other Red/Orange releases during the session: no new entry from 5 minutes before to
    news_wait_min (30) after (TJR D19: wait 15-30 minutes; skip if huge wicks), at half size
    (TJR D39: de-risk 0.5x on news days). FOMC minutes at 14:00: the same window.
  - US bank holidays when the stock market is open (Columbus Day, Veterans Day): no trading
    (TJR D38: a strict ban, even in forex).
  - The day before a holiday: half size (TJR D38); a Friday before a Monday holiday: the AM
    session only (ICT Ep35: trade Friday AM only, take Monday off). An early close: AM only.
  - A blank day (no Red/Orange US event): no trading, a study day (ICT checklist 2: skip blank-calendar
    days; Ep40: trade the killzones strictly on news-driver days; Caleb in Ep39: full size only on
    Medium/High news days). A blank Monday is a No-News Monday: close the laptop (Powell).
    "blank_day": "catalyst" in the config instead trades stocks with their own catalyst at half size.
Not financial advice.
"""

import argparse
import datetime
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import us_data as U  # noqa: E402
import official as O  # noqa: E402

STATIC = os.path.join(HERE, "econ.json")
LOCAL = os.path.join(U.WORK, "econ.json")
OFFICIAL = O.OFFICIAL
FF_URLS = ("https://nfs.faireconomy.media/ff_calendar_thisweek.json",
           "https://nfs.faireconomy.media/ff_calendar_nextweek.json")
TV_URL = "https://economic-calendar.tradingview.com/events?from=%s&to=%s&countries=US"
BANNED = ("CPI", "PPI", "NFP", "FOMC")
WORDS = {"CPI": "CPI (inflation)", "PPI": "PPI (producer prices)", "NFP": "the jobs report (NFP)",
         "FOMC": "the FOMC rate decision"}
DEFAULTS = {"news_wait_min": 30, "blank_day": "skip", "no_news_monday": "skip", "min_size": 0.25}


class NewsError(Exception):
    pass


# ---------------------------------------------------------------- reading calendars

# a Fed official speaking or testifying is a Red/Orange release like any other (a blackout, half size), never the
# FOMC rate decision: "FOMC Member Waller Speaks" on a Friday is not an FOMC day
SPEECH = (" speaks", " speech", " testif", " member ", " remarks", " hearing")


def classify(title):
    """An event title -> CPI | PPI | NFP | FOMC | FOMC-minutes | holiday | other. A speech or testimony is
    "other", and so are ADP's report and nonfarm productivity and labor costs (not the jobs report)."""
    t = " " + str(title or "").lower() + " "
    if "bank holiday" in t or t.strip() == "holiday":
        return "holiday"
    if ("minutes" in t) and ("fomc" in t or "fed" in t):
        return "FOMC-minutes"
    if any(w in t for w in SPEECH):
        return "other"
    if ("fomc" in t or "federal funds rate" in t or "fed interest rate decision" in t or
            "fed press conference" in t):
        return "FOMC"
    if "adp" in t or "productivity" in t or "labor cost" in t:
        return "other"
    if " cpi" in t or "consumer price index" in t or (" inflation rate" in t and "pce" not in t):
        return "CPI"
    if " ppi" in t or "producer price" in t:
        return "PPI"
    if ("non-farm" in t or "nonfarm" in t or "non farm" in t or "unemployment rate" in t or
            "average hourly earnings" in t):
        return "NFP"
    return "other"


CHAIR = re.compile(r"\bfed chair(man|woman)?\b")


def chair_talks(e):
    """The Fed Chair speaking or testifying (Forex Factory's "Fed Chair Powell Speaks", the Fed's own "Fed Chair
    Warsh testifies"); never the Vice Chair, a governor or the FOMC press conference (an FOMC day already)."""
    t = " " + str(e.get("title") or "").lower() + " "
    return (e.get("kind") == "other" and "vice chair" not in t and bool(CHAIR.search(t)) and
            any(w in t for w in SPEECH))


def _et_of_iso(text):
    """An ISO time with an offset ("2026-12-09T14:00:00-05:00" or "...Z") -> a naive ET datetime."""
    s = str(text).strip().replace("Z", "+00:00")
    dt = datetime.datetime.fromisoformat(s)
    if dt.tzinfo is not None:
        utc = (dt - dt.utcoffset()).replace(tzinfo=None)
        return U.to_et(utc)
    return dt


def _event(et_dt, title, impact, source, all_day=False):
    return {"date": et_dt.date().isoformat(), "time": None if all_day else et_dt.strftime("%H:%M"),
            "title": " ".join(str(title).split()), "impact": impact, "kind": classify(title), "source": source}


def parse_ff(text):
    """Forex Factory's weekly JSON -> US events: [{"date", "time" (ET or None all day), "title",
    "impact": high|medium|low|holiday|gray, "kind", "source"}]. Gray is Forex Factory's non-economic
    impact (TJR D19 keeps it on the calendar)."""
    try:
        doc = json.loads(text)
    except ValueError:
        raise NewsError("Forex Factory sent something that is not JSON")
    out = []
    for r in doc if isinstance(doc, list) else []:
        if str(r.get("country", "")).upper() not in ("USD", "US"):
            continue
        imp = str(r.get("impact", "")).lower()
        imp = {"high": "high", "medium": "medium", "low": "low", "holiday": "holiday",
               "non-economic": "gray"}.get(imp, "low")
        try:
            et_dt = _et_of_iso(r["date"])
        except (KeyError, ValueError):
            continue
        all_day = imp == "holiday" or (et_dt.hour == 0 and et_dt.minute == 0 and imp in ("holiday", "low"))
        out.append(_event(et_dt, r.get("title"), imp, "forexfactory", all_day))
    return out


def parse_tv(text):
    """TradingView's economic calendar JSON -> US events: importance 1 = high; 0 = medium only for the releases
    Forex Factory rates Orange (official.tv_impact: TradingView's 0 also holds bill auctions, mortgage rates and
    oil stocks); -1 = low. A title that names nothing ("Interest Rate") takes its indicator's name too
    ("FOMC Decision Fed Funds Tgt Rate"), so the FOMC decision is the FOMC."""
    try:
        doc = json.loads(text)
    except ValueError:
        raise NewsError("TradingView's calendar sent something that is not JSON")
    out = []
    for r in doc.get("result") or []:
        if str(r.get("country", "")).upper() != "US":
            continue
        title = " ".join(str(r.get("title") or r.get("indicator") or "").split())
        ind = " ".join(str(r.get("indicator") or "").split())
        imp = O.tv_impact(title, r.get("importance"))
        if ind and ind != title and classify(title) == "other" and classify(ind) != "other":
            title = "%s (%s)" % (title, ind)
        try:
            et_dt = _et_of_iso(str(r["date"]).replace(".000", ""))
        except (KeyError, ValueError):
            continue
        out.append(_event(et_dt, title, imp, "tradingview"))
    return out


def fetch_live(now_utc=None, http=None):
    """The live calendar: Forex Factory (this week and next), else TradingView (two weeks).
    -> (events, covered [(first, last) ET dates], source, errors)"""
    http = http or U._http
    now_utc = now_utc or U.utc_now()
    today = U.to_et(now_utc).date()
    monday = today - datetime.timedelta(days=today.weekday())
    errors, events, covered = [], [], []
    for k, url in enumerate(FF_URLS):
        try:
            evs = parse_ff(http(url, host="nfs.faireconomy.media"))
        except (U.USDataError, NewsError) as e:
            if k == 1 and "404" in str(e):
                continue        # Forex Factory posts next week's file late in the week: not there yet is normal
            errors.append("Forex Factory %s: %s" % ("this week" if k == 0 else "next week", e))
            continue
        events += evs
        start = monday + datetime.timedelta(days=7 * k)
        covered.append((start.isoformat(), (start + datetime.timedelta(days=6)).isoformat()))
    if covered:
        return events, covered, "Forex Factory", errors
    start, end = monday, monday + datetime.timedelta(days=13)
    url = TV_URL % (start.isoformat() + "T00:00:00.000Z", (end + datetime.timedelta(days=1)).isoformat() +
                    "T00:00:00.000Z")
    try:
        events = parse_tv(http(url, host="economic-calendar.tradingview.com"))
        covered = [(start.isoformat(), end.isoformat())]
        return events, covered, "TradingView", errors
    except (U.USDataError, NewsError) as e:
        errors.append("TradingView calendar: %s" % e)
    return [], [], None, errors


def refresh(path=LOCAL, now_utc=None, http=None):
    """Read the live calendar and keep it in trader-us/econ.json (older weeks are kept).
    -> (source or None, errors)"""
    events, covered, source, errors = fetch_live(now_utc, http)
    if not covered:
        return None, errors
    old = U.read_json(path, {}) or {}
    keep = [e for e in old.get("events") or [] if not any(a <= e["date"] <= b for a, b in covered)]
    ranges = [r for r in old.get("covered") or [] if not any(r[0] == a for a, b in covered)] + \
        [list(c) for c in covered]
    U.write_json(path, {"created_by": "nasdaq-data newsday.py", "source": source,
                        "fetched": (now_utc or U.utc_now()).strftime("%Y-%m-%dT%H:%M:%SZ"),
                        "note": "US economic events, New York time. impact: high = Red, medium = Orange.",
                        "covered": sorted(ranges), "events": sorted(keep + events,
                                                                    key=lambda e: (e["date"], e["time"] or ""))})
    return source, errors


def ensure(day, now_utc=None, path=LOCAL, http=None, official=OFFICIAL):
    """Refresh the live calendar when it does not cover `day` yet (a live tool's first read of the day), and the
    official calendars when they are a day old. -> the errors, if any (never raises: the shipped dates still
    apply)"""
    errs = O.ensure(now_utc, official, http)
    if _covered(load(path, official=official), day):
        return errs
    try:
        return refresh(path, now_utc, http)[1] + errs
    except Exception as e:                 # a calendar that cannot be read must not stop the tool
        return ["the economic calendar: %s" % e] + errs


def merge_official(events, official):
    """The official dates (official.py) join the calendar where it is missing them: a banned release (CPI, PPI,
    NFP, FOMC), FOMC minutes or a holiday of a kind the day does not list yet, or a Red/Orange release at a minute
    the live calendar lists nothing (its colour wins for a release it lists: Forex Factory rates every release).
    Yellow official dates stay out of the rules (official.py shows them)."""
    base, out = list(events), list(events)
    for e in official:
        if e.get("impact") not in ("high", "medium", "holiday"):
            continue
        same = [x for x in base if x["date"] == e["date"]]
        if e["kind"] in BANNED or e["kind"] in ("holiday", "FOMC-minutes"):
            if any(x["kind"] == e["kind"] and (e["kind"] not in BANNED or _red_orange(x)) for x in same):
                continue
        elif any((x.get("time") or "") == (e.get("time") or "") for x in same if x.get("source") != "shipped"):
            continue
        out.append(e)
    return out


def load(path=LOCAL, static=STATIC, official=OFFICIAL):
    """The calendar the rules read: the shipped banned releases, the live file, and the official calendars
    where those are missing a release; with the released numbers of each day (TJR D19's fraction rule).
    -> {"events": [...], "covered": [(first, last)], "source", "fetched", "readings": {date: [...]},
        "official": the official sources' state}"""
    st = U.read_json(static, {}) or {}
    loc = U.read_json(path, {}) or {}
    off = O._read(official) if official else {}
    covered = [tuple(c) for c in loc.get("covered") or []]
    events = [dict(e, impact="high", source="shipped") for e in st.get("events") or []]
    # classified again from the title, so a file written by an older classifier cannot carry a wrong kind
    live = [dict(e, kind=classify(e.get("title"))) for e in loc.get("events") or []]
    # a live week replaces the shipped events of that week (the live file has the moved dates)
    events = [e for e in events if not any(a <= e["date"] <= b for a, b in covered)] + live
    events = merge_official(events, [dict(e, kind=classify(e.get("title"))) for e in O.events(doc=off)])
    return {"events": events, "covered": covered, "source": loc.get("source"), "fetched": loc.get("fetched"),
            "readings": dict(off.get("actuals") or {}), "official": off.get("sources") or {}}


def fomc_days(cal_doc=None):
    """The FOMC decision dates the calendar knows ("YYYY-MM-DD"): ICT Ep40 leaves their whipsaw wicks out of
    the daily range (bias.bias's whipsaw)."""
    cal_doc = cal_doc if cal_doc is not None else load()
    return sorted({e["date"] for e in cal_doc.get("events") or [] if e.get("kind") == "FOMC"})


# ---------------------------------------------------------------- holidays

def bank_holidays(year):
    """US bank holidays when the stock market is OPEN: Columbus (Indigenous Peoples') Day, the second
    Monday of October, and Veterans Day, November 11 (Monday the 12th when the 11th is a Sunday;
    none when it is a Saturday). -> {date: name}"""
    out = {U._nth_weekday(year, 10, 0, 2): "Columbus Day (Indigenous Peoples' Day)"}
    v = datetime.date(year, 11, 11)
    if v.weekday() == 6:
        v += datetime.timedelta(days=1)
    if v.weekday() < 5:
        out[v] = "Veterans Day"
    return out


def _closed(d, cal=None):
    return not U.session(d, cal)


def _next_weekday(d):
    d += datetime.timedelta(days=1)
    while d.weekday() >= 5:
        d += datetime.timedelta(days=1)
    return d


# ---------------------------------------------------------------- the verdict

def _red_orange(e):
    """A Red or Orange event (the shipped dates count as Red); a Yellow one never moves a day's rules."""
    return e.get("impact", "high") in ("high", "medium")


def red_orange(events, day):
    """The day's Red and Orange US events, by time."""
    iso = day.isoformat()
    out = [e for e in events if e["date"] == iso and e.get("impact") in ("high", "medium") and e["kind"] != "holiday"]
    return sorted(out, key=lambda e: e["time"] or "")


def nfp_date(events, day):
    """The jobs-report date in `day`'s Monday-to-Friday week: known from the calendar, else assumed to be
    the first Friday of the month when that Friday is in this week. -> (date, known) or (None, False)."""
    mon = day - datetime.timedelta(days=day.weekday())
    fri = mon + datetime.timedelta(days=4)
    known = sorted({e["date"] for e in events if e["kind"] == "NFP" and _red_orange(e) and
                    mon.isoformat() <= e["date"] <= fri.isoformat()})
    if known:
        return datetime.date.fromisoformat(known[0]), True
    # any known NFP in the same month means the first-Friday guess is wrong
    month = "%04d-%02d" % (day.year, day.month)
    if any(e["kind"] == "NFP" and _red_orange(e) and e["date"].startswith(month) for e in events):
        return None, False
    if fri.day <= 7:
        return fri, False
    return None, False


def _covered(cal_doc, day):
    iso = day.isoformat()
    return any(a <= iso <= b for a, b in cal_doc.get("covered") or [])


def _at(day, hhmm):
    return U.et_clock(hhmm, day)


def verdict(day, cal_doc=None, cfg=None, cal=None):
    """The guide's news-day rules for one New York date.
    -> {"date", "trade", "study", "am", "pm", "size", "reasons", "cautions", "notes", "blackouts",
        "events", "gray", "readings", "fraction", "news_day", "catalyst_only", "known"}
    trade False = no ticket today (study only when the market is open); size multiplies the risk;
    blackouts = [("HH:MM", "HH:MM", why)] New York minutes with no new entry; readings = the Red/Orange numbers
    released today against their forecasts, fraction = TJR D19's fraction rule over them (official.fraction)."""
    cfg = dict(DEFAULTS, **{k: v for k, v in (cfg or {}).items() if k in DEFAULTS and v not in (None, "")})
    cal_doc = cal_doc if cal_doc is not None else load()
    events = cal_doc.get("events") or []
    v = {"date": day.isoformat(), "trade": True, "study": False, "am": True, "pm": True, "size": 1.0,
         "reasons": [], "cautions": [], "notes": [], "blackouts": [], "events": [], "gray": [], "readings": [],
         "fraction": O.fraction([]), "news_day": False, "catalyst_only": False, "known": _covered(cal_doc, day)}
    sess = U.session(day, cal)
    if not sess:
        v.update(trade=False, am=False, pm=False)
        v["reasons"].append("the US market is closed (%s)" % (U.trading_day(day, cal)[1] or "holiday"))
        return v

    def no(reason):
        v["trade"] = False
        v["study"] = True
        v["reasons"].append(reason)

    def half(reason):
        v["size"] *= 0.5
        v["cautions"].append(reason)

    todays = red_orange(events, day)
    v["events"] = todays
    iso = day.isoformat()
    # TJR D19 keeps Gray (Forex Factory's non-economic events) on the calendar: shown, with no rule of its own
    v["gray"] = [e for e in events if e["date"] == iso and e.get("impact") == "gray"]
    for e in v["gray"]:
        v["cautions"].append("Gray (non-economic) %s%s: TJR D19 keeps it on the calendar; no rule of its own, so "
                             "watch the price around it" % (e["title"], " at %s" % _at(day, e["time"]) if e.get("time")
                                                            else ""))
    with_readings(v, (cal_doc.get("readings") or {}).get(iso))
    kinds = set(e["kind"] for e in todays)
    for k in BANNED:
        if k in kinds:
            e = [x for x in todays if x["kind"] == k][0]
            why = {"CPI": "TJR D19 bans CPI days",
                   "PPI": "TJR D19 bans PPI days",
                   "NFP": "TJR D19 bans NFP; ICT Ep37: NFP Friday is a 1m/5m study only",
                   "FOMC": "TJR D19 bans FOMC days; ICT Ep23: never trade FOMC live while learning; Powell: no AM "
                           "session on FOMC days"}[k]
            no("%s at %s: no trading (%s)" % (WORDS[k], _at(day, e["time"] or "08:30"), why))
    talk = [e for e in todays if chair_talks(e)]
    if talk:
        e = talk[0]
        no("%s%s: no trading (TJR D25 bans the Fed Chair's speech and testimony days: winning on one by luck is worse "
           "than losing, because it breaks your risk discipline)" % (e["title"], " at %s" % _at(day, e["time"])
                                                                      if e.get("time") else ""))
    if "FOMC" in kinds:
        v["notes"].append("ICT Ep23 on FOMC: knee-jerk, whipsaw, repricing about 14:30 ET into a discount FVG, "
                          "then the real expansion; anchor Fibs wick to wick on FOMC/NFP (body to body normally).")

    nfp, nfp_known = nfp_date(events, day)
    if nfp and day < nfp:
        nxt = U.add_trading_days(day, 1, cal)
        if nxt == nfp:
            no("the day before the jobs report (%s%s): Powell closes the laptop" % (
                nfp.strftime("%a %Y-%m-%d"), "" if nfp_known else ", assumed: the first Friday"))
        elif day.weekday() >= 3:
            no("NFP week: ICT finishes NFP-week trading by Wednesday (Ep36, Ep37)")
        elif day.weekday() == 2:
            v["cautions"].append("Wednesday of NFP week: ICT's last trading day this week (Ep36)")
    elif nfp and day == nfp and "NFP" not in kinds:
        no("the jobs report day (assumed: the first Friday; TJR D19, ICT Ep37)")
    nxt_day = U.add_trading_days(day, 1, cal)
    for k in ("CPI", "PPI"):
        e = [x for x in events if x["kind"] == k and _red_orange(x) and x["date"] == nxt_day.isoformat()]
        if e and k not in kinds:
            no("the day before %s (%s %s): Powell's red flag (pre-CPI/PPI/NFP), no trading" % (
                WORDS[k], nxt_day.strftime("%a %Y-%m-%d"), _at(nxt_day, e[0]["time"] or "08:30")))

    bh = bank_holidays(day.year).get(day)
    hol = [e for e in events if e["date"] == iso and e["kind"] == "holiday"]
    if bh:
        no("%s: a US bank holiday with the stock market open; TJR D38 bans trading on bank holidays" % bh)
    elif hol:
        no("%s: a US bank holiday (the Fed's calendar or Forex Factory) with the stock market open; TJR D38 bans "
           "trading on bank holidays" % hol[0]["title"])

    # the day before a holiday, and early closes
    nwd = _next_weekday(day)
    hol_next = _closed(nwd, cal) or nwd in bank_holidays(nwd.year)
    if hol_next:
        half("the next weekday (%s) is a holiday: half size (TJR D38)" % nwd.strftime("%a %Y-%m-%d"))
        if day.weekday() == 4 and nwd.weekday() == 0:
            v["pm"] = False
            v["cautions"].append("Friday before a Monday holiday: the AM session only (ICT Ep35)")
    if sess[1] < U.REG_CLOSE:
        v["pm"] = False
        half("early close at %s: AM only, half size (TJR D38, D39)" % _at(day, sess[1].strftime("%H:%M")))

    # FOMC context
    fomc_days = sorted({e["date"] for e in events if e["kind"] == "FOMC" and _red_orange(e)})
    nd = U.add_trading_days(day, 1, cal).isoformat()
    if nd in fomc_days:
        v["cautions"].append("the day before an FOMC decision: often a narrow range (ICT Ep29)")
    mon = day - datetime.timedelta(days=day.weekday())
    if any(mon.isoformat() <= d <= (mon + datetime.timedelta(days=4)).isoformat() for d in fomc_days):
        v["notes"].append("FOMC week: keep this week's opening gap on the chart all week; true gaps are magnets "
                          "(ICT Ep34)")

    # releases inside the session
    wait = int(cfg["news_wait_min"])
    open_m = 9 * 60 + 30
    close_m = sess[1].hour * 60 + sess[1].minute
    in_session = False
    by_minute = {}
    for e in todays:
        if not e["time"]:
            continue
        h, m = (int(x) for x in e["time"].split(":"))
        t = h * 60 + m
        if t < open_m:
            continue
        if t >= close_m:
            continue
        in_session = True
        by_minute.setdefault(t, []).append(e)
    for t in sorted(by_minute):                 # one blackout per release minute, every release in it named
        es = by_minute[t]
        a, b = t - 5, t + (30 if any(e["kind"] in ("FOMC", "FOMC-minutes") for e in es) else wait)
        names = ", ".join("%s (%s)" % (e["title"], e["impact"]) for e in es[:3]) + (
            " and %d more" % (len(es) - 3) if len(es) > 3 else "")
        v["blackouts"].append(("%02d:%02d" % (a // 60, a % 60), "%02d:%02d" % (b // 60, b % 60),
                               "%s at %s: wait %d minutes (TJR D19)" % (names, _at(day, es[0]["time"]), b - t)))
    if in_session and v["trade"]:
        half("a Red/Orange release during the session: half size (TJR D39 de-risk)")
    v["news_day"] = bool(todays)
    pre = [e for e in todays if e["time"] and e["time"] < "09:30"]
    if pre:
        v["notes"].append("News before the open (%s): ICT Ep10's 8:30 smokescreen: the real move comes after the "
                          "release; 9:30 is a volatility event, never a trigger by itself (Ep21)." %
                          ", ".join("%s %s" % (e["title"], e["time"]) for e in pre[:4]))

    # blank days
    if not todays and v["known"]:
        if day.weekday() == 0 and cfg["no_news_monday"] == "skip":
            no("No-News Monday: no Red/Orange US event today; Powell closes the laptop")
        elif cfg["blank_day"] == "skip":
            no("a blank day (no Red/Orange US event): ICT skips it (checklist 2, Ep40: killzones only on news days)")
        elif cfg["blank_day"] == "catalyst":
            v["catalyst_only"] = True
            half("a blank day (no Red/Orange US event): only stocks with their own catalyst, half size "
                 "(ICT Ep40; Caleb, Ep39: full size only on news days)")
    elif not v["known"]:
        read = [k for k, x in (cal_doc.get("official") or {}).items() if x.get("ok") and k != "actuals"]
        v["cautions"].append("the live calendar does not cover this day: only the shipped CPI/PPI/NFP/FOMC dates%s "
                             "were checked. Look at Forex Factory (Red and Orange, USD) before you trade." % (
                                 " and the official Fed, BEA, Census and BLS calendars" if read else ""))
        if v["trade"]:
            half("unchecked calendar: half size")
    v["size"] = max(float(cfg["min_size"]), round(v["size"], 3)) if v["trade"] else 0.0
    if not v["trade"]:
        v["am"] = v["pm"] = False
    return v


def with_readings(v, readings):
    """Put the day's released numbers into a verdict: v["readings"] and v["fraction"] (TJR D19's fraction rule).
    Red and Orange releases only: on a day the live calendar covers, only the numbers of a release it rates Red or
    Orange (Forex Factory's colour wins over TradingView's). -> v"""
    rs = list(readings or [])
    if v.get("known"):
        times = set(e["time"] for e in v.get("events") or [] if e.get("time"))
        rs = [r for r in rs if r.get("time") in times]
    v["readings"] = rs
    v["fraction"] = O.fraction(rs)
    return v


def release_times(v):
    """The day's Red/Orange release minutes ("HH:MM" New York) whose numbers day.py waits for."""
    return sorted(set(e["time"] for e in v.get("events") or [] if e.get("time")) |
                  set(r["time"] for r in v.get("readings") or [] if r.get("time")))


def pine_times(v):
    """Today's releases as nasdaq-playbook/guide.pine's News times box takes them, e.g. "08:30,10:00/30,14:00/30":
    "/30" = the minutes of no new entries after a release inside the session (its blackout starts 5 minutes before);
    a release outside the session has none (it is only marked on the chart)."""
    waits = {}
    for a, b, _ in v.get("blackouts") or []:
        t = int(a[:2]) * 60 + int(a[3:5]) + 5
        waits["%02d:%02d" % (t // 60, t % 60)] = int(b[:2]) * 60 + int(b[3:5]) - t
    return ",".join(("%s/%d" % (t, waits[t])) if t in waits else t for t in release_times(v))


def pine_early_close(day):
    """nasdaq-playbook/guide.pine's Early close box for a day: "13:00" on an early-close day (the tool's calendar,
    us_data.session), "" on any other day."""
    sess = U.session(day)
    return sess[1].strftime("%H:%M") if sess and sess[1] < U.REG_CLOSE else ""


def add_release(v, hhmm, wait, why, close="16:00"):
    """A release heard during the session that no calendar listed (the Fed's statement or the Chair speaking, found in
    the Fed's RSS): no new entry from 5 minutes before its minute to wait minutes after it, as for a listed release
    (TJR D19). Shared by v and every copy of it. -> the blackout added, or None outside the session"""
    if not ("09:30" <= hhmm < close):
        return None
    t = int(hhmm[:2]) * 60 + int(hhmm[3:5])
    a, b = t - 5, t + int(wait)
    bo = ("%02d:%02d" % (a // 60, a % 60), "%02d:%02d" % (b // 60, b % 60), why)
    if bo not in v["blackouts"]:
        v["blackouts"].append(bo)
    return bo


def blocked_at(v, hhmm):
    """The blackout that covers New York time hh:mm, or None."""
    for a, b, why in v.get("blackouts") or []:
        if a <= hhmm < b:
            return why
    return None


def lines(v, day=None):
    """A verdict as you read it."""
    day = day or datetime.date.fromisoformat(v["date"])
    out = []
    head = "%s: %s" % (day.strftime("%a %Y-%m-%d"),
                       ("TRADE (size x%g%s%s)" % (v["size"], ", AM only" if v["am"] and not v["pm"] else "",
                                                 ", stocks with their own catalyst only" if v["catalyst_only"] else ""))
                       if v["trade"] else ("NO TRADING: study only" if v["study"] else "NO TRADING"))
    out.append(head)
    for r in v["reasons"]:
        out.append("  - " + r)
    for c in v["cautions"]:
        out.append("  ! " + c)
    for a, b, why in v["blackouts"]:
        out.append("  x no new entry %s to %s: %s" % (_at(day, a), _at(day, b), why))
    if v["events"]:
        out.append("  Red/Orange today: " + "; ".join(
            "%s %s (%s%s)" % (_at(day, e["time"]) if e["time"] else "all day", e["title"], e["impact"],
                              "; " + O.WHO[e["source"]] if e.get("source") in O.WHO else "")
            for e in v["events"]))
    done = [r for r in v.get("readings") or [] if r.get("actual") is not None]
    if done:
        out.append("  Released (TJR D19's fraction rule): " + "; ".join(
            "%s %s" % (_at(day, r["time"]), O.reading_text(r)) for r in done))
        ln = O.fraction_line(v.get("fraction"))
        if ln:
            out.append("  = " + ln[0].upper() + ln[1:] + ".")
    for n in v["notes"]:
        out.append("  · " + n)
    return out


# ---------------------------------------------------------------- command line

def main(argv=None):
    ap = argparse.ArgumentParser(description="The guide's news-day rules (Red/Orange US events).")
    ap.add_argument("cmd", nargs="?", default="today", choices=["today", "day", "week", "refresh"])
    ap.add_argument("date", nargs="?")
    ap.add_argument("--config", default=U.CONFIG)
    ap.add_argument("--no-refresh", action="store_true", help="do not read the live calendar first")
    a = ap.parse_args(argv)
    cfg = U.read_json(a.config, {}) or {}
    now = U.utc_now()
    today = U.to_et(now).date()
    if a.cmd == "refresh" or not a.no_refresh:
        src, errs = refresh(now_utc=now)
        errs += O.refresh(OFFICIAL, now)[1] if a.cmd == "refresh" else O.ensure(now)
        if a.cmd != "day" or a.date == today.isoformat():
            errs += [x for x in [O.refresh_actuals(today, now)[1]] if x]
        for e in errs:
            print("note: " + e)
        if a.cmd == "refresh":
            print("Calendar: %s" % (("read from %s into %s" % (src, LOCAL)) if src else
                                    "not reachable; the shipped CPI/PPI/NFP/FOMC dates are still used"))
            print("Official calendars: %s." % O.sources_line(O._read(OFFICIAL)))
            return 0 if src else 1
    doc = load()
    if a.cmd == "day":
        try:
            days = [datetime.date.fromisoformat(a.date)]
        except (TypeError, ValueError):
            print("give a date: newsday.py day 2026-12-10")
            return 2
    elif a.cmd == "week":
        # TJR D43's Sunday routine maps the COMING week: on a Saturday or Sunday that is next week
        mon = today + datetime.timedelta(days=(7 - today.weekday()) if today.weekday() >= 5 else -today.weekday())
        days = [mon + datetime.timedelta(days=k) for k in range(5)]
    else:
        days = [today]
    print("Calendar: %s; the official Fed, BEA, Census and BLS calendars %s. Times in Cairo with New York in "
          "brackets." % (("%s, read %s" % (doc["source"], doc.get("fetched"))) if doc.get("source") else
                         "the shipped CPI/PPI/NFP/FOMC dates only (no live calendar)",
                         "read" if any(x.get("ok") for x in (doc.get("official") or {}).values()) else "not read"))
    for d in days:
        for ln in lines(verdict(d, doc, cfg), d):
            print(ln)
    return 0


if __name__ == "__main__":
    sys.exit(main())
