# 🥋 BJJ Toernooiradar

Persoonlijke radar voor BJJ- en grapplingtoernooien: **Smoothcomp (Nederland + Europa)** en
**alle IBJJF-toernooien**. Wordt elke dag automatisch bijgewerkt via GitHub Actions en
gratis gehost op GitHub Pages.

- 🆕 **NIEUW**-label voor toernooien die in de afgelopen 7 dagen voor het eerst zijn gezien
- ⏰ **Early bird loopt bijna af** en 🚨 **Inschrijving sluit bijna**, met aantal dagen
- Filters op bron, land, Gi/No-Gi, status (+ alleen Europa)
- ✈️ Gereserveerde plek voor vluchtprijzen (nu: handmatige zoeklinks vanaf AMS/EIN)

---

## 1. Map- en bestandsstructuur

```
bjj-tracker/
├── .github/workflows/update.yml   # dagelijkse GitHub Action: scrapen → committen → website publiceren
├── scrapers/
│   ├── __init__.py                # register van alle bronnen (hier voeg je een nieuwe toe)
│   ├── base.py                    # gedeelde helpers: HTTP, datums, prijzen, landen, Gi/No-Gi, deadlines
│   ├── smoothcomp.py              # Smoothcomp (NL + Europa)
│   ├── ibjjf.py                   # IBJJF-kalender (wereldwijd, met label Europa/major)
│   ├── manual.py                  # handmatige toernooien uit data/manual_tournaments.json
│   └── _template.py               # sjabloon voor een nieuwe bron (AJP, Grappling Industries, ...)
├── data/
│   ├── tournaments.json           # de output (wordt automatisch bijgewerkt)
│   └── manual_tournaments.json    # zelf toernooien toevoegen
├── tests/test_core.py             # offline tests (draaien ook in de Action)
├── config.py                      # al je instellingen: landen, waarschuwingsdagen, thuisluchthavens
├── run_all.py                     # draait alle scrapers en voegt alles samen
├── flight_checker.py              # vluchtmodule (voorbereid, nog niet actief)
├── index.html                     # de website (Tailwind via CDN + vanilla JS)
├── requirements.txt
└── .nojekyll                      # zorgt dat GitHub Pages de bestanden ongewijzigd serveert
```

## 2. Hoe het werkt

1. `run_all.py` draait elke bron uit `scrapers/__init__.py` **los** in een eigen `try/except`.
   - Faalt een site? Dan blijven de vorige toernooien van die bron gewoon staan en draaien de
     andere bronnen door. In de kop van de website zie je per bron `ok`, `warning` of `error`.
   - Geeft een bron ineens **0** resultaten terwijl er eerst wel waren, dan wordt dat als storing
     gezien en blijft de oude data staan.
2. Elk toernooi krijgt een vaste `id` (`bron:bron-id`). Bij een nieuwe `id` wordt `first_seen`
   op vandaag gezet. Dat wordt een jaar onthouden, dus een toernooi dat even verdwijnt komt
   niet opnieuw als NIEUW binnen.
3. Daarna worden `days_until_early_bird`, `days_until_final_deadline`, `is_new` en de `flags`
   berekend. De website rekent de dagen **opnieuw uit in je browser**, zodat ze ook kloppen als
   de data een dag oud is.
4. `flight_checker.py` zet per toernooi de `flight_lookup`-sectie klaar.

### Datamodel (één toernooi in `data/tournaments.json`)

