"""regjistri i burimeve (docs/regjistri_i_burimeve.csv) per gold.DimSource, me kontrollet e tij"""
import re

import pandas as pd

from config import settings

REGISTER_FILE = settings.PROJECT_ROOT / "docs" / "regjistri_i_burimeve.csv"

# kolona e regjistrit -> (kolona jone, gjatesia max ne SQL). Gjatesite jane te njejta me
# 04_create_dimensions.sql: i kontrollojme ketu qe gabimi te jete i qarte, jo "would be truncated".
# Kolonat e tjera (metoda_e_qasjes, periudha, dimensionet, prioriteti...) jane per planifikim, jo per dashboard.
REGISTER_COLUMNS = {
    "id_burimi": ("source_code", 10),
    "fusha": ("domain_sq", 50),
    "titulli_shqip": ("title_sq", 300),
    "titulli_zyrtar_anglisht": ("title_en", 300),
    "botuesi": ("publisher_sq", 150),
    "url_shqip": ("url_sq", 500),
    "url_anglisht": ("url_en", 500),
    "frekuenca": ("frequency_sq", 100),
    "lloji_i_te_dhenave": ("data_type_sq", 200),
    "njesia": ("unit_sq", 100),
    "metodologjia_dhe_kufizimet": ("methodology_sq", 1000),
    "kushtet_e_riperdorimit": ("reuse_terms_sq", 500),
    "statusi_i_verifikimit": ("verification_status_sq", 100),
}
URL_COLUMNS = ["url_sq", "url_en"]  # vetem keto lejohen me qene NULL
SOURCE_CODE_PATTERN = re.compile(r"^[A-Z]{3}-\d{2}$")  # p.sh. POP-01, ECO-08


def load_register() -> pd.DataFrame:
    """Lexo regjistrin, mbaj kolonat qe na duhen dhe ndalo nese diqka nuk shkon"""
    # utf-8-sig: regjistri fillon me BOM (3 bajta qe Excel i shton); pa "-sig" kolona e pare
    # do quhej "﻿id_burimi" dhe do jepte KeyError.
    raw = pd.read_csv(REGISTER_FILE, dtype=str, keep_default_na=False, encoding="utf-8-sig")

    missing = [column for column in REGISTER_COLUMNS if column not in raw.columns]
    if missing:
        raise ValueError(f"{REGISTER_FILE.name} is missing columns: {missing}")

    df = raw[list(REGISTER_COLUMNS)].rename(columns={k: v[0] for k, v in REGISTER_COLUMNS.items()})
    df = df.apply(lambda column: column.str.strip())

    # nje URL qe s'fillon me https:// (p.sh. "Nuk ka version në shqip") nuk eshte link -> NULL
    for column in URL_COLUMNS:
        df[column] = df[column].where(df[column].str.startswith("https://"), None)

    problems = check_register(df)
    if problems:
        raise ValueError(f"{REGISTER_FILE.name} is not valid: " + "; ".join(problems))
    return df


def check_register(df: pd.DataFrame) -> list[str]:
    problems = []
    duplicates = df.loc[df["source_code"].duplicated(), "source_code"].tolist()
    if duplicates:
        problems.append(f"duplicate id_burimi: {duplicates}")
    wrong_codes = [code for code in df["source_code"] if not SOURCE_CODE_PATTERN.match(code)]
    if wrong_codes:
        problems.append(f"id_burimi must look like POP-01, found {wrong_codes}")

    for register_column, (column, max_length) in REGISTER_COLUMNS.items():
        values = df[column].dropna()
        if column not in URL_COLUMNS:
            empty = df.loc[df[column] == "", "source_code"].tolist()
            if empty:
                problems.append(f"{register_column} is empty for {empty}")
        too_long = df.loc[values[values.str.len() > max_length].index, "source_code"].tolist()
        if too_long:
            problems.append(f"{register_column} is longer than {max_length} characters for {too_long}")
    return problems


def check_silver_sources(register: pd.DataFrame, silver_codes: pd.DataFrame) -> list[str]:
    """qdo register_id ne Silver duhet me qene ne regjister: faktet duhet me ditur burimin e vet.

    silver_codes ka kolonat source (emri i tabeles silver) dhe register_id.
    """
    known = set(register["source_code"])
    return [
        f"{row.source}: register_id {row.register_id} is not in {REGISTER_FILE.name}"
        for row in silver_codes.itertuples()
        if row.register_id not in known
    ]
