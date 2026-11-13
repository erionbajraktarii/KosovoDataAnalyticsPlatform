"""ASK popullata (POP-01) nga bronze ne silver: nje rresht i paster per obzervim"""
import re

import pandas as pd
from sqlalchemy.types import Boolean, DateTime, Integer, NVARCHAR

from src.transformation.common import pxweb_to_dataframe, to_naive_utc
# Markeri i ASK's per "ska te dhana"
MISSING_MARKERS = {"."}

# kodet e kater komunave te veriut: 2011 nuk u mbajt numrimi, 2024 nuk ka perfunduar numrimi
# kodet tregojn komunat e njejta ne POP-01 dhe POP-04 (kontrrollume me compare_pop04.py).
NORTHERN_MUNICIPALITY_CODES = {"12", "28", "29", "38"}

# POP-01 (njerzit qe jane numeru ne te vertet): ASK kolona -> kolona jone, qdo gje tjeter esht e bome drop
POP01_COLUMN_NAMES = {
    "Vti_label": "year",
    "Gjinia_code": "sex_code",
    "Gjinia_label": "sex_sq",
    "Komuna_code": "municipality_code_ask",
    "Komuna_label": "municipality_name_ask",
    "Grup-Mosha_code": "age_group_code",
    "Grup-Mosha_label": "age_group_sq",
    "value_text": "value_text",
}

# POP-04 (2024 me te parashikuara per veriun). ASK emeroj variablen e komunes "Viti" 
# gabim: i mban te gjitha 39 komunat. Nuk ka variable te vitit; viti eshte ne titull.
POP04_COLUMN_NAMES = {
    "Viti_code": "municipality_code_ask",
    "Viti_label": "municipality_name_ask",
    "Gjinia_code": "sex_code",
    "Gjinia_label": "sex_sq",
    "Grupmosha_code": "age_group_code",
    "Grupmosha_label": "age_group_sq",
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


def year_from_title(title: str) -> int:
    """'... grup-moshave 2024 (me vlerësim)' -> 2024, vetem nje vit duhet te jete ne titull."""
    years = re.findall(r"\b(?:19|20)\d{2}\b", title)
    if len(years) != 1:
        raise ValueError(f"Pritet ekzakt nje vit ne titull, u gjet {years}: '{title}'")
    return int(years[0])


def _finish(df: pd.DataFrame, bronze: dict, source_file: str) -> pd.DataFrame:
    """Hapat e bere share nga dy tabelat: numrat, flamurat, detajet e burimeve, u rregullua  renditja e kolonav."""
    df["population"] = df["value_text"].map(parse_count).astype("Int64")  # Int64 = integer qe lejon NULL
    df["is_missing"] = df["population"].isna()
    df["is_northern_municipality"] = df["municipality_code_ask"].isin(NORTHERN_MUNICIPALITY_CODES)
    df["register_id"] = bronze["register_id"]
    df["source_file"] = source_file
    df["downloaded_at_utc"] = to_naive_utc(bronze["downloaded_at_utc"])
    return df[list(SILVER_DTYPES)]  # rregullua renditja e kolonav, value_text u bo drop


def transform_pop01(bronze: dict, source_file: str) -> pd.DataFrame:
    """POP-01: census 2011 dhe 2024, popullata e numruar ne te vertet"""
    df = pxweb_to_dataframe(bronze)
    df = df[list(POP01_COLUMN_NAMES)].rename(columns=POP01_COLUMN_NAMES)  # KeyError nese ASK bon rename ndonje variabel
    df["year"] = df["year"].astype(int)
    return _finish(df, bronze, source_file)


def transform_pop04(bronze: dict, source_file: str) -> pd.DataFrame:
    """POP-04: censusi 2024 me llogaritjet e peraferta te ASKs per 4 komunat e veriut"""
    df = pxweb_to_dataframe(bronze)
    df = df[list(POP04_COLUMN_NAMES)].rename(columns=POP04_COLUMN_NAMES)  # KeyError nese ASK bon rename ndonje variable
    df["year"] = year_from_title(bronze["metadata"]["title"])
    return _finish(df, bronze, source_file)