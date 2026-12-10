"""The official sources behind the news rules (official.py): the Fed's FOMC page, calendar feed and RSS, the BEA's
and the Census Bureau's release calendars, TradingView's released numbers and TJR D19's fraction rule, and how
newsday.py and the models use them. The fixtures are excerpts of the real files read on 2026-12-09."""

import datetime
import json
import os
import unittest

from _load import FIX, load, workdir

E = load("nasdaq-data", "us_data")
O = load("nasdaq-data", "official")
N = load("nasdaq-data", "newsday")
M = load("nasdaq-data", "models")

OFF = os.path.join(FIX, "official")


def read(name):
    with open(os.path.join(OFF, name), encoding="utf-8") as fh:
        return fh.read()


def fake_http(fail=(), pages=None):
    """The official sources from the fixtures; a URL containing any of `fail` answers HTTP 503."""
    mine = pages is None
    pages = pages or {"fomccalendars": read("fomc.htm"), "calendar.json": read("fedcal.json"),
                      "press_monetary": read("press_monetary.xml"), "testimony": read("testimony.xml"),
                      "speeches": read("testimony.xml"), "online-calendar": read("bea.ics"),
                      "calendar-listview-2026": read("census_2026.htm"), "calendar-listview.html":
                      read("census_2027.htm"), "economic-calendar": read("tv.json"), "bls.ics": read("bls.ics")}
    if mine:
        for p in ("cpi", "empsit", "ppi", "jolts", "eci"):
            pages.setdefault("news_release/%s.htm" % p, read("bls_%s.htm" % p))
    calls = []

    def http(url, host=None, headers=None):
        calls.append(url)
        http.headers[url] = dict(headers or {})
        for f in fail:
            if f in url:
                raise E.USDataError("%s answered HTTP 503" % host)
        for k, v in pages.items():
            if k in url:
                return v
        raise E.USDataError("%s answered HTTP 404" % host)
    http.calls = calls
    http.headers = {}
    return http


NOW = E.et_to_utc(datetime.datetime(2026, 12, 9, 9, 0))          # Wed 2026-12-09 09:00 New York


