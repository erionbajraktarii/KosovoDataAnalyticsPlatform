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