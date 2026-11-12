"""Bronze -> Silver per indikatort e World Bank."""
import pandas as pd
from sqlalchemy.exc import SQLAlchemyError

from config import settings
from config.sources import WORLD_BANK_INDICATORS
from src.database import audit
from src.database.silver_loader import load_silver_table
from src.transformation.common import latest_bronze_file, read_json, save_silver
from src.transformation.economy import SILVER_DTYPES, transform_world_bank
from src.utils.logger import get_logger

logger = get_logger(__name__)

PIPELINE_NAME = "silver_economy"
SILVER_TABLE = "WorldBankIndicator"


def run() -> None:
    run_id = audit.start_run(PIPELINE_NAME, "World Bank")
    try:
        frames = []
        for code, details in WORLD_BANK_INDICATORS.items():
            path = latest_bronze_file("world_bank", code.replace(".", "_"))
            df = transform_world_bank(read_json(path), details, str(path.relative_to(settings.PROJECT_ROOT)))
            logger.info("%s: %s vite, %s pa ndonje vler", code, len(df), int(df["value"].isna().sum()))
            frames.append(df)

        combined = pd.concat(frames, ignore_index=True)
        parquet_path = save_silver(combined, "world_bank_indicator")
        load_silver_table(combined, SILVER_TABLE, SILVER_DTYPES)
        logger.info("Ruajt %s dhe u bo load silver.%s (%s rows)", parquet_path.name, SILVER_TABLE, len(combined))
        audit.finish_run(run_id, "Succeeded", rows_read=len(combined), output_file=f"silver.{SILVER_TABLE}")
    except (FileNotFoundError, KeyError, ValueError, SQLAlchemyError) as error:
        logger.error("Silver economy failed - %s", error)
        audit.finish_run(run_id, "Failed", error_message=str(error))
        raise


if __name__ == "__main__":
    run()