class Fed(unittest.TestCase):
    def test_the_fomc_page(self):
        ms = O.parse_fomc_page(read("fomc.htm"))
        by = dict((m["decision"], m) for m in ms)
        self.assertEqual(by["2026-12-09"]["first"], "2026-12-08")
        self.assertTrue(by["2026-12-09"]["sep"])                         # * = the Summary of Economic Projections
        self.assertFalse(by["2026-10-28"]["sep"])
        self.assertEqual(sorted(d for d in by if d.startswith("2027")),
                         ["2027-01-27", "2027-03-17", "2027-04-28", "2027-06-09", "2027-07-28", "2027-09-15",
                          "2027-10-27", "2027-11-17"])
        # the Fed: the October 26-27, 2027 meeting is a strategy meeting with no policy decision
        self.assertFalse(by["2027-10-27"]["decision_day"])
        self.assertEqual(by["2028-01-26"]["note"], "tentative")         # "scheduled for January 25-26, 2028"
        ev = O.meeting_events([by["2026-12-09"], by["2027-10-27"]], "Warsh")
        self.assertEqual([(e["date"], e["time"], e["impact"], N.classify(e["title"])) for e in ev],
                         [("2026-12-09", "14:00", "high", "FOMC"), ("2026-12-09", "14:30", "high", "FOMC"),
                          ("2027-10-27", None, "low", "other")])
        self.assertIn("Summary of Economic Projections", ev[0]["title"])
        self.assertEqual(ev[1]["title"], "FOMC press conference (Chair Warsh)")

    def test_meetings_across_a_month_and_notation_votes(self):
        m = O._meeting(2024, "Apr/May", "30-1", "")
        self.assertEqual((m["first"], m["decision"]), ("2024-04-30", "2024-05-01"))
        self.assertEqual(O._meeting(2023, "Jan/Feb", "31-1", "")["decision"], "2023-02-01")
        self.assertIsNone(O._meeting(2025, "August", "22 (notation vote)", ""))
        self.assertEqual(O._meeting(2020, "March", "15 (unscheduled)", "")["note"], "unscheduled")
        with self.assertRaises(O.OfficialError):
            O.parse_fomc_page("<html>nothing</html>")

    def test_the_calendar_feed(self):
        ev, chair = O.parse_fed_calendar(read("fedcal.json"))          # with its byte-order mark
        self.assertEqual(chair, "Warsh")                               # read from the titles, never assumed
        day = dict(((e["date"], e["time"], e["title"]), e) for e in ev)
        self.assertEqual(day[("2026-12-09", "14:00", "FOMC rate decision and statement")]["impact"], "high")
        self.assertIn(("2026-12-09", "14:30", "FOMC press conference"), day)
        minutes = day[("2026-12-30", "14:00", "FOMC minutes")]
        self.assertEqual((minutes["impact"], N.classify(minutes["title"]), minutes["note"]),
                         ("high", "FOMC-minutes", "Meeting of December 8-9"))
        chair_t = day[("2026-07-14", "10:00", "Fed Chair Warsh testifies")]
        self.assertEqual((chair_t["impact"], N.classify(chair_t["title"])), ("high", "other"))   # never the FOMC
        self.assertEqual(day[("2026-12-11", "14:00", "Fed Governor Waller speaks")]["impact"], "low")
        self.assertEqual(day[("2026-12-01", "10:00", "Fed Vice Chair Bowman testifies")]["impact"], "low")
        hol = [(e["date"], N.classify(e["title"])) for e in ev if e["impact"] == "holiday"]
        self.assertIn(("2026-10-12", "holiday"), hol)                  # Columbus Day: the Fed closed, stocks open
        self.assertIn(("2026-11-11", "holiday"), hol)
        self.assertIn(("2026-12-16", "09:15", "Industrial production and capacity utilization (Fed G.17)"), day)
        self.assertNotIn("H.4.1", json.dumps(ev))                      # the weekly balance sheet moves nothing
        with self.assertRaises(O.OfficialError):
            O.parse_fed_calendar("not json")

    def test_feed_days_and_times(self):
        doc = {"events": [{"month": "2026-12", "days": "3, 10, 17", "time": "4:30 p.m.", "type": "Speeches",
                           "title": "Speech - Chair Jane Q. Doe, Jr."},
                          {"month": "", "days": "4", "time": "1:40 p.m.", "type": "events",
                           "title": "Discussion -- Chair Jerome H. Powell"}]}
        ev, chair = O.parse_fed_calendar(json.dumps(doc))
        self.assertEqual([(e["date"], e["time"]) for e in ev],
                         [("2026-12-03", "16:30"), ("2026-12-10", "16:30"), ("2026-12-17", "16:30")])
        self.assertEqual(chair, "Doe")                                 # a row with no month is left out
        self.assertEqual([O._clock(x) for x in ("2:00 p.m.", "10:00 a.m.", "12:00 p.m.", "Noon", "", "TBA")],
                         ["14:00", "10:00", "12:00", "12:00", None, None])

    def test_rss(self):
        h = O.parse_rss(read("press_monetary.xml"), "Monetary Policy")
        self.assertEqual(len(h), 15)
        self.assertEqual(h[0]["utc"], "2026-11-24T19:00:00Z")          # newest first, in UTC
        self.assertIn("Minutes of the Federal Open Market Committee, October 27-28, 2026", [x["title"] for x in h])
        self.assertTrue(all(x["link"].startswith("https://www.federalreserve.gov/") for x in h))
        self.assertEqual(O.parse_rss("<rss><item><title>x</title><pubDate>garbage</pubDate></item></rss>"), [])


