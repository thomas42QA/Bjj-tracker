"""
IBJJF-scraper (alle toernooien wereldwijd, met label voor Europa en grote toernooien).

EERLIJKE WAARSCHUWING
---------------------
De IBJJF-kalender (https://ibjjf.com/events/calendar) wordt op dit moment grotendeels
server-side gerenderd: elk toernooi is een link naar `/events/<slug>` met daarin
naam, datum (zonder jaartal!) en "Stad, Land". De detailpagina bevat de deadlines
("Registration deadline", "Early registration", prijswijzigingen enz.).

De exacte CSS-classes verschillen per versie van de site. Daarom gebruiken we
fallback-kettingen (`NAME_SELECTORS`, `DATE_SELECTORS`, `LOCAL_SELECTORS`) en
anders tekstherkenning. Levert de log "IBJJF: 0 events" op? Open de kalender in
je browser, rechtermuisknop -> Inspecteren op een toernooi, en voeg de juiste
class vooraan in de lijsten hieronder toe.

IBJJF-deadlines staan vaak als "Registration Deadline: Jan 05" (zonder jaar);
`base.parse_date` vult het jaartal slim aan.
"""
from __future__ import annotations

import logging
import re
from urllib.parse import urljoin

import config
from scrapers import base

log = logging.getLogger("radar.ibjjf")

SOURCE = "ibjjf"
BASE_URL = "https://ibjjf.com"
CALENDAR_URL = BASE_URL + "/events/calendar"

# Paden onder /events/ die geen toernooi zijn.
NON_EVENT_SLUGS = {"calendar", "results", "championships", "rules", "ranking", "rankings", "upcoming", "past"}

NAME_SELECTORS = [".event-name", ".name", ".title", "h3", "h4", "strong"]
DATE_SELECTORS = [".event-date", ".date", ".calendar-date", "time"]
LOCAL_SELECTORS = [".event-local", ".local", ".location", ".city", ".place"]

EVENT_HREF_RE = re.compile(r"^(?:https?://(?:www\.)?ibjjf\.com)?/events/([a-z0-9][a-z0-9\-]+)/?$", re.I)


def _is_major(name: str) -> bool:
    return base.contains_keyword(name, config.IBJJF_MAJOR_KEYWORDS)


def _style_for(name: str, extra: str | None = None) -> str:
    style = base.detect_style(name)
    if style != "unknown":
        return style
    # IBJJF: zonder "No-Gi" in de naam is het (bijna altijd) een Gi-toernooi.
    if re.search(r"no[\s\-]?gi", extra or "", re.I) and re.search(r"\bgi\b", name, re.I):
        return "both"
    return "gi"


def _parse_calendar(html: str) -> dict[str, dict]:
    soup = base.soup_of(html)
    events: dict[str, dict] = {}
    for a in soup.find_all("a", href=True):
        m = EVENT_HREF_RE.match(a["href"].strip())
        if not m or m.group(1).lower() in NON_EVENT_SLUGS:
            continue
        slug = m.group(1)
        card = a
        # Als de link zelf weinig tekst heeft: naar boven zoeken naar het kaartje.
        for _ in range(3):
            if len(card.get_text(" ", strip=True)) > 25 or card.parent is None:
                break
            card = card.parent
        name = base.first_text(card, NAME_SELECTORS) or base.clean(a.get_text(" "))
        date_text = base.first_text(card, DATE_SELECTORS)
        local = base.first_text(card, LOCAL_SELECTORS)
        full_text = base.clean(card.get_text(" | ")) or ""
        if not date_text:
            m_date = re.search(rf"((?:{base.MONTHS})\.?\s+\d{{1,2}}\*?(?:\s*-\s*(?:(?:{base.MONTHS})\.?\s+)?\d{{1,2}}\*?)?(?:,?\s+\d{{4}})?)",
                               full_text, re.I)
            date_text = m_date.group(1) if m_date else None
        if not local:
            for piece in full_text.split("|"):
                if base.normalize_country(piece)[0] and "," in piece:
                    local = piece.strip()
                    break
        if not name or len(name) < 6:
            continue
        if name and date_text and name.startswith(date_text):
            name = name[len(date_text):].strip()
        events[slug] = {
            "slug": slug,
            "name": name,
            "url": urljoin(BASE_URL, f"/events/{slug}"),
            "date_text": date_text,
            "local": local,
        }
    return events


def _parse_detail(session, entry: dict) -> dict:
    soup = base.soup_of(base.fetch(session, entry["url"]).text)
    info = {}
    h1 = soup.find("h1")
    if h1:
        info["name"] = base.clean(h1.get_text(" "))
    for ev in base.jsonld_events(soup):
        info.setdefault("start", ev.get("startDate"))
        info.setdefault("end", ev.get("endDate"))
    lines = base.page_lines(soup)
    info["lines"] = lines
    # Locatie / venue: zoek labels zoals "Venue" of "Location"
    for i, line in enumerate(lines):
        low = line.lower()
        if low in ("venue", "local", "location", "address") and i + 1 < len(lines):
            info.setdefault("venue", lines[i + 1])
    return info


def _build(entry: dict, detail: dict | None) -> dict:
    detail = detail or {}
    lines = detail.get("lines") or []
    name = entry["name"] or detail.get("name")

    if detail.get("start"):
        start = base.parse_date(detail["start"])
        end = base.parse_date(detail.get("end")) or start
    else:
        start, end = base.parse_date_range((entry.get("date_text") or "").replace("*", ""))

    city, code, country_name = base.split_location(entry.get("local"))
    if not code and lines:
        code, country_name = base.normalize_country(" ".join(lines[:60]))

    registration = base.finalize_registration(base.extract_deadlines(lines))
    tags = ["major"] if _is_major(name) else []

    return base.make_tournament(
        SOURCE, entry["slug"], name, entry["url"],
        organizer="IBJJF",
        start_date=start, end_date=end or start,
        city=city, country=country_name, country_code=code,
        venue=base.clean(detail.get("venue")),
        style=_style_for(name, " ".join(lines[:200])),
        tags=tags,
        registration=registration,
    )


def scrape(session) -> list[dict]:
    html = base.fetch(session, CALENDAR_URL).text
    entries = _parse_calendar(html)
    log.info("IBJJF: %s events op kalender", len(entries))
    if not entries:
        raise RuntimeError("IBJJF: 0 events gevonden – selectors aanpassen? Zie uitleg bovenin ibjjf.py")

    # Europa en grote toernooien eerst detail-ophalen (die zijn het belangrijkst).
    def priority(e: dict) -> tuple:
        code = base.normalize_country(e.get("local"))[0]
        return (code not in config.EUROPE_COUNTRY_CODES, not _is_major(e["name"]))

    results = []
    for i, entry in enumerate(sorted(entries.values(), key=priority)):
        detail = None
        if i < config.IBJJF_MAX_DETAIL_PAGES:
            try:
                detail = _parse_detail(session, entry)
            except Exception as exc:  # noqa: BLE001
                log.warning("IBJJF detail %s faalde: %s", entry["url"], exc)
        try:
            results.append(_build(entry, detail))
        except Exception as exc:  # noqa: BLE001
            log.warning("IBJJF event %s overgeslagen: %s", entry["slug"], exc)
    return results
