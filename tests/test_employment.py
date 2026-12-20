"""Testet e tregut te punes (EMP-01): kodet e gjinise ndryshe nga POP-01 dhe " Femra" me hapesire."""
import pytest

from config.sources import ASK_INDICATORS
from conftest import pxweb_bronze
from src.transformation.employment import transform_emp01

GJINIA_EMP01 = ("Gjinia", [("0", "Meshkuj"), ("1", " Femra"), ("2", "Gjithsej")])  # sic e dergon ASK
LABEL_0 = ASK_INDICATORS["EMP-01"]["0"][1]


def emp01(gjinia=GJINIA_EMP01, label=LABEL_0, value="43.2"):
    return pxweb_bronze(
        "EMP-01",
        [("Variabla", [("0", label)]), ("Viti", [("2024", "2024")]), gjinia],
        [(["0", "2024", "0"], "60.6"), (["0", "2024", "1"], "25.9"), (["0", "2024", "2"], value)],
    )


def test_sex_codes_are_translated_to_our_codes():
    df = transform_emp01(emp01(), "x").set_index("sex_code")
    assert df.loc["M", "value"] == 60.6     # 0 = Meshkuj ne EMP-01 (ne POP-01 0 = Gjithsej)
    assert df.loc["F", "value"] == 25.9     # " Femra" me hapesire pranohet
    assert df.loc["T", "value"] == 43.2


def test_indicator_code_comes_from_the_mapping():
    df = transform_emp01(emp01(), "x")
    assert set(df["indicator_code"]) == {"LFS_PARTICIPATION_15_64"}
    assert (df["year"] == 2024).all()


def test_unexpected_sex_label_stops_the_load():
    swapped = ("Gjinia", [("0", "Gjithsej"), ("1", "Meshkuj"), ("2", "Femra")])  # renditja e POP-01
    with pytest.raises(ValueError, match="ASK code 0 is 'Gjithsej', expected 'Meshkuj'"):
        transform_emp01(emp01(gjinia=swapped), "x")


def test_unexpected_indicator_label_stops_the_load():
    with pytest.raises(ValueError, match="ASK code 0"):
        transform_emp01(emp01(label="Shkalla e papunësisë (15-64 vjeç)"), "x")


def test_missing_markers_become_null():
    df = transform_emp01(emp01(value=":"), "x").set_index("sex_code")
    assert df["value"].isna()["T"] and bool(df.loc["T", "is_missing"])
