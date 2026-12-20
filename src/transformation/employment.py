"""ASK tregu i punes (EMP-01, Anketa e Fuqise Punetore) nga bronze ne silver: nje rresht per tregues, vit dhe gjini."""
import pandas as pd
from sqlalchemy.types import Boolean, DateTime, Float, Integer, NVARCHAR

from config.sources import ASK_INDICATORS
from src.transformation.common import map_ask_codes, parse_number, pxweb_to_dataframe, to_naive_utc

MISSING_MARKERS = {".", ":"}

# Gjinia ne EMP-01 ka kode TJERA nga POP-01 (atje 0 = Gjithsej): ketu 0 = Meshkuj, 1 = Femra, 2 = Gjithsej.
# Prandaj perkthehet ketu ne kodin tone (T/M/F) dhe Gold lidhet me DimSex.SexCode, jo me AskCode.
EMP01_SEX_CODES = {"0": ("M", "Meshkuj"), "1": ("F", "Femra"), "2": ("T", "Gjithsej")}

SILVER_DTYPES = {
    "register_id": NVARCHAR(20),
    "year": Integer(),
    "sex_code": NVARCHAR(10),
    "indicator_code": NVARCHAR(30),
    "indicator_label_ask": NVARCHAR(200),
    "value": Float(),
    "is_missing": Boolean(),
    "source_file": NVARCHAR(400),
    "downloaded_at_utc": DateTime(),
}


def transform_emp01(bronze: dict, source_file: str) -> pd.DataFrame:
    """EMP-01: 9 tregues ne perqindje, 2012-2024, sipas gjinise."""
    df = pxweb_to_dataframe(bronze)
    # KeyError nese ASK e riemerton ndonje variabel
    df = df[["Variabla_code", "Variabla_label", "Viti_label", "Gjinia_code", "Gjinia_label", "value_text"]].copy()

    df["sex_code"] = map_ask_codes(bronze["register_id"], df["Gjinia_code"], df["Gjinia_label"], EMP01_SEX_CODES)
    df["indicator_code"] = map_ask_codes(
        bronze["register_id"], df["Variabla_code"], df["Variabla_label"], ASK_INDICATORS["EMP-01"]
    )
    df["indicator_label_ask"] = df["Variabla_label"].str.strip()
    df["year"] = df["Viti_label"].astype(int)
    df["value"] = pd.to_numeric(df["value_text"].map(lambda text: parse_number(text, MISSING_MARKERS)))
    df["is_missing"] = df["value"].isna()
    df["register_id"] = bronze["register_id"]
    df["source_file"] = source_file
    df["downloaded_at_utc"] = to_naive_utc(bronze["downloaded_at_utc"])
    return df[list(SILVER_DTYPES)].sort_values(["indicator_code", "year", "sex_code"]).reset_index(drop=True)
