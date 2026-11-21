"""boni load dimensionet Gold: gold.DimMunicipality, gold.DimSex, gold.DimAgeGroup."""
import pandas as pd
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from src.database import audit
from src.database.connection import get_engine
from src.gold import demographics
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

MERGE_SEX = text("""
MERGE gold.DimSex AS target
USING (SELECT CAST(:code AS NVARCHAR(10))     AS SexCode,
              CAST(:name_sq AS NVARCHAR(50))  AS SexNameSq,
              CAST(:ask_code AS NVARCHAR(10)) AS AskCode,
              CAST(:is_total AS BIT)          AS IsTotal,
              CAST(:sort_order AS TINYINT)    AS SortOrder) AS source
ON target.SexCode = source.SexCode
WHEN MATCHED THEN
    UPDATE SET SexNameSq = source.SexNameSq,
               AskCode = source.AskCode,
               IsTotal = source.IsTotal,
               SortOrder = source.SortOrder,
               UpdatedAtUtc = SYSUTCDATETIME()
WHEN NOT MATCHED THEN
    INSERT (SexCode, SexNameSq, AskCode, IsTotal, SortOrder)
    VALUES (source.SexCode, source.SexNameSq, source.AskCode, source.IsTotal, source.SortOrder);
""")

MERGE_AGE_GROUP = text("""
MERGE gold.DimAgeGroup AS target
USING (SELECT CAST(:code AS NVARCHAR(10))     AS AgeGroupCode,
              CAST(:name_sq AS NVARCHAR(50))  AS AgeGroupNameSq,
              CAST(:ask_code AS NVARCHAR(10)) AS AskCode,
              CAST(:age_from AS TINYINT)      AS AgeFrom,
              CAST(:age_to AS TINYINT)        AS AgeTo,
              CAST(:is_total AS BIT)          AS IsTotal,
              CAST(:sort_order AS TINYINT)    AS SortOrder) AS source
ON target.AgeGroupCode = source.AgeGroupCode
WHEN MATCHED THEN
    UPDATE SET AgeGroupNameSq = source.AgeGroupNameSq,
               AskCode = source.AskCode,
               AgeFrom = source.AgeFrom,
               AgeTo = source.AgeTo,
               IsTotal = source.IsTotal,
               SortOrder = source.SortOrder,
               UpdatedAtUtc = SYSUTCDATETIME()
WHEN NOT MATCHED THEN
    INSERT (AgeGroupCode, AgeGroupNameSq, AskCode, AgeFrom, AgeTo, IsTotal, SortOrder)
    VALUES (source.AgeGroupCode, source.AgeGroupNameSq, source.AskCode, source.AgeFrom,
            source.AgeTo, source.IsTotal, source.SortOrder);
""")

COUNT_SEX = text("SELECT COUNT(*) FROM gold.DimSex")
COUNT_AGE_GROUP = text("SELECT COUNT(*) FROM gold.DimAgeGroup")

# kodet/emrat e ASK per gjinine dhe grupmoshen, me emra kolonash te njejte per check_ask_labels
SILVER_ASK_SEXES = text("""
SELECT DISTINCT register_id, sex_code AS ask_code, sex_sq AS ask_name
FROM silver.AskPopulation
""")

SILVER_ASK_AGE_GROUPS = text("""
SELECT DISTINCT register_id, age_group_code AS ask_code, age_group_sq AS ask_name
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


def _check_silver_codes(reference: pd.DataFrame, query, label: str) -> None:
    silver_pairs = pd.read_sql(query, get_engine())
    problems = demographics.check_ask_labels(reference, silver_pairs)
    if problems:
        raise ValueError(f"ASK {label} codes don't match the reference list:\n" + "\n".join(problems))
    logger.info("Check passed: gjitha %s kodet/emrat e ASK per %s perputhen", len(silver_pairs), label)


def _merge(statement, rows: list[dict], count_query, table: str) -> int:
    with get_engine().begin() as conn:  # nje transaksion per tabele: krejt rreshtat ose asnjo
        conn.execute(statement, rows)
        total = conn.execute(count_query).scalar_one()
    logger.info("%s now has %s rows", table, total)
    return total


def load_dim_sex() -> int:
    reference = demographics.load_sex_reference()
    _check_silver_codes(reference, SILVER_ASK_SEXES, "sex")
    rows = [
        {
            "code": row.sex_code,
            "name_sq": row.name_sq,
            "ask_code": row.ask_code or None,
            "is_total": int(row.is_total),
            "sort_order": int(row.sort_order),  # numpy int -> int i Python per pyodbc
        }
        for row in reference.itertuples()
    ]
    return _merge(MERGE_SEX, rows, COUNT_SEX, "gold.DimSex")


def load_dim_age_group() -> int:
    reference = demographics.load_age_group_reference()
    _check_silver_codes(reference, SILVER_ASK_AGE_GROUPS, "age group")
    rows = [
        {
            "code": row.age_group_code,
            "name_sq": row.name_sq,
            "ask_code": row.ask_code or None,
            "age_from": None if pd.isna(row.age_from) else int(row.age_from),  # NaN/None -> NULL
            "age_to": None if pd.isna(row.age_to) else int(row.age_to),
            "is_total": int(row.is_total),
            "sort_order": int(row.sort_order),  # numpy int -> int i Python per pyodbc
        }
        for row in reference.itertuples()
    ]
    return _merge(MERGE_AGE_GROUP, rows, COUNT_AGE_GROUP, "gold.DimAgeGroup")


# (emri ne audit, funksioni, tabela). Renditja s'ka rendesi: dimensionet nuk varen nga njera-tjetra.
DIMENSIONS = [
    ("DimMunicipality", load_dim_municipality, "gold.DimMunicipality"),
    ("DimSex", load_dim_sex, "gold.DimSex"),
    ("DimAgeGroup", load_dim_age_group, "gold.DimAgeGroup"),
]


def run() -> None:
    """nje rresht ne audit per qdo dimension; nese njera deshton, ndalojme (raise)."""
    for source_id, loader, table in DIMENSIONS:
        run_id = audit.start_run(PIPELINE_NAME, source_id)
        try:
            total = loader()
            audit.finish_run(run_id, "Succeeded", rows_read=total, output_file=table)
        except (FileNotFoundError, KeyError, ValueError, SQLAlchemyError) as error:
            logger.error("Gold dimension %s failed - %s", source_id, error)
            audit.finish_run(run_id, "Failed", error_message=str(error))
            raise


if __name__ == "__main__":
    run()
