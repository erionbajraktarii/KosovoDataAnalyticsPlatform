"""boni load tabelat Gold, tash per tash: gold.DimMunicipality."""
import pandas as pd
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from src.database import audit
from src.database.connection import get_engine
from src.gold.municipalities import check_ask_labels, load_reference
from src.utils.logger import get_logger

logger = get_logger(__name__)

PIPELINE_NAME = "gold_dimensions"

# Inserto komuna te reja, update ato qe ekzistojn. kurr mos fshi: faktet munen me trregu naj rresht.
# CAST i thot SQL Server tipin e qdo parametri per mos me bo guess
MERGE_MUNICIPALITY = text("""
MERGE gold.DimMunicipality AS target
USING (SELECT CAST(:code AS NVARCHAR(10))           AS MunicipalityCode,
              CAST(:name_sq AS NVARCHAR(100))       AS MunicipalityNameSq,
              CAST(:ask_code AS NVARCHAR(10))       AS AskCode,
              CAST(:is_kosovo_total AS BIT)         AS IsKosovoTotal,
              CAST(:is_northern AS BIT)             AS IsNorthern) AS source
ON target.MunicipalityCode = source.MunicipalityCode
WHEN MATCHED THEN
    UPDATE SET MunicipalityNameSq = source.MunicipalityNameSq,
               AskCode = source.AskCode,
               IsKosovoTotal = source.IsKosovoTotal,
               IsNorthern = source.IsNorthern,
               UpdatedAtUtc = SYSUTCDATETIME()
WHEN NOT MATCHED THEN
    INSERT (MunicipalityCode, MunicipalityNameSq, AskCode, IsKosovoTotal, IsNorthern)
    VALUES (source.MunicipalityCode, source.MunicipalityNameSq, source.AskCode,
            source.IsKosovoTotal, source.IsNorthern);
""")

SILVER_ASK_MUNICIPALITIES = text("""
SELECT DISTINCT register_id, municipality_code_ask, municipality_name_ask
FROM silver.AskPopulation
""")


def load_dim_municipality() -> int:
    reference = load_reference()
    logger.info("Reference list: %s rows (%s northern)", len(reference), int(reference["is_northern"].sum()))

    silver_pairs = pd.read_sql(SILVER_ASK_MUNICIPALITIES, get_engine())
    problems = check_ask_labels(reference, silver_pairs)
    if problems:
        raise ValueError("ASK codes don't match the reference list:\n" + "\n".join(problems))
    logger.info("Check passed: gjitha %s kodet/emrat e ASK perputhen me listen e references", len(silver_pairs))

    rows = [
        {
            "code": row.municipality_code,
            "name_sq": row.name_sq,
            "ask_code": row.ask_code or None,  # tekst i that -> NULL
            "is_kosovo_total": int(row.is_kosovo_total),  # True -> 1 per kolonen BIT
            "is_northern": int(row.is_northern),
        }
        for row in reference.itertuples()
    ]
    with get_engine().begin() as conn:  # nje transaksion: gjith 39 rreshtat ose asnjo
        conn.execute(MERGE_MUNICIPALITY, rows)
        total = conn.execute(text("SELECT COUNT(*) FROM gold.DimMunicipality")).scalar_one()
    logger.info("gold.DimMunicipality now has %s rows", total)
    return total


def run() -> None:
    run_id = audit.start_run(PIPELINE_NAME, "DimMunicipality")
    try:
        total = load_dim_municipality()
        audit.finish_run(run_id, "Succeeded", rows_read=total, output_file="gold.DimMunicipality")
    except (FileNotFoundError, KeyError, ValueError, SQLAlchemyError) as error:
        logger.error("Gold dimensions failed - %s", error)
        audit.finish_run(run_id, "Failed", error_message=str(error))
        raise


if __name__ == "__main__":
    run()
