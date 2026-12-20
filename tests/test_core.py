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
from scrapers import ajp, base, cbjje, ibjjf, organizations, smoothcomp  # noqa: E402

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


# Nagebootst op de echte opbouw (dec 2026): IBJJF calendar.json + detail-HTML,
# Smoothcomp `var events = [...]` in de lijstpagina.
IBJJF_API = json.dumps({"infosite_events": [
    {"id": 3409, "name": "European IBJJF Jiu-Jitsu Championship 2027", "region": "Europe",
     "intervalDays": "Jan 13* - Jan 23", "year": 2027, "local": "Pavilhão Multiusos de Odivelas",
     "city": "Odivelas", "status": "published", "pageUrl": "/events/european-2027", "eventGroups": []},
    {"id": 3487, "name": "London International Open IBJJF Jiu-Jitsu No-Gi Championship 2027", "region": "Europe",
     "intervalDays": "Feb 13 - Feb 14", "year": 2027, "local": "SportsDock", "city": "London",
     "status": "published", "pageUrl": "/events/london-nogi-2027",
     "eventGroups": [{"id": 3, "name": "No-Gi"}, {"id": 5, "name": "International Open"}]},
    {"id": 1, "name": "Old Open 2024", "region": "Europe", "intervalDays": "Jan 5", "year": 2024,
     "city": "Paris", "status": "finished", "pageUrl": "/events/old", "eventGroups": []},
    {"id": 2, "name": "Stale Published 2024", "region": "Asia", "intervalDays": "Jun 28 - Jun 30", "year": 2024,
     "city": "Chiba", "status": "published", "pageUrl": "/events/stale", "eventGroups": []},
]})

IBJJF_DETAIL = """<html><body>
<div class="location"><address><div class="local">Pavilhão Multiusos</div>
<div class="complement">Odivelas</div><div class="country">Portugal</div></address></div>
<div class="prices"><div class="title">Prices</div>
 <div class="price"><div class="price-title">Standard</div>
  <div class="price-string">$140.00 (USD)   until December 20th, 2026</div>
  <div class="price-string">$173.00 (USD)   until January 3rd, 2027</div></div>
 <div class="price"><div class="price-title">European 2027 - Combo</div>
  <div class="price-string">$245.00 (USD)   until December 20th, 2026</div></div>
</div>
<div class="registration-deadline"><div class="description">Registration deadline</div>
 <div class="date">January 3rd, 2027 <div class="collapse"><p>Before registering, until May 1st, 2027</p></div></div></div>
<a class="btn" href="https://app.ibjjfdb.com/athletes/championships/registrations/new/combo?championshipId=3409">Register now</a>
</body></html>"""

SC_EVENTS = [
    {"id": 1111, "title": "Dutch Open 2027", "url": "https://bjjfnl.smoothcomp.com/en/event/1111",
     "eventEnded": False, "location_country": "NL", "location_city": "Rotterdam, Zuid-Holland",
     "categoryGroups": ["1", "7"], "startdate": "2027-02-20", "enddate": "2027-02-21"},
    {"id": 2222, "title": "Texas Judo Cup", "url": "https://smoothcomp.com/en/event/2222", "eventEnded": False,
     "location_country": "US", "location_city": "Austin", "categoryGroups": ["26"], "startdate": "2027-02-20", "enddate": "2027-02-20"},
    {"id": 3333, "title": "Berlin Submission Only", "url": "https://smoothcomp.com/en/event/3333", "eventEnded": False,
     "location_country": "DE", "location_city": "Berlin", "categoryGroups": ["3"], "startdate": "2027-03-05", "enddate": "2027-03-05"},
    {"id": 4444, "title": "Miami BJJ Open", "url": "https://smoothcomp.com/en/event/4444", "eventEnded": False,
     "location_country": "US", "location_city": "Miami", "categoryGroups": ["1"], "startdate": "2027-03-05", "enddate": "2027-03-05"},
    {"id": 5555, "title": "Ben Docter Back-Attack Seminar", "url": "https://smoothcomp.com/en/event/5555", "eventEnded": False,
     "location_country": "NL", "location_city": "Utrecht", "categoryGroups": ["7"], "startdate": "2027-03-05", "enddate": "2027-03-05"},
    {"id": 6666, "title": "Judo Cup Amsterdam", "url": "https://smoothcomp.com/en/event/6666", "eventEnded": False,
     "location_country": "NL", "location_city": "Amsterdam", "categoryGroups": ["26"], "startdate": "2027-03-05", "enddate": "2027-03-05"},
    {"id": 7777, "title": "ADCC US Open - Los Angeles, CA", "url": "https://adcc.smoothcomp.com/en/event/7777",
     "eventEnded": False, "location_country": "US", "location_city": "Los Angeles",
     "categoryGroups": ["4"], "startdate": "2027-01-09", "enddate": "2027-01-09"},
    {"id": 8888, "title": "CBJJG SUMMER OPEN 2027 GI&NOGI (REGLAS IBJJF & ADCC)", "url": "https://smoothcomp.com/en/event/8888",
     "eventEnded": False, "location_country": "PE", "location_city": "Lima",
     "categoryGroups": ["4", "1"], "startdate": "2027-02-07", "enddate": "2027-02-07"},
]
SC_LIST = ("<html><head><script>var searchData = {tab: 'upcoming'}\n var events = "
           + json.dumps(SC_EVENTS) + "\n</script></head><body></body></html>")


