"""
AJP-scraper (Abu Dhabi Jiu-Jitsu Pro / AJP Tour), wereldwijd.

Bron: https://ajptour.com/en/events/upcoming
AJP Tour draait op het Smoothcomp-platform (white-label). De lijstpagina heeft dus
dezelfde `var events = [...]` als smoothcomp.com; het parsen gebeurt in
scrapers/smoothcomp_platform.py.

Wat je krijgt: naam, datums, stad, land, Gi/No-Gi (uit de titel, bv. "GI & NO-GI"),
eventtype (Grand Slam, International, National, Regional, ...) en de directe link
naar de eventpagina, waar je ook inschrijft.

Beperking: de AJP-eventpagina's zitten achter dezelfde Cloudflare-check als Smoothcomp,
dus early bird en prijzen worden niet automatisch opgehaald.
"""
from __future__ import annotations

import logging

import config
from scrapers import base, organizations
from scrapers import smoothcomp_platform as platform

log = logging.getLogger("radar.ajp")

SOURCE = "ajp"
BASE_URL = "https://ajptour.com"
LIST_URL = BASE_URL + "/en/events/upcoming"


def scrape(session) -> list[dict]:
    html = base.fetch(session, LIST_URL).text
    events = platform.extract_events(html, "AJP")
    log.info("AJP: %s events in lijst", len(events))
    results = []
    for ev in events:
        if ev.get("eventEnded") or not platform.is_tournament(ev):
            continue
        if config.AJP_COUNTRIES and (ev.get("location_country") or "").upper() not in config.AJP_COUNTRIES:
            continue
        results.append(platform.to_tournament(
            ev, SOURCE, BASE_URL, organization=organizations.AJP, organizer="AJP Tour"))
    log.info("AJP: %s toernooien", len(results))
    return results
