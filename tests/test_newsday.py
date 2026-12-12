"""The news-day rules (newsday.py): banned releases, NFP week, holidays, blackouts, blank days."""

import datetime
import json
import os
import unittest

from _load import load, workdir

E = load("nasdaq-data", "us_data")
N = load("nasdaq-data", "newsday")

FF = json.dumps([
    {"title": "FOMC Statement", "country": "USD", "date": "2026-12-09T14:00:00-05:00", "impact": "High",
     "forecast": "", "previous": ""},
    {"title": "Federal Funds Rate", "country": "USD", "date": "2026-12-09T14:00:00-05:00", "impact": "High"},
    {"title": "Crude Oil Inventories", "country": "USD", "date": "2026-12-09T10:30:00-05:00", "impact": "Medium"},
    {"title": "CPI m/m", "country": "USD", "date": "2026-12-10T08:30:00-05:00", "impact": "High"},
    {"title": "Unemployment Claims", "country": "USD", "date": "2026-12-10T08:30:00-05:00", "impact": "Medium"},
    {"title": "ADP Non-Farm Employment Change", "country": "USD", "date": "2026-12-02T08:15:00-05:00",
     "impact": "High"},
    {"title": "ISM Services PMI", "country": "USD", "date": "2026-12-11T10:00:00-05:00", "impact": "High"},
    {"title": "Prelim UoM Consumer Sentiment", "country": "USD", "date": "2026-12-11T10:00:00-05:00",
     "impact": "Low"},
    {"title": "German ZEW", "country": "EUR", "date": "2026-12-08T05:00:00-05:00", "impact": "High"},
    {"title": "Bank Holiday", "country": "USD", "date": "2026-12-25T00:00:00-05:00", "impact": "Holiday"},
])

TV = json.dumps({"status": "ok", "result": [
    {"title": "Inflation Rate MoM", "country": "US", "importance": 1, "date": "2026-12-10T13:30:00.000Z"},
    {"title": "Fed Interest Rate Decision", "country": "US", "importance": 1, "date": "2026-12-09T19:00:00.000Z"},
    {"title": "Redbook YoY", "country": "US", "importance": -1, "date": "2026-12-08T13:55:00.000Z"},
    {"title": "GDP", "country": "DE", "importance": 1, "date": "2026-12-08T07:00:00.000Z"}]})


def doc_with(events, covered=(("2026-12-07", "2026-12-13"),)):
    return {"events": events, "covered": [tuple(c) for c in covered]}


class Parse(unittest.TestCase):
    def test_classify(self):
        cases = {"CPI m/m": "CPI", "Core CPI y/y": "CPI", "Inflation Rate MoM": "CPI", "PPI m/m": "PPI",
                 "Non-Farm Employment Change": "NFP", "Unemployment Rate": "NFP", "FOMC Statement": "FOMC",
                 "Federal Funds Rate": "FOMC", "FOMC Meeting Minutes": "FOMC-minutes",
                 "ADP Non-Farm Employment Change": "other", "Unemployment Claims": "other",
                 "Core PCE Price Index m/m": "other", "Bank Holiday": "holiday",
                 "FOMC Press Conference": "FOMC", "FOMC Economic Projections": "FOMC",
                 "Fed Interest Rate Decision": "FOMC",
                 # a speech is not the decision, and productivity is not the jobs report
                 "FOMC Member Waller Speaks": "other", "Fed Chair Powell Speaks": "other",
                 "Fed Chair Powell Testifies": "other", "Revised Nonfarm Productivity q/q": "other",
                 "Revised Unit Labor Costs q/q": "other"}
        for t, k in cases.items():
            self.assertEqual(N.classify(t), k, t)

    def test_forex_factory(self):
        ev = N.parse_ff(FF)
        self.assertNotIn("German ZEW", [e["title"] for e in ev])          # USD only
        fomc = [e for e in ev if e["kind"] == "FOMC"]
        self.assertEqual((fomc[0]["date"], fomc[0]["time"], fomc[0]["impact"]), ("2026-12-09", "14:00", "high"))
        hol = [e for e in ev if e["kind"] == "holiday"][0]
        self.assertEqual((hol["time"], hol["impact"]), (None, "holiday"))

    def test_tradingview(self):
        ev = N.parse_tv(TV)
        self.assertEqual([(e["kind"], e["date"], e["time"], e["impact"]) for e in ev],
                         [("CPI", "2026-12-10", "08:30", "high"), ("FOMC", "2026-12-09", "14:00", "high"),
                          ("other", "2026-12-08", "08:55", "low")])

    def test_refresh_keeps_a_file(self):
        work = workdir()
        path = os.path.join(work, "econ.json")

        def http(url, host=None):
            if "thisweek" in url:
                return FF
            raise N.U.USDataError("%s answered HTTP 404" % host)
        src, errs = N.refresh(path, E.et_to_utc(datetime.datetime(2026, 12, 9, 7, 0)), http)
        self.assertEqual(src, "Forex Factory")
        self.assertEqual(errs, [])        # next week's file not posted yet: normal, not an error
        doc = N.load(path)
        self.assertEqual(doc["covered"], [("2026-12-07", "2026-12-13")])
        # the live week replaces the shipped events of that week
        self.assertEqual(sorted(e["source"] for e in doc["events"] if e["date"] == "2026-12-10"),
                         ["forexfactory", "forexfactory"])


