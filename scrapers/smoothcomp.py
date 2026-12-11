"""
Smoothcomp-scraper (Nederland + Europa).

EERLIJKE WAARSCHUWING
---------------------
Smoothcomp heeft geen officiële publieke API en bouwt een deel van de pagina's
met JavaScript op. Deze scraper probeert daarom meerdere strategieën na elkaar:

  1. Ingesloten JSON in de lijstpagina (Inertia `data-page`, `__NEXT_DATA__`,
     `window.x = {...}`) -> meest betrouwbaar als het er is.
  2. Links naar `/event/<id>` in de HTML -> werkt zolang de lijst server-side
     wordt gerenderd.
  3. Per event de detailpagina: JSON-LD (schema.org Event), meta-tags en
     tekstheuristiek voor datums, locatie, early bird/deadlines en prijzen.

Als Smoothcomp de opbouw van de site verandert, kan stap 1 of 2 niets meer
opleveren. Kijk dan in de log van GitHub Actions ("Smoothcomp: 0 events in lijst")
en pas `LIST_URL`, `EVENT_LINK_RE` of de selectors hieronder aan. Als de lijst
volledig via JavaScript/XHR wordt geladen: open de pagina in je browser,
DevTools -> Network -> filter op "XHR/Fetch" en zoek het JSON-verzoek met de
events. Zet die URL dan in `JSON_ENDPOINTS` – `_events_from_json` pakt het op.
"""
from __future__ import annotations

import logging
import re
from typing import Any

import config
from scrapers import base

log = logging.getLogger("radar.smoothcomp")

SOURCE = "smoothcomp"
BASE_URL = "https://smoothcomp.com"
LIST_URL = BASE_URL + "/en/events/upcoming"
MAX_LIST_PAGES = 10

# Optioneel: JSON-endpoints die je via DevTools hebt gevonden (worden eerst geprobeerd).
JSON_ENDPOINTS: list[str] = []

EVENT_LINK_RE = re.compile(r"(https?://[a-z0-9\-]*\.?smoothcomp\.com)?/(?:[a-z]{2}/)?event/(\d+)", re.I)

_NAME_KEYS = ("title", "name", "eventName", "event_name")
_START_KEYS = ("startDate", "start_date", "eventStartDate", "starts_at", "start", "dateFrom", "date_from", "date")
_END_KEYS = ("endDate", "end_date", "eventEndDate", "ends_at", "end", "dateTo", "date_to")
_URL_KEYS = ("url", "eventUrl", "event_url", "link", "href")
_CITY_KEYS = ("city", "locationCity", "location_city", "addressLocality")
_COUNTRY_KEYS = ("country", "countryCode", "country_code", "countryName", "country_name", "addressCountry")
_SPORT_KEYS = ("sport", "sports", "sportName", "sport_name", "discipline")


def _pick(obj: dict, keys: tuple[str, ...]) -> Any:
    for k in keys:
        v = obj.get(k)
        if v not in (None, "", [], {}):
            if isinstance(v, dict):
                v = v.get("name") or v.get("code") or v.get("title") or v.get("iso") or None
            if isinstance(v, list):
                v = ", ".join(str(x.get("name", x) if isinstance(x, dict) else x) for x in v)
            if v:
                return v
    # één niveau dieper: location / address / venue
    for nested in ("location", "address", "venue", "place"):
        sub = obj.get(nested)
        if isinstance(sub, dict):
            v = _pick(sub, keys)
            if v:
                return v
    return None


def _wanted_country(code: str | None) -> bool:
    allowed = config.SMOOTHCOMP_COUNTRIES or config.EUROPE_COUNTRY_CODES
    if code is None:
        return config.KEEP_UNKNOWN_COUNTRY
    return code in allowed


def _is_grappling(*texts: str | None) -> bool:
    return base.contains_keyword(" ".join(t for t in texts if t), config.SMOOTHCOMP_KEYWORDS)


# ---------------------------------------------------------------------------
# Stap 1 + 2: lijst met events
# ---------------------------------------------------------------------------


