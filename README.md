# 🥋 BJJ Toernooiradar

Persoonlijke radar voor BJJ- en grapplingtoernooien: **Smoothcomp (Nederland + Europa)** en
**alle IBJJF-, AJP-, ADCC- en CBJJE-toernooien**. Wordt elke dag automatisch bijgewerkt via GitHub Actions en
gratis gehost op GitHub Pages.

- 🆕 **NIEUW**-label voor toernooien die in de afgelopen 7 dagen voor het eerst zijn gezien
- ⏰ **Early bird loopt bijna af** en 🚨 **Inschrijving sluit bijna**, met aantal dagen
- Organisaties **IBJJF**, **AJP**, **ADCC**, **CBJJE** en **Overig** (lokale opens), elk met eigen badge
- Filters op organisatie, land, periode, Gi/No-Gi en status (+ alleen Europa, kids verbergen)
- 🔗 Per toernooi knoppen **Bekijk pagina** en **Inschrijven** (IBJJF: directe inschrijflink)
- ✍️ **Prijs invullen** op de site voor toernooien waarvan de prijs niet automatisch op te halen is
- ✈️ Gereserveerde plek voor vluchtprijzen (nu: handmatige zoeklinks vanaf AMS/EIN)

---

## 1. Map- en bestandsstructuur

