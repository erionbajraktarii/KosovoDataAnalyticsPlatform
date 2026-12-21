"""Testet e listave te referencave (config/*.csv, regjistri) dhe kalendarit - pa databaze."""
from datetime import date

import pandas as pd

from src.gold import demographics, indicators, municipalities, periods, source_register


def test_municipalities_reference_is_valid():
    reference = municipalities.load_reference()
    assert len(reference) == 39
    assert int(reference["is_kosovo_total"].sum()) == 1
    assert int(reference["is_northern"].sum()) == 4


def test_ask_label_check_catches_a_reordered_list():
    reference = municipalities.load_reference()
    silver = pd.DataFrame([{"register_id": "POP-01", "municipality_code_ask": "1", "municipality_name_ask": "Prishtinë"}])
    problems = municipalities.check_ask_labels(reference, silver)
    assert problems and "expected one of" in problems[0]


def test_age_groups_are_contiguous_with_one_open_end():
    groups = demographics.load_age_group_reference()
    assert len(groups) == 19
    assert demographics._age_range_problems(groups.astype(str).replace({"<NA>": ""})) == []


def test_calendar_has_every_period_once():
    df = periods.build_periods(2024, 2024)
    assert df["period_type"].value_counts().to_dict() == {"Month": 12, "Quarter": 4, "Year": 1}
    february = df[df["period_code"] == "2024-M02"].iloc[0]
    assert february["end_date"] == date(2024, 2, 29)            # vit i brishte
    assert df.sort_values("sort_order")["start_date"].is_monotonic_increasing


def test_indicator_codes_fit_the_database_and_units_are_known():
    reference = indicators.load_indicator_reference()            # ndalon vete nese diqka nuk shkon
    assert len(reference) == 17
    percentages = reference[reference["unit_code"] == "Percent"]
    assert not percentages["is_additive"].any()                  # perqindjet nuk mblidhen kurre


def test_source_register_loads_and_cleans_urls():
    register = source_register.load_register()
    assert len(register) == 34
    world_bank = register[register["source_code"] == "ECO-08"].iloc[0]
    assert pd.isna(world_bank["url_sq"])                         # "Nuk ka version në shqip" -> NULL


def test_municipality_map_matches_every_municipality_code():
    import json
    from src.gold import municipality_map

    reference = municipalities.load_reference()
    names = {r.municipality_code: r.map_name for r in reference[~reference["is_kosovo_total"]].itertuples()}
    topology = json.loads(municipality_map.SOURCE_MAP.read_text(encoding="utf-8"))
    shapes = [g["properties"]["shapeName"] for g in next(iter(topology["objects"].values()))["geometries"]]
    assert len(shapes) == 38
    assert municipality_map.check_map_names(names, shapes) == []


def test_municipality_map_check_catches_a_missing_shape():
    from src.gold.municipality_map import check_map_names

    problems = check_map_names({"PRI": "Municipality of Pristina", "MIV": "Municipality of North Mitrovica"},
                               ["Municipality of Pristina", "Municipality of Mitrovica"])
    assert "no shape for municipality codes ['MIV']" in problems[0]
    assert "Municipality of Mitrovica" in problems[1]