class BeaCensus(unittest.TestCase):
    def test_the_bea(self):
        ev = O.parse_bea_ics(read("bea.ics"))
        day = dict(((e["date"], e["title"].split(",")[0]), e) for e in ev)
        pce = day[("2026-12-23", "Personal Income and Outlays")]
        self.assertEqual((pce["time"], pce["impact"]), ("08:30", "high"))       # 13:30 UTC = 08:30 New York
        self.assertIn("the PCE inflation data", pce["title"])
        self.assertEqual(day[("2027-01-28", "GDP (Advance Estimate)")]["impact"], "high")
        self.assertEqual(day[("2027-02-25", "GDP (Second Estimate)")]["impact"], "medium")
        self.assertEqual(day[("2026-12-23", "GDP (Third Estimate)")]["impact"], "low")
        self.assertEqual(day[("2027-03-31", "Personal Income and Outlays")]["time"], "08:30")   # 12:30 UTC in EDT
        self.assertFalse(any("County" in e["title"] for e in ev))              # releases that move nothing
        self.assertEqual(O.bea_release("GDP by County and Personal Income by County, 2025"), None)
        with self.assertRaises(O.OfficialError):
            O.parse_bea_ics("<html></html>")

    def test_the_census_bureau(self):
        ev, year = O.parse_census(read("census_2026.htm"))
        self.assertEqual(year, 2026)
        day = dict(((e["date"], e["time"]), e) for e in ev)
        self.assertEqual(day[("2026-12-16", "08:30")]["impact"], "high")       # retail sales
        self.assertTrue(day[("2026-12-16", "08:30")]["title"].startswith("Retail sales"))
        self.assertEqual(day[("2026-12-23", "10:00")]["title"], "New home sales (New Residential Sales), November 2026")
        self.assertEqual(day[("2026-12-17", "08:30")]["impact"], "medium")     # housing starts and permits
        self.assertFalse(any("Quarterly" in e["title"] for e in ev))
        self.assertEqual(O.parse_census(read("census_2027.htm"))[1], 2027)

    def test_one_release_from_two_sources_is_one(self):
        bea = [e for e in O.parse_bea_ics(read("bea.ics")) if e["date"] == "2027-01-07"]
        cen = [e for e in O.parse_census(read("census_2027.htm"))[0] if e["date"] == "2027-01-07" and
               e["time"] == "08:30"]
        self.assertEqual(len(O._dedupe(bea + cen)), 1)                          # the trade balance


