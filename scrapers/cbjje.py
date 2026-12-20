"""
CBJJE-scraper (Confederação Brasileira de Jiu-Jitsu Esportivo).

Bron: https://cbjje.com.br/?p=campeonatos  (gecontroleerd december 2026)

Opbouw van de pagina (server-side HTML, geen JavaScript nodig):
    <div class="col-md-4 ...">
      <a href="https://eventocbjje.com.br/cbjje/evento/485/informacoes/">...</a>
      <div class="blog-meta">
        <span class="comments-type"><i class="fas fa-calendar-alt"></i> 30 e 31 Jan</span>
        <span class="date-type"><i class="fas fa-map-marker-alt"></i> Sâo Paulo - SP</span>
      </div>
      <div class="blog-text"><a href="..."><h4>TAÇA SÃO PAULO CBJJE</h4></a></div>
    </div>

* Datums zijn Portugees en zonder jaartal: "26 até 29 Nov", "30 e 31 Jan", "12 Dez",
  "28 Fev até 01 Mar". Het jaartal wordt aangevuld zoals bij IBJJF.
* De link gaat naar het inschrijfplatform eventocbjje.com.br. Dat platform zit achter
  een botcheck (Vercel Security Checkpoint) en wordt NIET uitgelezen: prijzen en
  deadlines vul je zelf in via de site ("Prijs invullen") of data/price_overrides.json.
* Internationale CBJJE/IFBJJS-events op bjjsport.smoothcomp.com komen via
  scrapers/smoothcomp.py binnen en krijgen daar ook organization = CBJJE.
"""
from __future__ import annotations

import logging
import re
from datetime import date

from scrapers import base, organizations

log = logging.getLogger("radar.cbjje")

SOURCE = "cbjje"
BASE_URL = "https://cbjje.com.br"
LIST_URL = BASE_URL + "/?p=campeonatos"

PT_MONTHS = {"jan": 1, "fev": 2, "mar": 3, "abr": 4, "mai": 5, "jun": 6,
             "jul": 7, "ago": 8, "set": 9, "out": 10, "nov": 11, "dez": 12}
_EVENT_ID_RE = re.compile(r"/evento/(\d+)")
_DAY_MONTH_RE = re.compile(r"(\d{1,2})(?:\s+(?:de\s+)?([A-Za-zçÇ]{3})[a-zç]*)?", re.I)

# Braziliaanse deelstaat -> nette naam (alleen voor weergave van de stad)
_CITY_FIXES = {"sâo paulo": "São Paulo", "sao paulo": "São Paulo"}


def parse_pt_dates(text: str | None, reference: date | None = None) -> tuple[str | None, str | None]:
    """'26 até 29 Nov' / '30 e 31 Jan' / '12 Dez' / '28 Fev até 01 Mar' -> (start, eind) ISO."""
    if not text:
        return None, None
    parts = [(int(d), (m or "").lower()[:3]) for d, m in _DAY_MONTH_RE.findall(text)]
    parts = [(d, m) for d, m in parts if 1 <= d <= 31]
    if not parts:
        return None, None
    # Maand ontbreekt bij de eerste dag ("26 até 29 Nov"): neem de maand van de laatste.
    last_month = next((m for _, m in reversed(parts) if m in PT_MONTHS), None)
    if not last_month:
        return None, None
    first_day, first_month = parts[0]
    last_day = parts[-1][0]
    first_month = first_month if first_month in PT_MONTHS else last_month
    reference = reference or base.today_local()
    try:
        start = base._infer_year(date(reference.year, PT_MONTHS[first_month], first_day), reference)
        end = date(start.year, PT_MONTHS[last_month], last_day)
    except ValueError:
        return None, None
    if end < start:  # over de jaarwisseling
        end = end.replace(year=end.year + 1)
    return start.isoformat(), end.isoformat()


def _split_city(text: str | None) -> tuple[str | None, str | None]:
    """'Sâo Paulo - SP' -> ('São Paulo', 'SP')."""
    if not text:
        return None, None
    city, _, state = (base.clean(text) or "").partition(" - ")
    city = _CITY_FIXES.get(city.lower(), city)
    return city or None, state.strip() or None


def _parse_cards(html: str) -> list[dict]:
    soup = base.soup_of(html)
    cards = []
    for meta in soup.select(".blog-meta"):
        card = meta.parent
        name = base.first_text(card, [".blog-text h4", "h4", "h3"])
        link = card.select_one('a[href*="evento"], .blog-text a[href], a[href]')
        if not name or not link:
            continue
        url = link["href"].strip()
        m = _EVENT_ID_RE.search(url)
        cards.append({
            "id": m.group(1) if m else re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-"),
            "name": re.sub(r"\bcbjje\b", "CBJJE", name, flags=re.I),
            "url": url,
            "date_text": base.first_text(meta, [".comments-type"]),
            "place": base.first_text(meta, [".date-type"]),
        })
    return cards


def scrape(session) -> list[dict]:
    html = base.fetch(session, LIST_URL).text
    cards = _parse_cards(html)
    log.info("CBJJE: %s kaartjes op de kalender", len(cards))
    if not cards:
        raise RuntimeError("CBJJE: geen toernooien gevonden – opbouw van cbjje.com.br veranderd?")
    results = []
    for c in cards:
        start, end = parse_pt_dates(c["date_text"])
        city, state = _split_city(c["place"])
        name = c["name"]
        t = base.make_tournament(
            SOURCE, c["id"], name, c["url"],
            organization=organizations.CBJJE,
            event_type=organizations.event_type(organizations.CBJJE, name),
            organizer="CBJJE",
            start_date=start, end_date=end,
            city=city, country_code="BR", country="Brazilië",
            venue=f"{city} ({state})" if city and state else None,
            style="nogi" if base.detect_style(name) == "nogi" else ("both" if base.detect_style(name) == "both" else "gi"),
            registration_url=c["url"],
        )
        if re.search(r"\bkids?\b|infantil", name, re.I) and not re.search(r"adult|master", name, re.I):
            t["tags"] = t["tags"] + ["kids"]
        if re.search(r"\bmundial\b|brasileiro|europe", name, re.I):
            t["tags"] = t["tags"] + ["major"]
        results.append(t)
    return results
