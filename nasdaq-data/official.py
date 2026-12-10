#!/usr/bin/env python3
"""The official sources behind the news rules: the Federal Reserve's, the BEA's, the Census Bureau's and the BLS's
own release calendars, the Fed's latest statements, and each released number against its forecast (TJR D19's
fraction rule).

    python3 nasdaq-data/official.py                  # the next official releases (reads the sources first)
    python3 nasdaq-data/official.py refresh          # read every source into trader-us/official.json
    python3 nasdaq-data/official.py week             # this week's official releases, day by day
    python3 nasdaq-data/official.py day 2026-12-23   # one New York date
    python3 nasdaq-data/official.py fomc             # the FOMC decision days, this year and next
    python3 nasdaq-data/official.py actuals          # today's released numbers and the fraction rule
    python3 nasdaq-data/official.py fed              # the Fed's latest policy releases, speeches, testimony

Where each piece comes from (each source is read on its own; one that cannot be read keeps its last copy):
  - federalreserve.gov, the FOMC calendar page: every meeting, this year and next (the Fed publishes the next
    year's tentative dates). The decision is at 14:00 New York on the meeting's second day and the Chair's press
    conference at 14:30; * marks the meetings with the Summary of Economic Projections. A meeting the Fed says
    has no policy decision (a strategy meeting) is not a decision day, and a notation vote is not a meeting.
  - federalreserve.gov, the calendar feed: the FOMC decision, press conference and minutes; the Chair's speeches
    and testimony (Red: Forex Factory rates the Chair High); the other governors (Yellow: the rules ignore them,
    Forex Factory rates the ones that matter); the Beige Book (Yellow); the Fed's holidays (Columbus Day and
    Veterans Day are bank holidays with the stock market open: TJR D38 bans trading).
  - federalreserve.gov, the RSS feeds: the latest monetary-policy press releases, speeches and testimony.
  - bea.gov, the release calendar: GDP (the advance estimate Red, the second Orange, the third Yellow) and
    Personal Income and Outlays (the PCE inflation data, Red); the trade balance (Yellow).
  - census.gov, the economic indicator calendar: retail sales (Red); durable goods, housing starts and building
    permits, new home sales (Orange); construction spending, trade, factory orders, inventories (Yellow).
  - bls.gov, the release schedule of each market-moving release (this year's and next year's dates) and its
    calendar file: CPI, PPI and the jobs report (Red: the guide bans trading them), JOLTS and the Employment Cost
    Index (Orange), import prices and productivity (Yellow). The BLS turns away readers that do not name
    themselves: the tool sends the same name it sends the SEC ("sec_user_agent" in your config, else a generic
    one).
  - TradingView's economic calendar: each released number against its forecast. TJR D19's fraction rule: the
    SPX500 is the quote side against the dollar, so a number better than forecast is good for USD = stocks
    down, and worse is bad for USD = stocks up (an unemployment rate or jobless claims under the forecast is
    the better number). Price action still overrides the headline: wait 15-30 minutes.

newsday.py merges these dates into the news rules: where Forex Factory's two weeks do not reach, and inside
them only what Forex Factory is missing (an FOMC decision, the Chair, a release at a minute it lists nothing).
Not financial advice.
"""

import argparse
import datetime
import email.utils
import html
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import us_data as U  # noqa: E402

OFFICIAL = os.path.join(U.WORK, "official.json")
FED_HOST = "www.federalreserve.gov"
FOMC_URL = "https://www.federalreserve.gov/monetarypolicy/fomccalendars.htm"
FEDCAL_URL = "https://www.federalreserve.gov/json/calendar.json"
FED_RSS = (("Monetary Policy", "https://www.federalreserve.gov/feeds/press_monetary.xml"),
           ("Speech", "https://www.federalreserve.gov/feeds/speeches.xml"),
           ("Testimony", "https://www.federalreserve.gov/feeds/testimony.xml"))
BEA_URL = "https://www.bea.gov/news/schedule/ics/online-calendar-subscription.ics"
CENSUS_URL = "https://www.census.gov/economic-indicators/calendar-listview.html"
CENSUS_YEAR_URL = "https://www.census.gov/economic-indicators/calendar-listview-%d.html"
BLS_HOST = "www.bls.gov"
BLS_ICS = "https://www.bls.gov/schedule/news_release/bls.ics"
BLS_PAGE = "https://www.bls.gov/schedule/news_release/%s.htm"
TV_HOST = "economic-calendar.tradingview.com"
TV_URL = "https://economic-calendar.tradingview.com/events?from=%s&to=%s&countries=US"
PAGE = {"Accept": "text/html,application/xhtml+xml,application/xml,text/calendar,*/*;q=0.8", "Origin": None}
SOURCES = ("fomc", "fedcal", "fedrss", "bea", "census", "bls")
WHO = {"fed": "the Federal Reserve", "bea": "the BEA", "census": "the Census Bureau", "bls": "the BLS"}
MAX_AGE_H = 20            # the release calendars are read again after this many hours
KEEP_DAYS = 7             # the days before today kept in official.json (FOMC days: KEEP_FOMC)
KEEP_FOMC = 400           # bias.py leaves the FOMC whipsaw out of the daily range (ICT Ep40): a year of them
KEEP_ACTUALS = 14
WAIT_ACTUAL_MIN = 20      # after a release, day.py looks for its number this many minutes, once a minute
MONTHS = ("january", "february", "march", "april", "may", "june", "july", "august", "september", "october",
          "november", "december")


class OfficialError(Exception):
    pass


# ---------------------------------------------------------------- small helpers

def _text(s):
    """HTML (the Fed's feed escapes it twice) -> plain text on one line."""
    s = html.unescape(html.unescape(str(s or "")))
    s = re.sub(r"<[^>]+>", " ", s)
    return " ".join(s.split())


def _month(name):
    n = str(name or "").strip().lower().rstrip(".")
    for i, full in enumerate(MONTHS, 1):
        if len(n) >= 3 and full.startswith(n):
            return i
    return None


