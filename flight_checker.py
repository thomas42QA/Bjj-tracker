"""
Vluchtprijzen – VOORBEREID, NOG NIET ACTIEF.

Nu doet deze module alleen dit: per toernooi een nette `flight_lookup`-sectie
klaarzetten (bestemmingsluchthaven, vertrekluchthavens, reisdatums en een
handige zoeklink), met status "not_configured". De website toont daardoor al
een blok "Vluchten (binnenkort)".

Datamodel van `flight_lookup` (per toernooi):
{
  "status": "not_configured" | "not_needed" | "no_airport" | "ok" | "error",
  "destination_airport": "LIS",
  "origin_airports": ["AMS", "EIN"],
  "depart_date": "2027-01-19",      # dag voor het toernooi
  "return_date": "2027-01-21",      # dag na het toernooi
  "quotes": [                       # later gevuld door een provider
     {"origin": "AMS", "price": 129.0, "currency": "EUR", "airline": "TP",
      "checked_at": "2027-01-01", "deeplink": "https://..."}
  ],
  "cheapest": null,                 # goedkoopste quote (kopie uit quotes)
  "search_links": {"AMS": "https://www.google.com/travel/flights?q=..."},
  "provider": null,
  "last_checked": null,
  "note": "..."
}

TODO – zo bouw je dit later uit:
  1. Kies een provider met een (gratis) API, bijvoorbeeld een vlucht-API met
     self-service sleutel, of een zoek-API die Google Flights-resultaten teruggeeft.
     Check de actuele voorwaarden en limieten; die veranderen regelmatig.
  2. Zet de API-sleutel als GitHub Secret (Settings -> Secrets and variables ->
     Actions -> New repository secret), bv. FLIGHT_API_KEY.
  3. Geef de secret door in .github/workflows/update.yml (staat al als commentaar klaar)
     en zet FLIGHT_PROVIDER=<naam>.
  4. Maak een subclass van `FlightProvider` en implementeer `search()`.
  5. Registreer hem in `PROVIDERS` hieronder.
  6. Beperk het aantal zoekopdrachten (MAX_LOOKUPS_PER_RUN) en hergebruik
     quotes die jonger zijn dan CACHE_DAYS, zodat je binnen gratis limieten blijft.
"""
from __future__ import annotations

import logging
import os
from dataclasses import asdict, dataclass
from datetime import date, timedelta
from urllib.parse import quote_plus

import config

log = logging.getLogger("radar.flights")

MAX_LOOKUPS_PER_RUN = 20   # TODO: afstemmen op de limiet van je provider
CACHE_DAYS = 3             # TODO: hoe lang een opgehaalde prijs geldig blijft


@dataclass
class FlightQuote:
    origin: str
    destination: str
    depart_date: str
    return_date: str | None
    price: float
    currency: str = "EUR"
    airline: str | None = None
    deeplink: str | None = None
    checked_at: str | None = None


class FlightProvider:
    """Basisklasse. Een echte provider implementeert `search`."""

    name = "base"

    def search(self, origin: str, destination: str, depart: str, ret: str | None) -> FlightQuote | None:
        raise NotImplementedError


class NotConfiguredProvider(FlightProvider):
    name = "not_configured"

    def search(self, origin, destination, depart, ret):
        return None


# TODO: voorbeeld van een echte provider
# class MyApiProvider(FlightProvider):
#     name = "myapi"
#     def __init__(self):
#         self.key = os.environ["FLIGHT_API_KEY"]
#     def search(self, origin, destination, depart, ret):
#         resp = requests.get("https://api.example.com/search", params={...},
#                             headers={"Authorization": f"Bearer {self.key}"}, timeout=30)
#         resp.raise_for_status()
#         best = min(resp.json()["data"], key=lambda o: o["price"])
#         return FlightQuote(origin, destination, depart, ret, float(best["price"]), "EUR",
#                            checked_at=date.today().isoformat())

PROVIDERS: dict[str, type[FlightProvider]] = {
    "not_configured": NotConfiguredProvider,
    # "myapi": MyApiProvider,
}


def get_provider() -> FlightProvider:
    name = os.environ.get("FLIGHT_PROVIDER", "not_configured")
    cls = PROVIDERS.get(name, NotConfiguredProvider)
    return cls()


def google_flights_link(origin: str, destination: str, depart: str, ret: str | None) -> str:
    """Handmatige zoeklink (geen API nodig) zodat je nu al snel kunt kijken."""
    q = f"Flights from {origin} to {destination} on {depart}"
    if ret:
        q += f" returning {ret}"
    return "https://www.google.com/travel/flights?q=" + quote_plus(q)


def build_lookup(t: dict, previous: dict | None = None) -> dict:
    """Maak/actualiseer de flight_lookup-sectie voor één toernooi."""
    previous = previous or {}
    dest = t.get("nearest_airport")
    origins = list(config.HOME_AIRPORTS)
    depart = ret = None
    if t.get("start_date"):
        depart = (date.fromisoformat(t["start_date"]) - timedelta(days=1)).isoformat()
        end = t.get("end_date") or t["start_date"]
        ret = (date.fromisoformat(end) + timedelta(days=1)).isoformat()

    if t.get("country_code") in config.NO_FLIGHT_COUNTRIES:
        status, note = "not_needed", "Bereikbaar met auto/trein"
    elif not dest:
        status, note = "no_airport", "Luchthaven onbekend – voeg de stad toe aan CITY_AIRPORTS in config.py"
    else:
        status, note = "not_configured", "Vluchtprijzen nog niet ingesteld (zie flight_checker.py)"

    links = {}
    if dest and depart and status != "not_needed":
        links = {o: google_flights_link(o, dest, depart, ret) for o in origins if o != dest}

    return {
        "status": previous.get("status") if previous.get("status") in ("ok",) else status,
        "destination_airport": dest,
        "origin_airports": origins,
        "depart_date": depart,
        "return_date": ret,
        "quotes": previous.get("quotes", []),
        "cheapest": previous.get("cheapest"),
        "search_links": links,
        "provider": previous.get("provider"),
        "last_checked": previous.get("last_checked"),
        "note": note,
    }


def enrich_all(tournaments: list[dict], today: date | None = None) -> None:
    """Vult `flight_lookup` voor alle toernooien. Haalt (nog) geen echte prijzen op."""
    provider = get_provider()
    lookups_done = 0
    for t in tournaments:
        t["flight_lookup"] = build_lookup(t, t.get("flight_lookup"))
        fl = t["flight_lookup"]
        if isinstance(provider, NotConfiguredProvider) or fl["status"] in ("not_needed", "no_airport"):
            continue
        if lookups_done >= MAX_LOOKUPS_PER_RUN:
            break
        # TODO: cache-check op fl["last_checked"] + CACHE_DAYS
        quotes = []
        for origin in fl["origin_airports"]:
            try:
                q = provider.search(origin, fl["destination_airport"], fl["depart_date"], fl["return_date"])
                lookups_done += 1
            except Exception as exc:  # noqa: BLE001
                log.warning("Vluchtcheck %s->%s faalde: %s", origin, fl["destination_airport"], exc)
                fl["status"] = "error"
                continue
            if q:
                quotes.append(asdict(q))
        if quotes:
            fl["quotes"] = quotes
            fl["cheapest"] = min(quotes, key=lambda q: q["price"])
            fl["status"] = "ok"
            fl["provider"] = provider.name
            fl["last_checked"] = (today or date.today()).isoformat()
