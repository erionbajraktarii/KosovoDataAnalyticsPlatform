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

}