def _events_from_json(blobs: list[Any]) -> dict[str, dict]:
    found: dict[str, dict] = {}
    for blob in blobs:
        for obj in base.walk_json(blob):
            name = _pick(obj, _NAME_KEYS)
            start = _pick(obj, _START_KEYS)
            event_id = obj.get("id") or obj.get("eventId") or obj.get("event_id")
            url = _pick(obj, _URL_KEYS)
            if url and not event_id:
                m = EVENT_LINK_RE.search(str(url))
                event_id = m.group(2) if m else None
            if not (name and start and event_id) or isinstance(name, (dict, list)):
                continue
            found[str(event_id)] = {
                "id": str(event_id),
                "name": str(name),
                "url": str(url) if url and str(url).startswith("http") else f"{BASE_URL}/en/event/{event_id}",
                "date_text": " - ".join(str(x) for x in (start, _pick(obj, _END_KEYS)) if x),
                "city": _pick(obj, _CITY_KEYS),
                "country": _pick(obj, _COUNTRY_KEYS),
                "sport": _pick(obj, _SPORT_KEYS),
            }
    return found


def _events_from_links(html: str) -> dict[str, dict]:
    soup = base.soup_of(html)
    found: dict[str, dict] = {}
    for a in soup.find_all("a", href=True):
        m = EVENT_LINK_RE.search(a["href"])
        if not m:
            continue
        event_id = m.group(2)
        # Zoek het "kaartje" rond de link voor extra tekst (datum/locatie).
        card = a
        for _ in range(4):
            if card.parent is None or len(card.parent.get_text(" ", strip=True)) > 600:
                break
            card = card.parent
        card_text = base.clean(card.get_text(" ")) or ""
        name = base.first_text(card, ["h1", "h2", "h3", "h4", ".title", ".event-title", ".name"]) \
            or base.clean(a.get_text(" ")) or a.get("title")
        if not name or len(name) < 4:
            continue
        entry = found.setdefault(event_id, {
            "id": event_id,
            "name": name,
            "url": (m.group(1) or BASE_URL) + f"/en/event/{event_id}",
            "date_text": None,
            "city": None,
            "country": None,
            "sport": None,
            "card_text": card_text,
        })
        if len(name) > len(entry["name"] or ""):
            entry["name"] = name
    return found


def _fetch_list(session) -> dict[str, dict]:
    events: dict[str, dict] = {}
    for endpoint in JSON_ENDPOINTS:
        try:
            events.update(_events_from_json([base.fetch(session, endpoint).json()]))
        except Exception as exc:  # noqa: BLE001
            log.warning("Smoothcomp JSON-endpoint %s faalde: %s", endpoint, exc)

    for page in range(1, MAX_LIST_PAGES + 1):
        url = LIST_URL if page == 1 else f"{LIST_URL}?page={page}"
        try:
            html = base.fetch(session, url).text
        except Exception as exc:  # noqa: BLE001
            if page == 1 and not events:
                raise
            log.info("Smoothcomp: stoppen bij pagina %s (%s)", page, exc)
            break
        before = len(events)
        from_json = _events_from_json(base.embedded_json_blobs(html))
        from_links = _events_from_links(html)
        for eid, ev in from_links.items():
            if eid in from_json:
                from_json[eid].setdefault("card_text", ev.get("card_text"))
        events.update(from_links)
        events.update(from_json)  # JSON is rijker, dus die wint
        log.info("Smoothcomp pagina %s: %s via JSON, %s via links", page, len(from_json), len(from_links))
        if len(events) == before:
            break
    return events


# ---------------------------------------------------------------------------
# Stap 3: detailpagina
# ---------------------------------------------------------------------------