class Numbers(unittest.TestCase):
    def setUp(self):
        self.acts = O.parse_tv_actuals(read("tv.json"))

    def test_the_colours(self):
        self.assertEqual(O.tv_impact("Non Farm Payrolls", 1), "high")
        self.assertEqual(O.tv_impact("Average Hourly Earnings MoM", 0), "medium")
        self.assertEqual(O.tv_impact("Initial Jobless Claims", 0), "medium")
        for t in ("4-Week Bill Auction Bid-to-Cover", "MBA 30-Year Mortgage Rate", "EIA Crude Oil Stocks Change",
                  "ADP Employment Change Weekly", "Inflation Rate MoM NSA", "Interest Rate on Reserve Balances",
                  "Durable Goods Orders Ex Transp MoM Final"):
            self.assertEqual(O.tv_impact(t, 0), "low", t)
        self.assertEqual(O.tv_impact("Government Payrolls", -1), "low")

    def test_the_fraction_rule_one_number(self):
        self.assertEqual(O.usd_reading("CPI MoM", 0.4, 0.3), "good")           # hotter: good for USD, stocks down
        self.assertEqual(O.usd_reading("Retail Sales MoM", -0.2, 0.1), "bad")  # weaker: bad for USD, stocks up
        self.assertEqual(O.usd_reading("Unemployment Rate", 4.0, 4.1), "good")  # lower unemployment is better
        self.assertEqual(O.usd_reading("Initial Jobless Claims", 210, 195), "bad")
        self.assertEqual(O.usd_reading("ISM Services PMI", 54.5, 54.5), "inline")
        self.assertIsNone(O.usd_reading("Existing Home Sales MoM", -6.2, None))   # no forecast, no reading

    def test_the_jobs_report(self):
        rs = self.acts["2026-12-04"]
        by = dict((r["title"], r) for r in rs)
        self.assertEqual((by["Non Farm Payrolls"]["usd"], by["Non Farm Payrolls"]["stocks"]), ("bad", "up"))
        self.assertEqual(by["Unemployment Rate"]["usd"], "good")
        self.assertEqual(by["Average Hourly Earnings YoY"]["usd"], "inline")
        self.assertNotIn("Government Payrolls", by)                            # Yellow
        self.assertEqual(O.reading_text(by["Non Farm Payrolls"]),
                         "Non Farm Payrolls -6K against 90K forecast: bad for USD, stocks up")
        fr = O.fraction(rs, "08:30")
        self.assertEqual(fr["usd"], "mixed")                  # payrolls bad, unemployment good: no push
        self.assertIn("no push", O.fraction_line(fr))
        self.assertIsNone(O.fraction(rs, "08:29")["usd"])     # nothing out yet

    def test_red_decides_then_orange(self):
        r = lambda t, imp, usd: {"time": t, "title": "x", "impact": imp, "usd": usd, "actual": 1, "forecast": 0}
        rs = [r("08:30", "medium", "bad"), r("10:00", "high", "good")]
        self.assertEqual(O.fraction(rs, "09:45")["usd"], "bad")            # only the Orange one is out
        self.assertEqual(O.fraction(rs, "10:00")["usd"], "good")           # the Red one decides
        self.assertEqual(O.fraction(rs, "10:00")["stocks"], "down")
        self.assertEqual(O.fraction([r("10:00", "high", "inline"), r("08:30", "medium", "bad")])["usd"], "inline")
        self.assertIn("stocks up", O.fraction_line(O.fraction(rs, "09:45")))

    def test_the_fomc_and_cpi_days(self):
        fomc = dict((r["title"], r) for r in self.acts["2026-12-09"])
        self.assertEqual((fomc["Interest Rate"]["time"], fomc["Interest Rate"]["usd"]), ("14:00", None))  # not out
        self.assertIn("not out yet (forecast 4.25%)", O.reading_text(fomc["Interest Rate"]))
        cpi = [r["title"] for r in self.acts["2026-12-10"]]
        self.assertIn("Core Inflation Rate MoM", cpi)
        self.assertIn("Initial Jobless Claims", cpi)
        self.assertFalse(any("Auction" in t or t in ("CPI", "CPI-W") for t in cpi))
        # TradingView's "Interest Rate" is the FOMC decision by its indicator's name (the TradingView fallback)
        ev = N.parse_tv(read("tv.json"))
        rate = [e for e in ev if e["date"] == "2026-12-09" and e["time"] == "14:00" and e["impact"] == "high"]
        self.assertEqual([e["kind"] for e in rate], ["FOMC"])
        self.assertEqual([e["impact"] for e in ev if "Auction" in e["title"]], ["low", "low"])


class Bls(unittest.TestCase):
    def test_each_release_schedule_page(self):
        ev = O.parse_bls_page(read("bls_cpi.htm"))
        by = dict((e["date"], e) for e in ev)
        self.assertEqual(by["2026-12-10"]["time"], "08:30")
        self.assertEqual(by["2026-12-10"]["impact"], "high")
        self.assertEqual(by["2026-12-10"]["title"], "CPI (the Consumer Price Index), November 2026")
        self.assertIn("2027-12-10", by)                                    # next year's dates are on the page
        self.assertEqual(N.classify(by["2026-12-10"]["title"]), "CPI")
        nfp = O.parse_bls_page(read("bls_empsit.htm"))
        self.assertEqual(N.classify(nfp[0]["title"]), "NFP")
        self.assertIn("2027-01-08", [e["date"] for e in nfp])
        self.assertEqual(N.classify(O.parse_bls_page(read("bls_ppi.htm"))[0]["title"]), "PPI")
        jolts = O.parse_bls_page(read("bls_jolts.htm"))
        self.assertEqual((jolts[0]["time"], jolts[0]["impact"], N.classify(jolts[0]["title"])),
                         ("10:00", "medium", "other"))
        with self.assertRaises(O.OfficialError):
            O.parse_bls_page("<html><h2>Schedule of Releases for the Employment Situation of Veterans</h2></html>")

    def test_the_calendar_file(self):
        ev = O.parse_bls_ics(read("bls.ics"))
        titles = set(e["title"] for e in ev)
        self.assertIn("CPI (the Consumer Price Index)", titles)
        self.assertIn("Import and export prices", titles)
        # the state, metro and annual releases are not the national numbers
        self.assertFalse(any("State" in t or "Metropolitan" in t or "Real Earnings" in t for t in titles))
        cpi = [e for e in ev if e["date"] == "2026-12-10" and e["title"].startswith("CPI")]
        self.assertEqual(cpi[0]["time"], "08:30")                          # TZID=US-Eastern: New York time
        self.assertEqual(O.bls_release("State Job Openings and Labor Turnover"), None)

    def test_the_bls_is_asked_with_a_name(self):
        http = fake_http()
        got, errs = O.fetch(NOW, http, only=("bls",))
        self.assertEqual(errs, [])
        asked = [h for u, h in http.headers.items() if "bls.gov" in u]
        self.assertEqual(len(asked), 6)                                    # five schedules and the calendar file
        self.assertTrue(all(h["User-Agent"] == E.sec_user_agent({}) for h in asked))
        self.assertEqual(O.bls_headers({"sec_user_agent": "Jo Trader jo@example.com"})["User-Agent"],
                         "Jo Trader jo@example.com")
        cpi = [e for e in got["bls"] if e["date"] == "2026-12-10" and e["title"].startswith("CPI")]
        self.assertEqual(len(cpi), 1)                                      # the page's copy and the file's: one
        self.assertIn("November 2026", cpi[0]["title"])
        # one page that cannot be read leaves the rest
        got, errs = O.fetch(NOW, fake_http(fail=("jolts",)), only=("bls",))
        self.assertTrue(got["bls"] and len(errs) == 1 and "jolts" in errs[0])


