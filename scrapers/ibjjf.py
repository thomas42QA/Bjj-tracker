"""
IBJJF-scraper (alle toernooien wereldwijd, met labels voor Europa, major en kids).

Hoe de IBJJF-site werkt (gecontroleerd december 2026)
-----------------------------------------------------
* De kalenderpagina (https://ibjjf.com/events/calendar) is leeg HTML; de inhoud wordt
  door JavaScript geladen uit een JSON-bestand:
      https://ibjjf.com/api/v1/events/calendar.json   (header X-Requested-With: XMLHttpRequest)
  -> lijst `infosite_events` met o.a. name, region, city, local (zaal), year,
     intervalDays ("Jan 13* - Jan 23"), status, pageUrl en eventGroups (No-Gi, Kids, ...).
* Elke detailpagina (https://ibjjf.com/events/<slug>) heeft vaste HTML-blokken:
      .location address .country          -> land
      .prices .price-string               -> "$99.00 (USD)   until December 16th, 2026" (prijsstappen)
      .registration-deadline .date        -> definitieve inschrijfdeadline
      a "Register now"                    -> directe inschrijflink (app.ibjjfdb.com)
Verandert de site? Pas dan de selectors in `_parse_detail` aan.
"""
from __future__ import annotations

import logging
import re
from datetime import date
from urllib.parse import urljoin

import config
from scrapers import base, organizations

log = logging.getLogger("radar.ibjjf")

SOURCE = "ibjjf"
BASE_URL = "https://ibjjf.com"
CALENDAR_API = BASE_URL + "/api/v1/events/calendar.json"

MONTH_NUM = {m: i for i, m in enumerate(
    ["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"], 1)}

# IBJJF-regio -> ons label
REGION_EUROPE = "Europe"


def _is_major(name: str) -> bool:
    return base.contains_keyword(name, config.IBJJF_MAJOR_KEYWORDS)


def _event_dates(ev: dict) -> tuple[str | None, str | None]:
    """Bouw start/eind uit year + intervalDays ('Jan 13* - Jan 23', 'Nov 9', 'Dec 30 - Jan 2')."""
    year = ev.get("year")
    text = (ev.get("intervalDays") or "").replace("*", "")
    parts = re.findall(r"([A-Za-z]{3})[a-z]*\.?\s+(\d{1,2})", text)
    if not year or not parts:
        return None, None
    try:
        start = date(int(year), MONTH_NUM[parts[0][0].lower()], int(parts[0][1]))
        end_m, end_d = parts[-1]
        end = date(int(year), MONTH_NUM[end_m.lower()], int(end_d))
        if end < start:  # loopt over de jaarwisseling
            end = end.replace(year=end.year + 1)
    except (KeyError, ValueError):
        return None, None
    return start.isoformat(), end.isoformat()


def _fetch_calendar(session) -> list[dict]:
    resp = base.fetch(session, CALENDAR_API, headers={
        "X-Requested-With": "XMLHttpRequest",
        "Accept": "application/json",
        "Referer": BASE_URL + "/events/calendar",
    })
    events = resp.json().get("infosite_events", [])
    if not events:
        raise RuntimeError("IBJJF: calendar.json bevat geen 'infosite_events' – API veranderd?")
    return events


_PRICE_STEP_RE = re.compile(r"until\s+(.+)$", re.I)


