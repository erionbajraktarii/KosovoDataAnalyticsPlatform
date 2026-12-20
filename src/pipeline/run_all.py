"""I gjithe pipeline-i me nje komande: Bronze (shkarkimi) -> Silver -> Gold (dimensionet, faktet).

    python -m src.pipeline.run_all                  # shkarko te dhena te reja dhe ndertoji te gjitha
    python -m src.pipeline.run_all --skip-download  # perdor skedaret Bronze qe ekzistojne (pa internet)

Rendi ka rendesi: Silver lexon Bronze, faktet Gold kane nevoje per dimensionet. Hapat Silver dhe Gold
ndalojne me gabim (raise), keshtu qe nje hap i deshtuar nuk le pas nje Gold gjysem te ngarkuar.
Shkarkimet nuk ndalojne: nese nje burim s'pergjigjet, Silver perdor skedarin Bronze me te fundit qe ka.
"""
import argparse
import time
from collections.abc import Callable

from src.ingestion import ask_economy, ask_employment, ask_population, world_bank
from src.pipeline import run_economy, run_employment, run_gold_dimensions, run_gold_facts, run_population
from src.utils.logger import get_logger

logger = get_logger(__name__)

DOWNLOADS: list[tuple[str, Callable[[], object]]] = [
    ("Bronze: World Bank", world_bank.run),
    ("Bronze: ASK popullsia", ask_population.run),
    ("Bronze: ASK tregu i punes", ask_employment.run),
    ("Bronze: ASK cmimet", ask_economy.run),
]

BUILD: list[tuple[str, Callable[[], None]]] = [
    ("Silver: popullsia", run_population.run),
    ("Silver: ekonomia (World Bank + IHCK)", run_economy.run),
    ("Silver: tregu i punes", run_employment.run),
    ("Gold: dimensionet", run_gold_dimensions.run),
    ("Gold: faktet", run_gold_facts.run),
]


def main(skip_download: bool = False) -> None:
    started = time.perf_counter()
    steps = BUILD if skip_download else DOWNLOADS + BUILD
    for number, (name, step) in enumerate(steps, start=1):
        logger.info("=== [%s/%s] %s", number, len(steps), name)
        step()
    logger.info("=== Pipeline perfundoi ne %.1f sekonda", time.perf_counter() - started)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Kosovo Data Analytics Platform: i gjithe pipeline-i.")
    parser.add_argument("--skip-download", action="store_true",
                        help="mos shkarko, ndertoje Silver dhe Gold nga skedaret Bronze ekzistues")
    main(skip_download=parser.parse_args().skip_download)