```jsonc
{
  "id": "ibjjf:european-championship-2027",
  "source": "ibjjf", "organizer": "IBJJF",
  "name": "European IBJJF Jiu-Jitsu Championship 2027",
  "url": "https://ibjjf.com/events/european-championship-2027",
  "start_date": "2027-01-21", "end_date": "2027-01-25",
  "city": "Lisbon", "country": "Portugal", "country_code": "PT",
  "venue": null, "region": "Europa", "nearest_airport": "LIS",
  "style": "gi",                       // gi | nogi | both | unknown
  "tags": ["major", "europe"],
  "registration": {
    "early_bird": { "deadline": "2026-12-18", "price": 130, "currency": "EUR" },
    "regular":    { "deadline": "2027-01-05", "price": 160, "currency": "EUR" },
    "late":       { "deadline": null, "price": null, "currency": null },
    "final_deadline": "2027-01-08",    // definitieve inschrijfdeadline
    "price_steps": [ ... ],            // alle gevonden prijsstappen
    "status": "open"                   // open | closed | not_open_yet | unknown
  },
  "first_seen": "2026-12-11", "last_seen": "2026-12-11", "is_new": true,
  "days_until_start": 41, "days_until_early_bird": 7, "days_until_final_deadline": 28,
  "flags": {
    "early_bird_closing_soon": true, "registration_closing_soon": false,
    "early_bird_expired": false, "registration_closed": false
  },
  "flight_lookup": {
    "status": "not_configured",        // not_configured | not_needed | no_airport | ok | error
    "destination_airport": "LIS", "origin_airports": ["AMS", "EIN"],
    "depart_date": "2027-01-20", "return_date": "2027-01-26",
    "quotes": [], "cheapest": null,
    "search_links": { "AMS": "https://www.google.com/travel/flights?q=...", "EIN": "..." },
    "provider": null, "last_checked": null, "note": "..."
  }
}
```

## 3. Eerlijk over de scrapers ⚠️

Ik kon Smoothcomp en IBJJF **niet live testen** vanuit de omgeving waarin dit is gebouwd. De
parse-logica is getest met **nagemaakte** HTML (`tests/test_core.py`). Reken erop dat je na de
eerste echte run misschien een selector moet bijstellen:

| Bron | Hoe de site werkt | Wat de scraper doet | Als het misgaat |
|---|---|---|---|
| **Smoothcomp** | Laravel/JS-site; de lijst kan deels via JavaScript laden. Geen officiële publieke API. | 1) ingesloten JSON (`data-page`, `__NEXT_DATA__`, `window.x=`), 2) links naar `/event/<id>`, 3) per event de detailpagina (JSON-LD + tekstherkenning) | Log toont `Smoothcomp: 0 events in lijst`. Zoek in je browser via DevTools → Network → Fetch/XHR het JSON-verzoek met events en zet die URL in `JSON_ENDPOINTS` in `smoothcomp.py`. |
| **IBJJF** | Kalender grotendeels server-side HTML; datums **zonder jaartal**. | Links naar `/events/<slug>` + CSS-selector-fallbacks; jaartal wordt slim aangevuld; detailpagina voor deadlines. | Log toont `IBJJF: 0 events`. Inspecteer een toernooi op de kalender en zet de juiste class vooraan in `NAME_SELECTORS` / `DATE_SELECTORS` / `LOCAL_SELECTORS`. |

- **Deadlines en prijzen** worden herkend via tekstpatronen (`Early bird`, `Regular`, `Late`,
  `Registration closes`, …) in `base.extract_deadlines`. Dat is heuristiek: niet elk toernooi zal
  alles opleveren. Op de website staat dan "Deadlines/prijzen niet automatisch gevonden".
- Als een site Cloudflare/botbescherming aanzet (HTTP 403), helpt een andere User-Agent meestal
  niet. Dan blijft de oude data staan en kun je toernooien tijdelijk in
  `data/manual_tournaments.json` zetten.
- Scrape netjes: 1× per dag, met pauzes tussen verzoeken (`REQUEST_DELAY_SECONDS`). Lees de
  voorwaarden van de sites; dit is bedoeld voor persoonlijk gebruik.

## 4. Stap voor stap op GitHub zetten

> Is de repo al voor je aangemaakt en gevuld? Begin dan bij stap 3.

