"""
Centrale instellingen voor de BJJ-toernooiradar.

Pas hier je voorkeuren aan. Je hoeft de scrapers zelf niet aan te raken
om bijvoorbeeld landen, waarschuwingstermijnen of je thuisluchthaven te wijzigen.
"""

# ---------------------------------------------------------------------------
# Algemeen
# ---------------------------------------------------------------------------

# Tijdzone waarin "vandaag" wordt bepaald (voor dagen-tot-deadline).
TIMEZONE = "Europe/Amsterdam"

# Een toernooi telt als NIEUW als het binnen zoveel dagen voor het eerst is gezien.
NEW_DAYS = 7

# Waarschuw als de early bird binnen zoveel dagen afloopt.
EARLY_BIRD_WARNING_DAYS = 7

# Waarschuw als de definitieve inschrijving binnen zoveel dagen sluit.
REGISTRATION_WARNING_DAYS = 7

# Toernooien die niet meer gevonden worden blijven nog zo lang staan
# (beschermt tegen een tijdelijk haperende website).
REMOVED_GRACE_DAYS = 3

# Afgelopen toernooien worden na zoveel dagen na de einddatum verwijderd.
KEEP_PAST_DAYS = 1

# Hoe lang we onthouden wanneer we een toernooi voor het eerst zagen
# (voorkomt dat een toernooi dat even verdwijnt opnieuw als NIEUW binnenkomt).
FIRST_SEEN_MEMORY_DAYS = 365

# ---------------------------------------------------------------------------
# Bronnen aan/uit
# ---------------------------------------------------------------------------

ENABLED_SOURCES = {
    "ibjjf": True,
    "ajp": True,
    "cbjje": True,
    "smoothcomp": True,
    "manual": True,  # data/manual_tournaments.json (handmatig toegevoegde toernooien)
}

# Netjes blijven: pauze tussen verzoeken naar dezelfde site (seconden).
REQUEST_DELAY_SECONDS = 1.0
REQUEST_TIMEOUT_SECONDS = 30

# ---------------------------------------------------------------------------
# Smoothcomp
# ---------------------------------------------------------------------------

# Welke landen (ISO-2 codes) we van Smoothcomp willen zien. Standaard: heel Europa.
SMOOTHCOMP_COUNTRIES = None  # None = alle landen in EUROPE_COUNTRY_CODES hieronder

# Maximaal aantal detailpagina's per run (detailpagina's bevatten deadlines/prijzen).
SMOOTHCOMP_MAX_DETAIL_PAGES = 150

# Smoothcomp host ook judo, worstelen, MMA enz. Alleen events waarvan naam/sport
# een van deze woorden bevat worden meegenomen.
SMOOTHCOMP_KEYWORDS = [
    "bjj", "jiu-jitsu", "jiu jitsu", "jiujitsu", "grappling", "submission",
    "no-gi", "nogi", "no gi", "adcc", "ajp", "uaejjf", "jjif", "naga",
    "grappling industries", "sub only", "subonly", "luta livre", "kids open",
]

# Events zonder herkend land toch tonen? (handig als het land-parsen faalt)
KEEP_UNKNOWN_COUNTRY = True

# ---------------------------------------------------------------------------
# AJP (ajptour.com)
# ---------------------------------------------------------------------------

# None = alle landen (net als IBJJF). Bijvoorbeeld {"NL", "BE", "DE"} om te beperken.
AJP_COUNTRIES = None

# ---------------------------------------------------------------------------
# IBJJF
# ---------------------------------------------------------------------------

IBJJF_MAX_DETAIL_PAGES = 120

# Woorden waaraan we grote (internationale) IBJJF-toernooien herkennen.
IBJJF_MAJOR_KEYWORDS = [
    "world", "pan ", "pans", "panamerican", "pan-american", "european championship",
    "european ibjjf", "brazilian national", "brasileiro", "american national",
    "asian championship", "asian ibjjf", "master international",
]

# ---------------------------------------------------------------------------
# Vluchten (voorbereid, nog niet actief) – zie flight_checker.py
# ---------------------------------------------------------------------------

HOME_AIRPORTS = ["AMS", "EIN"]