def _clock(text):
    """The Fed's "2:00 p.m.", "10:00 a.m.", "Noon" -> "14:00", "10:00", "12:00"; None when there is no time."""
    t = str(text or "").strip().lower()
    if not t:
        return None
    if t.startswith("noon"):
        return "12:00"
    m = re.match(r"(\d{1,2})(?::(\d{2}))?\s*([ap])\.?\s*m\.?", t)
    if not m:
        return None
    h, mi = int(m.group(1)) % 12, int(m.group(2) or 0)
    if m.group(3) == "p":
        h += 12
    return "%02d:%02d" % (h, mi)


def _days(text):
    """The Fed's "9" or "3, 10, 17, 24, 31" -> [9] or [3, 10, 17, 24, 31]."""
    out = []
    for p in re.split(r"[,\s]+", str(text or "")):
        if p.isdigit():
            out.append(int(p))
    return out


def _et_of_iso(text):
    """An ISO time with an offset ("2026-12-09T19:00:00.000Z") -> a naive New York datetime."""
    s = str(text).strip().replace("Z", "+00:00").replace(".000", "")
    dt = datetime.datetime.fromisoformat(s)
    if dt.tzinfo is not None:
        return U.to_et((dt - dt.utcoffset()).replace(tzinfo=None))
    return dt


def _event(day, hhmm, title, impact, source, note=None):
    e = {"date": day.isoformat(), "time": hhmm, "title": " ".join(str(title).split()), "impact": impact,
         "source": source}
    if note:
        e["note"] = note
    return e


def _key(e):
    """Two sources listing one release (the BEA and the Census Bureau both list the trade balance; the Fed's page
    and its feed both list a decision)."""
    head = re.split(r" \(|,|;", e["title"])[0].strip().lower()
    return e["date"], e.get("time") or "", head


def _dedupe(events, prefer=None):
    """One event per release; `prefer(e)` True marks the copy to keep."""
    seen, out = set(), []
    for e in sorted(events, key=lambda x: (x["date"], x.get("time") or "", 0 if prefer and prefer(x) else 1,
                                           x["title"])):
        k = _key(e)
        if k not in seen:
            seen.add(k)
            out.append(e)
    return out


def _read(path):
    try:
        return U.read_json(path, {}) or {}
    except (ValueError, OSError):
        return {}


# ---------------------------------------------------------------- the Federal Reserve

def _meeting(year, month_text, date_text, rest):
    """One row of the FOMC calendar page -> {"first", "decision", "sep", "decision_day", "note"} or None."""
    d = date_text.lower()
    if "notation vote" in d:
        return None
    sep = "*" in date_text
    nums = [int(x) for x in re.findall(r"\d{1,2}", date_text.split("(")[0])]
    months = [_month(x) for x in re.split(r"[/\-]", month_text) if _month(x)]
    if not nums or not months:
        return None
    m1 = months[0]
    m2 = months[-1] if len(months) > 1 else m1
    d1, d2 = nums[0], nums[-1]
    if len(nums) > 1 and d2 < d1 and m2 == m1:
        m2 = m1 % 12 + 1
    y2 = year + 1 if m2 < m1 else year
    try:
        first, decision = datetime.date(year, m1, d1), datetime.date(y2, m2, d2)
    except ValueError:
        return None
    strategy = "strategy meeting" in rest.lower()
    note = "unscheduled" if "unscheduled" in d else ("a strategy meeting, no policy decision" if strategy else "")
    return {"first": first.isoformat(), "decision": decision.isoformat(), "sep": sep, "decision_day": not strategy,
            "note": note}


def parse_fomc_page(text):
    """The Fed's FOMC calendar page -> every meeting it shows, by date: [{"first", "decision" (ISO dates), "sep",
    "decision_day", "note"}]. The page's note on the next year's first meeting ("A two-day meeting is scheduled for
    January 25-26, 2028") is a meeting too."""
    heads = sorted((m.start(), int(m.group(1))) for m in re.finditer(r"(\d{4}) FOMC Meetings", text))
    if not heads:
        raise OfficialError("the Fed's FOMC page has no meeting table")
    out = {}
    for k, (pos, year) in enumerate(heads):
        seg = text[pos:heads[k + 1][0] if k + 1 < len(heads) else len(text)]
        for row in re.split(r'<div class="[^"]*\brow fomc-meeting"', seg)[1:]:
            mm = re.search(r"fomc-meeting__month[^>]*>\s*<strong>(.*?)</strong>", row, re.S)
            dd = re.search(r"fomc-meeting__date[^>]*>(.*?)</div>", row, re.S)
            if not (mm and dd):
                continue
            m = _meeting(year, _text(mm.group(1)), _text(dd.group(1)), _text(row[dd.end():]))
            if m:
                out[m["decision"]] = m
    for m in re.finditer(r"scheduled for ([A-Z][a-z]+) (\d{1,2})-(\d{1,2}), (\d{4})", _text(text)):
        mt = _meeting(int(m.group(4)), m.group(1), "%s-%s" % (m.group(2), m.group(3)), "")
        if mt and mt["decision"] not in out:
            mt["note"] = "tentative"
            out[mt["decision"]] = mt
    if not out:
        raise OfficialError("the Fed's FOMC page lists no meeting")
    return [out[k] for k in sorted(out)]


def meeting_events(meetings, chair=None):
    """FOMC meetings -> the rules' events: the decision at 14:00 New York and the press conference at 14:30 on
    each decision day (Red); a strategy meeting with no decision, Yellow."""
    out = []
    for m in meetings:
        day = datetime.date.fromisoformat(m["decision"])
        if m["decision_day"]:
            out.append(_event(day, "14:00", "FOMC rate decision and statement%s" % (
                "; the Summary of Economic Projections" if m.get("sep") else ""), "high", "fed",
                "the two-day meeting %s to %s%s" % (m["first"], m["decision"], ", tentative" if m.get("note") ==
                                                    "tentative" else "")))
            out.append(_event(day, "14:30", "FOMC press conference%s" % (" (Chair %s)" % chair if chair else ""),
                              "high", "fed"))
        else:
            out.append(_event(day, None, "Fed monetary policy strategy meeting, no rate decision", "low", "fed",
                              "the Fed: %s to %s is dedicated to strategy; no policy decision" % (m["first"],
                                                                                               m["decision"])))
    return out


