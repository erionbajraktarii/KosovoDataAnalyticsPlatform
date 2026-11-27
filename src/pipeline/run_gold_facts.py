"""boni load tabelat e fakteve Gold, tash per tash: gold.FactPopulation (nga silver.AskPopulation)."""
from collections import Counter

import pandas as pd
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from src.database import audit
from src.database.connection import get_engine
from src.gold import demographics
from src.gold.municipalities import check_ask_labels, load_reference
from src.utils.logger import get_logger

logger = get_logger(__name__)

PIPELINE_NAME = "gold_facts"

# burimet qe FactPopulation i njeh. Duhet me qene te njejta me CASE-in e ObservationType ne
# MERGE_POPULATION me poshte: nje burim i ri ndryshohet ne te dy vendet ne te njejtin commit.
POPULATION_SOURCES = {"POP-01", "POP-04"}

# Silver -> qelsat e dimensioneve, krejt brenda SQL Server (set-based: nje urdher per 6669 rreshta).
# Kodet e ASK perkthehen permes AskCode ne dimensione - etiketat kontrollohen ne Python para ketij hapi.
POPULATION_SOURCE_ROWS = """
SELECT s.SourceKey, p.PeriodKey, m.MunicipalityKey, sx.SexKey, a.AgeGroupKey, i.IndicatorKey,
       ap.population AS Population,
       CASE ap.register_id
           WHEN N'POP-01' THEN N'CensusEnumerated'
           WHEN N'POP-04' THEN N'CensusWithEstimates'
       END AS ObservationType,   -- burim i panjohur -> NULL -> NOT NULL e refuzon
       CAST(CASE WHEN ap.register_id = N'POP-04' AND (m.IsNorthern = 1 OR m.IsKosovoTotal = 1)
                 THEN 1 ELSE 0 END AS BIT) AS IsEstimate,
       ap.source_file AS SourceFile,
       ap.downloaded_at_utc AS DownloadedAtUtc
FROM silver.AskPopulation AS ap
JOIN gold.DimSource       AS s  ON s.SourceCode = ap.register_id
JOIN gold.DimPeriod       AS p  ON p.PeriodType = N'Year' AND p.[Year] = ap.[year]
JOIN gold.DimMunicipality AS m  ON m.AskCode = ap.municipality_code_ask
JOIN gold.DimSex          AS sx ON sx.AskCode = ap.sex_code
JOIN gold.DimAgeGroup     AS a  ON a.AskCode = ap.age_group_code
JOIN gold.DimIndicator    AS i  ON i.IndicatorCode = N'POP_COUNT'
"""

# sa rreshta Silver gjejne qelsa ne te gjitha dimensionet (JOIN i hjek pa zhurme ata qe s'gjejne)
COUNT_JOINED = text(f"SELECT COUNT(*) FROM ({POPULATION_SOURCE_ROWS}) AS joined")  # konstante jone, pa input
COUNT_SILVER = text("SELECT COUNT(*) FROM silver.AskPopulation")
SILVER_REGISTER_IDS = text("SELECT DISTINCT register_id FROM silver.AskPopulation")

# shto te rejat, perditeso vetem ato qe ndryshuan, mos fshi kurr.
# "EXISTS (SELECT burimi EXCEPT SELECT target)" = a ndryshon ndonje kolon? EXCEPT i trajton NULL si te barabarta,
# kshtu NULL -> NULL nuk llogaritet ndryshim (nje "<>" i thjesht do gabonte me NULL).
MERGE_POPULATION = text(f"""
MERGE gold.FactPopulation AS target
USING ({POPULATION_SOURCE_ROWS}) AS source
ON  target.SourceKey = source.SourceKey
AND target.PeriodKey = source.PeriodKey
AND target.MunicipalityKey = source.MunicipalityKey
AND target.SexKey = source.SexKey
AND target.AgeGroupKey = source.AgeGroupKey
AND target.IndicatorKey = source.IndicatorKey
WHEN MATCHED AND EXISTS (
        SELECT source.Population, source.ObservationType, source.IsEstimate, source.SourceFile, source.DownloadedAtUtc
        EXCEPT
        SELECT target.Population, target.ObservationType, target.IsEstimate, target.SourceFile, target.DownloadedAtUtc)
    THEN UPDATE SET Population = source.Population,
                    ObservationType = source.ObservationType,
                    IsEstimate = source.IsEstimate,
                    SourceFile = source.SourceFile,
                    DownloadedAtUtc = source.DownloadedAtUtc,
                    UpdatedAtUtc = SYSUTCDATETIME()
WHEN NOT MATCHED BY TARGET THEN
    INSERT (SourceKey, PeriodKey, MunicipalityKey, SexKey, AgeGroupKey, IndicatorKey,
            Population, ObservationType, IsEstimate, SourceFile, DownloadedAtUtc)
    VALUES (source.SourceKey, source.PeriodKey, source.MunicipalityKey, source.SexKey, source.AgeGroupKey,
            source.IndicatorKey, source.Population, source.ObservationType, source.IsEstimate,
            source.SourceFile, source.DownloadedAtUtc)
OUTPUT $action;
""")