```
bjj-tracker/
├── .github/workflows/update.yml   # dagelijkse GitHub Action: scrapen → committen → website publiceren
├── scrapers/
│   ├── __init__.py                # register van alle bronnen (hier voeg je een nieuwe toe)
│   ├── base.py                    # gedeelde helpers: HTTP, datums, prijzen, landen, Gi/No-Gi, deadlines
│   ├── organizations.py           # IBJJF / AJP / ADCC / CBJJE / Overig herkennen + eventtypes
│   ├── smoothcomp_platform.py     # gedeelde parser voor sites op Smoothcomp-software
│   ├── ibjjf.py                   # IBJJF   – ibjjf.com (API + detailpagina's), wereldwijd
│   ├── ajp.py                     # AJP     – ajptour.com, wereldwijd
│   ├── cbjje.py                   # CBJJE   – cbjje.com.br (kalender), Brazilië
│   ├── smoothcomp.py              # ADCC (wereldwijd) + Overig (Europa) – smoothcomp.com
│   ├── manual.py                  # handmatige toernooien uit data/manual_tournaments.json
│   └── _template.py               # sjabloon voor een nieuwe bron (bv. Grappling Industries)
├── data/
│   ├── tournaments.json           # de output (wordt automatisch bijgewerkt)
│   ├── price_overrides.json       # prijzen die je zelf invult (zie 'Prijzen zelf invullen')
│   └── manual_tournaments.json    # zelf toernooien toevoegen
├── tests/test_core.py             # offline tests (draaien ook in de Action)
├── config.py                      # al je instellingen: landen, waarschuwingsdagen, thuisluchthavens
├── run_all.py                     # draait alle scrapers en voegt alles samen
├── flight_checker.py              # vluchtmodule (voorbereid, nog niet actief)
├── index.html                     # de website (Tailwind via CDN + vanilla JS, design tokens bovenin)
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
  "source": "ibjjf",                   // waar de data vandaan komt: ibjjf | ajp | cbjje | smoothcomp | manual
  "organization": "IBJJF",             // wie organiseert: IBJJF | AJP | ADCC | CBJJE | Overig
  "event_type": "Continental",         // bv. International Open, Grand Slam, Open, Nationals
  "organizer": "IBJJF",                // federatie/club, bv. "BJJFNL" of "AJP Tour"
  "name": "European IBJJF Jiu-Jitsu Championship 2027",
  "url": "https://ibjjf.com/events/european-championship-2027",
  "registration_url": "https://app.ibjjfdb.com/...",   // directe inschrijflink (indien bekend)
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

## 3. Organisaties en bronnen (gecontroleerd op de echte sites, december 2026)

Elk toernooi heeft twee velden die je niet moet verwarren:
- `source`: **waar** de data vandaan komt (`ibjjf`, `ajp`, `cbjje`, `smoothcomp`, `manual`);
- `organization`: **wie** het toernooi organiseert (`IBJJF`, `AJP`, `ADCC`, `CBJJE`, `Overig`).

| Organisatie | Bron | Bereik | Wat je krijgt |
|---|---|---|---|
| **IBJJF** | `scrapers/ibjjf.py`: officiële kalender-API `ibjjf.com/api/v1/events/calendar.json` + detailpagina per toernooi | Wereldwijd | Naam, datums, stad, land, zaal, Gi/No-Gi, type, label *Major*/*Kids*, **alle prijsstappen** (early bird → regulier → laat), Combo-prijs, **inschrijfdeadline** en **directe inschrijflink** |
| **AJP** | `scrapers/ajp.py`: `ajptour.com/en/events/upcoming` (AJP draait op Smoothcomp-software; geparsed door `smoothcomp_platform.py`) | Wereldwijd | Naam, datums, stad, land, Gi/No-Gi (uit de titel), type (Grand Slam, International, National, Regional…), link naar de eventpagina (= inschrijven) |
| **ADCC** | `scrapers/smoothcomp.py`: ADCC Opens en Nationals op `smoothcomp.com` (herkend via titel of `adcc*.smoothcomp.com`) | Wereldwijd | Zoals AJP |
| **CBJJE** | `scrapers/cbjje.py`: kalender op `cbjje.com.br/?p=campeonatos` (+ internationale CBJJE-events op `bjjsport.smoothcomp.com`, via `smoothcomp.py`) | Brazilië + internationaal | Naam, datums, stad/staat, Gi/No-Gi, type (Mundial, Brasileiro, Taça…), link naar het CBJJE-inschrijfplatform |
| **Overig** | `scrapers/smoothcomp.py`: BJJ Gi (groep 1), No-Gi (7), Grappling (3) op `smoothcomp.com` | Europa (`SMOOTHCOMP_COUNTRIES`) | Zoals AJP, plus de federatie (bv. BJJFNL) |
| *alle* | `scrapers/manual.py`: `data/manual_tournaments.json` | Wat je invult | Alles wat je invult, ook early bird en prijzen |

Welke organisatie een event krijgt, staat op één plek: **`scrapers/organizations.py`**
(regex op titel + host, met uitzonderingen zoals "REGLAS IBJJF & ADCC"). Daar staan ook de eventtypes.

**Beperkingen (bewust):**
- **Smoothcomp en AJP:** de detailpagina's van events (early bird, prijzen) zitten achter een
  Cloudflare-botcheck. Die omzeilen we niet. Deze toernooien hebben daarom geen early-birddatum.
  Op de site staat dan "Prijs op website".
- **CBJJE:** de inschrijfpagina's (`eventocbjje.com.br`) zitten achter de Vercel Security Checkpoint.
  Prijzen en deadlines komen daarom niet automatisch binnen. Naam, datum en plaats wel.
- **Grappling Industries:** de site gaf bij controle een serverfout (520), daarom is er (nog) geen scraper.
- **ADCC:** adcombat.com zit ook achter Cloudflare. ADCC Opens en Nationals komen via Smoothcomp
  binnen. Grote events zoals de **ADCC World Championship of Trials** die niet op Smoothcomp staan,
  zet je in `data/manual_tournaments.json` met `"organization": "ADCC"`.
- Officiële IBJJF-toernooien komen alleen uit `ibjjf.py`. "IBJJF" in een Smoothcomp-titel (sponsorprijs,
  regelset) telt als Overig.

Werkt een bron ineens niet meer (rode stip bovenaan de site)? Dan is de site waarschijnlijk veranderd.
De uitleg bovenin het betreffende bestand in `scrapers/` vertelt waar je moet kijken. De oude data
blijft intussen gewoon staan.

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
   **Deploy from a branch** → Branch **main**, map **/ (root)** → Save.
5. **Eerste run starten**: tab **Actions** → *Update toernooien* → **Run workflow**. Na een paar
   minuten staat de site op `https://<jouw-gebruikersnaam>.github.io/bjj-tracker/`.
6. **Controleren**: open de run → stap *Toernooien ophalen* en kijk of je regels ziet als
   `IBJJF: 140 events op kalender` en `smoothcomp: 35 toernooien`. Bovenin de website zie je ook
   per bron de status.

Daarna draait alles elke dag om 05:17 UTC vanzelf. GitHub Pages zet elke commit op `main`
automatisch live (ook de dagelijkse datacommit); dat zie je in de tab Actions als *pages-build-deployment*.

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

