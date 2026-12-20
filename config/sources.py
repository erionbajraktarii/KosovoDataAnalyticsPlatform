"""Definicionet e datasetev"""

WORLD_BANK_BASE_URL = "https://api.worldbank.org/v2"
WORLD_BANK_COUNTRY = "XKX"  # kodi Kosoves ne world bank api
WORLD_BANK_START_YEAR = 2000

# kodi indicators tregon detajet qe do shihen ne shabllona ne fund
WORLD_BANK_INDICATORS = {
    "NY.GDP.MKTP.CD": {
        "register_id": "ECO-08",
        "name_sq": "Bruto Produkti Vendor (USD aktuale)",
        "unit_sq": "USD aktuale",
    },
    "NY.GDP.PCAP.CD": {
        "register_id": "ECO-09",
        "name_sq": "BPV për banor (USD aktuale)",
        "unit_sq": "USD aktuale",
    },
    "NY.GDP.MKTP.KD.ZG": {
        "register_id": "ECO-10",
        "name_sq": "Rritja e BPV-së (% vjetore)",
        "unit_sq": "Përqindje",
    },
}


# ASKdata (Agjensia e Statistikave te Kosoves ) - PxWeb API v1 versioni shqip
ASK_API_BASE_URL = "https://askdata.rks-gov.net/api/v1/sq/ASKdata"

# Register id -> path i tabeles perfundi URLs baze (kopjuar prej ASKdata API panel).
ASK_TABLES = {
    "POP-01": {
        "path": "Census population/1_Demographic_Characteristics/tab05census.px",
        "title_sq": "Popullsia sipas komunës, gjinisë dhe grupmoshës, 2011 dhe 2024",
    },
    "POP-04": {
        "path": "Census population/1_Demographic_Characteristics/tab04census.px",
        "title_sq": "Popullsia sipas komunës, gjinisë dhe grupmoshës 2024 (me vlerësim)",
    },
    "EMP-01": {
        "path": "Labour market/Anketa e Fuqisë Punëtore/Annual labour market/tab1b.px",
        "title_sq": "Treguesit kryesorë të tregut të punës (%), 2012 – 2024",
    },
    "ECO-01": {
        "path": "Prices/Consumer Price Index/Monthly indicators/cpi01.px",
        "title_sq": "IHÇK, ndryshimet mujore dhe vjetore të çmimeve",
    },
}

# Kodet e treguesve te ASK (pozicione!) -> (kodi yn ne config/indicators.csv, etiketa qe ASK duhet me dergu).
# Etiketa kontrollohet ne Silver: nese ASK i rendit ndryshe treguesit, ngarkimi ndalet.
ASK_INDICATORS = {
    "EMP-01": {  # variabla "Variabla"
        "0": ("LFS_PARTICIPATION_15_64", "Shkalla e pjesëmarrjes në fuqinë punëtore (15-64 vjeç)"),
        "1": ("LFS_INACTIVITY_15_64", "Shkalla e popullsisë ekonomikisht jo aktive si pjesë e popullsisë në moshë pune (15-64 vjeç)"),
        "2": ("LFS_EMPLOYMENT_15_64", "Raporti punësim ndaj popullsisë - shkalla e punësimit (15-64 vjeç)"),
        "3": ("LFS_UNEMPLOYMENT_15_64", "Shkalla e papunësisë (15-64 vjeç)"),
        "4": ("LFS_YOUTH_PARTICIPATION_15_24", "Shkalla e fuqisë punëtore tek të rinjtë (15-24 vjeç)"),
        "5": ("LFS_YOUTH_EMPLOYMENT_15_24", "Raporti punësim ndaj popullsisë tek të rinjtë - shkalla e punësimit, tek të rinjtë (15-24 vjeç)"),
        "6": ("LFS_YOUTH_UNEMPLOYMENT_15_24", "Shkalla e papunësisë tek të rinjtë (15-24 vjeç)"),
        "7": ("LFS_YOUTH_NEET_15_24", "Pjesëmarrja e të rinjve NEET në popullsinë e re (15-24 vjeç)"),
        "8": ("LFS_VULNERABLE_EMPL_15_64", "Pjësëmarrja e punësimit të paqëndrueshëm në punësimin e përgjithshëm (15-64 vjeç)"),
    },
    "ECO-01": {  # variabla "variabla"; indeksi ndahet sipas bazes ne transformim (HICP_INDEX_2015 / _2025)
        "0": ("HICP_INDEX", "Indeksi (2015 = 100)"),
        "1": ("HICP_MOM_PCT", "Ndryshimi mujor në përqindje"),
        "2": ("HICP_YOY_PCT", "Ndryshimi vjetor në përqindje"),
    },
}