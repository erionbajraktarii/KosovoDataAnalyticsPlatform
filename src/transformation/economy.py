"""indikatort e world bank prej bronze ne silver: nje rresht per indikator dhe vit."""
import pandas as pd
from sqlalchemy.types import DateTime, Float, Integer, NVARCHAR

from src.transformation.common import to_naive_utc

SILVER_DTYPES = {
    "register_id": NVARCHAR(20),
    "indicator_code": NVARCHAR(50),
    "indicator_name_sq": NVARCHAR(200),
    "indicator_name_en": NVARCHAR(200),
    "unit_sq": NVARCHAR(50),
    "country_iso3": NVARCHAR(3),
    "year": Integer(),
    "value": Float(),
    "source_file": NVARCHAR(400),
    "downloaded_at_utc": DateTime(),
}


def transform_world_bank(bronze: dict, details: dict, source_file: str) -> pd.DataFrame:
    """Ktheje nje download te World Bank ne rreshta Silver."""
    records = []
    for page in bronze["pages"]:
        for record in page[1] or []:  # page[1] eshte None kur seria eshte e that
            records.append(
                {
                    "indicator_code": record["indicator"]["id"],
                    "indicator_name_en": record["indicator"]["value"],
                    "country_iso3": record["countryiso3code"],
                    "year": int(record["date"]),
                    "value": record["value"],  # None kur World Bank nuk ka vler
                }
            )

    df = pd.DataFrame(records, columns=["indicator_code", "indicator_name_en", "country_iso3", "year", "value"])
    df["value"] = pd.to_numeric(df["value"])  # None -> NaN, e cila bohet NULL ne SQL
    df["register_id"] = details["register_id"]
    df["indicator_name_sq"] = details["name_sq"]
    df["unit_sq"] = details["unit_sq"]
    df["source_file"] = source_file
    df["downloaded_at_utc"] = to_naive_utc(bronze["downloaded_at_utc"])
    return df[list(SILVER_DTYPES)].sort_values("year").reset_index(drop=True)
