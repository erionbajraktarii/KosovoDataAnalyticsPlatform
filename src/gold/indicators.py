"""lista e treguesve (config/indicators.csv) per gold.DimIndicator, me kontrollet e saj"""
import pandas as pd

from config import settings
from config.sources import WORLD_BANK_INDICATORS

INDICATOR_FILE = settings.PROJECT_ROOT / "config" / "indicators.csv"

# njesite qe kodi i njeh. Kur vjen nje njesi e re (p.sh. EUR, Thousands), shtoje ketu me qellim -
# nje njesi e panjohur ndalon load-in, qe mos me i perzi njesite. Index = IHCK (baza ne UnitSq).
ALLOWED_UNITS = {"Persons", "USD", "Percent", "Index"}
MAX_CODE_LENGTH = 30  # IndicatorCode / SourceIndicatorCode jane NVARCHAR(30) ne gold.DimIndicator dhe Silver


def load_indicator_reference() -> pd.DataFrame:
    """Lexo config/indicators.csv dhe ndalo nese diqka nuk shkon"""
    df = pd.read_csv(INDICATOR_FILE, dtype=str, keep_default_na=False, encoding="utf-8")

    problems = []
    for column in ["indicator_code", "sort_order"]:
        duplicates = df.loc[df[column].duplicated(), column].tolist()
        if duplicates:
            problems.append(f"duplicate {column}: {duplicates}")
    # kodet e jashtme mund te mungojne (POP_COUNT s'ka), po kur jane, duhet me qene unike
    external = df.loc[df["source_indicator_code"] != "", "source_indicator_code"]
    if external.duplicated().any():
        problems.append(f"duplicate source_indicator_code: {external[external.duplicated()].tolist()}")
    for column in ["indicator_code", "source_indicator_code"]:
        too_long = [code for code in df[column] if len(code) > MAX_CODE_LENGTH]
        if too_long:
            problems.append(f"{column} longer than {MAX_CODE_LENGTH} characters: {too_long}")
    unknown_units = sorted(set(df["unit_code"]) - ALLOWED_UNITS)
    if unknown_units:
        problems.append(f"unknown unit_code {unknown_units}, allowed: {sorted(ALLOWED_UNITS)}")
    if not df["is_additive"].isin(["0", "1"]).all():
        problems.append("is_additive must be 0 or 1")
    # perqindjet dhe vlerat per banor nuk mblidhen kurre
    wrong_additive = df.loc[(df["unit_code"] == "Percent") & (df["is_additive"] == "1"), "indicator_code"].tolist()
    if wrong_additive:
        problems.append(f"percentages can't be additive: {wrong_additive}")
    for column in ["decimals", "sort_order"]:
        if not df[column].str.isdigit().all():
            problems.append(f"{column} must be a whole number")
    for column in ["indicator_code", "name_sq", "domain_sq", "unit_sq"]:
        if (df[column].str.strip() == "").any():
            problems.append(f"{column} is empty in some row")
    problems += check_world_bank_config(df)
    if problems:
        raise ValueError(f"{INDICATOR_FILE.name} is not valid: " + "; ".join(problems))

    df["is_additive"] = df["is_additive"] == "1"
    for column in ["decimals", "sort_order"]:
        df[column] = df[column].astype(int)
    df["source_indicator_code"] = df["source_indicator_code"].where(df["source_indicator_code"] != "", None)  # "" -> NULL
    return df


def check_world_bank_config(df: pd.DataFrame) -> list[str]:
    """emrat dhe njesite shqip te World Bank jane edhe ne config/sources.py: duhet me qene identike.

    Perndryshe kemi dy "te verteta" per te njejtin tregues, dhe Silver e Gold shfaqin tekst te ndryshem.
    """
    by_code = {row.source_indicator_code: row for row in df.itertuples() if row.source_indicator_code}
    problems = []
    for code, details in WORLD_BANK_INDICATORS.items():
        row = by_code.get(code)
        if row is None:
            problems.append(f"World Bank indicator {code} is not in {INDICATOR_FILE.name}")
            continue
        for key in ["name_sq", "unit_sq"]:
            if getattr(row, key) != details[key]:
                problems.append(f"{code}: {key} is '{getattr(row, key)}' here but '{details[key]}' in config/sources.py")
    return problems


def check_silver_indicators(reference: pd.DataFrame, silver_codes: pd.DataFrame) -> list[str]:
    """qdo indicator_code ne silver.WorldBankIndicator duhet me pas rresht ne DimIndicator.

    silver_codes ka kolonen indicator_code.
    """
    known = set(reference["source_indicator_code"].dropna())
    return [
        f"silver.WorldBankIndicator: indicator {code} is not in {INDICATOR_FILE.name}"
        for code in silver_codes["indicator_code"]
        if code not in known
    ]
