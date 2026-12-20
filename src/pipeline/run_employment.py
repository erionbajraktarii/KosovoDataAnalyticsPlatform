"""Bronze -> Silver per tregun e punes (EMP-01, Anketa e Fuqise Punetore)."""
from sqlalchemy.exc import SQLAlchemyError

from config import settings
from src.database import audit
from src.database.silver_loader import load_silver_table
from src.transformation.common import latest_bronze_file, read_json, save_silver
from src.transformation.employment import SILVER_DTYPES, transform_emp01
from src.utils.logger import get_logger

logger = get_logger(__name__)

PIPELINE_NAME = "silver_employment"
SILVER_TABLE = "AskLabourMarket"


def run() -> None:
    run_id = audit.start_run(PIPELINE_NAME, "EMP-01")
    try:
        path = latest_bronze_file("ask", "EMP-01")
        df = transform_emp01(read_json(path), str(path.relative_to(settings.PROJECT_ROOT)))
        logger.info("EMP-01: %s rows from %s, %s indicators, years %s-%s, %s missing values",
                    len(df), path.name, df["indicator_code"].nunique(),
                    df["year"].min(), df["year"].max(), int(df["is_missing"].sum()))

        parquet_path = save_silver(df, "ask_labour_market")
        load_silver_table(df, SILVER_TABLE, SILVER_DTYPES)
        logger.info("Ruajt %s dhe u bo load silver.%s (%s rows)", parquet_path.name, SILVER_TABLE, len(df))
        audit.finish_run(run_id, "Succeeded", rows_read=len(df), output_file=f"silver.{SILVER_TABLE}")
    except (FileNotFoundError, KeyError, ValueError, SQLAlchemyError) as error:
        logger.error("Silver employment failed - %s", error)
        audit.finish_run(run_id, "Failed", error_message=str(error))
        raise


if __name__ == "__main__":
    run()