def _parse_detail(session, entry: dict) -> dict:
    html = base.fetch(session, entry["url"]).text
    soup = base.soup_of(html)
    info: dict[str, Any] = {}

    # JSON-LD (schema.org Event)
    for ev in base.jsonld_events(soup):
        info["name"] = info.get("name") or ev.get("name")
        info["start"] = info.get("start") or ev.get("startDate")
        info["end"] = info.get("end") or ev.get("endDate")
        loc = ev.get("location") or {}
        if isinstance(loc, list):
            loc = loc[0] if loc else {}
        if isinstance(loc, dict):
            info["venue"] = info.get("venue") or loc.get("name")
            addr = loc.get("address") or {}
            if isinstance(addr, dict):
                info["city"] = info.get("city") or addr.get("addressLocality")
                country = addr.get("addressCountry")
                if isinstance(country, dict):
                    country = country.get("name")
                info["country"] = info.get("country") or country
            elif isinstance(addr, str):
                info["address"] = addr
        offers = ev.get("offers") or []
        if isinstance(offers, dict):
            offers = [offers]
        steps = []
        for off in offers:
            if not isinstance(off, dict):
                continue
            deadline = base.parse_date(off.get("validThrough") or off.get("priceValidUntil"))
            try:
                price = float(off.get("price")) if off.get("price") not in (None, "") else None
            except (TypeError, ValueError):
                price = None
            steps.append({"label": off.get("name"), "deadline": deadline, "price": price,
                          "currency": off.get("priceCurrency")})
        if steps:
            info["steps"] = steps

    # Meta-tags als aanvulling
    og_title = soup.find("meta", property="og:title")
    if og_title and not info.get("name"):
        info["name"] = og_title.get("content")
    description = soup.find("meta", attrs={"name": "description"}) or soup.find("meta", property="og:description")
    info["description"] = description.get("content") if description else None

    lines = base.page_lines(soup)
    info["lines"] = lines
    return info


def _build(entry: dict, detail: dict | None) -> dict | None:
    detail = detail or {}
    lines = detail.get("lines") or []
    text_blob = " ".join(lines[:400])
    name = detail.get("name") or entry["name"]

    # Datums
    start, end = None, None
    if detail.get("start"):
        start = base.parse_date(detail["start"])
        end = base.parse_date(detail.get("end")) or start
    if not start and entry.get("date_text"):
        start, end = base.parse_date_range(entry["date_text"])
    if not start:
        dates = base.find_dates(" ".join(lines[:60]) or entry.get("card_text") or "")
        if dates:
            start, end = dates[0], dates[0]

    # Locatie
    city = detail.get("city") or entry.get("city")
    country_raw = detail.get("country") or entry.get("country")
    code, country_name = base.normalize_country(country_raw)
    if not code:
        for candidate in [detail.get("address"), entry.get("card_text"), " ".join(lines[:80])]:
            code, country_name = base.normalize_country(candidate)
            if code:
                break
    if not _wanted_country(code):
        return None

    # Registratie / deadlines
    if detail.get("steps"):
        registration = base.registration_from_steps(detail["steps"])
    else:
        registration = base.extract_deadlines(lines)
    registration = base.finalize_registration(registration)

    style = base.detect_style(name, detail.get("description"), text_blob[:3000])
    organizer = None
    host_match = re.match(r"https?://([a-z0-9\-]+)\.smoothcomp\.com", entry["url"], re.I)
    if host_match and host_match.group(1) not in ("www",):
        organizer = host_match.group(1).upper()

    return base.make_tournament(
        SOURCE, entry["id"], name, entry["url"],
        organizer=organizer or "Smoothcomp",
        start_date=start, end_date=end or start,
        city=base.clean(city), country=country_name, country_code=code,
        venue=base.clean(detail.get("venue")),
        style=style,
        registration=registration,
    )


def scrape(session) -> list[dict]:
    entries = _fetch_list(session)
    log.info("Smoothcomp: %s events in lijst", len(entries))
    if not entries:
        raise RuntimeError("Smoothcomp: 0 events in lijst – site-opbouw veranderd? Zie uitleg bovenin smoothcomp.py")

    # Voorfilter: sport en (indien bekend) land, om detailverzoeken te besparen.
    candidates = []
    for entry in entries.values():
        if not _is_grappling(entry["name"], entry.get("sport"), entry.get("card_text")):
            continue
        code, _ = base.normalize_country(entry.get("country") or entry.get("card_text"))
        if code and not _wanted_country(code):
            continue
        candidates.append(entry)
    log.info("Smoothcomp: %s kandidaten na sport/land-filter", len(candidates))

    results = []
    for i, entry in enumerate(candidates):
        detail = None
        if i < config.SMOOTHCOMP_MAX_DETAIL_PAGES:
            try:
                detail = _parse_detail(session, entry)
            except Exception as exc:  # noqa: BLE001 – één kapotte pagina mag de rest niet stoppen
                log.warning("Smoothcomp detail %s faalde: %s", entry["url"], exc)
        try:
            t = _build(entry, detail)
        except Exception as exc:  # noqa: BLE001
            log.warning("Smoothcomp event %s overgeslagen: %s", entry["id"], exc)
            continue
        if t:
            results.append(t)
    return results