FACT_SUMMARY = text("""
SELECT s.SourceCode, p.[Year], COUNT(*) AS Rows,
       SUM(CASE WHEN f.Population IS NULL THEN 1 ELSE 0 END) AS NullRows,
       SUM(CAST(f.IsEstimate AS INT)) AS EstimateRows
FROM gold.FactPopulation AS f
JOIN gold.DimSource AS s ON s.SourceKey = f.SourceKey
JOIN gold.DimPeriod AS p ON p.PeriodKey = f.PeriodKey
GROUP BY s.SourceCode, p.[Year]
ORDER BY s.SourceCode, p.[Year]
""")

# kodet/emrat e ASK ne Silver (te njejtat pyetje si te run_gold_dimensions)
SILVER_MUNICIPALITIES = text("SELECT DISTINCT register_id, municipality_code_ask, municipality_name_ask FROM silver.AskPopulation")
SILVER_SEXES = text("SELECT DISTINCT register_id, sex_code AS ask_code, sex_sq AS ask_name FROM silver.AskPopulation")
SILVER_AGE_GROUPS = text("SELECT DISTINCT register_id, age_group_code AS ask_code, age_group_sq AS ask_name FROM silver.AskPopulation")


def check_population_inputs() -> int:
    """Para se me shkru: Silver duhet me perputh listat e referencave dhe me gjet qelsa per qdo rresht.

    Dimensionet mund te jene ngarkuar para se Silver te rifreskohej, prandaj etiketat e ASK
    kontrollohen prap ketu. Kthen numrin e rreshtave Silver.
    """
    engine = get_engine()
    problems = []

    unknown = sorted(set(pd.read_sql(SILVER_REGISTER_IDS, engine)["register_id"]) - POPULATION_SOURCES)
    if unknown:
        problems.append(f"silver.AskPopulation has sources FactPopulation doesn't know: {unknown}")

    problems += check_ask_labels(load_reference(), pd.read_sql(SILVER_MUNICIPALITIES, engine))
    problems += demographics.check_ask_labels(demographics.load_sex_reference(), pd.read_sql(SILVER_SEXES, engine))
    problems += demographics.check_ask_labels(
        demographics.load_age_group_reference(), pd.read_sql(SILVER_AGE_GROUPS, engine)
    )

    with engine.connect() as conn:
        silver_rows = conn.execute(COUNT_SILVER).scalar_one()
        joined_rows = conn.execute(COUNT_JOINED).scalar_one()
    if joined_rows != silver_rows:
        problems.append(
            f"only {joined_rows} of {silver_rows} Silver rows found keys in every dimension - "
            "run run_gold_dimensions first, or a reference list is missing a code"
        )

    if problems:
        raise ValueError("FactPopulation inputs are not valid:\n" + "\n".join(problems))
    logger.info("Check passed: gjitha %s rreshtat Silver kan qelsa ne qdo dimension", silver_rows)
    return silver_rows


def load_fact_population() -> int:
    silver_rows = check_population_inputs()

    with get_engine().begin() as conn:  # nje transaksion: krejt MERGE ose asgje
        actions = Counter(row[0] for row in conn.execute(MERGE_POPULATION))  # OUTPUT $action: INSERT / UPDATE
        summary = pd.read_sql(FACT_SUMMARY, conn)

    unchanged = silver_rows - sum(actions.values())
    logger.info("FactPopulation: %s inserted, %s updated, %s unchanged",
                actions.get("INSERT", 0), actions.get("UPDATE", 0), unchanged)
    logger.info("gold.FactPopulation per burim dhe vit:\n%s", summary.to_string(index=False))
    return int(summary["Rows"].sum())


def run() -> None:
    run_id = audit.start_run(PIPELINE_NAME, "FactPopulation")
    try:
        total = load_fact_population()
        audit.finish_run(run_id, "Succeeded", rows_read=total, output_file="gold.FactPopulation")
    except (FileNotFoundError, KeyError, ValueError, SQLAlchemyError) as error:
        logger.error("Gold facts failed - %s", error)
        audit.finish_run(run_id, "Failed", error_message=str(error))
        raise


if __name__ == "__main__":
    run()
