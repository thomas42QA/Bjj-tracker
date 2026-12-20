#!/usr/bin/env python3
"""
Draait alle scrapers, voegt de resultaten samen met de bestaande data en schrijft
data/tournaments.json.

Gebruik:
    python run_all.py                    # alle ingeschakelde bronnen
    python run_all.py --only ibjjf       # één bron
    python run_all.py --dry-run          # niets wegschrijven, alleen tonen

Robuustheid:
  * Elke bron draait in een eigen try/except. Faalt een site, dan blijven de
    vorige toernooien van die bron staan en draaien de andere bronnen gewoon door.
  * Levert een bron ineens 0 toernooien op terwijl er eerder wel waren, dan
    behandelen we dat als storing (site veranderd?) en houden we de oude data vast.
  * `first_seen` wordt onthouden (ook als een toernooi even verdwijnt), zodat
    alleen echt nieuwe toernooien als NIEUW worden gemarkeerd.
"""
from __future__ import annotations

import argparse
import json
import logging
import sys
import traceback
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import config
import flight_checker
from scrapers import SCRAPERS, base, organizations

ROOT = Path(__file__).resolve().parent
DATA_FILE = ROOT / "data" / "tournaments.json"
OVERRIDES_FILE = ROOT / "data" / "price_overrides.json"
SCHEMA_VERSION = 1

log = logging.getLogger("radar")


# ---------------------------------------------------------------------------
# Laden / opslaan
# ---------------------------------------------------------------------------


def load_existing(path: Path = DATA_FILE) -> dict:
    if not path.exists():
        return {"tournaments": [], "meta": {}}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        log.error("Bestaande %s is geen geldige JSON – begin opnieuw", path)
        return {"tournaments": [], "meta": {}}
    if isinstance(data, list):  # heel oud formaat
        data = {"tournaments": data, "meta": {}}
    data.setdefault("tournaments", [])
    data.setdefault("meta", {})
    return data


def save(data: dict, path: Path = DATA_FILE) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    tmp.replace(path)  # atomair: nooit een half geschreven bestand


# ---------------------------------------------------------------------------
# Scrapers draaien
# ---------------------------------------------------------------------------


def run_scrapers(only: list[str] | None = None) -> tuple[dict[str, list[dict]], dict[str, dict]]:
    session = base.make_session()
    results: dict[str, list[dict]] = {}
    statuses: dict[str, dict] = {}
    for name, func in SCRAPERS.items():
        if only and name not in only:
            continue
        if not only and not config.ENABLED_SOURCES.get(name, False):
            continue
        started = datetime.now(timezone.utc)
        log.info("=== Bron: %s ===", name)
        try:
            items = func(session)
            results[name] = items
            statuses[name] = {"status": "ok", "count": len(items), "error": None}
            log.info("%s: %s toernooien", name, len(items))
        except Exception as exc:  # noqa: BLE001 – één falende site mag de rest niet blokkeren
            log.error("%s FAALDE: %s", name, exc)
            log.debug(traceback.format_exc())
            statuses[name] = {"status": "error", "count": 0, "error": f"{type(exc).__name__}: {exc}"[:500]}
        statuses[name]["duration_s"] = round((datetime.now(timezone.utc) - started).total_seconds(), 1)
    return results, statuses


# ---------------------------------------------------------------------------
# Samenvoegen
# ---------------------------------------------------------------------------


def enrich_static(t: dict) -> dict:
    """Velden die we uit andere velden kunnen afleiden."""
    t = base.normalize_tournament(t)
    if not t["country_code"] and t["country"]:
        t["country_code"], t["country"] = base.normalize_country(t["country"])
    elif t["country_code"] and not t["country"]:
        t["country_code"], t["country"] = base.normalize_country(t["country_code"])
    t["region"] = t["region"] or base.region_for(t["country_code"])
    if not t.get("organization"):  # oudere data van vóór het organization-veld
        t["organization"] = organizations.IBJJF if t["source"] == "ibjjf" else organizations.classify(t["name"], t["url"])
    if not t.get("event_type"):
        t["event_type"] = organizations.event_type(t["organization"], t["name"])
    t["nearest_airport"] = t["nearest_airport"] or base.airport_for(t["city"])
    if t["style"] not in base.STYLE_VALUES:
        t["style"] = "unknown"
    if t["region"] == "Europa" and "europe" not in t["tags"]:
        t["tags"] = t["tags"] + ["europe"]
    return t