class Store(unittest.TestCase):
    def test_refresh_reads_every_source_and_keeps_a_last_copy(self):
        path = os.path.join(workdir(), "official.json")
        doc, errs = O.refresh(path, NOW, fake_http())
        self.assertEqual(errs, [])
        self.assertTrue(all(doc["sources"][s]["ok"] for s in O.SOURCES))
        self.assertEqual(doc["chair"], "Warsh")
        dec = [e for e in doc["events"] if e["date"] == "2026-12-09" and e["time"] == "14:00"]
        self.assertEqual(len(dec), 1)                         # the page and the feed list one decision
        self.assertIn("Summary of Economic Projections", dec[0]["title"])   # the page's copy wins
        self.assertTrue(any(e["source"] == "census" and e["date"] == "2026-12-16" for e in doc["events"]))
        self.assertTrue(any(e["date"] == "2027-01-15" for e in doc["events"]))   # this year's and next year's pages
        self.assertTrue(any(e["source"] == "bls" and e["date"] == "2027-01-13" for e in doc["events"]))
        self.assertEqual(doc["headlines"][0]["utc"][:10], "2026-11-30")
        # the BEA cannot be read: its last copy stays, marked
        doc2, errs = O.refresh(path, NOW + datetime.timedelta(days=1), fake_http(fail=("bea.gov",)))
        self.assertEqual(len(errs), 1)
        self.assertIn("the BEA's release calendar", errs[0])
        self.assertFalse(doc2["sources"]["bea"]["ok"])
        self.assertEqual(doc2["sources"]["bea"]["read"], doc["sources"]["bea"]["read"])
        self.assertTrue(any(e["source"] == "bea" and e["date"] == "2026-12-23" for e in doc2["events"]))

    def test_the_session_read_of_the_feeds_is_not_the_days_full_read(self):
        path = os.path.join(workdir(), "official.json")
        doc, _ = O.refresh(path, NOW, fake_http())
        http = fake_http()
        later = NOW + datetime.timedelta(hours=6)
        doc2, errs = O.refresh(path, later, http, only=("fedrss",))      # day.py, every 10 minutes
        self.assertEqual(errs, [])
        self.assertTrue(all("feeds" in u for u in http.calls))          # only the Fed's RSS was read
        self.assertEqual(doc2["fetched"], doc["fetched"])                # the full read stays due on time
        self.assertEqual(doc2["sources"]["fedrss"]["read"], later.strftime("%Y-%m-%dT%H:%M:%SZ"))
        self.assertEqual(len(doc2["events"]), len(doc["events"]))        # the calendars are kept

    def test_ensure_reads_once_a_day_and_never_raises(self):
        path = os.path.join(workdir(), "official.json")
        http = fake_http()
        self.assertEqual(O.ensure(NOW, path, http), [])
        n = len(http.calls)
        self.assertEqual(O.ensure(NOW + datetime.timedelta(hours=3), path, http), [])
        self.assertEqual(len(http.calls), n)                  # fresh: nothing read again

        def broken(url, host=None, headers=None):
            raise RuntimeError("boom")
        errs = O.ensure(NOW + datetime.timedelta(days=2), path, broken)
        self.assertTrue(errs and all("boom" in e for e in errs))

    def test_the_days_numbers(self):
        path = os.path.join(workdir(), "official.json")
        rs, err = O.refresh_actuals(datetime.date(2026, 12, 4), NOW, path, fake_http())
        self.assertIsNone(err)
        self.assertIn("Non Farm Payrolls", [r["title"] for r in rs])
        self.assertEqual(O.readings(datetime.date(2026, 12, 4), path), rs)
        rs2, err = O.refresh_actuals(datetime.date(2026, 12, 4), NOW, path, fake_http(fail=("tradingview",)))
        self.assertIn("HTTP 503", err)
        self.assertEqual(rs2, rs)                             # the stored numbers still count
        self.assertEqual(O.due(["08:30", "10:00", "14:00"], "10:05", {"08:30"}), ["10:00"])


