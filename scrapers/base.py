"""
Gedeelde hulpfuncties voor alle scrapers.

Elke scraper-module levert een lijst toernooi-dicts aan die gemaakt zijn met
`make_tournament(...)`. Daardoor heeft elk toernooi altijd exact dezelfde velden,
ongeacht de bron. De rest (first_seen, is_new, dagen-tot-deadline, vluchten)
regelt run_all.py.
"""
from __future__ import annotations

import copy
import json
import logging
import re
import time
from datetime import date, datetime, timedelta
from typing import Any, Iterable
from urllib.parse import urlparse

import requests
from bs4 import BeautifulSoup
from dateutil import parser as dateparser
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

import config

log = logging.getLogger("radar")

USER_AGENT = (
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/131.0 Safari/537.36 BJJ-Toernooiradar/1.0 (persoonlijk hobbyproject)"
)

# ---------------------------------------------------------------------------
# HTTP
# ---------------------------------------------------------------------------


def make_session() -> requests.Session:
    """Een requests-sessie met automatische retries bij tijdelijke fouten."""
    session = requests.Session()
    retry = Retry(
        total=3,
        backoff_factor=2,
        status_forcelist=(429, 500, 502, 503, 504),
        allowed_methods=("GET", "HEAD"),
        respect_retry_after_header=True,
    )
    adapter = HTTPAdapter(max_retries=retry)
    session.mount("https://", adapter)
    session.mount("http://", adapter)
    session.headers.update({
        "User-Agent": USER_AGENT,
        "Accept": "text/html,application/xhtml+xml,application/json;q=0.9,*/*;q=0.8",
        "Accept-Language": "en-GB,en;q=0.9,nl;q=0.8",
    })
    return session


_last_request: dict[str, float] = {}


def fetch(session: requests.Session, url: str, **kwargs) -> requests.Response:
    """GET met beleefde pauze per host en een duidelijke fout bij problemen."""
    host = urlparse(url).netloc
    wait = config.REQUEST_DELAY_SECONDS - (time.monotonic() - _last_request.get(host, 0))
    if wait > 0:
        time.sleep(wait)
    kwargs.setdefault("timeout", config.REQUEST_TIMEOUT_SECONDS)
    try:
        resp = session.get(url, **kwargs)
    finally:
        _last_request[host] = time.monotonic()
    resp.raise_for_status()
    return resp


def soup_of(html: str) -> BeautifulSoup:
    return BeautifulSoup(html, "html.parser")


def clean(text: Any) -> str | None:
    """Witruimte opschonen; lege strings worden None."""
    if text is None:
        return None
    text = re.sub(r"\s+", " ", str(text)).strip()
    return text or None


def page_lines(soup: BeautifulSoup) -> list[str]:
    """Zichtbare tekst van een pagina als lijst niet-lege regels."""
    for tag in soup(["script", "style", "noscript", "svg"]):
        tag.decompose()
    lines = [clean(l) for l in soup.get_text("\n").split("\n")]
    return [l for l in lines if l]


# ---------------------------------------------------------------------------
# Datamodel
# ---------------------------------------------------------------------------

STYLE_VALUES = ("gi", "nogi", "both", "unknown")


def _price_step() -> dict:
    return {"deadline": None, "price": None, "currency": None}