def _parse_detail(session, url: str) -> dict:
    soup = base.soup_of(base.fetch(session, url).text)
    info: dict = {}

    addr = soup.select_one(".location address")
    if addr:
        info["country"] = base.first_text(addr, [".country"])
        info["venue"] = base.first_text(addr, [".local"])
        info["city"] = base.first_text(addr, [".complement"])

    # Er kunnen meerdere prijstabellen zijn ("Standard", "... - Combo" voor Gi+No-Gi).
    # De eerste tabel bepaalt early bird / regular / late; de rest bewaren we met label.
    steps, extra_steps = [], []
    for idx, block in enumerate(soup.select(".prices .price")):
        title = base.first_text(block, [".price-title"]) or "Standard"
        for el in block.select(".price-string"):
            text = base.clean(el.get_text(" ")) or ""
            price, currency = base.parse_price(text)
            m = _PRICE_STEP_RE.search(text)
            deadline = base.parse_date(m.group(1)) if m else None
            if price is None and not deadline:
                continue
            step = {"label": title, "deadline": deadline, "price": price, "currency": currency}
            (steps if idx == 0 else extra_steps).append(step)
    info["steps"] = steps
    info["extra_steps"] = extra_steps

    reg_deadline = soup.select_one(".registration-deadline .date")
    if reg_deadline:
        # De .date bevat ook een uitklaptekst; alleen de eerste tekstregel is de datum.
        first = next((s.strip() for s in reg_deadline.strings if s.strip()), None)
        info["final_deadline"] = base.parse_date(first)

    register = soup.find("a", string=re.compile(r"register", re.I), href=re.compile(r"ibjjfdb|registration", re.I))
    if register:
        info["registration_url"] = register["href"]

    if not soup.select_one(".prices") and not reg_deadline:
        info["no_registration_info"] = True
    return info


def _build(ev: dict, detail: dict) -> dict:
    name = ev["name"]
    groups = {g.get("name", "").lower() for g in ev.get("eventGroups") or []}
    start, end = _event_dates(ev)

    country_raw = detail.get("country")
    code, country = base.normalize_country(country_raw)
    if not code:
        city_code = config.CITY_COUNTRY.get((ev.get("city") or "").strip().lower())
        code, country = base.normalize_country(city_code or ev.get("city"))

    style = "nogi" if ("no-gi" in groups or base.detect_style(name) == "nogi") else "gi"
    tags = []
    if _is_major(name):
        tags.append("major")
    if "kids" in groups or re.search(r"\bkids\b", name, re.I):
        tags.append("kids")

    reg = base.registration_from_steps(detail.get("steps") or [])
    reg["price_steps"] = reg["price_steps"] + (detail.get("extra_steps") or [])
    if detail.get("final_deadline"):
        reg["final_deadline"] = detail["final_deadline"]
    reg = base.finalize_registration(reg)

    url = urljoin(BASE_URL, ev.get("pageUrl") or "/events/calendar")
    t = base.make_tournament(
        SOURCE, ev.get("id") or ev.get("pageUrl"), name, url,
        organization=organizations.IBJJF,
        event_type=organizations.event_type(organizations.IBJJF, name, ev.get("championshipType")),
        organizer="IBJJF",
        start_date=start, end_date=end,
        city=detail.get("city") or ev.get("city"),
        country=country, country_code=code,
        venue=ev.get("local") or detail.get("venue"),
        region="Europa" if ev.get("region") == REGION_EUROPE else ("Buiten Europa" if ev.get("region") else None),
        style=style,
        tags=tags,
        registration=reg,
        registration_url=detail.get("registration_url"),
    )
    return t


def scrape(session) -> list[dict]:
    today = base.today_local().isoformat()
    events = _fetch_calendar(session)
    upcoming = []
    for ev in events:
        if ev.get("status") == "finished" or not ev.get("pageUrl"):
            continue
        start, end = _event_dates(ev)
        if not start or (end or start) < today:
            continue
        upcoming.append(ev)
    log.info("IBJJF: %s events in API, %s komend", len(events), len(upcoming))

    # Europa en grote toernooien eerst (voor als de detail-limiet bereikt wordt).
    upcoming.sort(key=lambda e: (e.get("region") != REGION_EUROPE, not _is_major(e["name"])))

    results = []
    for i, ev in enumerate(upcoming):
        detail = {}
        if i < config.IBJJF_MAX_DETAIL_PAGES:
            try:
                detail = _parse_detail(session, urljoin(BASE_URL, ev["pageUrl"]))
            except Exception as exc:  # noqa: BLE001 – één kapotte pagina mag de rest niet stoppen
                log.warning("IBJJF detail %s faalde: %s", ev["pageUrl"], exc)
        try:
            results.append(_build(ev, detail))
        except Exception as exc:  # noqa: BLE001
            log.warning("IBJJF event %s overgeslagen: %s", ev.get("name"), exc)
    return results