ROLE = re.compile(r"^(Vice Chair(?:man|woman)?(?: for Supervision)?|Chair(?:man|woman)?|Governor)\s+(.+)$")
FED_STATS = {"G.17": "Industrial production and capacity utilization (Fed G.17)",
             "G.19": "Consumer credit (Fed G.19)"}


def _who(title):
    """"Speech - Chairman Kevin Warsh" -> ("Speech", "chair" | "vice" | "governor", "Warsh") or None."""
    m = re.match(r"^\s*([A-Za-z ]+?)\s*-{1,2}\s*(.+)$", title)
    if not m:
        return None
    r = ROLE.match(m.group(2).strip())
    if not r:
        return None
    words = [w for w in r.group(2).replace(",", " ").split() if w.rstrip(".") not in ("Jr", "Sr", "II", "III")]
    if not words:
        return None
    role = "vice" if r.group(1).startswith("Vice") else ("chair" if r.group(1).startswith("Chair") else "governor")
    return m.group(1).strip(), role, words[-1]


def parse_fed_calendar(text):
    """The Fed's calendar feed (calendar.json, with a byte-order mark) -> (events, the Chair's last name or None).
    The FOMC decision, press conference and minutes and the Chair's speeches and testimony are Red; the other
    governors, the Beige Book, industrial production and consumer credit Yellow; the Fed's holidays are holidays."""
    try:
        doc = json.loads(str(text).lstrip("﻿"))
    except ValueError:
        raise OfficialError("the Fed's calendar feed is not JSON")
    rows = doc.get("events") if isinstance(doc, dict) else doc
    if not isinstance(rows, list):
        raise OfficialError("the Fed's calendar feed has no events")
    out, chair, chair_day = [], None, ""
    for r in rows:
        if not isinstance(r, dict):
            continue
        month = str(r.get("month") or "")
        if not re.match(r"^\d{4}-\d{2}$", month):
            continue
        typ = str(r.get("type") or "")
        title = _text(r.get("title"))
        desc = _text(r.get("description"))
        hhmm = _clock(r.get("time"))
        low = title.lower()
        for dnum in _days(r.get("days")):
            try:
                day = datetime.date(int(month[:4]), int(month[5:]), dnum)
            except ValueError:
                continue
            if typ == "FOMC":
                if "minutes" in low:
                    out.append(_event(day, hhmm or "14:00", "FOMC minutes", "high", "fed", desc or None))
                elif "press conference" in low:
                    out.append(_event(day, hhmm or "14:30", "FOMC press conference", "high", "fed"))
                elif "meeting" in low:
                    out.append(_event(day, hhmm or "14:00", "FOMC rate decision and statement", "high", "fed",
                                      desc or None))
            elif typ in ("Speeches", "Testimony", "events"):
                w = _who(title)
                if not w:
                    continue
                what, role, name = w
                verb = "testifies" if typ == "Testimony" or what.lower().startswith("testimony") else "speaks"
                head = {"chair": "Fed Chair", "vice": "Fed Vice Chair", "governor": "Fed Governor"}[role]
                out.append(_event(day, hhmm, "%s %s %s" % (head, name, verb), "high" if role == "chair" else "low",
                                  "fed", "; ".join(x for x in (desc, _text(r.get("location"))) if x) or None))
                if role == "chair" and day.isoformat() >= chair_day:
                    chair, chair_day = name, day.isoformat()
            elif typ == "Beige":
                out.append(_event(day, hhmm or "14:00", "Fed Beige Book", "low", "fed"))
            elif typ == "Stat":
                code = title.split(" ")[0]
                if code in FED_STATS:
                    out.append(_event(day, hhmm, FED_STATS[code], "low", "fed"))
            elif typ == "Other" and low.startswith("holiday"):
                name = title.split("-", 1)[-1].strip() if "-" in title else title
                out.append(_event(day, None, "Bank holiday: %s (the Fed is closed)" % name, "holiday", "fed"))
    return _dedupe(out), chair


def parse_rss(text, label=""):
    """One of the Fed's RSS feeds -> [{"utc", "title", "link", "category"}], newest first. Read with regular
    expressions, not an XML parser: nothing in the feed is expanded."""
    out = []
    for item in re.findall(r"<item\b.*?</item>", str(text), re.S):
        def tag(name):
            m = re.search(r"<%s\b[^>]*>(.*?)</%s>" % (name, name), item, re.S)
            v = (m.group(1) if m else "").strip()
            c = re.match(r"^<!\[CDATA\[(.*)\]\]>$", v, re.S)
            return _text(c.group(1) if c else v)
        try:
            when = email.utils.parsedate_to_datetime(tag("pubDate"))
        except (TypeError, ValueError, IndexError):
            continue
        if when is None:
            continue
        if when.tzinfo is not None:
            when = (when - when.utcoffset()).replace(tzinfo=None)
        out.append({"utc": when.strftime("%Y-%m-%dT%H:%M:%SZ"), "title": tag("title"), "link": tag("link"),
                    "category": tag("category") or label})
    return sorted(out, key=lambda h: h["utc"], reverse=True)


# The Fed's own releases that move the market like a Red event: a policy statement, the minutes, the projections,
# a rate or emergency action (not the discount-rate minutes or a schedule), and the Chair's speeches and testimony.
RED_POLICY = re.compile(r"FOMC statement|Minutes of the Federal Open Market Committee|economic projections|"
                        r"federal funds|interest rates?\b|unscheduled|emergency|liquidity facilit|swap lines?", re.I)