def merge(previous: dict, fresh: dict[str, list[dict]], statuses: dict[str, dict], today: date) -> list[dict]:
    """Combineer nieuwe resultaten met de vorige run."""
    today_s = today.isoformat()
    old_by_id = {t["id"]: t for t in previous.get("tournaments", []) if t.get("id")}
    first_seen_index: dict[str, str] = dict(previous.get("meta", {}).get("first_seen_index", {}))
    for t in old_by_id.values():
        if t.get("first_seen"):
            first_seen_index.setdefault(t["id"], t["first_seen"])

    prev_sources = previous.get("meta", {}).get("sources", {})
    merged: dict[str, dict] = {}
    for source, items in fresh.items():
        # Eerste geslaagde run van een bron = basisimport: niet alles als NIEUW markeren.
        initial_import = not (prev_sources.get(source) or {}).get("last_success") and not any(
            t.get("source") == source for t in old_by_id.values())
        old_count = sum(1 for t in old_by_id.values() if t.get("source") == source)
        if not items and old_count:
            log.warning("%s gaf 0 resultaten (eerder %s) – oude data blijft staan", source, old_count)
            statuses[source].update(status="warning", error="0 resultaten; vorige data behouden")
            continue
        for t in items:
            t = enrich_static(t)
            old = old_by_id.get(t["id"])
            t["first_seen"] = first_seen_index.get(t["id"]) or today_s
            t["seeded"] = bool(old.get("seeded")) if old else initial_import
            t["last_seen"] = today_s
            if old:
                # Info die eerder wél gevonden is niet kwijtraken door een haperende detailpagina.
                for key in ("start_date", "end_date", "city", "country", "country_code", "venue", "nearest_airport"):
                    if not t.get(key) and old.get(key):
                        t[key] = old[key]
                if t["style"] == "unknown" and old.get("style"):
                    t["style"] = old["style"]
                old_reg, new_reg = old.get("registration") or {}, t["registration"]
                if old_reg.get("manual_override"):
                    old_reg = {}  # handmatige prijzen komen elke run opnieuw uit price_overrides.json
                for step in ("early_bird", "regular", "late"):
                    if not new_reg[step].get("deadline") and (old_reg.get(step) or {}).get("deadline"):
                        new_reg[step] = old_reg[step]
                if not new_reg.get("final_deadline") and old_reg.get("final_deadline"):
                    new_reg["final_deadline"] = old_reg["final_deadline"]
                t["flight_lookup"] = old.get("flight_lookup") or {}
            merged[t["id"]] = t

    # Oude toernooien die nu niet terugkwamen
    grace_limit = (today - timedelta(days=config.REMOVED_GRACE_DAYS)).isoformat()
    for tid, old in old_by_id.items():
        if tid in merged:
            continue
        source = old.get("source")
        source_failed = source not in fresh or statuses.get(source, {}).get("status") != "ok"
        if source_failed or (old.get("last_seen") or today_s) >= grace_limit:
            merged[tid] = enrich_static(old)

    # Afgelopen toernooien weggooien
    cutoff = (today - timedelta(days=config.KEEP_PAST_DAYS)).isoformat()
    result = [t for t in merged.values()
              if not (t.get("end_date") or t.get("start_date")) or (t.get("end_date") or t.get("start_date")) >= cutoff]

    # first_seen-geheugen bijwerken en opschonen
    memory_cutoff = (today - timedelta(days=config.FIRST_SEEN_MEMORY_DAYS)).isoformat()
    for t in result:
        first_seen_index[t["id"]] = t["first_seen"]
    previous.setdefault("meta", {})["first_seen_index"] = {
        k: v for k, v in first_seen_index.items() if v >= memory_cutoff
    }
    return result


def load_price_overrides(path: Path = OVERRIDES_FILE) -> dict[str, dict]:
    """Handmatig ingevulde prijzen/deadlines (data/price_overrides.json), per toernooi-id."""
    if not path.exists():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        log.error("%s is geen geldige JSON (%s) – handmatige prijzen overgeslagen", path.name, exc)
        return {}
    return data.get("overrides", data) if isinstance(data, dict) else {}


def apply_price_overrides(tournaments: list[dict], overrides: dict[str, dict]) -> int:
    """Leg handmatige prijzen over de automatische data. Geeft het aantal toegepaste overrides."""
    by_id = {t["id"]: t for t in tournaments}
    applied = 0
    for tid, ovr in overrides.items():
        if tid.startswith("_") or not isinstance(ovr, dict):
            continue
        t = by_id.get(tid)
        if not t:
            log.info("Handmatige prijs voor %s: toernooi niet (meer) gevonden", tid)
            continue
        reg = t["registration"]
        currency = ovr.get("currency")
        for step in ("early_bird", "regular", "late"):
            val = ovr.get(step)
            if isinstance(val, dict) and (val.get("deadline") or val.get("price") is not None):
                reg[step] = {"deadline": val.get("deadline"), "price": val.get("price"),
                             "currency": val.get("currency") or currency or reg[step].get("currency")}
        if ovr.get("final_deadline"):
            reg["final_deadline"] = ovr["final_deadline"]
        base.finalize_registration(reg)
        reg["manual_override"] = True
        reg["status"] = "unknown"  # opnieuw bepalen in compute_derived
        applied += 1
    return applied


