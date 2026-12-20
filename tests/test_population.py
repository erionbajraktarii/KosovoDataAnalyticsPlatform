"""Testet e popullsise: rregullat qe gjetem ne te dhenat e verteta te ASK (POP-01, POP-04)."""
import pandas as pd
import pytest

from conftest import pxweb_bronze
from src.transformation.population import parse_count, transform_pop01, transform_pop04, year_from_title
from src.validation.population_checks import municipalities_vs_kosovo_total

GJINIA = ("Gjinia", [("0", "Gjithsej"), ("1", "Meshkuj"), ("2", "Femra")])
KOMUNA = ("Komuna", [("0", "KOSOVA"), ("1", "Deçan"), ("12", "Leposaviq")])


def test_parse_count_reads_numbers_and_the_ask_missing_marker():
    assert parse_count("1739825") == 1739825
    assert parse_count(".") is None          # mungese = NULL, kurre 0


def test_parse_count_rejects_unknown_markers():
    with pytest.raises(ValueError):
        parse_count("..")                     # nje shenues i ri duhet me deshtu me ze


def test_year_from_title_needs_exactly_one_year():
    assert year_from_title("Popullsia ... grupmoshës 2024 (me vlerësim)") == 2024
    with pytest.raises(ValueError):
        year_from_title("Popullsia 2011 dhe 2024")
    with pytest.raises(ValueError):
        year_from_title("Popullsia pa vit")


def test_transform_pop01_takes_the_year_from_the_label_and_keeps_missing_as_null():
    bronze = pxweb_bronze(
        "POP-01",
        [("Vti", [("0", "2011"), ("1", "2024")]), GJINIA, KOMUNA, ("Grup-Mosha", [("0", "Gjithsej")])],
        [(["0", "0", "12", "0"], "."), (["1", "0", "12", "0"], "3185"), (["1", "0", "1", "0"], "38000")],
    )
    df = transform_pop01(bronze, "data/bronze/ask/POP_01_x.json")

    assert sorted(df["year"].unique()) == [2011, 2024]        # "Vti" kod 0/1, viti vjen nga etiketa
    north_2011 = df[(df["year"] == 2011) & (df["municipality_code_ask"] == "12")].iloc[0]
    assert pd.isna(north_2011["population"]) and bool(north_2011["is_missing"])
    assert df.loc[df["municipality_code_ask"] == "12", "is_northern_municipality"].all()
    assert not df.loc[df["municipality_code_ask"] == "1", "is_northern_municipality"].any()


def test_transform_pop04_reads_municipalities_from_the_misnamed_viti_variable():
    bronze = pxweb_bronze(
        "POP-04",
        [("Viti", [("0", "KOSOVA"), ("12", "Leposaviq")]), GJINIA, ("Grupmosha", [("0", "Gjithsej")])],
        [(["0", "0", "0"], "1602515"), (["12", "0", "0"], "9485")],
        title="Popullsia sipas komunës, gjinisë dhe grupmoshës 2024 (me vlerësim)",
    )
    df = transform_pop04(bronze, "x")
    assert set(df["municipality_code_ask"]) == {"0", "12"}    # "Viti" mban komunat, jo vitin
    assert (df["year"] == 2024).all()                         # viti nga titulli


def test_transform_pop01_fails_loudly_when_ask_renames_a_variable():
    bronze = pxweb_bronze("POP-01", [("Viti", [("0", "2011")]), GJINIA, KOMUNA, ("Grup-Mosha", [("0", "Gjithsej")])],
                          [(["0", "0", "0", "0"], "1")])
    with pytest.raises(KeyError):
        transform_pop01(bronze, "x")


def test_municipalities_vs_kosovo_total_reports_only_differences():
    rows = []
    for code, value in [("0", 30), ("1", 10), ("2", 20)]:             # 10 + 20 = 30: ne rregull
        rows.append({"register_id": "POP-01", "year": 2024, "sex_code": "0", "age_group_code": "0",
                     "municipality_code_ask": code, "population": value})
    for code, value in [("0", 31), ("1", 10), ("2", 20)]:             # 31 != 30: ndryshim
        rows.append({"register_id": "POP-01", "year": 2024, "sex_code": "1", "age_group_code": "0",
                     "municipality_code_ask": code, "population": value})
    differences = municipalities_vs_kosovo_total(pd.DataFrame(rows))
    assert len(differences) == 1
    assert differences.iloc[0]["sex_code"] == "1" and differences.iloc[0]["difference"] == 1