def fed_red(h, chair=None):
    """Is one of the Fed's RSS items (parse_rss) a Red release: a policy action or the Chair speaking?"""
    title = str(h.get("title") or "")
    cat = str(h.get("category") or "")
    if cat.startswith("Monetary") and RED_POLICY.search(title) and not re.search(
            r"discount rate meetings|schedule", title, re.I):
        return True
    who = title.split(",")[0].strip().lower()
    return bool(chair) and cat in ("Speech", "Testimony") and who == str(chair).split()[-1].lower()


# ---------------------------------------------------------------- the BEA, the Census Bureau and the BLS

def bea_release(title):
    """A BEA release title -> (impact, the title the rules show) or None for a release that does not move markets."""
    t = title.lower()
    if t.startswith("personal income and outlays"):
        return "high", "%s (the PCE inflation data)" % title
    if t.startswith("gdp") or t.startswith("gross domestic product,") or t.startswith("gross domestic product ("):
        if "advance" in t:
            return "high", title
        if "second" in t:
            return "medium", title
        if "third" in t:
            return "low", title
        return None
    if t.startswith("u.s. international trade in goods and services"):
        return "low", "Trade balance (%s)" % title
    return None


def parse_ics(text, release, source, who):
    """An agency's release calendar (iCalendar: UTC, TZID or floating New York times) -> the events whose title
    `release(title)` rates: (impact, the title the rules show)."""
    t = str(text).replace("\r\n", "\n").replace("\n ", "").replace("\n\t", "")
    if "BEGIN:VCALENDAR" not in t:
        raise OfficialError("%s calendar is not an iCalendar file" % who)
    out = []
    for blk in re.findall(r"BEGIN:VEVENT(.*?)END:VEVENT", t, re.S):
        sm = re.search(r"^SUMMARY[^:\n]*:(.*)$", blk, re.M)
        dm = re.search(r"^DTSTART([^:\n]*):(\d{8})(?:T(\d{4,6})(Z?))?\s*$", blk, re.M)
        if not (sm and dm):
            continue
        title = sm.group(1).replace("\\,", ",").replace("\\;", ";").replace("\\n", " ").strip()
        rel = release(title)
        if not rel:
            continue
        day = datetime.datetime.strptime(dm.group(2), "%Y%m%d")
        if dm.group(3):
            hh = dm.group(3)
            local = day.replace(hour=int(hh[:2]), minute=int(hh[2:4]))
            et = U.to_et(local) if dm.group(4) == "Z" else local      # TZID=America/New_York or floating
            out.append(_event(et.date(), et.strftime("%H:%M"), rel[1], rel[0], source))
        else:
            out.append(_event(day.date(), None, rel[1], rel[0], source))
    return _dedupe(out)


def parse_bea_ics(text):
    """The BEA's release calendar (iCalendar, UTC times) -> the events of the releases that move markets."""
    return parse_ics(text, bea_release, "bea", "the BEA's")


CENSUS = (("advance monthly sales for retail", "high", "Retail sales (Advance Monthly Sales for Retail and Food "
                                                         "Services)"),
          ("advance report on durable goods", "medium", "Durable goods orders (Advance Report)"),
          ("new residential construction", "medium", "Housing starts and building permits (New Residential "
                                                     "Construction)"),
          ("new residential sales", "medium", "New home sales (New Residential Sales)"),
          ("advance economic indicators", "low", "Advance economic indicators (goods trade, inventories)"),
          ("construction spending", "low", "Construction spending"),
          ("international trade in goods and services", "low", "Trade balance (U.S. International Trade in Goods "
                                                                "and Services)"),
          ("manufacturers' shipments, inventories and orders", "low", "Factory orders (Manufacturers' Shipments, "
                                                                       "Inventories and Orders)"),
          ("monthly wholesale trade", "low", "Wholesale inventories (Monthly Wholesale Trade)"),
          ("manufacturing and trade: inventories and sales", "low", "Business inventories (Manufacturing and "
                                                                    "Trade)"))


def census_release(name):
    n = " ".join(name.lower().split())
    for words, impact, label in CENSUS:
        if words in n:
            return impact, label
    return None


def parse_census(text):
    """The Census Bureau's economic indicator calendar (list view) -> (the events of the releases that move
    markets, the year the page shows or None). The release time is the row's sort key, New York time."""
    year = re.search(r"(\d{4}) Economic Indicator Release Schedule", str(text))
    out = []
    for row in re.findall(r"<tr[^>]*>(.*?)</tr>", str(text), re.S):
        km = re.search(r'sorttable_customkey="(\d{12})"', row)
        if not km:
            continue
        cells = re.findall(r"<td[^>]*>(.*?)</td>", row, re.S)
        if not cells:
            continue
        rel = census_release(_text(cells[0]))
        if not rel:
            continue
        period = _text(cells[3]) if len(cells) > 3 else ""
        et = datetime.datetime.strptime(km.group(1), "%Y%m%d%H%M")
        out.append(_event(et.date(), et.strftime("%H:%M"), "%s, %s" % (rel[1], period) if period else rel[1],
                          rel[0], "census"))
    if not out and not year:
        raise OfficialError("the Census Bureau's calendar has no release table")
    return _dedupe(out), int(year.group(1)) if year else None


# the BLS's releases that move the index (Forex Factory's colours); the page name of each release's schedule
BLS = (("consumer price index", "cpi", "high", "CPI (the Consumer Price Index)"),
       ("employment situation", "empsit", "high", "Non-Farm Payrolls and the unemployment rate (the jobs report)"),
       ("producer price index", "ppi", "high", "PPI (the Producer Price Index)"),
       ("job openings and labor turnover survey", "jolts", "medium", "JOLTS job openings (the Job Openings and "
                                                                     "Labor Turnover Survey)"),
       ("employment cost index", "eci", "medium", "Employment Cost Index"),
       ("u.s. import and export price indexes", None, "low", "Import and export prices"),
       ("productivity and costs", None, "low", "Productivity and unit labor costs"))
