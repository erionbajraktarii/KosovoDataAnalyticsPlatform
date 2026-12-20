"""bon download tregun e punes nga ASK (Anketa e Fuqise Punetore) dhe e ruan raw ne bronze"""
from pathlib import Path

from src.ingestion.ask_tables import collect

PIPELINE_NAME = "ask_employment"
EMPLOYMENT_TABLES = ["EMP-01"]  # treguesit kryesore te tregut te punes (%), vjetore


def run() -> list[Path]:
    return collect(PIPELINE_NAME, EMPLOYMENT_TABLES)


if __name__ == "__main__":
    run()