# Landen waarvoor je waarschijnlijk geen vlucht nodig hebt (rijden/trein).
NO_FLIGHT_COUNTRIES = ["NL", "BE"]

# ---------------------------------------------------------------------------
# Landen & luchthavens
# ---------------------------------------------------------------------------

# ISO-code -> (Nederlandse naam, [alternatieve schrijfwijzen])
EUROPE_COUNTRIES = {
    "NL": ("Nederland", ["netherlands", "the netherlands", "holland", "nederland"]),
    "BE": ("België", ["belgium", "belgie", "belgië", "belgique", "belgien"]),
    "DE": ("Duitsland", ["germany", "deutschland", "duitsland", "allemagne"]),
    "FR": ("Frankrijk", ["france", "frankrijk", "frankreich"]),
    "GB": ("Verenigd Koninkrijk", ["united kingdom", "uk", "great britain", "england",
                                    "scotland", "wales", "northern ireland", "engeland"]),
    "IE": ("Ierland", ["ireland", "ierland", "éire"]),
    "ES": ("Spanje", ["spain", "españa", "espana", "spanje"]),
    "PT": ("Portugal", ["portugal"]),
    "IT": ("Italië", ["italy", "italia", "italie", "italië"]),
    "PL": ("Polen", ["poland", "polska", "polen"]),
    "SE": ("Zweden", ["sweden", "sverige", "zweden"]),
    "DK": ("Denemarken", ["denmark", "danmark", "denemarken"]),
    "NO": ("Noorwegen", ["norway", "norge", "noorwegen"]),
    "FI": ("Finland", ["finland", "suomi"]),
    "IS": ("IJsland", ["iceland", "ísland", "ijsland"]),
    "CH": ("Zwitserland", ["switzerland", "schweiz", "suisse", "svizzera", "zwitserland"]),
    "AT": ("Oostenrijk", ["austria", "österreich", "oesterreich", "oostenrijk"]),
    "LU": ("Luxemburg", ["luxembourg", "luxemburg"]),
    "CZ": ("Tsjechië", ["czech republic", "czechia", "česko", "tsjechie", "tsjechië"]),
    "SK": ("Slowakije", ["slovakia", "slovensko", "slowakije"]),
    "HU": ("Hongarije", ["hungary", "magyarország", "hongarije"]),
    "SI": ("Slovenië", ["slovenia", "slovenija", "slovenie"]),
    "HR": ("Kroatië", ["croatia", "hrvatska", "kroatie"]),
    "RS": ("Servië", ["serbia", "srbija", "servie"]),
    "BA": ("Bosnië", ["bosnia and herzegovina", "bosnia"]),
    "ME": ("Montenegro", ["montenegro"]),
    "MK": ("Noord-Macedonië", ["north macedonia", "macedonia"]),
    "AL": ("Albanië", ["albania"]),
    "GR": ("Griekenland", ["greece", "hellas", "griekenland"]),
    "BG": ("Bulgarije", ["bulgaria", "bulgarije"]),
    "RO": ("Roemenië", ["romania", "roemenie"]),
    "MD": ("Moldavië", ["moldova"]),
    "UA": ("Oekraïne", ["ukraine", "oekraine"]),
    "LT": ("Litouwen", ["lithuania", "lietuva", "litouwen"]),
    "LV": ("Letland", ["latvia", "latvija", "letland"]),
    "EE": ("Estland", ["estonia", "eesti", "estland"]),
    "CY": ("Cyprus", ["cyprus"]),
    "MT": ("Malta", ["malta"]),
    "TR": ("Turkije", ["turkey", "türkiye", "turkiye", "turkije"]),
    "GE": ("Georgië", ["georgia"]),
    "AM": ("Armenië", ["armenia"]),
    "MC": ("Monaco", ["monaco"]),
    "AD": ("Andorra", ["andorra"]),
    "SM": ("San Marino", ["san marino"]),
    "LI": ("Liechtenstein", ["liechtenstein"]),
    "XK": ("Kosovo", ["kosovo"]),
}

