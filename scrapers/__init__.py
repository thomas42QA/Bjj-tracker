"""
Register van alle bronnen.

Nieuwe bron toevoegen? Zie scrapers/_template.py en voeg hier één regel toe.
De sleutel moet overeenkomen met de naam in config.ENABLED_SOURCES.
"""
from scrapers import ibjjf, manual, smoothcomp

SCRAPERS = {
    "smoothcomp": smoothcomp.scrape,
    "ibjjf": ibjjf.scrape,
    "manual": manual.scrape,
    # "ajp": ajp.scrape,
    # "grappling_industries": grappling_industries.scrape,
}
