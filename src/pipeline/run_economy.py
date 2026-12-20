"""Bronze -> Silver per ekonomine: treguesit e World Bank dhe IHCK i ASK (ECO-01)."""
import pandas as pd
from sqlalchemy.exc import SQLAlchemyError

from config import settings
from config.sources import WORLD_BANK_INDICATORS
from src.database import audit
from src.database.silver_loader import load_silver_table
from src.transformation import prices
from src.transformation.common import latest_bronze_file, read_json, save_silver
from src.transformation.economy import SILVER_DTYPES, transform_world_bank
from src.utils.logger import get_logger

logger = get_logger(__name__)

PIPELINE_NAME = "silver_economy"
SILVER_TABLE = "WorldBankIndicator"
PRICES_TABLE = "AskPrices"


def load_world_bank() -> None:
    run_id = audit.start_run(PIPELINE_NAME, "World Bank")
    try:
        frames = []
        for code, details in WORLD_BANK_INDICATORS.items():
            path = latest_bronze_file("world_bank", code)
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


def load_prices() -> None:
    """ECO-01 -> silver.AskPrices. Mosperputhjet e ASK shkruhen si paralajmerim; numrat mbeten si i publikoi ASK."""
    run_id = audit.start_run(PIPELINE_NAME, "ECO-01")
    try:
        path = latest_bronze_file("ask", "ECO-01")
        df, warnings = prices.transform_eco01(read_json(path), str(path.relative_to(settings.PROJECT_ROOT)))
        for warning in warnings:
            logger.warning("ECO-01 ASK data: %s", warning)
        logger.info("ECO-01: %s rows from %s, %s missing values, index base change at %s",
                    len(df), path.name, int(df["is_missing"].sum()), prices.HICP_REBASE_MONTH)

        parquet_path = save_silver(df, "ask_prices")
        load_silver_table(df, PRICES_TABLE, prices.SILVER_DTYPES)
        logger.info("Ruajt %s dhe u bo load silver.%s (%s rows)", parquet_path.name, PRICES_TABLE, len(df))
        audit.finish_run(run_id, "Succeeded", rows_read=len(df), output_file=f"silver.{PRICES_TABLE}")
    except (FileNotFoundError, KeyError, ValueError, SQLAlchemyError) as error:
        logger.error("Silver prices failed - %s", error)
        audit.finish_run(run_id, "Failed", error_message=str(error))
        raise


def run() -> None:
    load_world_bank()
    load_prices()


if __name__ == "__main__":
    run()