# Belangrijke landen buiten Europa (vooral voor IBJJF).
WORLD_COUNTRIES = {
    "US": ("Verenigde Staten", ["usa", "united states", "united states of america", "us"]),
    "BR": ("Brazilië", ["brazil", "brasil"]),
    "CA": ("Canada", ["canada"]),
    "MX": ("Mexico", ["mexico", "méxico"]),
    "AR": ("Argentinië", ["argentina"]),
    "CL": ("Chili", ["chile"]),
    "CO": ("Colombia", ["colombia"]),
    "PE": ("Peru", ["peru"]),
    "CR": ("Costa Rica", ["costa rica"]),
    "PR": ("Puerto Rico", ["puerto rico"]),
    "AE": ("Verenigde Arabische Emiraten", ["uae", "united arab emirates", "abu dhabi", "dubai"]),
    "SA": ("Saoedi-Arabië", ["saudi arabia"]),
    "QA": ("Qatar", ["qatar"]),
    "BH": ("Bahrein", ["bahrain"]),
    "IL": ("Israël", ["israel"]),
    "JP": ("Japan", ["japan"]),
    "KR": ("Zuid-Korea", ["south korea", "korea"]),
    "CN": ("China", ["china"]),
    "HK": ("Hongkong", ["hong kong"]),
    "TW": ("Taiwan", ["taiwan"]),
    "SG": ("Singapore", ["singapore"]),
    "TH": ("Thailand", ["thailand"]),
    "PH": ("Filipijnen", ["philippines"]),
    "ID": ("Indonesië", ["indonesia"]),
    "IN": ("India", ["india"]),
    "AU": ("Australië", ["australia"]),
    "NZ": ("Nieuw-Zeeland", ["new zealand"]),
    "ZA": ("Zuid-Afrika", ["south africa"]),
    "MA": ("Marokko", ["morocco"]),
    "EG": ("Egypte", ["egypt"]),
    "JO": ("Jordanië", ["jordan"]),
    "KW": ("Koeweit", ["kuwait"]),
    "OM": ("Oman", ["oman"]),
    "KZ": ("Kazachstan", ["kazakhstan"]),
    "UZ": ("Oezbekistan", ["uzbekistan"]),
    "AO": ("Angola", ["angola"]),
    "NA": ("Namibië", ["namibia"]),
    "NG": ("Nigeria", ["nigeria"]),
    "KE": ("Kenia", ["kenya"]),
    "PA": ("Panama", ["panama"]),
    "EC": ("Ecuador", ["ecuador"]),
    "UY": ("Uruguay", ["uruguay"]),
    "PY": ("Paraguay", ["paraguay"]),
    "BO": ("Bolivia", ["bolivia"]),
    "GT": ("Guatemala", ["guatemala"]),
    "DO": ("Dominicaanse Republiek", ["dominican republic"]),
    "VN": ("Vietnam", ["vietnam", "viet nam"]),
    "MY": ("Maleisië", ["malaysia"]),
}

EUROPE_COUNTRY_CODES = set(EUROPE_COUNTRIES)