class ScraperTests(unittest.TestCase):
    def test_ibjjf(self):
        pages = {ibjjf.CALENDAR_API: IBJJF_API,
                 "https://ibjjf.com/events/european-2027": IBJJF_DETAIL}
        with mock.patch.object(base, "fetch", fake_fetch(pages)), \
             mock.patch.object(base, "today_local", return_value=REF):
            items = ibjjf.scrape(None)
        by_id = {t["id"]: t for t in items}
        self.assertEqual(set(by_id), {"ibjjf:3409", "ibjjf:3487"})  # afgelopen/oude eruit
        euro = by_id["ibjjf:3409"]
        self.assertEqual((euro["start_date"], euro["end_date"]), ("2027-01-13", "2027-01-23"))
        self.assertEqual(euro["country_code"], "PT")
        self.assertEqual(euro["region"], "Europa")
        self.assertEqual(euro["style"], "gi")
        self.assertIn("major", euro["tags"])
        self.assertEqual(euro["organization"], "IBJJF")
        reg = euro["registration"]
        self.assertEqual(reg["early_bird"], {"deadline": "2026-12-20", "price": 140.0, "currency": "USD"})
        self.assertEqual(reg["regular"]["price"], 173.0)
        self.assertEqual(reg["final_deadline"], "2027-01-03")
        self.assertEqual(reg["price_steps"][-1]["label"], "European 2027 - Combo")
        self.assertIn("ibjjfdb.com", euro["registration_url"])
        london = by_id["ibjjf:3487"]  # detailpagina faalt -> toch basisinfo
        self.assertEqual(london["style"], "nogi")
        self.assertEqual(london["country_code"], "GB")
        self.assertEqual(london["url"], "https://ibjjf.com/events/london-nogi-2027")

    def test_ibjjf_dates_over_new_year(self):
        self.assertEqual(ibjjf._event_dates({"year": 2026, "intervalDays": "Dec 30 - Jan 2"}),
                         ("2026-12-30", "2027-01-02"))
        self.assertEqual(ibjjf._event_dates({"year": 2027, "intervalDays": "Nov 9"}),
                         ("2027-11-09", "2027-11-09"))

    def test_smoothcomp(self):
        with mock.patch.object(base, "fetch", fake_fetch({smoothcomp.LIST_URL: SC_LIST})):
            items = smoothcomp.scrape(None)
        by_id = {t["id"]: t for t in items}
        # judo, seminar en lokale events buiten Europa eruit; ADCC wél wereldwijd
        self.assertEqual(set(by_id), {"smoothcomp:1111", "smoothcomp:3333", "smoothcomp:7777"})
        self.assertEqual(by_id["smoothcomp:7777"]["organization"], "ADCC")
        self.assertEqual(by_id["smoothcomp:7777"]["event_type"], "Open")
        self.assertEqual(by_id["smoothcomp:7777"]["style"], "nogi")
        self.assertEqual(by_id["smoothcomp:1111"]["organization"], "Overig")
        dutch = by_id["smoothcomp:1111"]
        self.assertEqual((dutch["country_code"], dutch["city"]), ("NL", "Rotterdam"))
        self.assertEqual(dutch["style"], "both")
        self.assertEqual(dutch["organizer"], "BJJFNL")
        self.assertEqual(dutch["end_date"], "2027-02-21")
        self.assertEqual(by_id["smoothcomp:3333"]["style"], "nogi")


