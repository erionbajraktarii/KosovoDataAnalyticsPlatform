"""boni load tabelat e fakteve Gold: FactPopulation (silver.AskPopulation), FactEconomy (silver.WorldBankIndicator
+ silver.AskPrices) dhe FactLabourMarket (silver.AskLabourMarket)."""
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

# --- FactEconomy ------------------------------------------------------------------------------

# burimet qe FactEconomy i njeh; te njejta me CASE-in e ObservationType ne ECONOMY_SOURCE_ROWS.
ECONOMY_SOURCES = {"ECO-08", "ECO-09", "ECO-10"}

# treguesi gjendet me kodin e World Bank (DimIndicator.SourceIndicatorCode), jo me emer.
ECONOMY_SOURCE_ROWS = """
SELECT s.SourceKey, p.PeriodKey, i.IndicatorKey,
       w.value AS Value,
       CASE WHEN w.register_id IN (N'ECO-08', N'ECO-09', N'ECO-10') THEN N'Compiled' END AS ObservationType,
       w.source_file AS SourceFile,
       w.downloaded_at_utc AS DownloadedAtUtc
FROM silver.WorldBankIndicator AS w
JOIN gold.DimSource    AS s ON s.SourceCode = w.register_id
JOIN gold.DimPeriod    AS p ON p.PeriodType = N'Year' AND p.[Year] = w.[year]
JOIN gold.DimIndicator AS i ON i.SourceIndicatorCode = w.indicator_code
"""

COUNT_ECONOMY_JOINED = text(f"SELECT COUNT(*) FROM ({ECONOMY_SOURCE_ROWS}) AS joined")  # konstante jone, pa input
COUNT_WORLD_BANK = text("SELECT COUNT(*) FROM silver.WorldBankIndicator")
WORLD_BANK_REGISTER_IDS = text("SELECT DISTINCT register_id FROM silver.WorldBankIndicator")

# njesia ne Silver duhet me qene e njejta si ne DimIndicator: perndryshe nje "USD" mund te behej "%"
WORLD_BANK_UNIT_MISMATCHES = text("""
SELECT DISTINCT w.indicator_code, w.unit_sq AS silver_unit, i.UnitSq AS gold_unit
FROM silver.WorldBankIndicator AS w
JOIN gold.DimIndicator AS i ON i.SourceIndicatorCode = w.indicator_code
WHERE w.unit_sq <> i.UnitSq
""")

# IHCK i ASK (ECO-01): muaji gjendet ne DimPeriod me PeriodType = Month, treguesi me kodin tone
# (Silver e ka perkthye kodin e ASK dhe e ka kontrolluar etiketen).
PRICES_SOURCE_ROWS = """
SELECT s.SourceKey, p.PeriodKey, i.IndicatorKey,
       a.value AS Value,
       CASE WHEN a.register_id = N'ECO-01' THEN N'PriceIndex' END AS ObservationType,
       a.source_file AS SourceFile,
       a.downloaded_at_utc AS DownloadedAtUtc
FROM silver.AskPrices AS a
JOIN gold.DimSource    AS s ON s.SourceCode = a.register_id
JOIN gold.DimPeriod    AS p ON p.PeriodType = N'Month' AND p.[Year] = a.[year] AND p.[Month] = a.[month]
JOIN gold.DimIndicator AS i ON i.IndicatorCode = a.indicator_code
"""
PRICES_SOURCES = {"ECO-01"}
COUNT_PRICES_JOINED = text(f"SELECT COUNT(*) FROM ({PRICES_SOURCE_ROWS}) AS joined")  # konstante jone, pa input
COUNT_PRICES = text("SELECT COUNT(*) FROM silver.AskPrices")
PRICES_REGISTER_IDS = text("SELECT DISTINCT register_id FROM silver.AskPrices")

MERGE_ECONOMY_TEMPLATE = """
MERGE gold.FactEconomy AS target
USING ({source_rows}) AS source
ON  target.SourceKey = source.SourceKey
AND target.PeriodKey = source.PeriodKey
AND target.IndicatorKey = source.IndicatorKey
WHEN MATCHED AND EXISTS (
        SELECT source.Value, source.ObservationType, source.SourceFile, source.DownloadedAtUtc
        EXCEPT
        SELECT target.Value, target.ObservationType, target.SourceFile, target.DownloadedAtUtc)
    THEN UPDATE SET Value = source.Value,
                    ObservationType = source.ObservationType,
                    SourceFile = source.SourceFile,
                    DownloadedAtUtc = source.DownloadedAtUtc,
                    UpdatedAtUtc = SYSUTCDATETIME()
WHEN NOT MATCHED BY TARGET THEN
    INSERT (SourceKey, PeriodKey, IndicatorKey, Value, ObservationType, SourceFile, DownloadedAtUtc)
    VALUES (source.SourceKey, source.PeriodKey, source.IndicatorKey, source.Value, source.ObservationType,
            source.SourceFile, source.DownloadedAtUtc)
OUTPUT $action;
"""
# i njejti MERGE per dy burime (World Bank vjetor, ASK mujor); vetem pjesa USING ndryshon. Konstante, pa input.
MERGE_ECONOMY = text(MERGE_ECONOMY_TEMPLATE.format(source_rows=ECONOMY_SOURCE_ROWS))
MERGE_PRICES = text(MERGE_ECONOMY_TEMPLATE.format(source_rows=PRICES_SOURCE_ROWS))