# Stad (kleine letters) -> dichtstbijzijnde grote luchthaven (IATA).
# Vul gerust aan; dit wordt gebruikt voor de vluchtsectie.
CITY_AIRPORTS = {
    # Nederland / België
    "amsterdam": "AMS", "rotterdam": "RTM", "eindhoven": "EIN", "utrecht": "AMS",
    "den haag": "AMS", "the hague": "AMS", "groningen": "GRQ", "maastricht": "MST",
    "brussels": "BRU", "brussel": "BRU", "bruxelles": "BRU", "antwerp": "BRU",
    "antwerpen": "BRU", "ghent": "BRU", "gent": "BRU", "charleroi": "CRL", "liège": "LGG",
    # Duitsland
    "berlin": "BER", "munich": "MUC", "münchen": "MUC", "hamburg": "HAM",
    "frankfurt": "FRA", "cologne": "CGN", "köln": "CGN", "düsseldorf": "DUS",
    "dusseldorf": "DUS", "stuttgart": "STR", "hannover": "HAJ", "nuremberg": "NUE",
    "nürnberg": "NUE", "leipzig": "LEJ", "dortmund": "DTM", "bremen": "BRE",
    # Frankrijk
    "paris": "CDG", "lyon": "LYS", "marseille": "MRS", "nice": "NCE",
    "toulouse": "TLS", "bordeaux": "BOD", "lille": "LIL", "nantes": "NTE", "strasbourg": "SXB",
    # VK / Ierland
    "london": "LHR", "manchester": "MAN", "birmingham": "BHX", "glasgow": "GLA",
    "edinburgh": "EDI", "bristol": "BRS", "leeds": "LBA", "liverpool": "LPL",
    "newcastle": "NCL", "cardiff": "CWL", "belfast": "BFS", "dublin": "DUB", "cork": "ORK",
    # Spanje / Portugal
    "madrid": "MAD", "barcelona": "BCN", "valencia": "VLC", "seville": "SVQ",
    "sevilla": "SVQ", "malaga": "AGP", "málaga": "AGP", "bilbao": "BIO",
    "alicante": "ALC", "palma": "PMI", "lisbon": "LIS", "lisboa": "LIS",
    "porto": "OPO", "faro": "FAO", "odivelas": "LIS", "sintra": "LIS", "cascais": "LIS",
    "alcobendas": "MAD", "getafe": "MAD", "leganés": "MAD", "badalona": "BCN", "hospitalet": "BCN",
    "petit-lancy": "GVA", "lancy": "GVA", "saint-ouen": "CDG", "nanterre": "CDG", "créteil": "CDG",
    "milton keynes": "LTN", "reading": "LHR", "nottingham": "EMA", "sheffield": "MAN",
    "coventry": "BHX", "southampton": "SOU", "plymouth": "EXT", "aberdeen": "ABZ", "dundee": "EDI",
    "hennef": "CGN", "bonn": "CGN", "essen": "DUS", "duisburg": "DUS", "bochum": "DUS",
    "wuppertal": "DUS", "mannheim": "FRA", "wiesbaden": "FRA", "mainz": "FRA", "augsburg": "MUC",
    "potsdam": "BER", "kiel": "HAM", "lübeck": "HAM", "freiburg": "BSL", "karlsruhe": "STR",
    "odense": "BLL", "aalborg": "AAL", "uppsala": "ARN", "västerås": "ARN", "lund": "MMX",
    "tampere": "TMP", "turku": "TKU", "katowice": "KTW", "łódź": "LCJ", "lodz": "LCJ", "lublin": "LUB",
    "szczecin": "SZZ", "brno": "BRQ", "graz": "GRZ", "salzburg": "SZG", "innsbruck": "INN", "linz": "LNZ",
    "padova": "VCE", "verona": "VRN", "genova": "GOA", "pisa": "PSA", "bari": "BRI", "palermo": "PMO",
    "catania": "CTA", "cagliari": "CAG", "brescia": "BGY", "bergamo": "BGY", "rimini": "RMI",
    "murcia": "RMU", "zaragoza": "ZAZ", "granada": "GRX", "córdoba": "SVQ", "vigo": "VGO",
    "a coruña": "LCG", "oviedo": "OVD", "gijón": "OVD", "santander": "SDR", "valladolid": "VLL",
    "braga": "OPO", "coimbra": "OPO", "almada": "LIS", "amadora": "LIS", "funchal": "FNC",
    "morges": "GVA", "lausanne": "GVA", "espoo": "HEL", "vantaa": "HEL", "mölndal": "GOT",
    "molndal": "GOT", "moindal": "GOT", "tbilisi": "TBS", "doha": "DOH", "kuwait city": "KWI",
    "amman": "AMM", "luanda": "LAD", "riyadh": "RUH", "jeddah": "JED", "manama": "BAH",
    "muscat": "MCT", "osaka": "KIX", "vaasa": "VAA", "ponte de lima": "OPO", "mykolaiv": "ODS",
    "limerick": "SNN", "galway": "SNN", "cluj-napoca": "CLJ", "timișoara": "TSR", "iași": "IAS",
    # Italië
    "rome": "FCO", "roma": "FCO", "milan": "MXP", "milano": "MXP", "naples": "NAP",
    "napoli": "NAP", "turin": "TRN", "torino": "TRN", "bologna": "BLQ",
    "florence": "FLR", "firenze": "FLR", "venice": "VCE", "venezia": "VCE",
    # Scandinavië
    "copenhagen": "CPH", "københavn": "CPH", "aarhus": "AAR", "stockholm": "ARN",
    "gothenburg": "GOT", "göteborg": "GOT", "malmö": "MMX", "malmo": "MMX",
    "oslo": "OSL", "bergen": "BGO", "helsinki": "HEL", "reykjavik": "KEF",
    # Centraal / Oost-Europa
    "warsaw": "WAW", "warszawa": "WAW", "krakow": "KRK", "kraków": "KRK",
    "gdansk": "GDN", "gdańsk": "GDN", "wroclaw": "WRO", "wrocław": "WRO",
    "poznan": "POZ", "poznań": "POZ", "prague": "PRG", "praha": "PRG",
    "vienna": "VIE", "wien": "VIE", "budapest": "BUD", "bratislava": "BTS",
    "zurich": "ZRH", "zürich": "ZRH", "geneva": "GVA", "genève": "GVA", "basel": "BSL",
    "ljubljana": "LJU", "zagreb": "ZAG", "split": "SPU", "belgrade": "BEG",
    "bucharest": "OTP", "sofia": "SOF", "athens": "ATH", "thessaloniki": "SKG",
    "vilnius": "VNO", "riga": "RIX", "tallinn": "TLL", "kyiv": "KBP", "kiev": "KBP",
    "istanbul": "IST", "luxembourg": "LUX", "valletta": "MLA", "limassol": "LCA",
    "larnaca": "LCA", "nicosia": "LCA",
    # Grote IBJJF-locaties buiten Europa
    "long beach": "LAX", "los angeles": "LAX", "irvine": "SNA", "anaheim": "SNA",
    "kissimmee": "MCO", "orlando": "MCO", "las vegas": "LAS", "new york": "JFK",
    "san diego": "SAN", "dallas": "DFW", "houston": "IAH", "chicago": "ORD",
    "miami": "MIA", "atlanta": "ATL", "boston": "BOS", "denver": "DEN",
    "seattle": "SEA", "san francisco": "SFO", "sao paulo": "GRU", "são paulo": "GRU",
    "barueri": "GRU", "rio de janeiro": "GIG", "abu dhabi": "AUH", "dubai": "DXB",
    "tokyo": "HND", "sydney": "SYD", "melbourne": "MEL", "toronto": "YYZ",
    "montreal": "YUL", "vancouver": "YVR", "mexico city": "MEX", "seoul": "ICN",
    "singapore": "SIN", "hong kong": "HKG", "bangkok": "BKK", "manila": "MNL",
}