class NewsRules(unittest.TestCase):
    def setUp(self):
        self.work = workdir()
        self.off = os.path.join(self.work, "official.json")
        O.refresh(self.off, NOW, fake_http())
        O.refresh_actuals(datetime.date(2026, 12, 4), NOW, self.off, fake_http())

    def load(self, live=None):
        path = os.path.join(self.work, "econ.json")
        if live is not None:
            with open(path, "w", encoding="utf-8") as fh:
                json.dump(live, fh)
        return N.load(path, official=self.off)

    def test_the_official_dates_fill_the_days_past_the_live_calendar(self):
        doc = self.load()
        v = N.verdict(datetime.date(2026, 12, 23), doc)
        titles = [e["title"] for e in v["events"]]
        self.assertTrue(any(t.startswith("Personal Income and Outlays") for t in titles))   # Red, 08:30
        self.assertTrue(any(t.startswith("Durable goods orders") for t in titles))          # Orange, 08:30 too
        self.assertEqual(v["blackouts"][0][:2], ("09:55", "10:30"))                          # new home sales 10:00
        self.assertIn("the official Fed, BEA, Census and BLS calendars", " ".join(v["cautions"]))
        self.assertIn("the Census Bureau", "\n".join(N.lines(v)))
        # the strategy meeting is no FOMC day; next year's decision days are
        self.assertTrue(N.verdict(datetime.date(2027, 10, 27), doc)["trade"])
        self.assertIn("2028-01-26", N.fomc_days(doc))

    def test_the_live_calendar_keeps_its_colours(self):
        live = {"covered": [["2026-12-21", "2026-12-27"]], "events": [
            {"date": "2026-12-23", "time": "08:30", "title": "Core PCE Price Index m/m", "impact": "medium",
             "source": "forexfactory"},
            {"date": "2026-12-23", "time": "10:00", "title": "New Home Sales", "impact": "low", "source": "forexfactory"}]}
        v = N.verdict(datetime.date(2026, 12, 23), self.load(live))
        self.assertEqual([(e["time"], e["title"]) for e in v["events"]], [("08:30", "Core PCE Price Index m/m")])
        self.assertEqual(v["blackouts"], [])                  # Forex Factory rates new home sales Yellow

    def test_a_missing_fomc_decision_is_added(self):
        live = {"covered": [["2027-01-25", "2027-01-31"]], "events": [
            {"date": "2027-01-27", "time": "10:00", "title": "Something Else", "impact": "low", "source": "tradingview"}]}
        v = N.verdict(datetime.date(2027, 1, 27), self.load(live))
        self.assertFalse(v["trade"])
        self.assertIn("the FOMC rate decision", v["reasons"][0])

    def test_the_numbers_in_the_verdict(self):
        doc = self.load()
        v = N.verdict(datetime.date(2026, 12, 4), doc)
        self.assertEqual(v["fraction"]["usd"], "mixed")
        out = "\n".join(N.lines(v))
        self.assertIn("Released (TJR D19's fraction rule):", out)
        self.assertIn("Non Farm Payrolls -6K against 90K forecast: bad for USD, stocks up", out)
        # on a day the live calendar covers, only the numbers of a release it rates Red or Orange count
        live = {"covered": [["2026-11-30", "2026-12-06"]], "events": [
            {"date": "2026-12-04", "time": "08:30", "title": "Non-Farm Employment Change", "impact": "high",
             "source": "forexfactory"},
            {"date": "2026-12-04", "time": "10:00", "title": "Prelim UoM Consumer Sentiment", "impact": "low",
             "source": "forexfactory"}]}
        v = N.verdict(datetime.date(2026, 12, 4), self.load(live))
        self.assertEqual(sorted(set(r["time"] for r in v["readings"])), ["08:30"])
        self.assertEqual(N.release_times(v), ["08:30"])

    def test_gray_and_the_feds_holidays(self):
        ff = json.dumps([{"title": "President Speaks", "country": "USD", "date": "2026-12-11T12:00:00-05:00",
                          "impact": "Non-Economic"}])
        ev = N.parse_ff(ff)
        self.assertEqual(ev[0]["impact"], "gray")
        v = N.verdict(datetime.date(2026, 12, 11), {"events": ev, "covered": [("2026-12-07", "2026-12-13")]})
        self.assertIn("Gray (non-economic) President Speaks", " ".join(v["cautions"]))
        self.assertEqual(v["blackouts"], [])                  # no rule of its own
        hol = {"events": [{"date": "2026-12-14", "time": None, "title": "Bank holiday: Test Day (the Fed is closed)",
                           "impact": "holiday", "kind": "holiday", "source": "fed"}], "covered": []}
        v = N.verdict(datetime.date(2026, 12, 14), hol)
        self.assertFalse(v["trade"])
        self.assertIn("TJR D38 bans trading on bank holidays", v["reasons"][0])