BLS_PAGES = tuple(b[1] for b in BLS if b[1])


def bls_release(title):
    """A BLS release title -> (impact, the title the rules show), or None (the state, metro, veterans' and
    industry versions of a release are not the national number)."""
    t = " ".join(str(title or "").lower().split())
    for name, _page, impact, label in BLS:
        if t == name:
            return impact, label
    return None


def parse_bls_ics(text):
    """The BLS's calendar file (TZID=US-Eastern times) -> the events of the releases that move markets."""
    return parse_ics(text, bls_release, "bls", "the BLS's")


def parse_bls_page(text):
    """A BLS release schedule page ("Schedule of Releases for the Consumer Price Index": reference month, release
    date, release time) -> its events, each titled with its reference month."""
    t = str(text)
    hm = re.search(r"Schedule of Releases for the\s+([^<]+)</h2>", t)
    if not hm:
        raise OfficialError("the BLS page has no release schedule")
    rel = bls_release(_text(hm.group(1)))
    if not rel:
        raise OfficialError("the BLS schedule of %s is not a release the rules read" % _text(hm.group(1)))
    out = []
    for row in re.findall(r"<tr[^>]*>(.*?)</tr>", t, re.S):
        cells = [_text(c) for c in re.findall(r"<td[^>]*>(.*?)</td>", row, re.S)]
        if len(cells) < 3:
            continue
        dm = re.match(r"([A-Za-z]+)\.?\s+(\d{1,2}),\s*(\d{4})$", cells[1])
        mon = _month(dm.group(1)) if dm else None
        hhmm = _clock(cells[2])
        if not (dm and mon):
            continue
        day = datetime.date(int(dm.group(3)), mon, int(dm.group(2)))
        out.append(_event(day, hhmm, "%s, %s" % (rel[1], cells[0]) if cells[0] else rel[1], rel[0], "bls"))
    if not out:
        raise OfficialError("the BLS schedule of %s lists no dates" % _text(hm.group(1)))
    return out


def bls_headers(cfg=None):
    """The BLS answers readers that name themselves (HTTP 403 otherwise): the name the tool gives the SEC."""
    if cfg is None:
        try:
            cfg = U.read_config()[0]
        except Exception:                  # an unreadable config still gets the generic name
            cfg = {}
    return dict(PAGE, **{"User-Agent": U.sec_user_agent(cfg), "Accept-Encoding": None})


# ---------------------------------------------------------------- the released numbers (TJR D19's fraction rule)

# TradingView's "medium" (importance 0) holds auctions, mortgage rates and oil stocks: only these are Orange
TV_ORANGE = ("adp employment change", "average hourly earnings", "retail sales", "durable goods orders",
             "building permits", "housing starts", "new home sales", "pending home sales", "existing home sales",
             "philadelphia fed manufacturing", "ny empire state manufacturing", "pmi flash", "chicago pmi",
             "gdp growth rate", "gdp price index", "pce price index", "core pce", "personal income",
             "personal spending", "ppi", "producer price", "consumer confidence", "michigan consumer",
             "michigan inflation", "jolts", "ism manufacturing pmi", "ism services pmi", "ism non-manufacturing",
             "initial jobless claims", "challenger job cuts", "non farm payrolls", "nonfarm payrolls",
             "unemployment rate", "inflation rate", "core inflation", "interest rate decision")
TV_NOT = ("weekly", " final", "4-week average", " nsa", "projection", "reserve balances")
# a lower number is the better one for the dollar
LOWER_GOOD = ("unemployment rate", "jobless claims", "continuing claims", "initial claims", "challenger job cuts")


def tv_impact(title, importance):
    """TradingView's importance -> the rules' colour: 1 = Red (high); 0 = Orange (medium) only for the releases
    Forex Factory rates Orange or Red; the rest Yellow (low)."""
    t = " " + str(title or "").lower() + " "
    try:
        imp = int(importance)
    except (TypeError, ValueError):
        imp = -1
    if imp >= 1:
        return "high"
    if imp == 0 and any(w in t for w in TV_ORANGE) and not any(w in t for w in TV_NOT):
        return "medium"
    return "low"


def usd_reading(title, actual, forecast):
    """TJR D19's fraction rule for one released number -> "good" (better than forecast: good for USD, so the
    SPX500, the quote side, goes down), "bad" (stocks up), "inline", or None (no number or no forecast)."""
    try:
        a, f = float(actual), float(forecast)
    except (TypeError, ValueError):
        return None
    if abs(a - f) < 1e-9:
        return "inline"
    better = a > f
    if any(w in str(title).lower() for w in LOWER_GOOD):
        better = not better
    return "good" if better else "bad"


def parse_tv_actuals(text):
    """TradingView's economic calendar -> {New York date: [the Red and Orange US releases with "time", "title",
    "impact", "actual", "forecast", "previous", "unit", "scale", "usd", "stocks"]}."""
    try:
        doc = json.loads(text)
    except ValueError:
        raise OfficialError("TradingView's calendar sent something that is not JSON")
    out = {}
    for r in (doc.get("result") if isinstance(doc, dict) else None) or []:
        if str(r.get("country", "")).upper() != "US":
            continue
        title = " ".join(str(r.get("title") or r.get("indicator") or "").split())
        imp = tv_impact(title, r.get("importance"))
        if imp not in ("high", "medium"):
            continue
        try:
            et = _et_of_iso(r["date"])
        except (KeyError, ValueError):
            continue
        usd = usd_reading(title, r.get("actual"), r.get("forecast"))
        out.setdefault(et.date().isoformat(), []).append({
            "time": et.strftime("%H:%M"), "title": title, "impact": imp, "actual": r.get("actual"),
            "forecast": r.get("forecast"), "previous": r.get("previous"), "unit": r.get("unit") or "",
            "scale": r.get("scale") or "", "usd": usd, "stocks": {"good": "down", "bad": "up"}.get(usd)})
    for d in out:
        out[d].sort(key=lambda x: (x["time"], x["title"]))
    return out


