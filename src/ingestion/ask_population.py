"""bon download popullsin nga ASK dhe i ruan te dhenat raw ne bronze (me gabime)"""
from pathlib import Path

from src.ingestion.ask_tables import collect

PIPELINE_NAME = "ask_population"
POPULATION_TABLES = ["POP-01", "POP-04"]  # regjistron id nga docs/regjistri_i_burimeve.csv


def run() -> list[Path]:
    """Downloado gjith tabelat e popullsis. Nje deshtim nuk i nal tjerat"""
    return collect(PIPELINE_NAME, POPULATION_TABLES)


if __name__ == "__main__":
    run()
