"""Bronze -> Silver per ASK popullata (POP-01)."""
from sqlalchemy.exc import SQLAlchemyError

from config import settings
from src.database import audit
from src.database.silver_loader import load_silver_table
from src.transformation.common import latest_bronze_file, read_json, save_silver
from src.transformation.population import SILVER_DTYPES, transform_population
from src.utils.logger import get_logger
from src.validation.population_checks import municipalities_vs_kosovo_total

logger = get_logger(__name__)

PIPELINE_NAME = "silver_population"
SILVER_TABLE = "AskPopulation"


def run() -> None:
    run_id = audit.start_run(PIPELINE_NAME, "POP-01")
    try:
        path = latest_bronze_file("ask", "POP_01")
        source_file = str(path.relative_to(settings.PROJECT_ROOT))
        logger.info("Reading %s", source_file)

        df = transform_population(read_json(path), source_file)
        logger.info(
            "POP-01: %s rows, years %s, %s missing values",
            len(df), sorted(df["year"].unique().tolist()), int(df["is_missing"].sum()),
        )

        differences = municipalities_vs_kosovo_total(df)
        if differences.empty:
            logger.info("Check passed: komunat jan te barabarta me totalin e KOSOVA")
        else:
            logger.warning(
                "Check: komunat dallojn prej totalit te KOSOVA ne %s kombinime, p.sh \n%s",
                len(differences), differences.head(5).to_string(index=False),
            )

        parquet_path = save_silver(df, "ask_population")
        load_silver_table(df, SILVER_TABLE, SILVER_DTYPES)
        logger.info("Ruajt %s dhe u bo load silver.%s", parquet_path.name, SILVER_TABLE)
        audit.finish_run(run_id, "Succeeded", rows_read=len(df), output_file=f"silver.{SILVER_TABLE}")
    except (FileNotFoundError, KeyError, ValueError, SQLAlchemyError) as error:
        logger.error("Silver population failed - %s", error)
        audit.finish_run(run_id, "Failed", error_message=str(error))
        raise  # stop m errorin full, nje transformim nuk duhet me deshtu nqetsi


if __name__ == "__main__":
    run()