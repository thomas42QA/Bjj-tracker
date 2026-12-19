"""
Handmatige bron: data/manual_tournaments.json

Handig voor toernooien van sites zonder scraper (lokale opens, AJP, Grappling
Industries, ...) of als een scraper tijdelijk stuk is. Vul alleen de velden in
die je weet; de rest wordt automatisch aangevuld. Zie het voorbeeld in dat bestand.
Items met "example": true worden genegeerd.
"""
from __future__ import annotations

import json
import logging
import re
from pathlib import Path

from scrapers import base, organizations

log = logging.getLogger("radar.manual")

SOURCE = "manual"
MANUAL_FILE = Path(__file__).resolve().parent.parent / "data" / "manual_tournaments.json"


def _slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")[:60]


def scrape(session=None) -> list[dict]:
    if not MANUAL_FILE.exists():
        return []
    items = json.loads(MANUAL_FILE.read_text(encoding="utf-8"))
    if isinstance(items, dict):
        items = items.get("tournaments", [])
    results = []
    for item in items:
        if item.get("example"):
            continue
        name = item.get("name")
        if not name or not item.get("start_date"):
            log.warning("Handmatig toernooi zonder name/start_date overgeslagen: %s", item)
            continue
        source_id = item.get("source_id") or f"{_slug(name)}-{item['start_date']}"
        fields = {k: v for k, v in item.items() if k not in ("name", "url", "source", "source_id", "id")}
        code, country = base.normalize_country(item.get("country_code") or item.get("country"))
        fields.setdefault("organizer", item.get("organizer") or "Handmatig")
        org = item.get("organization") or organizations.classify(name, item.get("url"))
        fields["organization"] = org
        fields.setdefault("event_type", organizations.event_type(org, name))
        fields["country_code"], fields["country"] = code, country
        if not item.get("style"):
            fields["style"] = base.detect_style(name)
        t = base.make_tournament(SOURCE, source_id, name, item.get("url"), **fields)
        t["registration"] = base.finalize_registration(t["registration"])
        results.append(t)
    return results