EMPTY_TOURNAMENT: dict[str, Any] = {
    "id": None,                 # "<bron>:<bron-id>", uniek en stabiel
    "source": None,             # waar de data vandaan komt: ibjjf | ajp | smoothcomp | manual
    "source_id": None,
    "organization": None,       # wie het organiseert: IBJJF | AJP | ADCC | Overig (scrapers/organizations.py)
    "event_type": None,         # bv. "International Open", "Grand Slam", "Open", "Nationals"
    "organizer": None,          # federatie/club achter het event, bv. "BJJFNL", "AJP Tour"
    "name": None,
    "url": None,                # directe link naar de toernooipagina
    "registration_url": None,   # directe inschrijflink (indien bekend)
    "start_date": None,         # "YYYY-MM-DD"
    "end_date": None,           # "YYYY-MM-DD"
    "city": None,
    "country": None,            # Nederlandse landnaam
    "country_code": None,       # ISO-2, bv. "PT"
    "venue": None,
    "region": None,             # "Europa" | "Buiten Europa"
    "nearest_airport": None,    # IATA, bv. "LIS"
    "style": "unknown",         # gi | nogi | both | unknown
    "tags": [],                 # bv. ["major"]
    "registration": {
        "early_bird": _price_step(),
        "regular": _price_step(),
        "late": _price_step(),
        "final_deadline": None,  # definitieve inschrijfdeadline "YYYY-MM-DD"
        "price_steps": [],       # alle gevonden prijsstappen [{label, deadline, price, currency}]
        "status": "unknown",     # open | closed | not_open_yet | unknown
    },
    # --- door run_all.py berekend ---
    "first_seen": None,
    "last_seen": None,
    "is_new": False,
    "seeded": False,            # True = binnengekomen bij de allereerste import (nooit NIEUW)
    "days_until_start": None,
    "days_until_early_bird": None,
    "days_until_final_deadline": None,
    "flags": {
        "early_bird_closing_soon": False,
        "registration_closing_soon": False,
        "early_bird_expired": False,
        "registration_closed": False,
    },
    # --- door flight_checker.py gevuld (nu nog placeholder) ---
    "flight_lookup": {},
}


def _deep_merge(base: dict, extra: dict) -> dict:
    for key, value in extra.items():
        if isinstance(value, dict) and isinstance(base.get(key), dict):
            _deep_merge(base[key], value)
        elif value is not None:
            base[key] = value
    return base


def make_tournament(source: str, source_id: Any, name: str, url: str, **fields) -> dict:
    """Maak een toernooi-dict met alle standaardvelden ingevuld."""
    t = copy.deepcopy(EMPTY_TOURNAMENT)
    _deep_merge(t, fields)
    t["source"] = source
    t["source_id"] = str(source_id)
    t["id"] = f"{source}:{source_id}"
    t["name"] = clean(name)
    t["url"] = url
    return t


def normalize_tournament(t: dict) -> dict:
    """Zorgt dat een (evt. oud of handmatig) toernooi alle velden heeft."""
    full = copy.deepcopy(EMPTY_TOURNAMENT)
    _deep_merge(full, t)
    return full


# ---------------------------------------------------------------------------
# Datums
# ---------------------------------------------------------------------------

MONTHS = (
    r"jan(?:uary|uari)?|feb(?:ruary|ruari)?|mar(?:ch)?|maart|apr(?:il)?|may|mei|"
    r"jun(?:e|i)?|jul(?:y|i)?|aug(?:ust|ustus)?|sep(?:t(?:ember)?)?|oct(?:ober)?|"
    r"okt(?:ober)?|nov(?:ember)?|dec(?:ember)?"
)
_DUTCH_MONTHS = {
    "januari": "january", "februari": "february", "maart": "march", "mei": "may",
    "juni": "june", "juli": "july", "augustus": "august", "okt": "oct", "oktober": "october",
}

# Vangt o.a. "Jan 15, 2027", "15 Jan 2027", "January 15th", "2027-01-15", "15/01/2027", "15.01.2027"
DATE_RE = re.compile(
    rf"""(
        \d{{4}}-\d{{2}}-\d{{2}}                                   # 2027-01-15
      | \d{{1,2}}[./]\d{{1,2}}[./]\d{{2,4}}                        # 15/01/2027
      | \d{{1,2}}(?:st|nd|rd|th)?\s+(?:of\s+)?(?:{MONTHS})\.?,?(?:\s+\d{{4}})?   # 15 Jan 2027
      | (?:{MONTHS})\.?\s+\d{{1,2}}(?:st|nd|rd|th)?(?:,?\s+\d{{4}})?             # Jan 15, 2027
    )""",
    re.IGNORECASE | re.VERBOSE,
)


