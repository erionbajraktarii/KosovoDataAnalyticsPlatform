"""Bronze -> Silver per ASK popullata (POP-01)."""
import pandas as pd
from sqlalchemy.exc import SQLAlchemyError

from config import settings
from src.database import audit
from src.database.silver_loader import load_silver_table
from src.transformation.common import latest_bronze_file, read_json, save_silver
from src.transformation.population import SILVER_DTYPES, transform_pop01, transform_pop04
from src.utils.logger import get_logger
from src.validation.population_checks import municipalities_vs_kosovo_total

logger = get_logger(__name__)

PIPELINE_NAME = "silver_population"
SILVER_TABLE = "AskPopulation"

# register id -> (Bronze file prefix, funksion qe e shndrron ne rreshta Silver)
TABLES = {
    "POP-01": ("POP_01", transform_pop01),
    "POP-04": ("POP_04", transform_pop04),
}

def run() -> None:
    run_id = audit.start_run(PIPELINE_NAME, ",".join(TABLES))  # source_id "POP-01,POP-04"
    try:
        frames = []
        for register_id, (file_prefix, transform) in TABLES.items():
            path = latest_bronze_file("ask", file_prefix)
            source_file = str(path.relative_to(settings.PROJECT_ROOT))
            df = transform(read_json(path), source_file)
            logger.info(
                "%s: %s rows from %s, years %s, %s missing values",
                register_id, len(df), path.name, sorted(df["year"].unique().tolist()), int(df["is_missing"].sum()),
            )
            frames.append(df)

        df = pd.concat(frames, ignore_index=True)

        differences = municipalities_vs_kosovo_total(df)
        if differences.empty:
            logger.info("Check passed: shuma e gjith komunave japin totalin e KOSOVA ne cdo tabel")
        else:
            # nje gabim, jo nje error, kshtu e ka postu ASK. Statistikat shkojn si jan shkru ne ASK
            logger.warning(
                "Check: municipalities differ from the KOSOVA total in %s combinations:\n%s",
                len(differences), differences.to_string(index=False),
            )
        parquet_path = save_silver(df, "ask_population")
        load_silver_table(df, SILVER_TABLE, SILVER_DTYPES)
        logger.info("Saved %s and loaded silver.%s (%s rows)", parquet_path.name, SILVER_TABLE, len(df))
        audit.finish_run(run_id, "Succeeded", rows_read=len(df), output_file=f"silver.{SILVER_TABLE}")
    except (FileNotFoundError, KeyError, ValueError, SQLAlchemyError) as error:
        logger.error("Silver population failed - %s", error)
        audit.finish_run(run_id, "Failed", error_message=str(error))
        raise  # stop me full errorin: nje transformim nuk deshton ne qetsi


if __name__ == "__main__":
    run()