def num(x, unit="", scale=""):
    """A released number as you read it: 0.4%, 181K, -120.3B."""
    if x is None:
        return "-"
    try:
        s = "%g" % float(x)
    except (TypeError, ValueError):
        return str(x)
    if unit == "%":
        return s + "%"
    return ("$" if unit == "$" else "") + s + (scale or "")


def reading_text(r):
    """"CPI MoM 0.4% against 0.3% forecast: good for USD, stocks down"."""
    a = num(r.get("actual"), r.get("unit"), r.get("scale"))
    f = num(r.get("forecast"), r.get("unit"), r.get("scale"))
    if r.get("actual") is None:
        return "%s: not out yet (forecast %s)" % (r["title"], f)
    if r.get("usd") is None:
        return "%s %s (no forecast)" % (r["title"], a)
    if r["usd"] == "inline":
        return "%s %s, as forecast" % (r["title"], a)
    return "%s %s against %s forecast: %s for USD, stocks %s" % (r["title"], a, f, r["usd"], r["stocks"])


def fraction(readings, upto=None):
    """TJR D19's fraction rule over the numbers released by `upto` ("HH:MM" New York; None = all of them). The Red
    numbers decide: all better than forecast for the dollar = good for USD (stocks down), all worse = bad for USD
    (stocks up), some of each = mixed; with no Red number out yet, the Orange ones decide.
    -> {"usd": "good" | "bad" | "mixed" | "inline" | None, "stocks": "down" | "up" | None, "used", "short"}"""
    out = [r for r in readings or [] if r.get("usd") in ("good", "bad", "inline") and
           (upto is None or (r.get("time") or "99:99") <= upto)]
    tier = [r for r in out if r.get("impact") == "high"] or out
    moved = [r for r in tier if r["usd"] in ("good", "bad")]
    if not out:
        usd = None
    elif not moved:
        usd = "inline"
    else:
        sides = set(r["usd"] for r in moved)
        usd = sides.pop() if len(sides) == 1 else "mixed"
    short = "; ".join("%s %s vs %s" % (r["title"], num(r.get("actual"), r.get("unit"), r.get("scale")),
                                       num(r.get("forecast"), r.get("unit"), r.get("scale"))) for r in moved[:3])
    if len(moved) > 3:
        short += "; %d more" % (len(moved) - 3)
    return {"usd": usd, "stocks": {"good": "down", "bad": "up"}.get(usd), "used": tier, "short": short}


def fraction_line(fr):
    """The day's reading in one line, or None."""
    if not fr or not fr.get("usd"):
        return None
    if fr["usd"] == "inline":
        return "the numbers came in as forecast: no push from the news (TJR D19)"
    if fr["usd"] == "mixed":
        return "the numbers were mixed for the dollar (%s): no push from the news (TJR D19)" % fr["short"]
    return ("%s for USD (%s): TJR D19's fraction rule says stocks %s; price action overrides the headline "
            "(wait 15-30 minutes)" % (fr["usd"], fr["short"], fr["stocks"]))


# ---------------------------------------------------------------- reading the sources

def _get(http, url, host, page=True, headers=None):
    return http(url, host=host, headers=headers or PAGE) if page else http(url, host=host)


def fetch(now_utc=None, http=None, only=None):
    """Read each official source. -> ({source: what it gave}, errors); a source that fails is left out."""
    http = http or U._http
    now_utc = now_utc or U.utc_now()
    today = U.to_et(now_utc).date()
    got, errors = {}, []
    want = only or SOURCES

    def attempt(name, what, fn):
        try:
            got[name] = fn()
        except Exception as e:         # one source that cannot be read (or parsed) leaves the others
            errors.append("%s: %s" % (what, e))

    if "fomc" in want:
        attempt("fomc", "the Fed's FOMC calendar", lambda: parse_fomc_page(_get(http, FOMC_URL, FED_HOST)))
    if "fedcal" in want:
        attempt("fedcal", "the Fed's calendar feed", lambda: parse_fed_calendar(_get(http, FEDCAL_URL, FED_HOST)))
    if "fedrss" in want:
        heads, errs = [], []
        for label, url in FED_RSS:
            try:
                heads += parse_rss(_get(http, url, FED_HOST), label)
            except U.USDataError as e:
                errs.append("%s: %s" % (label, e))
        if heads:
            got["fedrss"] = sorted(heads, key=lambda h: h["utc"], reverse=True)
        if errs:
            errors.append("the Fed's RSS feeds: %s" % "; ".join(errs))
    if "bea" in want:
        attempt("bea", "the BEA's release calendar", lambda: parse_bea_ics(_get(http, BEA_URL, "www.bea.gov")))
    if "census" in want:
        def census():
            evs, year = parse_census(_get(http, CENSUS_URL, "www.census.gov"))
            if year != today.year:               # the page moves to next year in December: read this year's too
                try:
                    evs += parse_census(_get(http, CENSUS_YEAR_URL % today.year, "www.census.gov"))[0]
                except (U.USDataError, OfficialError) as e:
                    errors.append("the Census Bureau's %d calendar: %s" % (today.year, e))
            return _dedupe(evs)
        attempt("census", "the Census Bureau's calendar", census)
    if "bls" in want:
        def bls():
            hdr, evs, errs = bls_headers(), [], []
            for page in BLS_PAGES:          # each release's own schedule: this year's and next year's dates
                try:
                    evs += parse_bls_page(_get(http, BLS_PAGE % page, BLS_HOST, headers=hdr))
                except Exception as e:      # one page that cannot be read (or parsed) leaves the others
                    errs.append("%s: %s" % (page, e))
            try:                            # the calendar file: every release of the coming months
                evs += parse_bls_ics(_get(http, BLS_ICS, BLS_HOST, headers=hdr))
            except Exception as e:
                errs.append("bls.ics: %s" % e)
            if not evs:
                raise OfficialError("; ".join(errs) or "nothing listed")
            if errs:
                errors.append("the BLS's release schedules (partly read): %s" % "; ".join(errs))
            # a page's copy (it names the reference month) wins over the calendar file's copy of the release
            return _dedupe(evs, prefer=lambda e: "," in e["title"])
        attempt("bls", "the BLS's release schedules", bls)
    return got, errors