def today_local() -> date:
    try:
        from zoneinfo import ZoneInfo
        return datetime.now(ZoneInfo(config.TIMEZONE)).date()
    except Exception:  # pragma: no cover
        return date.today()


def _infer_year(d: date, reference: date) -> date:
    """Datum zonder jaartal: kies het jaar zodat de datum niet ver in het verleden ligt."""
    candidate = d.replace(year=reference.year)
    if candidate < reference - timedelta(days=60):
        candidate = candidate.replace(year=reference.year + 1)
    return candidate


def parse_date(text: str | None, reference: date | None = None,
               default: date | None = None) -> str | None:
    """Tekst -> 'YYYY-MM-DD'. Ontbrekend jaartal wordt slim aangevuld."""
    if not text:
        return None
    raw = clean(text)
    if not raw:
        return None
    raw = re.sub(r"(\d)(st|nd|rd|th)\b", r"\1", raw, flags=re.I)
    raw = raw.replace("*", "")
    low = raw.lower()
    for nl, en in _DUTCH_MONTHS.items():
        low = re.sub(rf"\b{nl}\b", en, low)
    has_year = bool(re.search(r"\b\d{4}\b", low)) or bool(re.search(r"\d[./]\d{1,2}[./]\d{2}\b", low))
    reference = reference or today_local()
    try:
        iso_like = bool(re.match(r"^\d{4}-\d{2}-\d{2}", low))
        dt = dateparser.parse(
            low,
            dayfirst=not iso_like,
            fuzzy=True,
            default=datetime.combine(default or reference, datetime.min.time()),
        ).date()
    except (ValueError, OverflowError, TypeError):
        return None
    if not has_year and default is None:
        dt = _infer_year(dt, reference)
    return dt.isoformat()


def parse_date_range(text: str | None, reference: date | None = None) -> tuple[str | None, str | None]:
    """'Jan 30 - Feb 1, 2027' of '15-17 March 2027' -> ('2027-01-30', '2027-02-01')."""
    if not text:
        return None, None
    raw = clean(text).replace("–", "-").replace("—", "-").replace(" to ", " - ")
    # "15-17 March 2027"
    m = re.match(rf"^(\d{{1,2}})\s*-\s*(\d{{1,2}})\s+((?:{MONTHS}).*)$", raw, re.I)
    if m:
        end = parse_date(f"{m.group(2)} {m.group(3)}", reference)
        start = parse_date(f"{m.group(1)} {m.group(3)}", reference)
        return start, end
    parts = [p.strip() for p in re.split(r"\s+-\s+|(?<=\d)-(?=[A-Za-z])", raw) if p.strip()]
    if len(parts) >= 2:
        end = parse_date(parts[-1], reference)
        if end:
            end_d = date.fromisoformat(end)
            start = parse_date(parts[0], reference, default=end_d) if re.search(r"\b\d{4}\b", parts[0]) is None else parse_date(parts[0], reference)
            # Alleen een dag ("15 - Jan 17")? dan maand van einddatum gebruiken
            if start and date.fromisoformat(start) > end_d:
                start = (date.fromisoformat(start).replace(year=end_d.year - 1)).isoformat()
            return start, end
    single = parse_date(raw, reference)
    return single, single


def find_dates(text: str, reference: date | None = None) -> list[str]:
    """Alle datums in een stuk tekst, in volgorde."""
    found = []
    for m in DATE_RE.finditer(text or ""):
        d = parse_date(m.group(0), reference)
        if d:
            found.append(d)
    return found


def days_between(today: date, iso: str | None) -> int | None:
    if not iso:
        return None
    try:
        return (date.fromisoformat(iso[:10]) - today).days
    except ValueError:
        return None


# ---------------------------------------------------------------------------
# Prijzen
# ---------------------------------------------------------------------------