### Prijzen zelf invullen (Smoothcomp, AJP, ADCC, CBJJE)
Waar de prijs niet automatisch op te halen is, open je het toernooi op de site en klik je op
**Prijs invullen**. Vul per stap (early bird, regulier, laat) de laatste dag en het bedrag in, plus
eventueel de sluitdatum en de valuta. Je ziet het meteen, inclusief "early bird loopt af"-waarschuwingen.

Dit staat eerst **alleen in je browser**. Om het permanent te maken (alle apparaten, elke dagelijkse update):
1. Klik bovenaan de lijst op **Kopieer voor GitHub**.
2. Klik op **Open bestand op GitHub** (opent `data/price_overrides.json` in de editor van GitHub).
3. Selecteer alles, plak, en klik **Commit changes**.

De Action neemt het bij de volgende run over (of start hem handmatig onder *Actions*). Het formaat:
```json
{ "overrides": { "smoothcomp:12345": {
    "currency": "EUR",
    "early_bird": { "deadline": "2027-02-01", "price": 45 },
    "regular":    { "deadline": "2027-02-20", "price": 55 },
    "final_deadline": "2027-02-20" } } }
```
De sleutel is het `id` van het toernooi uit `data/tournaments.json`. Haal je een override weg, dan
valt het toernooi terug op wat de scraper vindt.

### Een toernooi met de hand toevoegen
Zet het in `data/manual_tournaments.json` (zie het voorbeeld; haal `"example": true` weg).
Alleen `name` en `start_date` zijn verplicht.

### Het ontwerp aanpassen
Alle kleuren staan als design tokens bovenin `index.html` (`:root { --bg, --surface, --accent, ... }`).
Eén accentkleur (matgroen `#2F5D50`); de rest is neutraal grijs. Pas je `--accent` aan, dan volgt
de hele site. Componenten (`.btn-primary`, `.segmented`, `.org`, `.tag`, …) staan in het
`<style type="text/tailwindcss">`-blok daaronder.

### Een nieuwe organisatie toevoegen (bv. NAGA)
1. Voeg een regel toe aan `ORGANIZATIONS` in `scrapers/organizations.py` (titel-regex en eventueel host).
2. Voeg eventtypes toe aan `EVENT_TYPES`.
3. Zet de naam in `ORG_ORDER` (in `organizations.py` én in `index.html`).
Draait de organisatie op Smoothcomp, dan is dit alles: de bestaande Smoothcomp-scraper labelt ze dan vanzelf.

### Een nieuwe bron toevoegen (bv. Grappling Industries)
1. Kopieer `scrapers/_template.py` naar `scrapers/grappling_industries.py` en pas `SOURCE`, de URL en de
   parse-logica aan. Gebruik de helpers uit `base.py` (`parse_date_range`, `split_location`,
   `detect_style`, `extract_deadlines`, `jsonld_events`, …).
2. In `scrapers/__init__.py`: `from scrapers import grappling_industries` en `"grappling_industries": grappling_industries.scrape`.
3. In `config.py`: `ENABLED_SOURCES["grappling_industries"] = True`.
4. Test: `python run_all.py --only grappling_industries --dry-run`.
5. Optioneel: in `index.html` bij `SOURCE_LABELS` en `SOURCE_SITES` een naam toevoegen.
6. Eerste echte run met een nieuwe bron of een ruimer filter? Gebruik `python run_all.py --seed`
   zodat niet honderden bestaande toernooien ineens als NIEUW verschijnen. (De allereerste run van
   een gloednieuwe bron doet dit al automatisch.)
Draait de site op Smoothcomp-software (zoals ajptour.com)? Kopieer dan `scrapers/ajp.py`: dat is ±20 regels.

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
| Site wordt niet bijgewerkt | Stap 4: Pages-source op **Deploy from a branch** (main, /) zetten en kijk bij *pages-build-deployment* in Actions. |
| Website toont "Nog geen data" | De eerste run is nog niet klaar of mislukt: kijk in de tab Actions. |
| Een bron staat op `error` | Open de log van de run; zie sectie 3 hierboven. Oude data blijft staan. |
| Verkeerde datum, deadline of land | Check de detailpagina; vul `CITY_AIRPORTS`/landaliassen in `config.py` aan of verfijn de regex in `base.py`. |
| Geplande run draait niet | GitHub pauzeert geplande workflows na 60 dagen zonder activiteit in de repo. Klik dan op *Enable workflow*. |