AJP_EVENTS = [
    {"id": 1582, "title": "AJP TOUR PARIS INTERNATIONAL JIU-JITSU CHAMPIONSHIP 2027 - GI & NO-GI",
     "url": "https://ajptour.com/en/event/1582", "eventEnded": False, "location_country": "FR",
     "location_city": "Paris", "categoryGroups": ["1"], "startdate": "2027-01-31", "enddate": "2027-02-01"},
    {"id": 1574, "title": "AJP TOUR ABU DHABI INTERNATIONAL JIU-JITSU CHAMPIONSHIP 2027 - GI",
     "url": "https://ajptour.com/en/event/1574", "eventEnded": False, "location_country": "AE",
     "location_city": "DUBAI ", "categoryGroups": ["1"], "startdate": "2027-01-15", "enddate": "2027-01-15"},
    {"id": 1534, "title": "ABU DHABI GRAND SLAM JIU-JITSU WORLD TOUR 2026-2027 - ROME - GI & NO-GI",
     "url": "https://ajptour.com/en/event/1534", "eventEnded": False, "location_country": "IT",
     "location_city": "Rome", "categoryGroups": ["1"], "startdate": "2027-02-12", "enddate": "2027-02-14"},
]
AJP_LIST = "<html><script>var events = " + json.dumps(AJP_EVENTS) + "\n</script></html>"


class AjpTests(unittest.TestCase):
    def test_ajp(self):
        with mock.patch.object(base, "fetch", fake_fetch({ajp.LIST_URL: AJP_LIST})):
            items = {t["id"]: t for t in ajp.scrape(None)}
        self.assertEqual(len(items), 3)
        paris = items["ajp:1582"]
        self.assertEqual((paris["organization"], paris["style"], paris["event_type"]), ("AJP", "both", "International"))
        self.assertEqual(paris["country_code"], "FR")
        self.assertEqual(paris["url"], "https://ajptour.com/en/event/1582")
        self.assertEqual(items["ajp:1574"]["style"], "gi")
        self.assertEqual(items["ajp:1574"]["city"], "Dubai")
        self.assertEqual(items["ajp:1534"]["event_type"], "Grand Slam")


class OrganizationTests(unittest.TestCase):
    def test_classify(self):
        c = organizations.classify
        self.assertEqual(c("ADCC Belgium 2027"), "ADCC")
        self.assertEqual(c("National Championship 2027", "https://adcc-australia.smoothcomp.com/en/event/1"), "ADCC")
        self.assertEqual(c("CBJJG OPEN (REGLAS IBJJF & ADCC)"), "Overig")
        self.assertEqual(c("AJP TOUR LISBON INTERNATIONAL"), "AJP")
        self.assertEqual(c("Abu Dhabi Grand Slam Rome"), "AJP")
        self.assertEqual(c("BJJ Dutch Open 2026 GI"), "Overig")

    def test_event_type(self):
        e = organizations.event_type
        self.assertEqual(e("IBJJF", "x", "[city name] International Open Kids"), "International Open Kids")
        self.assertEqual(e("ADCC", "ADCC European Trials 2027"), "Trials")
        self.assertEqual(e("Overig", "Dutch Open"), None)


class MergeTests(unittest.TestCase):
    def _t(self, tid, **kw):
        src, sid = tid.split(":")
        kw.setdefault("start_date", "2027-03-01")
        return base.make_tournament(src, sid, kw.pop("name", tid), "https://x", **kw)

    def test_first_seen_and_new(self):
        prev = {"tournaments": [], "meta": {"sources": {"ibjjf": {"last_success": "2026-12-01"}}}}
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




class InitialImportTests(unittest.TestCase):
    def test_first_import_not_new(self):
        t = base.make_tournament("ibjjf", "a", "A", "https://x", start_date="2027-03-01")
        st = {"ibjjf": {"status": "ok", "count": 1}}
        out = [run_all.compute_derived(x, date(2027, 1, 1))
               for x in run_all.merge({"tournaments": [], "meta": {}}, {"ibjjf": [t]}, st, date(2027, 1, 1))]
        self.assertFalse(out[0]["is_new"])
        self.assertTrue(out[0]["seeded"])