CURRENCY_SYMBOLS = {"€": "EUR", "£": "GBP", "$": "USD", "kr": "SEK", "zł": "PLN", "chf": "CHF", "r$": "BRL"}
PRICE_RE = re.compile(
    r"(?P<pre>€|£|R\$|\$|EUR|GBP|USD|SEK|DKK|NOK|PLN|CHF|BRL)?\s?"
    r"(?P<amount>\d{1,4}(?:[.,]\d{2})?)"
    r"\s?(?P<post>€|£|EUR|GBP|USD|SEK|DKK|NOK|PLN|CHF|kr|zł|BRL)?",
    re.IGNORECASE,
)


def parse_price(text: str | None) -> tuple[float | None, str | None]:
    """'€ 45,00' -> (45.0, 'EUR'). Alleen bedragen met een valuta tellen mee."""
    if not text:
        return None, None
    for m in PRICE_RE.finditer(text):
        cur = m.group("pre") or m.group("post")
        if not cur:
            continue
        amount = float(m.group("amount").replace(",", "."))
        cur_l = cur.lower()
        currency = CURRENCY_SYMBOLS.get(cur_l, cur.upper())
        return amount, currency
    return None, None


# ---------------------------------------------------------------------------
# Gi / No-Gi
# ---------------------------------------------------------------------------

_NOGI_RE = re.compile(r"\bno[\s\-]?gi\b|\bnogi\b|\bsubmission only\b|\bgrappling\b(?!\s+industries)", re.I)
_GI_RE = re.compile(r"\bgi\b|\bkimono\b|\bkimonos\b", re.I)


def detect_style(*texts: str | None) -> str:
    """Bepaal gi / nogi / both / unknown uit één of meer stukken tekst."""
    text = " ".join(t for t in texts if t)
    has_nogi = bool(_NOGI_RE.search(text))
    without_nogi = re.sub(r"\bno[\s\-]?gi\b|\bnogi\b", " ", text, flags=re.I)
    has_gi = bool(_GI_RE.search(without_nogi))
    if re.search(r"\bgi\s*(?:&|and|\+|/|en)\s*no[\s\-]?gi\b", text, re.I):
        return "both"
    if has_gi and has_nogi:
        return "both"
    if has_nogi:
        return "nogi"
    if has_gi:
        return "gi"
    return "unknown"


# ---------------------------------------------------------------------------
# Land / stad / luchthaven
# ---------------------------------------------------------------------------

_ALL_COUNTRIES = {**config.EUROPE_COUNTRIES, **config.WORLD_COUNTRIES}


def normalize_country(text: str | None) -> tuple[str | None, str | None]:
    """'Portugal' / 'PT' / 'Lisbon, Portugal' -> ('PT', 'Portugal')."""
    if not text:
        return None, None
    raw = clean(text) or ""
    if len(raw) == 2 and raw.upper() in _ALL_COUNTRIES:
        code = raw.upper()
        return code, _ALL_COUNTRIES[code][0]
    if raw.upper() == "UK":
        return "GB", _ALL_COUNTRIES["GB"][0]
    low = raw.lower()
    candidates = [p.strip() for p in low.split(",")][::-1] + [low]
    for cand in candidates:
        for code, (nl_name, aliases) in _ALL_COUNTRIES.items():
            if cand == nl_name.lower() or cand in aliases:
                return code, nl_name
    # laatste redmiddel: alias ergens in de tekst
    for code, (nl_name, aliases) in _ALL_COUNTRIES.items():
        for alias in aliases:
            if len(alias) > 3 and re.search(rf"\b{re.escape(alias)}\b", low):
                return code, nl_name
    return None, None


def region_for(country_code: str | None) -> str | None:
    if not country_code:
        return None
    return "Europa" if country_code in config.EUROPE_COUNTRY_CODES else "Buiten Europa"


