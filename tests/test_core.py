"""
Offline tests (geen internet nodig). Draai met:  python -m unittest discover -s tests -v

De HTML hieronder is NAGEMAAKT om de parse-logica te testen; het is geen kopie
van de echte sites. Werkt een scraper live niet meer, dan zie je dat in de
GitHub Actions-log, niet hier.
"""
import json
import sys
import unittest
from datetime import date
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import run_all  # noqa: E402
from scrapers import base, ibjjf, smoothcomp  # noqa: E402

REF = date(2026, 12, 11)


class FakeResponse:
    def __init__(self, text):
        self.text = text

    def json(self):
        return json.loads(self.text)


def fake_fetch(pages):
    def _fetch(session, url, **kw):
        if url not in pages:
            raise RuntimeError(f"404 {url}")
        return FakeResponse(pages[url])
    return _fetch


class DateTests(unittest.TestCase):
    def test_parse_dates(self):
        self.assertEqual(base.parse_date("Jan 15, 2027"), "2027-01-15")
        self.assertEqual(base.parse_date("15 januari 2027"), "2027-01-15")
        self.assertEqual(base.parse_date("2027-03-01"), "2027-03-01")
        self.assertEqual(base.parse_date("01/03/2027"), "2027-03-01")  # dag eerst
        # zonder jaartal -> volgend jaar als het anders ver in het verleden ligt
        self.assertEqual(base.parse_date("Jan 5", REF), "2027-01-05")
        self.assertEqual(base.parse_date("Dec 20", REF), "2026-12-20")

    def test_ranges(self):
        self.assertEqual(base.parse_date_range("Jan 21 - Jan 25", REF), ("2027-01-21", "2027-01-25"))
        self.assertEqual(base.parse_date_range("Dec 30 - Jan 2", REF), ("2026-12-30", "2027-01-02"))
        self.assertEqual(base.parse_date_range("15-17 March 2027", REF), ("2027-03-15", "2027-03-17"))
        self.assertEqual(base.parse_date_range("Feb 8", REF), ("2027-02-08", "2027-02-08"))

    def test_find_dates(self):
        self.assertEqual(base.find_dates("Early bird until Jan 10, 2027 then Feb 1, 2027"),
                         ["2027-01-10", "2027-02-01"])


class HelperTests(unittest.TestCase):
    def test_style(self):
        self.assertEqual(base.detect_style("Paris Open No-Gi"), "nogi")
        self.assertEqual(base.detect_style("Paris Open Gi"), "gi")
        self.assertEqual(base.detect_style("Dutch Open Gi & No-Gi"), "both")
        self.assertEqual(base.detect_style("Dutch Open"), "unknown")

    def test_price(self):
        self.assertEqual(base.parse_price("Price: € 45,00"), (45.0, "EUR"))
        self.assertEqual(base.parse_price("60 EUR"), (60.0, "EUR"))
        self.assertEqual(base.parse_price("$120"), (120.0, "USD"))
        self.assertEqual(base.parse_price("Category 15"), (None, None))

    def test_country(self):
        self.assertEqual(base.normalize_country("Lisbon, Portugal"), ("PT", "Portugal"))
        self.assertEqual(base.normalize_country("NL"), ("NL", "Nederland"))
        self.assertEqual(base.normalize_country("United Kingdom"), ("GB", "Verenigd Koninkrijk"))
        self.assertEqual(base.split_location("Lisbon, Portugal"), ("Lisbon", "PT", "Portugal"))
        self.assertEqual(base.airport_for("Lisbon"), "LIS")

    def test_extract_deadlines(self):
        lines = [
            "Registration",
            "Early bird registration until Jan 10, 2027 – €40",
            "Regular registration until Feb 1, 2027 – €55",
            "Late registration fee until Feb 10, 2027 – €75",
            "Registration closes Feb 10, 2027",
        ]
        reg = base.extract_deadlines(lines)
        self.assertEqual(reg["early_bird"], {"deadline": "2027-01-10", "price": 40.0, "currency": "EUR"})
        self.assertEqual(reg["regular"]["deadline"], "2027-02-01")
        self.assertEqual(reg["late"]["price"], 75.0)
        self.assertEqual(reg["final_deadline"], "2027-02-10")