ECONOMY_SUMMARY = text("""
SELECT i.IndicatorCode, i.UnitCode, p.PeriodType, COUNT(*) AS Rows,
       SUM(CASE WHEN f.Value IS NULL THEN 1 ELSE 0 END) AS NullRows,
       MIN(CASE WHEN f.Value IS NOT NULL THEN p.[Year] END) AS FirstYearWithValue,
       MAX(p.[Year]) AS LastYear
FROM gold.FactEconomy AS f
JOIN gold.DimIndicator AS i ON i.IndicatorKey = f.IndicatorKey
JOIN gold.DimPeriod    AS p ON p.PeriodKey = f.PeriodKey
GROUP BY i.IndicatorCode, i.UnitCode, p.PeriodType, i.SortOrder
ORDER BY i.SortOrder
""")

# --- FactLabourMarket ---------------------------------------------------------------------------

LABOUR_SOURCES = {"EMP-01"}

# gjinia lidhet me kodin TONE (DimSex.SexCode): kodet e ASK per gjinine ne EMP-01 jane tjera nga POP-01,
# prandaj Silver i ka perkthye ne T/M/F me kontroll te etiketave.
LABOUR_SOURCE_ROWS = """
SELECT s.SourceKey, p.PeriodKey, sx.SexKey, i.IndicatorKey,
       l.value AS Value,
       CASE WHEN l.register_id = N'EMP-01' THEN N'Survey' END AS ObservationType,
       l.source_file AS SourceFile,
       l.downloaded_at_utc AS DownloadedAtUtc
FROM silver.AskLabourMarket AS l
JOIN gold.DimSource    AS s  ON s.SourceCode = l.register_id
JOIN gold.DimPeriod    AS p  ON p.PeriodType = N'Year' AND p.[Year] = l.[year]
JOIN gold.DimSex       AS sx ON sx.SexCode = l.sex_code
JOIN gold.DimIndicator AS i  ON i.IndicatorCode = l.indicator_code AND i.UnitCode = N'Percent'
"""
COUNT_LABOUR_JOINED = text(f"SELECT COUNT(*) FROM ({LABOUR_SOURCE_ROWS}) AS joined")  # konstante jone, pa input
COUNT_LABOUR = text("SELECT COUNT(*) FROM silver.AskLabourMarket")
LABOUR_REGISTER_IDS = text("SELECT DISTINCT register_id FROM silver.AskLabourMarket")

MERGE_LABOUR = text(f"""
MERGE gold.FactLabourMarket AS target
USING ({LABOUR_SOURCE_ROWS}) AS source
ON  target.SourceKey = source.SourceKey
AND target.PeriodKey = source.PeriodKey
AND target.SexKey = source.SexKey
AND target.IndicatorKey = source.IndicatorKey
WHEN MATCHED AND EXISTS (
        SELECT source.Value, source.ObservationType, source.SourceFile, source.DownloadedAtUtc
        EXCEPT
        SELECT target.Value, target.ObservationType, target.SourceFile, target.DownloadedAtUtc)
    THEN UPDATE SET Value = source.Value,
                    ObservationType = source.ObservationType,
                    SourceFile = source.SourceFile,
                    DownloadedAtUtc = source.DownloadedAtUtc,
                    UpdatedAtUtc = SYSUTCDATETIME()
WHEN NOT MATCHED BY TARGET THEN
    INSERT (SourceKey, PeriodKey, SexKey, IndicatorKey, Value, ObservationType, SourceFile, DownloadedAtUtc)
    VALUES (source.SourceKey, source.PeriodKey, source.SexKey, source.IndicatorKey, source.Value,
            source.ObservationType, source.SourceFile, source.DownloadedAtUtc)
OUTPUT $action;
""")

