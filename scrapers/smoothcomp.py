"""
Smoothcomp-scraper.

Bron: https://smoothcomp.com/en/events/upcoming (alle federaties, ±1400 events wereldwijd).
Hoe de pagina in elkaar zit staat in scrapers/smoothcomp_platform.py.

Wat we eruit halen
------------------
* organization = ADCC  -> ADCC Opens / Nationals, WERELDWIJD (zoals IBJJF en AJP).
* organization = Overig -> lokale BJJ/grappling-toernooien in de landen van
  config.SMOOTHCOMP_COUNTRIES (standaard heel Europa).
* AJP-events staan niet op smoothcomp.com maar op ajptour.com: zie scrapers/ajp.py.
  Mocht er toch een AJP-event tussen zitten, dan krijgt het hier organization = AJP.

Beperking: de detailpagina's (early bird, prijzen) zitten achter een Cloudflare-check
en worden niet opgehaald. Zie smoothcomp_platform.py.
"""
from __future__ import annotations

import logging

import config
from scrapers import base, organizations
from scrapers import smoothcomp_platform as platform

log = logging.getLogger("radar.smoothcomp")

SOURCE = "smoothcomp"
BASE_URL = "https://smoothcomp.com"
LIST_URL = BASE_URL + "/en/events/upcoming"

# Organisaties die we wereldwijd willen zien (de rest alleen in de gekozen landen).
WORLDWIDE_ORGANIZATIONS = {organizations.ADCC, organizations.AJP, organizations.IBJJF, organizations.CBJJE}


def _wanted_country(code: str | None) -> bool:
    allowed = config.SMOOTHCOMP_COUNTRIES or config.EUROPE_COUNTRY_CODES
    if not code:
        return config.KEEP_UNKNOWN_COUNTRY
    return code.upper() in allowed


def scrape(session) -> list[dict]:
    html = base.fetch(session, LIST_URL).text
    events = platform.extract_events(html, "Smoothcomp")
    log.info("Smoothcomp: %s events in lijst (wereldwijd)", len(events))

    results = []
    for ev in events:
        if ev.get("eventEnded") or not platform.is_tournament(ev):
            continue
        if not platform.is_grappling(ev, config.SMOOTHCOMP_KEYWORDS):
            continue
        org = organizations.classify(ev.get("title"), ev.get("url"))
        if org == organizations.IBJJF:
            # Officiële IBJJF-events staan niet op Smoothcomp (die komen uit scrapers/ibjjf.py);
            # "IBJJF" in een Smoothcomp-titel is bv. een sponsorprijs of regelset.
            org = organizations.OTHER
        if org not in WORLDWIDE_ORGANIZATIONS and not _wanted_country(ev.get("location_country")):
            continue
        results.append(platform.to_tournament(ev, SOURCE, BASE_URL, organization=org))

    by_org = {}
    for t in results:
        by_org[t["organization"]] = by_org.get(t["organization"], 0) + 1
    log.info("Smoothcomp: %s toernooien %s", len(results), by_org)
    return results