CBJJE_HTML = """<html><body><div class="row">
<div class="col-md-4"><div class="single-blog"><a href="https://eventocbjje.com.br/cbjje/evento/95/informacoes/"><img></a></div>
 <div class="blog-meta"><span class="comments-type"><i></i> 26 até 29 Nov</span><span class="date-type"><i></i> Sâo Paulo - SP</span></div>
 <div class="blog-text"><a href="https://eventocbjje.com.br/cbjje/evento/95/informacoes/"><h4>MUNDIAL CBJJE - JUVENIL / ADULTO / MASTER</h4></a></div></div>
<div class="col-md-4"><div class="single-blog"><a href="https://eventocbjje.com.br/cbjje/evento/471/informacoes/"><img></a></div>
 <div class="blog-meta"><span class="comments-type"><i></i> 28 Dez até 02 Jan</span><span class="date-type"><i></i> Rio de Janeiro - RJ</span></div>
 <div class="blog-text"><a href="https://eventocbjje.com.br/cbjje/evento/471/informacoes/"><h4>Mundial Nogi 2027 Cbjje</h4></a></div></div>
</div></body></html>"""


class CbjjeTests(unittest.TestCase):
    def test_dates(self):
        self.assertEqual(cbjje.parse_pt_dates("30 e 31 Jan", REF), ("2027-01-30", "2027-01-31"))
        self.assertEqual(cbjje.parse_pt_dates("12 Dez", REF), ("2026-12-12", "2026-12-12"))
        self.assertEqual(cbjje.parse_pt_dates("28 Fev até 01 Mar", REF), ("2027-02-28", "2027-03-01"))
        self.assertEqual(cbjje.parse_pt_dates("28 Dez até 02 Jan", REF), ("2026-12-28", "2027-01-02"))

    def test_scrape(self):
        with mock.patch.object(base, "fetch", fake_fetch({cbjje.LIST_URL: CBJJE_HTML})), \
             mock.patch.object(base, "today_local", return_value=REF):
            items = {t["id"]: t for t in cbjje.scrape(None)}
        self.assertEqual(set(items), {"cbjje:95", "cbjje:471"})
        mundial = items["cbjje:95"]
        self.assertEqual((mundial["organization"], mundial["city"], mundial["country_code"]), ("CBJJE", "São Paulo", "BR"))
        self.assertEqual(mundial["event_type"], "World Championship")
        self.assertIn("major", mundial["tags"])
        nogi = items["cbjje:471"]
        self.assertEqual((nogi["style"], nogi["end_date"]), ("nogi", "2027-01-02"))
        self.assertIn("eventocbjje.com.br", nogi["registration_url"])

    def test_classify(self):
        self.assertEqual(organizations.classify("European Championship", "https://bjjsport.smoothcomp.com/pt_BR/event/1"), "CBJJE")


class PriceOverrideTests(unittest.TestCase):
    def test_apply(self):
        t = run_all.enrich_static(base.make_tournament("smoothcomp", "1", "Dutch Open", "https://x", start_date="2027-03-01"))
        n = run_all.apply_price_overrides([t], {
            "smoothcomp:1": {"currency": "EUR", "early_bird": {"deadline": "2027-01-10", "price": 40},
                             "regular": {"deadline": "2027-02-01", "price": 55}},
            "smoothcomp:onbekend": {"final_deadline": "2027-01-01"},
            "_voorbeeld": {},
        })
        self.assertEqual(n, 1)
        reg = t["registration"]
        self.assertEqual(reg["early_bird"], {"deadline": "2027-01-10", "price": 40, "currency": "EUR"})
        self.assertEqual(reg["final_deadline"], "2027-02-01")  # afgeleid van de laatste stap
        self.assertTrue(reg["manual_override"])
        out = run_all.compute_derived(t, date(2027, 1, 5))
        self.assertTrue(out["flags"]["early_bird_closing_soon"])

    def test_removed_override_does_not_stick(self):
        old = run_all.enrich_static(base.make_tournament("ibjjf", "x", "X", "https://x", start_date="2027-03-01",
            registration={"early_bird": {"deadline": "2027-01-10", "price": 40}, "manual_override": True}))
        old["first_seen"] = old["last_seen"] = "2027-01-01"
        fresh = {"ibjjf": [base.make_tournament("ibjjf", "x", "X", "https://x", start_date="2027-03-01")]}
        out = run_all.merge({"tournaments": [old], "meta": {}}, fresh, {"ibjjf": {"status": "ok", "count": 1}}, date(2027, 1, 2))
        self.assertIsNone(out[0]["registration"]["early_bird"]["deadline"])

if __name__ == "__main__":
    unittest.main()