1. **Repo aanmaken**: github.com → **New repository** → naam `bjj-tracker` → **Public**
   (GitHub Pages is gratis voor publieke repo's) → *niets* aanvinken (geen README) → **Create**.
2. **Bestanden uploaden**: *uploading an existing file* → sleep alle bestanden en mappen erin →
   **Commit changes**. (Of met git: `git remote add origin https://github.com/<jij>/bjj-tracker.git && git push -u origin main`.)
   Let op: de map `.github` moet mee. Sommige uploaders verbergen mappen die met een punt
   beginnen. Maak het bestand anders via **Add file → Create new file** met de naam
   `.github/workflows/update.yml` en plak de inhoud.
3. **Actions schrijfrechten geven**: repo → **Settings → Actions → General** → onderaan
   *Workflow permissions* → **Read and write permissions** → Save.
4. **GitHub Pages aanzetten**: **Settings → Pages** → *Build and deployment* → Source:
   **GitHub Actions**.
5. **Eerste run starten**: tab **Actions** → *Update toernooien* → **Run workflow**. Na een paar
   minuten staat de site op `https://<jouw-gebruikersnaam>.github.io/bjj-tracker/`.
6. **Controleren**: open de run → stap *Toernooien ophalen* en kijk of je regels ziet als
   `IBJJF: 140 events op kalender` en `smoothcomp: 35 toernooien`. Bovenin de website zie je ook
   per bron de status.

Daarna draait alles elke dag om 05:17 UTC vanzelf. Elke push naar `main` publiceert de site ook
opnieuw.

## 5. Lokaal draaien (optioneel)

```bash
python -m venv .venv && source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python -m unittest discover -s tests -v                # offline tests
python run_all.py --dry-run                            # alles ophalen, niets opslaan
python run_all.py --only ibjjf -v                      # één bron, met extra logging
python -m http.server 8000                             # site bekijken op http://localhost:8000
```

## 6. Uitbreiden

### Instellingen aanpassen
Alles staat in `config.py`: `NEW_DAYS`, `EARLY_BIRD_WARNING_DAYS`, `REGISTRATION_WARNING_DAYS`,
landen (`SMOOTHCOMP_COUNTRIES = ["NL", "BE", "DE"]` voor alleen die landen), zoekwoorden,
`HOME_AIRPORTS`, en `CITY_AIRPORTS` (stad → luchthaven).

### Een toernooi met de hand toevoegen
Zet het in `data/manual_tournaments.json` (zie het voorbeeld; haal `"example": true` weg).
Alleen `name` en `start_date` zijn verplicht.

### Een nieuwe toernooisite toevoegen (bv. AJP Tour of Grappling Industries)
1. Kopieer `scrapers/_template.py` naar `scrapers/ajp.py` en pas `SOURCE`, de URL en de
   parse-logica aan. Gebruik de helpers uit `base.py` (`parse_date_range`, `split_location`,
   `detect_style`, `extract_deadlines`, `jsonld_events`, …).
2. In `scrapers/__init__.py`: `from scrapers import ajp` en `"ajp": ajp.scrape`.
3. In `config.py`: `ENABLED_SOURCES["ajp"] = True`.
4. Test: `python run_all.py --only ajp --dry-run`.
5. Optioneel: in `index.html` bij `SOURCE_LABELS` een mooie naam toevoegen (`ajp: "AJP Tour"`).

Breekt je nieuwe scraper? Dan heeft dat geen effect op de andere bronnen.

### Vluchtprijzen activeren (later)
De structuur staat al klaar (`flight_lookup` in de data, blok op de website). Volg de TODO's
bovenin `flight_checker.py`:
1. Kies een vlucht-API met een gratis laag en maak een API-sleutel aan.
2. Repo → **Settings → Secrets and variables → Actions → New repository secret** →
   `FLIGHT_API_KEY`.
3. Haal in `.github/workflows/update.yml` het commentaar weg bij `FLIGHT_PROVIDER` en
   `FLIGHT_API_KEY`.
4. Implementeer een `FlightProvider`-subclass met `search()` en registreer hem in `PROVIDERS`.
5. De website toont automatisch "vanaf € …" zodra `flight_lookup.status == "ok"`.

Tot die tijd staan er per toernooi handmatige zoeklinks vanaf AMS en EIN. Toernooien in NL/BE
tonen "Geen vlucht nodig" (`NO_FLIGHT_COUNTRIES`).

## 7. Problemen oplossen

| Probleem | Oplossing |
|---|---|
| Action faalt bij *Wijzigingen committen* (403) | Stap 3: *Read and write permissions* aanzetten. |
| Action faalt bij *Publiceren op GitHub Pages* | Stap 4: Pages-source op **GitHub Actions** zetten. |
| Website toont "Nog geen data" | De eerste run is nog niet klaar of mislukt: kijk in de tab Actions. |
| Een bron staat op `error` | Open de log van de run; zie sectie 3 hierboven. Oude data blijft staan. |
| Verkeerde datum, deadline of land | Check de detailpagina; vul `CITY_AIRPORTS`/landaliassen in `config.py` aan of verfijn de regex in `base.py`. |
| Geplande run draait niet | GitHub pauzeert geplande workflows na 60 dagen zonder activiteit in de repo. Klik dan op *Enable workflow*. |