class Verdict(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = N.load(os.path.join(workdir(), "none.json"))       # the shipped dates only

    def v(self, iso, doc=None, cfg=None):
        return N.verdict(datetime.date.fromisoformat(iso), doc or self.doc, cfg)

    def test_fomc_day_is_a_study_day(self):
        v = self.v("2026-12-09")
        self.assertEqual((v["trade"], v["study"], v["am"], v["pm"]), (False, True, False, False))
        self.assertIn("FOMC", v["reasons"][0])

    def test_cpi_ppi_nfp_days(self):
        for iso in ("2026-12-10", "2026-12-15", "2027-01-08"):
            self.assertFalse(self.v(iso)["trade"], iso)

    def test_nfp_week(self):
        self.assertTrue(self.v("2027-01-06")["trade"])                       # Wednesday: the last day
        self.assertIn("day before the jobs report", self.v("2027-01-07")["reasons"][0])

    def test_bank_holidays(self):
        self.assertIn("Columbus", self.v("2026-10-12")["reasons"][0])
        self.assertIn("Veterans", self.v("2026-11-11")["reasons"][0])
        self.assertEqual(N.bank_holidays(2027), {datetime.date(2027, 10, 11): "Columbus Day (Indigenous Peoples' Day)",
                                                 datetime.date(2027, 11, 11): "Veterans Day"})

    def test_friday_before_a_monday_holiday(self):
        v = self.v("2027-01-15")
        self.assertEqual((v["trade"], v["am"], v["pm"]), (True, True, False))
        self.assertLess(v["size"], 1)

    def test_closed(self):
        v = self.v("2026-12-25")
        self.assertEqual((v["trade"], v["study"]), (False, False))

    def test_blackout_after_a_session_release(self):
        doc = doc_with(N.parse_ff(FF))
        v = self.v("2026-12-11", doc)
        self.assertTrue(v["trade"])
        self.assertEqual(v["blackouts"][0][:2], ("09:55", "10:30"))
        self.assertEqual(N.blocked_at(v, "10:10")[:15], "ISM Services PM")
        self.assertIsNone(N.blocked_at(v, "10:30"))
        self.assertEqual(v["size"], 0.5)

    def test_blank_days(self):
        doc = doc_with([])
        mon = self.v("2026-12-07", doc)
        self.assertFalse(mon["trade"])                                       # No-News Monday
        tue = self.v("2026-12-08", doc)
        self.assertFalse(tue["trade"])                                       # ICT checklist 2: skip blank days
        self.assertTrue(tue["study"])
        self.assertIn("blank day", tue["reasons"][0])
        tue = self.v("2026-12-08", doc, {"blank_day": "catalyst"})
        self.assertEqual((tue["trade"], tue["catalyst_only"], tue["size"]), (True, True, 0.5))
        self.assertTrue(self.v("2026-12-07", doc, {"no_news_monday": "trade", "blank_day": "catalyst"})["trade"])

    def test_the_days_before_cpi_and_ppi_are_for_study(self):
        doc = doc_with([{"date": "2026-12-10", "time": "08:30", "title": "CPI", "kind": "CPI", "impact": "high"},
                        {"date": "2026-12-15", "time": "08:30", "title": "PPI", "kind": "PPI", "impact": "high"}],
                       covered=(("2026-12-07", "2026-12-18"),))
        mon = self.v("2026-12-14", doc)                                      # PPI on Tuesday the 15th
        self.assertFalse(mon["trade"])
        self.assertTrue(any("the day before PPI" in r for r in mon["reasons"]))
        wed = self.v("2026-12-09", doc)                                      # FOMC, and CPI on Thursday
        self.assertTrue(any("the day before CPI" in r for r in wed["reasons"]))

    def test_a_fed_chair_speech_day_is_for_study(self):
        doc = doc_with([{"date": "2026-12-16", "time": "12:30", "title": "Fed Chair Warsh speaks", "kind": "other",
                         "impact": "high", "source": "fed"},
                        {"date": "2026-12-17", "time": "10:00", "title": "Fed Vice Chair Bowman testifies",
                         "kind": "other", "impact": "high", "source": "fed"}],
                       covered=(("2026-12-14", "2026-12-18"),))
        wed = self.v("2026-12-16", doc)
        self.assertEqual((wed["trade"], wed["study"]), (False, True))
        self.assertIn("TJR D25", wed["reasons"][0])
        thu = self.v("2026-12-17", doc)                 # the Vice Chair: a blackout at her minute, not a ban
        self.assertTrue(thu["trade"])
        self.assertEqual(thu["blackouts"][0][:2], ("09:55", "10:30"))
        self.assertFalse(N.chair_talks({"title": "FOMC press conference (Chair Warsh)", "kind": "FOMC"}))
        self.assertTrue(N.chair_talks({"title": "Fed Chair Powell Testifies", "kind": N.classify("Fed Chair Powell Testifies")}))

    def test_the_real_week_of_2026_12_07(self):
        # Forex Factory's week as the Mac read it on 2026-12-09, saved with the kinds an older classifier gave
        # (a Fed speech as "FOMC", nonfarm productivity as "NFP"): loading classifies them again from the title
        rows = [("2026-12-07", "15:00", "low", "Consumer Credit m/m", "other"),
                ("2026-12-08", "08:30", "low", "Revised Nonfarm Productivity q/q", "NFP"),
                ("2026-12-08", "08:30", "low", "Trade Balance", "other"),
                ("2026-12-08", "09:30", "medium", "Treasury Sec Bessent Speaks", "other"),
                ("2026-12-09", "14:00", "high", "Federal Funds Rate", "FOMC"),
                ("2026-12-09", "14:00", "high", "FOMC Statement", "FOMC"),
                ("2026-12-09", "14:30", "high", "FOMC Press Conference", "FOMC"),
                ("2026-12-10", "08:30", "high", "CPI m/m", "CPI"),
                ("2026-12-10", "08:30", "high", "Core CPI m/m", "CPI"),
                ("2026-12-11", "09:40", "low", "FOMC Member Barkin Speaks", "FOMC"),
                ("2026-12-11", "14:00", "medium", "FOMC Member Waller Speaks", "FOMC")]
        path = os.path.join(workdir(), "econ.json")
        with open(path, "w", encoding="utf-8") as fh:
            json.dump({"events": [{"date": d, "time": tm, "impact": imp, "title": ti, "kind": k,
                                   "source": "forexfactory"} for d, tm, imp, ti, k in rows],
                       "covered": [["2026-12-07", "2026-12-13"]], "source": "Forex Factory"}, fh)
        doc = N.load(path)
        mon, tue, wed, thu, fri = (self.v(iso, doc) for iso in
                                   ("2026-12-07", "2026-12-08", "2026-12-09", "2026-12-10", "2026-12-11"))
        everything = " ".join(" ".join(v["reasons"] + v["cautions"]) for v in (mon, tue, wed, thu, fri))
        self.assertNotIn("jobs report", everything)               # the jobs report was Friday the 4th
        self.assertTrue(mon["study"])                             # No-News Monday
        self.assertEqual((tue["trade"], tue["size"]), (True, 0.5))  # Bessent at 09:30: a blackout, half size
        self.assertEqual(tue["blackouts"][0][:2], ("09:25", "10:00"))
        self.assertIn("the day before an FOMC decision: often a narrow range (ICT Ep29)", tue["cautions"])
        self.assertTrue(wed["study"])                             # FOMC, and CPI tomorrow
        self.assertTrue(thu["study"])                             # CPI
        self.assertNotIn("the day before an FOMC decision: often a narrow range (ICT Ep29)", thu["cautions"])
        self.assertEqual((fri["trade"], fri["study"], fri["size"]), (True, False, 0.5))   # Waller speaks: not FOMC
        self.assertEqual(fri["blackouts"][0][:2], ("13:55", "14:30"))
        self.assertFalse(any("FOMC" in r for r in fri["reasons"]))

    def test_lines_read_in_cairo(self):
        out = "\n".join(N.lines(self.v("2026-12-09")))
        self.assertIn("21:00 Cairo (14:00 ET)", out)


if __name__ == "__main__":
    unittest.main()