def airport_for(city: str | None) -> str | None:
    if not city:
        return None
    low = city.lower().strip()
    if low in config.CITY_AIRPORTS:
        return config.CITY_AIRPORTS[low]
    for name, iata in config.CITY_AIRPORTS.items():
        if re.search(rf"\b{re.escape(name)}\b", low):
            return iata
    return None


def split_location(text: str | None) -> tuple[str | None, str | None, str | None]:
    """'Lisbon, Portugal' -> (stad, landcode, landnaam)."""
    if not text:
        return None, None, None
    raw = clean(text)
    code, name = normalize_country(raw)
    parts = [p.strip() for p in raw.split(",") if p.strip()]
    city = parts[0] if parts else None
    if city and normalize_country(city)[0] and len(parts) == 1:
        city = None  # alleen een land opgegeven
    return city, code, name


# ---------------------------------------------------------------------------
# Deadlines & prijzen uit vrije tekst (heuristiek)
# ---------------------------------------------------------------------------

_EARLY_RE = re.compile(r"early[\s\-]?bird|early registration|first deadline|1st deadline|"
                       r"vroegboek|vroege inschrijving|frühbucher|pre[\s\-]?sale", re.I)
_REGULAR_RE = re.compile(r"\bregular\b|\bstandard\b|\bnormal\b|second deadline|2nd deadline|"
                         r"\bnormale?\b", re.I)
_LATE_RE = re.compile(r"\blate\b|last[\s\-]?minute|\blaat\b|third deadline|3rd deadline", re.I)
_FINAL_RE = re.compile(r"registration (?:closes|deadline|ends|end)|registration close|"
                       r"final deadline|last day to register|closing date|"
                       r"inschrijving sluit|deadline", re.I)


_CONTEXT_RE = re.compile(r"regist|fee|price|prijs|deadline|inschrijv|until|tot\b", re.I)


def _label_for(line: str) -> str | None:
    if _EARLY_RE.search(line):
        return "early_bird"
    if _LATE_RE.search(line) and _CONTEXT_RE.search(line):
        return "late"
    if _REGULAR_RE.search(line) and _CONTEXT_RE.search(line):
        return "regular"
    if _FINAL_RE.search(line):
        return "final"
    return None


def extract_deadlines(lines: list[str], reference: date | None = None) -> dict:
    """
    Probeert early bird / regular / late / definitieve deadline + prijzen te vinden
    in een lijst tekstregels. Dit is heuristiek: sites formuleren dit allemaal anders.
    Kijkt per regel naar de regel zelf plus de twee regels erna.
    """
    reg = copy.deepcopy(EMPTY_TOURNAMENT["registration"])
    steps: list[dict] = []
    labels = [_label_for(line) for line in lines]
    for i, line in enumerate(lines):
        label = labels[i]
        if not label:
            continue
        # Kijk naar de regel zelf + max. 2 volgende regels, maar stop bij een nieuw label.
        window_lines = [line]
        for j in range(i + 1, min(i + 3, len(lines))):
            if labels[j]:
                break
            window_lines.append(lines[j])
        window = " ".join(window_lines)
        dates = find_dates(window, reference)
        price, currency = parse_price(window)
        deadline = dates[0] if dates else None
        if label == "final":
            if deadline and not reg["final_deadline"]:
                reg["final_deadline"] = deadline
            continue
        bucket = reg[label]
        if deadline and not bucket["deadline"]:
            bucket["deadline"] = deadline
        if price is not None and bucket["price"] is None:
            bucket["price"], bucket["currency"] = price, currency
        if deadline or price is not None:
            steps.append({"label": label, "deadline": deadline, "price": price, "currency": currency})
    reg["price_steps"] = steps
    return reg


def finalize_registration(reg: dict) -> dict:
    """Vul ontbrekende definitieve deadline aan met de laatste bekende stap."""
    if not reg.get("final_deadline"):
        candidates = [reg[k]["deadline"] for k in ("late", "regular", "early_bird") if reg[k]["deadline"]]
        if candidates:
            reg["final_deadline"] = max(candidates)
    return reg


