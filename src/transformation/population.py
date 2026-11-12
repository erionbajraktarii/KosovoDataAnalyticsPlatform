"""ASK popullata (POP-01) nga bronze ne silver: nje rresht i paster per obzervim"""
import pandas as pd
from sqlalchemy.types import Boolean, DateTime, Integer, NVARCHAR

from src.transformation.common import pxweb_to_dataframe, to_naive_utc

# Markeri i ASK's per "ska te dhana"
MISSING_MARKERS = {"."}

# kodet e kater komunave te veriut: 2011 nuk u mbajt numrimi, 2024 nuk ka perfunduar numrimi
NORTHERN_MUNICIPALITY_CODES = {"12", "28", "29", "38"}

#ASK kolona -> kolonat tona, qdo gje e pa listume bohet drop
COLUMN_NAMES = {
    "Vti_label": "year",
    "Gjinia_code": "sex_code",
    "Gjinia_label": "sex_sq",
    "Komuna_code": "municipality_code_ask",
    "Komuna_label": "municipality_name_ask",
    "Grup-Mosha_code": "age_group_code",
    "Grup-Mosha_label": "age_group_sq",
    "value_text": "value_text",
}

# tipet e kolonave ne SQL per tabelen silver.AskPopulation.
SILVER_DTYPES = {
    "register_id": NVARCHAR(20),
    "year": Integer(),
    "sex_code": NVARCHAR(10),
    "sex_sq": NVARCHAR(20),
    "municipality_code_ask": NVARCHAR(10),
    "municipality_name_ask": NVARCHAR(100),
    "age_group_code": NVARCHAR(10),
    "age_group_sq": NVARCHAR(20),
    "population": Integer(),
    "is_missing": Boolean(),
    "is_northern_municipality": Boolean(),
    "source_file": NVARCHAR(400),
    "downloaded_at_utc": DateTime(),
}


def parse_count(text: str) -> int | None:
    """'1739825' -> 1739825, ASK's '.' -> ska t dhana. Cdo gje tjeter e papritur thirr ValueError."""
    value = text.strip()
    if value in MISSING_MARKERS:
        return None
    return int(value)


def transform_population(bronze: dict, source_file: str) -> pd.DataFrame:
    """Ktheje pergjigjen e ruajtur te POP-01 ne tabelen Silver"""
    df = pxweb_to_dataframe(bronze)
    df = df[list(COLUMN_NAMES)].rename(columns=COLUMN_NAMES)  # KeyError nese ASK ka ndryshuar emrin e nje variable

    df["year"] = df["year"].astype(int)
    df["population"] = df["value_text"].map(parse_count).astype("Int64")  # Int64 = integer qe lejon NULL
    df["is_missing"] = df["population"].isna()
    df["is_northern_municipality"] = df["municipality_code_ask"].isin(NORTHERN_MUNICIPALITY_CODES)
    df["register_id"] = bronze["register_id"]
    df["source_file"] = source_file
    df["downloaded_at_utc"] = to_naive_utc(bronze["downloaded_at_utc"])

    return df[list(SILVER_DTYPES)]  # renditja e kolonav eshte rregullu, value_text e bome drop