"""
SJABLOON voor een nieuwe bron (bv. AJP Tour, Grappling Industries, een lokale open).

Zo voeg je een bron toe:
  1. Kopieer dit bestand naar scrapers/<naam>.py (bv. scrapers/ajp.py).
  2. Pas SOURCE, LIST_URL en de parse-logica aan.
  3. Registreer hem in scrapers/__init__.py  (SCRAPERS["ajp"] = ajp.scrape)
  4. Zet hem aan in config.py                (ENABLED_SOURCES["ajp"] = True)
  5. Test lokaal:  python run_all.py --only ajp --dry-run

Regels voor een scraper:
  * Functie `scrape(session) -> list[dict]` die toernooien maakt met base.make_tournament(...).
  * Gooi gerust een Exception als het echt misgaat: run_all.py vangt die op,
    houdt de vorige data van deze bron vast en de andere bronnen draaien gewoon door.
  * Geef `source_id` iets stabiels (id of slug uit de URL), anders werkt first_seen/NIEUW niet.
"""
from __future__ import annotations

import logging

from scrapers import base

log = logging.getLogger("radar.template")

SOURCE = "template"
LIST_URL = "https://example.com/events"


def scrape(session) -> list[dict]:
    soup = base.soup_of(base.fetch(session, LIST_URL).text)
    results = []

    # Tip: probeer eerst JSON-LD, veel evenementensites hebben dat.
    for ev in base.jsonld_events(soup):
        url = ev.get("url") or LIST_URL
        start = base.parse_date(ev.get("startDate"))
        loc = ev.get("location") or {}
        addr = loc.get("address", {}) if isinstance(loc, dict) else {}
        city = addr.get("addressLocality") if isinstance(addr, dict) else None
        code, country = base.normalize_country(addr.get("addressCountry") if isinstance(addr, dict) else None)
        results.append(base.make_tournament(
            SOURCE, url.rstrip("/").rsplit("/", 1)[-1], ev.get("name"), url,
            organizer="Voorbeeld",
            start_date=start, end_date=base.parse_date(ev.get("endDate")) or start,
            city=city, country=country, country_code=code,
            style=base.detect_style(ev.get("name"), ev.get("description")),
        ))

    # Geen JSON-LD? Gebruik dan CSS-selectors, bijvoorbeeld:
    # for card in soup.select(".event-card"):
    #     name = base.first_text(card, [".title", "h3"])
    #     start, end = base.parse_date_range(base.first_text(card, [".date"]))
    #     city, code, country = base.split_location(base.first_text(card, [".location"]))
    #     detail_lines = base.page_lines(base.soup_of(base.fetch(session, link).text))
    #     registration = base.finalize_registration(base.extract_deadlines(detail_lines))
    #     ...
    return results
