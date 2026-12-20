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

def parse_number(text: str, missing_markers: set[str]) -> float | None:
    """'43.2' -> 43.2, nje shenues mungese i njohur ('.', ':') -> None. Qdo tekst tjeter jep ValueError."""
    value = text.strip()
    if value in missing_markers:
        return None
    return float(value)


def map_ask_codes(register_id: str, codes: pd.Series, labels: pd.Series,
                  mapping: dict[str, tuple[str, str]]) -> pd.Series:
    """Kodi i ASK (pozicion) -> kodi yn, VETEM nese etiketa e ASK eshte ajo qe presim.

    mapping: {"0": ("KODI_YNE", "etiketa e pritur"), ...}. Etiketat krahasohen pa hapesira anash
    (ASK dergon p.sh. " Femra"). Nje kod i panjohur ose nje etikete tjeter -> ValueError, sepse
    ASK mund ta kete renditur listen ndryshe dhe numrat do shkonin te treguesi i gabuar.
    """
    problems = []
    for code, label in sorted(set(zip(codes, labels.str.strip()))):
        expected = mapping.get(code)
        if expected is None:
            problems.append(f"ASK code {code} ('{label}') is not in the mapping")
        elif expected[1] != label:
            problems.append(f"ASK code {code} is '{label}', expected '{expected[1]}'")
    if problems:
        raise ValueError(f"{register_id}: ASK codes don't match the mapping:\n" + "\n".join(problems))
    return codes.map(lambda code: mapping[code][0])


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