IBJJF_CAL = """
<html><body><div class="calendar">
 <a href="/events/european-championship-2027" class="event">
   <div class="date">Jan 21 - Jan 25</div>
   <div class="name">European IBJJF Jiu-Jitsu Championship 2027</div>
   <div class="local">Lisbon, Portugal</div>
 </a>
 <a href="/events/paris-open-no-gi-2027"><div class="date">Feb 6*</div>
   <div class="name">Paris International Open IBJJF Jiu-Jitsu No-Gi Championship 2027</div>
   <div class="local">Paris, France</div></a>
 <a href="/events/results">Results</a>
</div></body></html>"""

IBJJF_DETAIL = """<html><body><h1>European IBJJF Jiu-Jitsu Championship 2027</h1>
<div>Deadlines</div><div>Early registration deadline: Dec 18</div>
<div>Registration deadline: Jan 8</div><div>Price: €120</div></body></html>"""

SC_LIST = """<html><body>
<div id="app" data-page='{"props":{"events":[
  {"id":1111,"title":"Dutch Open Grappling 2027","startDate":"2027-02-20","endDate":"2027-02-21","city":"Rotterdam","country":{"name":"Netherlands"},"sport":"Brazilian Jiu-Jitsu"},
  {"id":2222,"title":"Texas Judo Cup","startDate":"2027-02-20","city":"Austin","country":"United States","sport":"Judo"},
  {"id":3333,"title":"Berlin Submission Only","startDate":"2027-03-05","city":"Berlin","country":"DE","sport":"Grappling"}
]}}'></div></body></html>"""

SC_DETAIL_1111 = """<html><head>
<script type="application/ld+json">{"@context":"https://schema.org","@type":"SportsEvent",
"name":"Dutch Open Grappling 2027","startDate":"2027-02-20","endDate":"2027-02-21",
"location":{"@type":"Place","name":"Topsportcentrum","address":{"addressLocality":"Rotterdam","addressCountry":"NL"}},
"offers":[{"price":"40","priceCurrency":"EUR","validThrough":"2026-12-15"},
          {"price":"55","priceCurrency":"EUR","validThrough":"2027-02-01"},
          {"price":"70","priceCurrency":"EUR","validThrough":"2027-02-14"}]}</script>
</head><body>Gi and No-Gi divisions</body></html>"""

SC_DETAIL_3333 = """<html><body><h1>Berlin Submission Only</h1>
<p>Early bird price € 30 until 2027-01-31</p><p>Registration closes 2027-03-01</p></body></html>"""


class ScraperTests(unittest.TestCase):
    def test_ibjjf(self):
        pages = {ibjjf.CALENDAR_URL: IBJJF_CAL,
                 "https://ibjjf.com/events/european-championship-2027": IBJJF_DETAIL}
        with mock.patch.object(base, "fetch", fake_fetch(pages)), \
             mock.patch.object(base, "today_local", return_value=REF):
            items = ibjjf.scrape(None)
        by_id = {t["id"]: t for t in items}
        self.assertEqual(len(items), 2)
        euro = by_id["ibjjf:european-championship-2027"]
        self.assertEqual(euro["country_code"], "PT")
        self.assertEqual(euro["city"], "Lisbon")
        self.assertEqual(euro["start_date"], "2027-01-21")
        self.assertEqual(euro["style"], "gi")
        self.assertIn("major", euro["tags"])
        self.assertEqual(euro["registration"]["early_bird"]["deadline"], "2026-12-18")
        self.assertEqual(euro["registration"]["final_deadline"], "2027-01-08")
        paris = by_id["ibjjf:paris-open-no-gi-2027"]
        self.assertEqual(paris["style"], "nogi")
        self.assertEqual(paris["start_date"], "2027-02-06")

    def test_smoothcomp(self):
        pages = {smoothcomp.LIST_URL: SC_LIST,
                 "https://smoothcomp.com/en/event/1111": SC_DETAIL_1111,
                 "https://smoothcomp.com/en/event/3333": SC_DETAIL_3333}
        with mock.patch.object(base, "fetch", fake_fetch(pages)):
            items = smoothcomp.scrape(None)
        by_id = {t["id"]: t for t in items}
        self.assertEqual(set(by_id), {"smoothcomp:1111", "smoothcomp:3333"})  # judo/VS eruit
        dutch = by_id["smoothcomp:1111"]
        self.assertEqual(dutch["country_code"], "NL")
        self.assertEqual(dutch["venue"], "Topsportcentrum")
        self.assertEqual(dutch["style"], "both")
        self.assertEqual(dutch["registration"]["early_bird"]["price"], 40.0)
        self.assertEqual(dutch["registration"]["final_deadline"], "2027-02-14")
        berlin = by_id["smoothcomp:3333"]
        self.assertEqual(berlin["style"], "nogi")
        self.assertEqual(berlin["registration"]["early_bird"]["deadline"], "2027-01-31")
        self.assertEqual(berlin["registration"]["final_deadline"], "2027-03-01")