def compute_derived(t: dict, today: date) -> dict:
    """Dagen-tot-deadline, NIEUW-label en waarschuwingsvlaggen."""
    reg = t["registration"]
    t["days_until_start"] = base.days_between(today, t.get("start_date"))
    t["days_until_early_bird"] = base.days_between(today, reg["early_bird"].get("deadline"))
    t["days_until_final_deadline"] = base.days_between(today, reg.get("final_deadline"))

    first_seen_days = base.days_between(today, t.get("first_seen"))
    t["is_new"] = (not t.get("seeded")) and first_seen_days is not None and -first_seen_days < config.NEW_DAYS

    eb, fd = t["days_until_early_bird"], t["days_until_final_deadline"]
    t["flags"] = {
        "early_bird_closing_soon": eb is not None and 0 <= eb <= config.EARLY_BIRD_WARNING_DAYS,
        "registration_closing_soon": fd is not None and 0 <= fd <= config.REGISTRATION_WARNING_DAYS,
        "early_bird_expired": eb is not None and eb < 0,
        "registration_closed": fd is not None and fd < 0,
    }
    if reg.get("status") in (None, "unknown"):
        if fd is not None:
            reg["status"] = "closed" if fd < 0 else "open"
    return t


def build_output(previous: dict, tournaments: list[dict], statuses: dict[str, dict], today: date) -> dict:
    tournaments.sort(key=lambda t: (t.get("start_date") or "9999", t.get("name") or ""))
    prev_sources = previous.get("meta", {}).get("sources", {})
    sources = {**prev_sources}
    now = datetime.now(timezone.utc).isoformat(timespec="seconds")
    for name, st in statuses.items():
        sources[name] = {**st, "checked_at": now,
                         "last_success": now if st["status"] == "ok" else (prev_sources.get(name) or {}).get("last_success")}
    return {
        "meta": {
            "schema_version": SCHEMA_VERSION,
            "generated_at": now,
            "generated_for_date": today.isoformat(),
            "count": len(tournaments),
            "settings": {
                "new_days": config.NEW_DAYS,
                "early_bird_warning_days": config.EARLY_BIRD_WARNING_DAYS,
                "registration_warning_days": config.REGISTRATION_WARNING_DAYS,
                "home_airports": config.HOME_AIRPORTS,
            },
            "sources": sources,
            "organizations": organizations.ORG_ORDER,
            "first_seen_index": previous.get("meta", {}).get("first_seen_index", {}),
        },
        "tournaments": tournaments,
    }


# ---------------------------------------------------------------------------
# main
# ---------------------------------------------------------------------------


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="BJJ-toernooiradar bijwerken")
    parser.add_argument("--only", nargs="+", help="alleen deze bron(nen), bv. --only ibjjf")
    parser.add_argument("--dry-run", action="store_true", help="niet wegschrijven")
    parser.add_argument("--verbose", "-v", action="store_true")
    parser.add_argument("--seed", action="store_true",
                        help="nieuw gevonden toernooien NIET als NIEUW markeren (handig na het toevoegen van een bron of filter)")
    args = parser.parse_args(argv)

    logging.basicConfig(level=logging.DEBUG if args.verbose else logging.INFO,
                        format="%(asctime)s %(levelname)-7s %(name)s: %(message)s")
    logging.getLogger("urllib3").setLevel(logging.WARNING)

    today = base.today_local()
    previous = load_existing()
    fresh, statuses = run_scrapers(args.only)
    tournaments = merge(previous, fresh, statuses, today)
    if args.seed:
        for t in tournaments:
            if t["first_seen"] == today.isoformat():
                t["seeded"] = True
    applied = apply_price_overrides(tournaments, load_price_overrides())
    if applied:
        log.info("Handmatige prijzen toegepast op %s toernooien", applied)
    tournaments = [compute_derived(t, today) for t in tournaments]
    flight_checker.enrich_all(tournaments, today)
    output = build_output(previous, tournaments, statuses, today)

    new_count = sum(t["is_new"] for t in tournaments)
    log.info("Klaar: %s toernooien (%s nieuw). Bronnen: %s", len(tournaments), new_count,
             ", ".join(f"{k}={v['status']}({v['count']})" for k, v in statuses.items()))
    if args.dry_run:
        for t in tournaments[:25]:
            print(f"{t['start_date']}  {t['source']:<10} {t['country_code'] or '??'}  {t['name']}")
        return 0
    save(output)
    log.info("Opgeslagen in %s", DATA_FILE.relative_to(ROOT))
    # Altijd 0: een falende bron is geen reden om de hele workflow rood te maken.
    return 0


if __name__ == "__main__":
    sys.exit(main())