def refresh(path=OFFICIAL, now_utc=None, http=None, only=None):
    """Read the official sources into trader-us/official.json; a source that fails keeps its last copy.
    -> (doc, errors)"""
    now_utc = now_utc or U.utc_now()
    stamp = now_utc.strftime("%Y-%m-%dT%H:%M:%SZ")
    today = U.to_et(now_utc).date()
    got, errors = fetch(now_utc, http, only)
    doc = _read(path)
    srcs = dict(doc.get("sources") or {})
    for name in only or SOURCES:
        if name in got:
            srcs[name] = {"ok": True, "read": stamp}
        else:
            old = srcs.get(name) or {}
            srcs[name] = {"ok": False, "tried": stamp, "read": old.get("read"),
                          "error": next((e for e in errors if e.startswith(_what(name))), "not read")}
    chair = doc.get("chair")
    meetings = doc.get("meetings") or []
    if "fedcal" in got and got["fedcal"][1]:
        chair = got["fedcal"][1]
    if "fomc" in got:
        meetings = got["fomc"]
    first = (today - datetime.timedelta(days=KEEP_FOMC)).isoformat()
    meetings = [m for m in meetings if m["decision"] >= first]
    by_src = {}
    for e in doc.get("events") or []:
        by_src.setdefault(e.get("from") or e.get("source"), []).append(e)
    if "fomc" in got:
        by_src["fomc"] = [dict(e, **{"from": "fomc"}) for e in meeting_events(meetings, chair)]
    if "fedcal" in got:
        by_src["fedcal"] = [dict(e, **{"from": "fedcal"}) for e in got["fedcal"][0]]
    if "bea" in got:
        by_src["bea"] = [dict(e, **{"from": "bea"}) for e in got["bea"]]
    if "census" in got:
        by_src["census"] = [dict(e, **{"from": "census"}) for e in got["census"]]
    if "bls" in got:
        by_src["bls"] = [dict(e, **{"from": "bls"}) for e in got["bls"]]
    keep_from = (today - datetime.timedelta(days=KEEP_DAYS)).isoformat()
    events = []
    for name, evs in by_src.items():
        for e in evs:
            fomc = "FOMC rate decision" in e["title"] or "FOMC press conference" in e["title"]
            if e["date"] >= (first if fomc else keep_from):
                events.append(e)
    # the FOMC page wins for the decision days (it marks the projections): the feed's copy is the same release
    events = _dedupe(events, prefer=lambda e: e.get("from") == "fomc")
    if only and set(only) != set(SOURCES):      # a partial read (the Fed's RSS during the session) is not a full one
        stamp = doc.get("fetched") or ""
    doc.update({"created_by": "nasdaq-data official.py", "fetched": stamp, "sources": srcs, "chair": chair,
                "meetings": meetings, "events": events,
                "note": "Official US release dates, New York time: the Federal Reserve, the BEA, the Census Bureau, "
                        "the BLS. "
                        "impact: high = Red, medium = Orange, low = Yellow."})
    if "fedrss" in got:
        doc["headlines"] = got["fedrss"][:30]
    U.write_json(path, doc)
    return doc, errors


def _what(name):
    return {"fomc": "the Fed's FOMC calendar", "fedcal": "the Fed's calendar feed", "fedrss": "the Fed's RSS feeds",
            "bea": "the BEA's release calendar", "census": "the Census Bureau's",
            "bls": "the BLS's release schedules"}.get(name, name)


def ensure(now_utc=None, path=OFFICIAL, http=None, max_age_h=MAX_AGE_H):
    """Read the official sources again when official.json is missing or older than max_age_h hours.
    -> the errors, if any (never raises: the last copy and the other calendars still apply)"""
    now_utc = now_utc or U.utc_now()
    doc = _read(path)
    try:
        last = datetime.datetime.strptime(doc.get("fetched") or "", "%Y-%m-%dT%H:%M:%SZ")
        if (now_utc - last).total_seconds() < max_age_h * 3600:
            return []
    except ValueError:
        pass
    try:
        return refresh(path, now_utc, http)[1]
    except Exception as e:             # an official source that cannot be read must not stop the tool
        return ["the official calendars: %s" % e]


def refresh_actuals(day, now_utc=None, path=OFFICIAL, http=None):
    """Read the day's released numbers (TradingView) into official.json. -> (readings, error or None)"""
    http = http or U._http
    now_utc = now_utc or U.utc_now()
    url = TV_URL % (day.isoformat() + "T00:00:00.000Z",
                    (day + datetime.timedelta(days=1)).isoformat() + "T06:00:00.000Z")
    try:
        got = parse_tv_actuals(_get(http, url, TV_HOST, page=False))
    except Exception as e:             # never stops the tool: the rules run without the numbers
        return readings(day, path), "TradingView's calendar (the released numbers): %s" % e
    doc = _read(path)
    acts = dict(doc.get("actuals") or {})
    acts[day.isoformat()] = got.get(day.isoformat(), [])
    for d in sorted(acts)[:-KEEP_ACTUALS]:
        acts.pop(d, None)
    doc["actuals"] = acts
    srcs = dict(doc.get("sources") or {})
    srcs["actuals"] = {"ok": True, "read": now_utc.strftime("%Y-%m-%dT%H:%M:%SZ"), "day": day.isoformat()}
    doc["sources"] = srcs
    U.write_json(path, doc)
    return acts[day.isoformat()], None


def readings(day, path=OFFICIAL, doc=None):
    """The day's stored released numbers (Red and Orange)."""
    doc = doc if doc is not None else _read(path)
    return list((doc.get("actuals") or {}).get(day.isoformat()) or [])


