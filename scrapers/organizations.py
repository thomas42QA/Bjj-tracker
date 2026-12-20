"""
Organisaties: wie organiseert een toernooi, en wat voor type event is het?

`source` (in een toernooi) = waar de data vandaan komt (ibjjf, ajp, smoothcomp, manual).
`organization`             = wie het toernooi organiseert (IBJJF, AJP, ADCC, Overig).

Een nieuwe organisatie toevoegen (bv. "NAGA" of "Grappling Industries"):
  1. Voeg een regel toe aan ORGANIZATIONS hieronder.
  2. Voeg eventueel eventtypes toe aan EVENT_TYPES.
  3. Voeg in index.html de naam toe aan ORG_ORDER.
"""
from __future__ import annotations

import re

IBJJF = "IBJJF"
AJP = "AJP"
ADCC = "ADCC"
CBJJE = "CBJJE"
OTHER = "Overig"

ORG_ORDER = [IBJJF, AJP, ADCC, CBJJE, OTHER]

# Herkenning op basis van titel en URL (voor platforms met events van meerdere organisaties,
# zoals Smoothcomp). Volgorde telt: de eerste match wint.
#   title_re   : regex op de titel
#   host_re    : regex op de host van de event-URL (bv. adcc.smoothcomp.com)
#   exclude_re : titels die op een andere organisatie lijken maar het niet zijn
ORGANIZATIONS = [
    {
        "name": ADCC,
        "title_re": re.compile(r"\badcc\b", re.I),
        "host_re": re.compile(r"^adcc[\w\-]*\.", re.I),
        # "(REGLAS IBJJF & ADCC)" = toernooi met ADCC-regels, niet van ADCC zelf
        "exclude_re": re.compile(r"\b(?:rules?|reglas|regras|regeln|regles|règles)\b[^|]*\badcc\b|\badcc\b[^|]*\b(?:rules?|reglas|regras)\b", re.I),
    },
    {
        "name": AJP,
        "title_re": re.compile(r"\bajp\b|abu dhabi (?:grand slam|world professional|kings)", re.I),
        "host_re": re.compile(r"(^|\.)ajptour\.com$|^ajp\.", re.I),
        "exclude_re": None,
    },
    {
        # Confederação Brasileira de Jiu-Jitsu Esportivo; internationaal ook als IFBJJS / bjj.international
        "name": CBJJE,
        "title_re": re.compile(r"\bcbjje\b|\bifbjjs\b", re.I),
        "host_re": re.compile(r"(^|\.)(?:event)?cbjje\.com\.br$|^bjjsport\.smoothcomp\.com$", re.I),
        "exclude_re": None,
    },
    {
        "name": IBJJF,
        "title_re": re.compile(r"\bibjjf\b", re.I),
        "host_re": re.compile(r"(^|\.)ibjjf\.com$", re.I),
        "exclude_re": re.compile(r"\b(?:rules?|reglas|regras)\b", re.I),
    },
]

# Eventtype per organisatie: (regex op titel, label). Eerste match wint.
EVENT_TYPES = {
    IBJJF: [
        (r"\bworld master|master international|masters? only", "Masters"),
        (r"\bworld\b", "World Championship"),
        (r"\bpan\b|pan-?american|\bpans\b", "Pan Championship"),
        (r"european|asian|south american|continental", "Continental"),
        (r"brasileiro|\bnationals?\b", "National"),
        (r"grand slam", "Grand Slam"),
        (r"international open", "International Open"),
        (r"\bopen\b", "Open"),
    ],
    AJP: [
        (r"grand slam", "Grand Slam"),
        (r"world pro|world professional|world championship", "World Pro"),
        (r"continental", "Continental"),
        (r"regional", "Regional"),
        (r"\bnational\b", "National"),
        (r"festival", "Festival"),
        (r"international", "International"),
    ],
    ADCC: [
        (r"world championship|\bworlds\b", "World Championship"),
        (r"\btrials?\b", "Trials"),
        (r"\bnationals?\b", "Nationals"),
        (r"\bopen\b", "Open"),
        (r"championship|cup", "Championship"),
    ],
    CBJJE: [
        (r"\bmundial\b|world", "World Championship"),
        (r"europe|european|europeu", "Continental"),
        (r"brasileiro|brazilian national", "National"),
        (r"\bpaulista\b|\bestadual\b|state", "State"),
        (r"\bta[çc]a\b|\bcopa\b|\bcup\b", "Cup"),
        (r"\bopen\b|\baberto\b", "Open"),
    ],
    OTHER: [],
}


def _host(url: str | None) -> str:
    m = re.match(r"https?://([^/]+)", url or "", re.I)
    return m.group(1).lower() if m else ""


def classify(title: str | None, url: str | None = None, default: str = OTHER) -> str:
    """Bepaal de organisatie van een toernooi op basis van titel en URL."""
    title = title or ""
    host = _host(url)
    for org in ORGANIZATIONS:
        if org["exclude_re"] and org["exclude_re"].search(title) and not org["host_re"].search(host):
            continue
        if org["title_re"].search(title) or org["host_re"].search(host):
            return org["name"]
    return default


def event_type(organization: str | None, title: str | None, hint: str | None = None) -> str | None:
    """Eventtype ('Grand Slam', 'Open', ...). `hint` = type dat de bron zelf meegeeft."""
    if hint:
        hint = re.sub(r"\[[^\]]*\]\s*", "", hint).strip()  # IBJJF: "[city name] International Open Kids"
        if hint:
            return hint
    for pattern, label in EVENT_TYPES.get(organization or OTHER, []):
        if re.search(pattern, title or "", re.I):
            return label
    return None
