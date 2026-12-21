"""Harta e komunave per Power BI: kufijte e geoBoundaries (OpenStreetMap) te lidhur me KODET TONA.

Skedari burimor (config/geo/geoBoundaries-XKX-ADM2.topojson, licenca CC BY-SA 2.0) i emeron komunat
me drejtshkrime te perziera ("Municipality of Pristina", "North Mitrovica", "Drenas"). Kurre nuk
lidhemi me emra: config/municipalities.csv ka kolonen map_name me emrin e sakte te formes, dhe ky
modul shkruan nje harte te re ku qdo forme mban vetem kodin tone (kodi) dhe emrin zyrtar (komuna).
Power BI (Shape map) lidh harten me Komuna[Kodi i komunës].

    python -m src.gold.municipality_map
"""
import json
from pathlib import Path

from config import settings
from src.gold.municipalities import load_reference
from src.utils.logger import get_logger

logger = get_logger(__name__)

SOURCE_MAP = settings.PROJECT_ROOT / "config" / "geo" / "geoBoundaries-XKX-ADM2.topojson"
# Power BI e ruan harten si "registered resource" te raportit dhe e lexon pikerisht kete skedar
OUTPUT_MAP = (settings.PROJECT_ROOT / "powerbi" / "KosovoAnalytics.Report" / "StaticResources"
              / "RegisteredResources" / "komunat_e_kosoves.topojson")
OUTPUT_OBJECT = "komunat"  # emri i objektit ne TopoJSON-in e ri


def check_map_names(reference_names: dict[str, str], shape_names: list[str]) -> list[str]:
    """qdo komune (pa rreshtin e Kosoves) duhet me pas sakt nje forme, dhe qdo forme nje komune.

    reference_names: {kodi yne: map_name}; shape_names: shapeName e qdo forme ne harte.
    """
    problems = []
    duplicates = sorted({name for name in shape_names if shape_names.count(name) > 1})
    if duplicates:
        problems.append(f"map has duplicate shape names: {duplicates}")
    missing = sorted(code for code, name in reference_names.items() if name not in shape_names)
    if missing:
        problems.append(f"no shape for municipality codes {missing}")
    unused = sorted(set(shape_names) - set(reference_names.values()))
    if unused:
        problems.append(f"shapes not in municipalities.csv map_name: {unused}")
    return problems


def build_municipality_map(source: Path = SOURCE_MAP, output: Path = OUTPUT_MAP) -> int:
    """Shkruan harten me kodet tona; kthen numrin e formave."""
    reference = load_reference()
    municipalities = reference[~reference["is_kosovo_total"]]
    by_map_name = {row.map_name: row for row in municipalities.itertuples()}
    reference_names = {row.municipality_code: row.map_name for row in municipalities.itertuples()}

    topology = json.loads(source.read_text(encoding="utf-8"))
    (object_name, geometry_collection), = topology["objects"].items()  # pritet sakt nje objekt
    geometries = geometry_collection["geometries"]

    problems = check_map_names(reference_names, [g["properties"]["shapeName"] for g in geometries])
    if problems:
        raise ValueError(f"{source.name} doesn't match municipalities.csv:\n" + "\n".join(problems))

    for geometry in geometries:
        row = by_map_name[geometry["properties"]["shapeName"]]
        # vetem kodi yne dhe emri zyrtar mbeten; ID-te dhe emrat e OSM s'i duhen raportit
        geometry["properties"] = {"kodi": row.municipality_code, "komuna": row.name_sq}
    topology["objects"] = {OUTPUT_OBJECT: geometry_collection}

    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(topology, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    logger.info("Harta: %s forma nga '%s' -> %s (%s KB)", len(geometries), object_name,
                output.relative_to(settings.PROJECT_ROOT), output.stat().st_size // 1024)
    return len(geometries)


if __name__ == "__main__":
    build_municipality_map()
