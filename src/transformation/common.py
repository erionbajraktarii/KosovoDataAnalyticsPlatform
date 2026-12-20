"""Ndihmsat te bom share me te gjith transformacionet (Bronze -> Silver)"""
import json
from pathlib import Path

import pandas as pd

from config import settings
from src.utils.file_utils import bronze_file_prefix

def latest_bronze_file(source_folder: str, name: str) -> Path:
    """Kthe bronze file me te riun per nje dataset, p.sh 'POP-01' -> data/bronze/ask/POP_01_<time>.json.

    `name` eshte i njejti emër qe iu dha save_bronze_json (id e regjistrit ose kodi i World Bank).
    """
    name_prefix = bronze_file_prefix(name)
    files = sorted((settings.BRONZE_DIR / source_folder).glob(f"{name_prefix}_*.json"))
    if not files:
        raise FileNotFoundError(
            f"Ska bronze file '{name_prefix}_*.json' ne data/bronze/{source_folder} - bone run collector niher."
        )
    return files [-1] # shenimi i kohes ne emer sortohet nga koha dmth ajo e fundit eshte me e reja

def read_json(path: Path) -> dict:
    """Lexo nje JSON file ne Python"""
    with open(path, encoding="utf-8") as f:
        return json.load(f)

def pxweb_to_dataframe(bronze: dict) -> pd.DataFrame:
    """Shendrro ni pergjigje te ruajtur te  nje PxWeb ne nje tabel: nje rresht per numer, me kode dhe shkrime shqip
    
    Per cdo variabel krijojm dy kolona, p.sh 'Komuna_code' ('17') dhe Komuna_label ('Peje')
    Numri rrin si tekst ne 'value_text'; secila dataset vendos si me e lexu.
    """

    variables = bronze["metadata"]["variables"]
    codes = [variable["code"] for variable in variables]
    # nje shikim per variabel : {"Komuna": { "0": "KOSOVA", "17": "Pejë", ...}, ...}
    labels = {variable["code"]: dict(zip(variable["values"], variable["valueTexts"])) for variable in variables}

    records = []
    for row in bronze["response"]["data"]:
        record = {}
        for variable_code, value_code in zip(codes, row["key"]):
            record[f"{variable_code}_code"] = value_code
            record[f"{variable_code}_label"] = labels[variable_code][value_code]
        record["value_text"] = row["values"][0]
        records.append(record)
    return pd.DataFrame(records)

def save_silver(df: pd.DataFrame, name: str) -> Path:
    """Ruaje nje tabel Silver si data/silver/<name>.parquet (ndryshon qdo run)"""
    settings.SILVER_DIR.mkdir(parents=True, exist_ok=True)
    path = settings.SILVER_DIR / f"{name}.parquet"
    df.to_parquet(path, index=False)
    return path

def to_naive_utc(iso_text: str) -> pd.Timestamp:
    """'2026-11-10T17:36:16+00:00' -> nje shenim kohe UTC pa info time-zone (qka SQL serveri ruan)"""
    timestamp = pd.Timestamp(iso_text)
    # nje tekst bosh/i pavlefshem jep NaT ("not a time") pa gabim; ndalo ketu me mesazh te qarte,
    # jo me vone si NULL ne nje kolone NOT NULL (DownloadedAtUtc).
    if not isinstance(timestamp, pd.Timestamp):
        raise ValueError(f"Not a valid timestamp: {iso_text!r}")
    return timestamp.tz_convert("UTC").tz_localize(None)