LABOUR_SUMMARY = text("""
SELECT sx.SexCode, COUNT(*) AS Rows, COUNT(DISTINCT f.IndicatorKey) AS Indicators,
       MIN(p.[Year]) AS FirstYear, MAX(p.[Year]) AS LastYear,
       SUM(CASE WHEN f.Value IS NULL THEN 1 ELSE 0 END) AS NullRows
FROM gold.FactLabourMarket AS f
JOIN gold.DimSex    AS sx ON sx.SexKey = f.SexKey
JOIN gold.DimPeriod AS p  ON p.PeriodKey = f.PeriodKey
GROUP BY sx.SexCode, sx.SortOrder
ORDER BY sx.SortOrder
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


def check_economy_inputs() -> int:
    """Para se me shkru: burime te njohura, njesi te njejta, dhe qelsa per qdo rresht Silver."""
    engine = get_engine()
    problems = []

    unknown = sorted(set(pd.read_sql(WORLD_BANK_REGISTER_IDS, engine)["register_id"]) - ECONOMY_SOURCES)
    if unknown:
        problems.append(f"silver.WorldBankIndicator has sources FactEconomy doesn't know: {unknown}")

    mismatches = pd.read_sql(WORLD_BANK_UNIT_MISMATCHES, engine)
    for row in mismatches.itertuples():
        problems.append(f"{row.indicator_code}: unit is '{row.silver_unit}' in Silver but '{row.gold_unit}' in DimIndicator")

    unknown = sorted(set(pd.read_sql(PRICES_REGISTER_IDS, engine)["register_id"]) - PRICES_SOURCES)
    if unknown:
        problems.append(f"silver.AskPrices has sources FactEconomy doesn't know: {unknown}")

    silver_rows = 0
    with engine.connect() as conn:
        for label, count_silver, count_joined in [
            ("silver.WorldBankIndicator", COUNT_WORLD_BANK, COUNT_ECONOMY_JOINED),
            ("silver.AskPrices", COUNT_PRICES, COUNT_PRICES_JOINED),
        ]:
            rows = conn.execute(count_silver).scalar_one()
            joined = conn.execute(count_joined).scalar_one()
            silver_rows += rows
            if joined != rows:
                problems.append(
                    f"{label}: only {joined} of {rows} rows found keys in every dimension - "
                    "run run_gold_dimensions first, or indicators.csv is missing a code"
                )

    if problems:
        raise ValueError("FactEconomy inputs are not valid:\n" + "\n".join(problems))
    logger.info("Check passed: gjitha %s rreshtat (World Bank + IHCK) kan qelsa dhe njesi te njejta", silver_rows)
    return silver_rows


def load_fact_economy() -> int:
    silver_rows = check_economy_inputs()

    with get_engine().begin() as conn:  # te dy burimet ne nje transaksion
        actions = Counter(row[0] for row in conn.execute(MERGE_ECONOMY))
        actions.update(row[0] for row in conn.execute(MERGE_PRICES))
        summary = pd.read_sql(ECONOMY_SUMMARY, conn)

    unchanged = silver_rows - sum(actions.values())
    logger.info("FactEconomy: %s inserted, %s updated, %s unchanged",
                actions.get("INSERT", 0), actions.get("UPDATE", 0), unchanged)
    logger.info("gold.FactEconomy per tregues:\n%s", summary.to_string(index=False))
    return int(summary["Rows"].sum())


def check_labour_inputs() -> int:
    """Burime te njohura dhe qelsa per qdo rresht Silver (perfshi njesine Percent ne JOIN)."""
    engine = get_engine()
    problems = []

    unknown = sorted(set(pd.read_sql(LABOUR_REGISTER_IDS, engine)["register_id"]) - LABOUR_SOURCES)
    if unknown:
        problems.append(f"silver.AskLabourMarket has sources FactLabourMarket doesn't know: {unknown}")

    with engine.connect() as conn:
        silver_rows = conn.execute(COUNT_LABOUR).scalar_one()
        joined_rows = conn.execute(COUNT_LABOUR_JOINED).scalar_one()
    if joined_rows != silver_rows:
        problems.append(
            f"only {joined_rows} of {silver_rows} Silver rows found keys in every dimension "
            "(or an indicator is not Percent) - run run_gold_dimensions first"
        )

    if problems:
        raise ValueError("FactLabourMarket inputs are not valid:\n" + "\n".join(problems))
    logger.info("Check passed: gjitha %s rreshtat e tregut te punes kan qelsa", silver_rows)
    return silver_rows


def load_fact_labour_market() -> int:
    silver_rows = check_labour_inputs()

    with get_engine().begin() as conn:
        actions = Counter(row[0] for row in conn.execute(MERGE_LABOUR))
        summary = pd.read_sql(LABOUR_SUMMARY, conn)

    unchanged = silver_rows - sum(actions.values())
    logger.info("FactLabourMarket: %s inserted, %s updated, %s unchanged",
                actions.get("INSERT", 0), actions.get("UPDATE", 0), unchanged)
    logger.info("gold.FactLabourMarket per gjini:\n%s", summary.to_string(index=False))
    return int(summary["Rows"].sum())


# (emri ne audit, funksioni, tabela). Faktet nuk varen nga njera-tjetra, vetem nga dimensionet.
FACTS = [
    ("FactPopulation", load_fact_population, "gold.FactPopulation"),
    ("FactEconomy", load_fact_economy, "gold.FactEconomy"),
    ("FactLabourMarket", load_fact_labour_market, "gold.FactLabourMarket"),
]


def run() -> None:
    """nje rresht ne audit per qdo tabel faktesh; nese njera deshton, ndalojme (raise)."""
    for source_id, loader, table in FACTS:
        run_id = audit.start_run(PIPELINE_NAME, source_id)
        try:
            total = loader()
            audit.finish_run(run_id, "Succeeded", rows_read=total, output_file=table)
        except (FileNotFoundError, KeyError, ValueError, SQLAlchemyError) as error:
            logger.error("Gold fact %s failed - %s", source_id, error)
            audit.finish_run(run_id, "Failed", error_message=str(error))
            raise


if __name__ == "__main__":
    run()
