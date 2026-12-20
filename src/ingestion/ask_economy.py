"""bon download te dhenat ekonomike nga ASK (IHCK - cmimet e konsumit) dhe i ruan raw ne bronze"""
from pathlib import Path

from src.ingestion.ask_tables import collect

PIPELINE_NAME = "ask_economy"
ECONOMY_TABLES = ["ECO-01"]  # IHCK mujor: indeksi, ndryshimi mujor dhe vjetor


def run() -> list[Path]:
    return collect(PIPELINE_NAME, ECONOMY_TABLES)


if __name__ == "__main__":
    run()
