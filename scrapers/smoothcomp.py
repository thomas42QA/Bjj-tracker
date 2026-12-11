"""
Smoothcomp-scraper (Nederland + Europa).

Hoe Smoothcomp werkt (gecontroleerd december 2026)
--------------------------------------------------
* https://smoothcomp.com/en/events/upcoming bevat ALLE komende events (wereldwijd,
  ±1400 stuks) als JavaScript-variabele in de HTML:
      var events = [{"id":..., "title":..., "url":..., "startdate":"2027-02-20",
                     "enddate":..., "location_country":"NL", "location_city":"Rotterdam",
                     "categoryGroups":["1","7"], ...}, ...]
  Die lezen we direct uit; geen JavaScript nodig.
* categoryGroups (sport): 1 = BJJ Gi, 7 = BJJ No-Gi, 3 = Grappling / submission only,
  4 = ADCC. Andere nummers zijn judo, MMA, kickboksen, wushu enz.
* De DETAILPAGINA's van events (deadlines, prijzen) zitten achter een Cloudflare-
  botcheck ("Just a moment..."). Die proberen we NIET te omzeilen. Daarom heeft een
  Smoothcomp-toernooi wel naam, datum, plaats, Gi/No-Gi en een directe link,
  maar meestal geen early-bird-datum of prijs: klik door naar de pagina.
  Wil je voor een specifiek toernooi toch de early bird bijhouden? Zet het dan in
  data/manual_tournaments.json (zie README).
  `FETCH_DETAILS = True` probeert de detailpagina wel op te halen en slaat hem
  stil over als Cloudflare blokkeert.
"""
from __future__ import annotations

import json
import logging
import re

import config
from scrapers import base

log = logging.getLogger("radar.smoothcomp")

SOURCE = "smoothcomp"
BASE_URL = "https://smoothcomp.com"
LIST_URL = BASE_URL + "/en/events/upcoming"

GROUP_GI = "1"
GROUP_NOGI = "7"
GROUP_GRAPPLING = "3"
GROUP_ADCC = "4"
GRAPPLING_GROUPS = {GROUP_GI, GROUP_NOGI, GROUP_GRAPPLING, GROUP_ADCC}

# Geen toernooien maar seminars/stages/kampen.
NOT_A_TOURNAMENT_RE = re.compile(r"\bseminar|\bstage de\b|\bcamp\b|\bclinic\b|\bworkshop\b|\bopen mat\b", re.I)

FETCH_DETAILS = False


def _extract_events(html: str) -> list[dict]:
    """Lees `var events = [...]` uit de HTML."""
    marker = re.search(r"var\s+events\s*=\s*", html)
    if not marker:
        raise RuntimeError("Smoothcomp: 'var events =' niet gevonden – opbouw van de pagina veranderd?")
    events, _ = json.JSONDecoder().raw_decode(html[marker.end():])
    if not isinstance(events, list):
        raise RuntimeError("Smoothcomp: 'events' is geen lijst")
    return events


def _wanted_country(code: str | None) -> bool:
    allowed = config.SMOOTHCOMP_COUNTRIES or config.EUROPE_COUNTRY_CODES
    if not code:
        return config.KEEP_UNKNOWN_COUNTRY
    return code.upper() in allowed


def _is_grappling(ev: dict) -> bool:
    groups = set(ev.get("categoryGroups") or [])
    if groups & GRAPPLING_GROUPS:
        return True
    return base.contains_keyword(ev.get("title"), config.SMOOTHCOMP_KEYWORDS)


def _style(ev: dict) -> str:
    groups = set(ev.get("categoryGroups") or [])
    from_title = base.detect_style(ev.get("title"))
    if from_title == "both" or (GROUP_GI in groups and (GROUP_NOGI in groups or GROUP_ADCC in groups or GROUP_GRAPPLING in groups)):
        return "both"
    if GROUP_GI in groups:
        return "gi" if from_title != "nogi" else "both"
    if groups & {GROUP_NOGI, GROUP_GRAPPLING, GROUP_ADCC}:
        return "nogi" if from_title != "gi" else "both"
    return from_title


def _organizer(url: str) -> str:
    m = re.match(r"https?://([a-z0-9\-]+)\.smoothcomp\.com", url or "", re.I)
    if m and m.group(1).lower() not in ("www",):
        return m.group(1).upper()
    return "Smoothcomp"


def _try_detail(session, url: str) -> dict:
    """Optioneel: deadlines van de detailpagina (werkt niet als Cloudflare blokkeert)."""
    try:
        resp = session.get(url, timeout=config.REQUEST_TIMEOUT_SECONDS)
    except Exception:  # noqa: BLE001
        return {}
    if resp.status_code != 200 or "Just a moment" in resp.text[:2000]:
        return {}
    lines = base.page_lines(base.soup_of(resp.text))
    return {"registration": base.finalize_registration(base.extract_deadlines(lines))}


def scrape(session) -> list[dict]:
    html = base.fetch(session, LIST_URL).text
    events = _extract_events(html)
    log.info("Smoothcomp: %s events in lijst (wereldwijd)", len(events))

    results = []
    for ev in events:
        if ev.get("eventEnded"):
            continue
        if not _is_grappling(ev) or NOT_A_TOURNAMENT_RE.search(ev.get("title") or ""):
            continue
        code = (ev.get("location_country") or "").upper() or None
        if not _wanted_country(code):
            continue
        url = ev.get("url") or f"{BASE_URL}/en/event/{ev['id']}"
        code, country = base.normalize_country(code)
        city = (ev.get("location_city") or "").split(",")[0].strip() or None
        detail = _try_detail(session, url) if FETCH_DETAILS else {}
        t = base.make_tournament(
            SOURCE, ev["id"], ev.get("title"), url,
            organizer=_organizer(url),
            start_date=ev.get("startdate"),
            end_date=ev.get("enddate") or ev.get("startdate"),
            city=city, country=country or ev.get("location_country_human"), country_code=code,
            style=_style(ev),
            registration=detail.get("registration"),
            registration_url=url,  # inschrijfknop staat op de eventpagina
        )
        if base.contains_keyword(ev.get("title"), ["kids", "kinder", "enfant", "youth", "jeugd"]):
            t["tags"] = t["tags"] + ["kids"]
        results.append(t)
    log.info("Smoothcomp: %s BJJ/grappling-events in gekozen landen", len(results))
    return results