# Stad -> land (fallback als een detailpagina geen land oplevert). Vul gerust aan.
CITY_COUNTRY = {
    "london": "GB", "manchester": "GB", "dublin": "IE", "paris": "FR", "lyon": "FR",
    "lisbon": "PT", "lisboa": "PT", "odivelas": "PT", "porto": "PT", "barcelona": "ES",
    "madrid": "ES", "alcobendas": "ES", "valencia": "ES", "geneva": "CH", "zurich": "CH",
    "rome": "IT", "roma": "IT", "milan": "IT", "amsterdam": "NL", "rotterdam": "NL",
    "brussels": "BE", "antwerp": "BE", "berlin": "DE", "munich": "DE", "cologne": "DE",
    "warsaw": "PL", "krakow": "PL", "copenhagen": "DK", "stockholm": "SE", "oslo": "NO",
    "helsinki": "FI", "vienna": "AT", "prague": "CZ", "athens": "GR",
    "kissimmee": "US", "las vegas": "US", "long beach": "US", "irvine": "US", "anaheim": "US",
    "new york": "US", "hempstead": "US", "san diego": "US", "dallas": "US", "houston": "US",
    "chicago": "US", "miami": "US", "atlanta": "US", "boston": "US", "denver": "US",
    "seattle": "US", "orlando": "US", "honolulu": "US", "sao paulo": "BR", "são paulo": "BR",
    "barueri": "BR", "rio de janeiro": "BR", "teresopolis": "BR", "abu dhabi": "AE",
    "dubai": "AE", "tokyo": "JP", "chiba": "JP", "toronto": "CA", "montreal": "CA",
    "vancouver": "CA", "mexico city": "MX", "sydney": "AU", "melbourne": "AU",
}
