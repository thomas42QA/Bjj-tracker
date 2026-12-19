"""
Gedeelde parser voor sites die op het Smoothcomp-platform draaien.

Wie gebruikt dit?
  * scrapers/smoothcomp.py -> https://smoothcomp.com/en/events/upcoming   (alle federaties)
  * scrapers/ajp.py        -> https://ajptour.com/en/events/upcoming       (AJP Tour, white-label)

Hoe het platform werkt (gecontroleerd december 2026)
-----------------------------------------------------
* De lijstpagina bevat alle komende events als JavaScript-variabele in de HTML:
      var events = [{"id":..., "title":..., "url":..., "startdate":"2027-02-20",
                     "enddate":..., "location_country":"NL", "location_city":"Rotterdam",
                     "categoryGroups":["1","7"], "eventEnded":false, ...}, ...]
  Die lezen we direct uit; geen JavaScript nodig.
* categoryGroups (sport): 1 = BJJ Gi, 7 = BJJ No-Gi, 3 = Grappling / submission only,
  4 = ADCC. Andere nummers zijn judo, MMA, kickboksen, wushu enz.
* De DETAILPAGINA's van events (deadlines, prijzen) zitten achter een Cloudflare-
  botcheck ("Just a moment..."). Die omzeilen we bewust NIET. Events van dit platform
  hebben daarom naam, datum, plaats, Gi/No-Gi, type en een directe link, maar geen
  early-bird-datum of prijs. Zet een specifiek toernooi met deadlines in
  data/manual_tournaments.json als je daar toch een waarschuwing voor wilt.
"""
from __future__ import annotations

import json
import re

from scrapers import base, organizations

GROUP_GI = "1"
GROUP_NOGI = "7"
GROUP_GRAPPLING = "3"
GROUP_ADCC = "4"
GRAPPLING_GROUPS = {GROUP_GI, GROUP_NOGI, GROUP_GRAPPLING, GROUP_ADCC}

# Geen toernooien maar seminars/stages/kampen.
NOT_A_TOURNAMENT_RE = re.compile(
    r"\bseminar|\bstage de\b|\bcamp\b|\bclinic\b|\bworkshop\b|\bopen mat\b|\bcourse\b|\bcertification\b", re.I)

_KIDS_RE = re.compile(r"\bkids?\b|\bkinder|\benfants?\b|\bjeugd\b|\bjunior\b|\bpee[\s\-]?wee\b", re.I)
_ADULT_RE = re.compile(r"\badults?\b|\bmasters?\b|\bsenior|\babsolute\b|\bvolwassen|\badultes?\b", re.I)


def extract_events(html: str, site: str = "Smoothcomp") -> list[dict]:
    """Lees `var events = [...]` uit de HTML van een lijstpagina."""
    marker = re.search(r"var\s+events\s*=\s*", html)
    if not marker:
        raise RuntimeError(f"{site}: 'var events =' niet gevonden – opbouw van de pagina veranderd?")
    events, _ = json.JSONDecoder().raw_decode(html[marker.end():])
    if not isinstance(events, list):
        raise RuntimeError(f"{site}: 'events' is geen lijst")
    return events


def is_grappling(ev: dict, keywords: list[str]) -> bool:
    groups = set(ev.get("categoryGroups") or [])
    if groups & GRAPPLING_GROUPS:
        return True
    return base.contains_keyword(ev.get("title"), keywords)


def is_tournament(ev: dict) -> bool:
    return not NOT_A_TOURNAMENT_RE.search(ev.get("title") or "")


def style_of(ev: dict) -> str:
    """Gi / No-Gi uit de sportcategorieën, aangevuld met de titel ("GI & NO-GI")."""
    groups = set(ev.get("categoryGroups") or [])
    from_title = base.detect_style(ev.get("title"))
    if from_title != "unknown" and not groups - {GROUP_GI}:
        # Alleen groep 1 (zoals bij AJP): de titel is preciezer.
        return from_title
    nogi_groups = groups & {GROUP_NOGI, GROUP_GRAPPLING, GROUP_ADCC}
    if from_title == "both" or (GROUP_GI in groups and nogi_groups):
        return "both"
    if GROUP_GI in groups:
        return "gi" if from_title != "nogi" else "both"
    if nogi_groups:
        return "nogi" if from_title != "gi" else "both"
    return from_title


def organizer_of(url: str, default: str = "Smoothcomp") -> str:
    """Federatie/organisator uit het subdomein, bv. bjjfnl.smoothcomp.com -> BJJFNL."""
    m = re.match(r"https?://([a-z0-9\-]+)\.smoothcomp\.com", url or "", re.I)
    if m and m.group(1).lower() != "www":
        return m.group(1).upper()
    return default


def is_kids_only(title: str | None) -> bool:
    return bool(_KIDS_RE.search(title or "")) and not _ADULT_RE.search(title or "")


def _clean_city(raw: str | None) -> str | None:
    city = (raw or "").split(",")[0].strip()
    if city and city.isupper() and len(city) > 3:
        city = city.title()
    return city or None


def to_tournament(ev: dict, source: str, base_url: str, organization: str | None = None,
                  organizer: str | None = None) -> dict:
    """Zet één platform-event om naar ons toernooi-formaat."""
    title = base.clean(ev.get("title"))
    url = ev.get("url") or f"{base_url}/en/event/{ev['id']}"
    org = organization or organizations.classify(title, url)
    raw_code = (ev.get("location_country") or "").upper() or None
    code, country = base.normalize_country(raw_code)
    if not code and raw_code and len(raw_code) == 2:
        # Land staat niet in config.py: neem de ISO-code en naam van het platform over.
        code, country = raw_code, base.clean(ev.get("location_country_human"))
    t = base.make_tournament(
        source, ev["id"], title, url,
        organization=org,
        event_type=organizations.event_type(org, title),
        organizer=organizer or organizer_of(url),
        start_date=ev.get("startdate"),
        end_date=ev.get("enddate") or ev.get("startdate"),
        city=_clean_city(ev.get("location_city")),
        country=country or ev.get("location_country_human"),
        country_code=code,
        style=style_of(ev),
        registration_url=url,  # inschrijfknop staat op de eventpagina
    )
    if is_kids_only(title):
        t["tags"] = t["tags"] + ["kids"]
    return t