class Models(unittest.TestCase):
    """TJR D19's fraction rule in the rule chain (models.make): bad for USD = a confluence, good = context, or a
    block with news_fraction strict; only the numbers out by the confirming candle's close count."""

    def make(self, readings, st=None, ci=40):
        tr = load("tests", "test_reference")
        c = tr.ctx([tr.FLAT] * 400, market={"dxy": {"state": "falling"}}, news={"readings": readings})
        st = dict(M.settings(), chop_check=False, **(st or {}))
        return M.make(c, "tjr", "model 3", ci, 10.0, 9.9, {"target": 10.33}, ["sweep"], [("x", "one")], st,
                      extra={"drivers": ["hunt liquidity: the sweep of a low"]})

    def test_bad_for_usd_is_a_confluence(self):
        bad = [{"time": "10:00", "title": "Retail Sales MoM", "impact": "high", "usd": "bad", "actual": -0.2,
                "forecast": 0.1, "unit": "%"}]
        s = self.make(bad)                                    # confirmed at 10:11 New York
        self.assertIn("news_usd", s["extras"])
        self.assertTrue(any("bad for USD (Retail Sales MoM -0.2% vs 0.1%): stocks up" in x for x in s["confluences"]))
        self.assertNotIn("news_usd", self.make(bad, ci=20)["extras"])          # 09:51: not out yet
        self.assertNotIn("news_usd", self.make(bad, {"news_fraction": "off"})["extras"])

    def test_good_for_usd_is_context_or_a_block(self):
        good = [{"time": "08:30", "title": "CPI MoM", "impact": "high", "usd": "good", "actual": 0.4,
                 "forecast": 0.3, "unit": "%"}]
        s = self.make(good)
        self.assertNotIn("news_usd", s["extras"])
        self.assertTrue(any("good for USD (CPI MoM 0.4% vs 0.3%)" in x for x in s["context"]))
        self.assertNotIn("news_fraction", s["why_not"] or "")
        s = self.make(good, {"news_fraction": "strict"})
        self.assertIn("news_fraction strict", s["why_not"])


if __name__ == "__main__":
    unittest.main()