def events(path=OFFICIAL, doc=None):
    """The official events the news rules merge (newsday.load)."""
    doc = doc if doc is not None else _read(path)
    return [dict(e) for e in doc.get("events") or []]


def due(times, now_hm, done):
    """The release times ("HH:MM" New York) that have passed and are still waiting for their number."""
    return sorted(t for t in set(times) if t and t <= now_hm and t not in done)


# ---------------------------------------------------------------- what you read

def event_line(e, day=None):
    day = day or datetime.date.fromisoformat(e["date"])
    when = U.et_clock(e["time"], day) if e.get("time") else "all day"
    colour = {"high": "Red", "medium": "Orange", "low": "Yellow", "holiday": "holiday"}.get(e["impact"], e["impact"])
    return "%s  %s (%s; %s)%s" % (when, e["title"], colour, WHO.get(e["source"], e["source"]),
                                  ("  " + e["note"]) if e.get("note") else "")


def day_lines(doc, day, low=False):
    iso = day.isoformat()
    evs = [e for e in doc.get("events") or [] if e["date"] == iso and (low or e["impact"] != "low")]
    out = ["%s:" % day.strftime("%a %Y-%m-%d")]
    out += ["  " + event_line(e, day) for e in evs] or ["  nothing official%s" % ("" if low else " in Red/Orange")]
    rs = readings(day, doc=doc)
    if rs:
        out.append("  Released:")
        out += ["    %s %s" % (U.et_clock(r["time"], day), reading_text(r)) for r in rs]
        ln = fraction_line(fraction(rs))
        if ln:
            out.append("  " + ln[0].upper() + ln[1:] + ".")
    return out


def sources_line(doc):
    parts = []
    for name in SOURCES + ("actuals",):
        s = (doc.get("sources") or {}).get(name)
        if not s:
            continue
        parts.append("%s %s" % (_what(name) if name != "actuals" else "the released numbers",
                                "read %s" % s.get("read") if s.get("ok") else "NOT READ (%s; last copy %s)" % (
                                    s.get("error"), s.get("read") or "none")))
    return "; ".join(parts) or "nothing read yet"


def main(argv=None):
    ap = argparse.ArgumentParser(description="The official US release calendars behind the news rules.")
    ap.add_argument("cmd", nargs="?", default="next",
                    choices=["next", "refresh", "week", "day", "fomc", "actuals", "fed"])
    ap.add_argument("date", nargs="?")
    ap.add_argument("--no-refresh", action="store_true", help="do not read the sources first")
    ap.add_argument("--all", action="store_true", help="the Yellow releases too")
    a = ap.parse_args(argv)
    now = U.utc_now()
    today = U.to_et(now).date()
    if a.cmd == "refresh" or not a.no_refresh:
        doc, errs = refresh(now_utc=now) if a.cmd == "refresh" else (None, ensure(now))
        for e in errs:
            print("note: " + e)
    doc = _read(OFFICIAL)
    print("Official calendars (times in Cairo with New York in brackets): %s." % sources_line(doc))
    if a.cmd == "refresh":
        return 0 if doc.get("events") else 1
    if a.cmd == "actuals":
        try:
            day = datetime.date.fromisoformat(a.date) if a.date else today
        except ValueError:
            print("give a date: official.py actuals 2026-12-10")
            return 2
        rs, err = refresh_actuals(day, now) if not a.no_refresh else (readings(day), None)
        if err:
            print("note: " + err)
        print("%s, the released Red and Orange numbers (TradingView; TJR D19's fraction rule):" % day.strftime(
            "%a %Y-%m-%d"))
        for r in rs:
            print("  %s %s" % (U.et_clock(r["time"], day), reading_text(r)))
        if not rs:
            print("  none")
        ln = fraction_line(fraction(rs))
        print("  " + (ln[0].upper() + ln[1:] + "." if ln else "Nothing released against a forecast yet."))
        return 0
    if a.cmd == "fed":
        print("The Fed's latest (federalreserve.gov RSS):")
        for h in (doc.get("headlines") or [])[:15]:
            utc = datetime.datetime.strptime(h["utc"], "%Y-%m-%dT%H:%M:%SZ")
            print("  %s  [%s] %s  %s" % (U.cairo_et(utc, date=True), h["category"], h["title"], h["link"]))
        if doc.get("chair"):
            print("The Chair: %s (the Fed's calendar)." % doc["chair"])
        return 0
    if a.cmd == "fomc":
        print("FOMC meetings (the Fed's calendar page; the decision at 14:00 New York, the press conference "
              "14:30):")
        for m in doc.get("meetings") or []:
            if m["decision"] < (today - datetime.timedelta(days=60)).isoformat():
                continue
            d = datetime.date.fromisoformat(m["decision"])
            print("  %s to %s  %s%s%s" % (m["first"], d.strftime("%a %Y-%m-%d"),
                                          "decision %s" % U.et_clock("14:00", d) if m["decision_day"] else
                                          "NO DECISION", "  with projections (SEP)" if m.get("sep") else "",
                                          ("  " + m["note"]) if m.get("note") else ""))
        return 0
    if a.cmd == "day":
        try:
            days = [datetime.date.fromisoformat(a.date)]
        except (TypeError, ValueError):
            print("give a date: official.py day 2026-12-23")
            return 2
    elif a.cmd == "week":
        mon = today - datetime.timedelta(days=today.weekday())
        days = [mon + datetime.timedelta(days=k) for k in range(5)]
    else:
        iso = today.isoformat()
        nxt = sorted({e["date"] for e in doc.get("events") or [] if e["date"] >= iso and
                      (a.all or e["impact"] in ("high", "medium", "holiday"))})[:6]
        days = [datetime.date.fromisoformat(d) for d in nxt]
    for d in days:
        for ln in day_lines(doc, d, a.all):
            print(ln)
    return 0


if __name__ == "__main__":
    sys.exit(main())