def registration_from_steps(steps: list[dict]) -> dict:
    """
    Zet een gesorteerde lijst prijsstappen [{deadline, price, currency, label?}]
    om naar early bird / regular / late. Eerste stap = early bird, laatste = definitief.
    """
    reg = copy.deepcopy(EMPTY_TOURNAMENT["registration"])
    steps = sorted([s for s in steps if s.get("deadline")], key=lambda s: s["deadline"])
    reg["price_steps"] = steps
    if not steps:
        return reg
    names = ["early_bird", "regular", "late"]
    if len(steps) == 1:
        mapping = {"regular": steps[0]}
    elif len(steps) == 2:
        mapping = {"early_bird": steps[0], "regular": steps[1]}
    else:
        mapping = {"early_bird": steps[0], "regular": steps[1], "late": steps[-1]}
    for name in names:
        if name in mapping:
            s = mapping[name]
            reg[name] = {"deadline": s.get("deadline"), "price": s.get("price"), "currency": s.get("currency")}
    reg["final_deadline"] = steps[-1]["deadline"]
    return reg


# ---------------------------------------------------------------------------
# JSON-LD & ingesloten JSON (werkt op veel moderne sites)
# ---------------------------------------------------------------------------


def jsonld_events(soup: BeautifulSoup) -> list[dict]:
    """Alle schema.org Event-objecten uit <script type="application/ld+json">."""
    events = []
    for tag in soup.find_all("script", type="application/ld+json"):
        try:
            data = json.loads(tag.string or tag.get_text() or "")
        except (json.JSONDecodeError, TypeError):
            continue
        for obj in walk_json(data):
            typ = obj.get("@type")
            types = typ if isinstance(typ, list) else [typ]
            if any(isinstance(x, str) and x.endswith("Event") for x in types):
                events.append(obj)
    return events


def walk_json(data: Any) -> Iterable[dict]:
    """Loop recursief door alle dicts in een JSON-structuur."""
    stack = [data]
    while stack:
        item = stack.pop()
        if isinstance(item, dict):
            yield item
            stack.extend(item.values())
        elif isinstance(item, list):
            stack.extend(item)


def embedded_json_blobs(html: str) -> list[Any]:
    """
    Zoekt JSON die in de HTML is ingebed: Next.js (__NEXT_DATA__), Inertia (data-page),
    Nuxt, `window.__X__ = {...}` en <script type="application/json">.
    """
    blobs: list[Any] = []
    soup = soup_of(html)
    for tag in soup.find_all("script"):
        typ = (tag.get("type") or "").lower()
        content = tag.string or ""
        if typ in ("application/json", "application/ld+json") or tag.get("id") == "__NEXT_DATA__":
            try:
                blobs.append(json.loads(content))
            except (json.JSONDecodeError, TypeError):
                pass
            continue
        for m in re.finditer(r"=\s*(\{.*?\}|\[.*?\])\s*;?\s*(?:\n|$)", content, re.S):
            try:
                blobs.append(json.loads(m.group(1)))
            except json.JSONDecodeError:
                pass
        for m in re.finditer(r"JSON\.parse\(\s*'(.*?)'\s*\)", content, re.S):
            try:
                blobs.append(json.loads(m.group(1).encode().decode("unicode_escape")))
            except (json.JSONDecodeError, UnicodeDecodeError):
                pass
    for tag in soup.find_all(attrs={"data-page": True}):
        try:
            blobs.append(json.loads(tag["data-page"]))
        except (json.JSONDecodeError, TypeError):
            pass
    return blobs


def first_text(node, selectors: list[str]) -> str | None:
    """Eerste niet-lege tekst van een lijst CSS-selectors (fallback-ketting)."""
    for sel in selectors:
        found = node.select_one(sel)
        if found:
            text = clean(found.get_text(" "))
            if text:
                return text
    return None


def contains_keyword(text: str | None, keywords: list[str]) -> bool:
    low = (text or "").lower()
    return any(k in low for k in keywords)
