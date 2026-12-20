"""
Register van alle bronnen.

Nieuwe bron toevoegen? Zie scrapers/_template.py en voeg hier één regel toe.
De sleutel moet overeenkomen met de naam in config.ENABLED_SOURCES.
"""
from scrapers import ajp, cbjje, ibjjf, manual, smoothcomp

# bron -> scrape-functie. Elke bron levert toernooien met een `organization`
# (IBJJF / AJP / ADCC / Overig); zie scrapers/organizations.py.
SCRAPERS = {
    "ibjjf": ibjjf.scrape,          # IBJJF         – ibjjf.com (API + detailpagina's)
    "ajp": ajp.scrape,              # AJP           – ajptour.com (Smoothcomp-platform)
    "cbjje": cbjje.scrape,          # CBJJE         – cbjje.com.br
    "smoothcomp": smoothcomp.scrape,  # ADCC + Overig – smoothcomp.com
    "manual": manual.scrape,        # alles         – data/manual_tournaments.json
    # "grappling_industries": grappling_industries.scrape,
}