class MergeTests(unittest.TestCase):
    def _t(self, tid, **kw):
        src, sid = tid.split(":")
        kw.setdefault("start_date", "2027-03-01")
        return base.make_tournament(src, sid, kw.pop("name", tid), "https://x", **kw)

    def test_first_seen_and_new(self):
        prev = {"tournaments": [], "meta": {}}
        fresh = {"ibjjf": [self._t("ibjjf:a")]}
        st = {"ibjjf": {"status": "ok", "count": 1}}
        day1 = date(2027, 1, 1)
        out = [run_all.compute_derived(t, day1) for t in run_all.merge(prev, fresh, st, day1)]
        self.assertEqual(out[0]["first_seen"], "2027-01-01")
        self.assertTrue(out[0]["is_new"])
        prev = {"tournaments": out, "meta": prev["meta"]}
        day10 = date(2027, 1, 10)
        fresh = {"ibjjf": [self._t("ibjjf:a"), self._t("ibjjf:b")]}
        out = {t["id"]: run_all.compute_derived(t, day10) for t in run_all.merge(prev, fresh, st, day10)}
        self.assertEqual(out["ibjjf:a"]["first_seen"], "2027-01-01")
        self.assertFalse(out["ibjjf:a"]["is_new"])
        self.assertTrue(out["ibjjf:b"]["is_new"])

    def test_failed_source_keeps_old_data(self):
        old = run_all.enrich_static(self._t("smoothcomp:1"))
        old["first_seen"] = old["last_seen"] = "2027-01-01"
        prev = {"tournaments": [old], "meta": {}}
        st = {"smoothcomp": {"status": "error", "count": 0}}
        out = run_all.merge(prev, {}, st, date(2027, 1, 20))
        self.assertEqual([t["id"] for t in out], ["smoothcomp:1"])

    def test_zero_results_is_suspicious(self):
        old = run_all.enrich_static(self._t("ibjjf:x"))
        old["first_seen"] = old["last_seen"] = "2027-01-01"
        st = {"ibjjf": {"status": "ok", "count": 0}}
        out = run_all.merge({"tournaments": [old], "meta": {}}, {"ibjjf": []}, st, date(2027, 1, 20))
        self.assertEqual(len(out), 1)
        self.assertEqual(st["ibjjf"]["status"], "warning")

    def test_past_removed_and_flags(self):
        past = self._t("ibjjf:old", start_date="2026-12-01", end_date="2026-12-01")
        soon = self._t("ibjjf:soon", registration={"early_bird": {"deadline": "2027-01-05"},
                                                  "final_deadline": "2027-01-20"})
        st = {"ibjjf": {"status": "ok", "count": 2}}
        today = date(2027, 1, 1)
        out = [run_all.compute_derived(t, today)
               for t in run_all.merge({"tournaments": [], "meta": {}}, {"ibjjf": [past, soon]}, st, today)]
        self.assertEqual([t["id"] for t in out], ["ibjjf:soon"])
        self.assertEqual(out[0]["days_until_early_bird"], 4)
        self.assertTrue(out[0]["flags"]["early_bird_closing_soon"])
        self.assertFalse(out[0]["flags"]["registration_closing_soon"])


if __name__ == "__main__":
    unittest.main()
