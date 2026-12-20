"""Testet e ekonomise: World Bank (faqet, gabimet me HTTP 200) dhe IHCK i ASK (thyerja e bazes, 2007M1)."""
from unittest import mock

import pandas as pd
import pytest

from conftest import pxweb_bronze
from src.ingestion import world_bank
from src.transformation import prices
from src.transformation.common import parse_number, to_naive_utc
from src.transformation.economy import transform_world_bank
from src.utils.file_utils import bronze_file_prefix

VARIABLA = ("variabla", [("0", "Indeksi (2015 = 100)"), ("1", "Ndryshimi mujor në përqindje"),
                         ("2", "Ndryshimi vjetor në përqindje")])


# --- ndihmesit e perbashket ------------------------------------------------------------------

def test_bronze_file_prefix_is_the_same_rule_for_every_source():
    assert bronze_file_prefix("POP-01") == "POP_01"
    assert bronze_file_prefix("NY.GDP.MKTP.CD") == "NY_GDP_MKTP_CD"


def test_parse_number_markers():
    assert parse_number(" 5.9 ", {".", ":"}) == 5.9
    assert parse_number(":", {".", ":"}) is None
    with pytest.raises(ValueError):
        parse_number("x", {".", ":"})


def test_to_naive_utc_rejects_an_invalid_time():
    assert to_naive_utc("2026-11-10T17:36:16+00:00") == pd.Timestamp("2026-11-10 17:36:16")
    with pytest.raises(ValueError):
        to_naive_utc("")


# --- World Bank --------------------------------------------------------------------------------

def fake_response(payload):
    response = mock.Mock()
    response.raise_for_status = lambda: None
    response.json = lambda: payload
    return response


def test_world_bank_reads_every_page_and_stops():
    pages_asked = []

    def fake_get(url, params, timeout):
        pages_asked.append(params["page"])
        return fake_response([{"page": params["page"], "pages": 3, "total": 3}, [{"x": params["page"]}]])

    with mock.patch.object(world_bank.requests, "get", side_effect=fake_get):
        result = world_bank.fetch_indicator("NY.GDP.MKTP.CD")
    assert pages_asked == [1, 2, 3]
    assert len(result["pages"]) == 3 and result["total_records"] == 3
    assert "page" not in result["request_params"]


def test_world_bank_error_with_http_200_is_an_error():
    error = [{"message": [{"id": "120", "key": "Invalid value"}]}]
    with mock.patch.object(world_bank.requests, "get", return_value=fake_response(error)):
        with pytest.raises(world_bank.WorldBankAPIError):
            world_bank.fetch_indicator("NOT.A.CODE")


def test_transform_world_bank_keeps_missing_years_as_null():
    bronze = {"downloaded_at_utc": "2026-11-10T17:36:16+00:00", "pages": [[{}, [
        {"indicator": {"id": "NY.GDP.MKTP.CD", "value": "GDP"}, "countryiso3code": "XKX", "date": "2007", "value": None},
        {"indicator": {"id": "NY.GDP.MKTP.CD", "value": "GDP"}, "countryiso3code": "XKX", "date": "2008", "value": 5.0e9},
    ]]]}
    details = {"register_id": "ECO-08", "name_sq": "BPV", "unit_sq": "USD aktuale"}
    df = transform_world_bank(bronze, details, "x").set_index("year")
    assert pd.isna(df.loc[2007, "value"]) and df.loc[2008, "value"] == 5.0e9


# --- IHCK (ECO-01) -----------------------------------------------------------------------------

def hicp_series(rebase_at: str | None):
    """24 muaj (2025-2026) me rritje 1 % ne muaj; nga `rebase_at` indeksi kalon ne baze 2025=100.

    Fillon rreth 130 (si IHCK i vertete ne bazen 2015) qe kalimi ne 2025=100 te jete nje renie e madhe.
    """
    periods = [f"{year}M{month:02d}" for year in (2025, 2026) for month in range(1, 13)]
    index, mom, level = [], [], 130.0
    for period in periods:
        level *= 1.01
        index.append(level)
        mom.append(1.0)
    index = pd.Series(index, index=periods)
    if rebase_at:
        average_2025 = index[[p.startswith("2025") for p in periods]].mean()
        index[[p >= rebase_at for p in periods]] = index[[p >= rebase_at for p in periods]] / average_2025 * 100
    return index, pd.Series(mom, index=periods)


def test_rebase_is_accepted_only_at_the_expected_month(monkeypatch):
    monkeypatch.setattr(prices, "HICP_REBASE_MONTH", "2026M04")
    index, mom = hicp_series(rebase_at="2026M04")
    assert prices.check_hicp_rebase(index, mom) == []

    monkeypatch.setattr(prices, "HICP_REBASE_MONTH", "2026M05")
    with pytest.raises(ValueError, match="found \\['2026M04'\\]"):
        prices.check_hicp_rebase(index, mom)


def test_rebase_check_fails_when_there_is_no_break(monkeypatch):
    monkeypatch.setattr(prices, "HICP_REBASE_MONTH", "2026M04")
    index, mom = hicp_series(rebase_at=None)
    with pytest.raises(ValueError, match="found \\[\\]"):
        prices.check_hicp_rebase(index, mom)


def test_small_ask_inconsistency_is_a_warning_not_an_error(monkeypatch):
    monkeypatch.setattr(prices, "HICP_REBASE_MONTH", "2026M04")
    index, mom = hicp_series(rebase_at="2026M04")
    mom["2025M04"] = 3.0                         # si 2025M04 e verteta: 2.0 % ne vend te 0.2 %
    warnings = prices.check_hicp_rebase(index, mom)
    assert len(warnings) == 1 and warnings[0].startswith("2025M04")


def test_transform_eco01_normalises_2007m1_and_splits_the_index(monkeypatch):
    monkeypatch.setattr(prices, "check_hicp_rebase", lambda index, mom: [])  # thyerja testohet me lart
    monkeypatch.setattr(prices, "HICP_REBASE_MONTH", "2026M04")
    bronze = pxweb_bronze(
        "ECO-01",
        [("Viti/muaji", [("2007M1", "2007M1"), ("2026M04", "2026M04")]), VARIABLA],
        [(["2007M1", "0"], "79.4"), (["2007M1", "1"], "0.9"), (["2007M1", "2"], "2.3"),
         (["2026M04", "0"], "106.6"), (["2026M04", "1"], "1.1"), (["2026M04", "2"], ":")],
    )
    df, warnings = prices.transform_eco01(bronze, "x")
    january = df[df["period_code_ask"] == "2007M1"]
    assert set(january["month"]) == {1} and set(january["year"]) == {2007}
    codes = dict(zip(df["period_code_ask"] + "/" + df["indicator_code"], df["value"]))
    assert codes["2007M1/HICP_INDEX_2015"] == 79.4
    assert codes["2026M04/HICP_INDEX_2025"] == 106.6
    assert pd.isna(codes["2026M04/HICP_YOY_PCT"])      # ":" -> NULL
