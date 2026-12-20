"""boni load dimensionet Gold: DimMunicipality, DimSex, DimAgeGroup, DimPeriod, DimSource, DimIndicator."""
import pandas as pd
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from src.database import audit
from src.database.connection import get_engine
from src.gold import demographics, indicators, periods, source_register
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
COUNT_PERIOD = text("SELECT COUNT(*) FROM gold.DimPeriod")

MERGE_PERIOD = text("""
MERGE gold.DimPeriod AS target
USING (SELECT CAST(:code AS NVARCHAR(10))        AS PeriodCode,
              CAST(:period_type AS NVARCHAR(10)) AS PeriodType,
              CAST(:name_sq AS NVARCHAR(30))     AS PeriodNameSq,
              CAST(:year AS SMALLINT)            AS [Year],
              CAST(:quarter AS TINYINT)          AS [Quarter],
              CAST(:month AS TINYINT)            AS [Month],
              CAST(:start_date AS DATE)          AS StartDate,
              CAST(:end_date AS DATE)            AS EndDate,
              CAST(:sort_order AS INT)           AS SortOrder) AS source
ON target.PeriodCode = source.PeriodCode
WHEN MATCHED THEN
    UPDATE SET PeriodType = source.PeriodType,
               PeriodNameSq = source.PeriodNameSq,
               [Year] = source.[Year],
               [Quarter] = source.[Quarter],
               [Month] = source.[Month],
               StartDate = source.StartDate,
               EndDate = source.EndDate,
               SortOrder = source.SortOrder,
               UpdatedAtUtc = SYSUTCDATETIME()
WHEN NOT MATCHED THEN
    INSERT (PeriodCode, PeriodType, PeriodNameSq, [Year], [Quarter], [Month], StartDate, EndDate, SortOrder)
    VALUES (source.PeriodCode, source.PeriodType, source.PeriodNameSq, source.[Year], source.[Quarter],
            source.[Month], source.StartDate, source.EndDate, source.SortOrder);
""")

COUNT_SOURCE = text("SELECT COUNT(*) FROM gold.DimSource")

MERGE_SOURCE = text("""
MERGE gold.DimSource AS target
USING (SELECT CAST(:code AS NVARCHAR(10))                    AS SourceCode,
              CAST(:domain_sq AS NVARCHAR(50))               AS DomainSq,
              CAST(:title_sq AS NVARCHAR(300))               AS TitleSq,
              CAST(:title_en AS NVARCHAR(300))               AS TitleEn,
              CAST(:publisher_sq AS NVARCHAR(150))           AS PublisherSq,
              CAST(:url_sq AS NVARCHAR(500))                 AS UrlSq,
              CAST(:url_en AS NVARCHAR(500))                 AS UrlEn,
              CAST(:frequency_sq AS NVARCHAR(100))           AS FrequencySq,
              CAST(:data_type_sq AS NVARCHAR(200))           AS DataTypeSq,
              CAST(:unit_sq AS NVARCHAR(100))                AS UnitSq,
              CAST(:methodology_sq AS NVARCHAR(1000))        AS MethodologySq,
              CAST(:reuse_terms_sq AS NVARCHAR(500))         AS ReuseTermsSq,
              CAST(:verification_status_sq AS NVARCHAR(100)) AS VerificationStatusSq) AS source
ON target.SourceCode = source.SourceCode
WHEN MATCHED THEN
    UPDATE SET DomainSq = source.DomainSq,
               TitleSq = source.TitleSq,
               TitleEn = source.TitleEn,
               PublisherSq = source.PublisherSq,
               UrlSq = source.UrlSq,
               UrlEn = source.UrlEn,
               FrequencySq = source.FrequencySq,
               DataTypeSq = source.DataTypeSq,
               UnitSq = source.UnitSq,
               MethodologySq = source.MethodologySq,
               ReuseTermsSq = source.ReuseTermsSq,
               VerificationStatusSq = source.VerificationStatusSq,
               UpdatedAtUtc = SYSUTCDATETIME()
WHEN NOT MATCHED THEN
    INSERT (SourceCode, DomainSq, TitleSq, TitleEn, PublisherSq, UrlSq, UrlEn, FrequencySq,
            DataTypeSq, UnitSq, MethodologySq, ReuseTermsSq, VerificationStatusSq)
    VALUES (source.SourceCode, source.DomainSq, source.TitleSq, source.TitleEn, source.PublisherSq,
            source.UrlSq, source.UrlEn, source.FrequencySq, source.DataTypeSq, source.UnitSq,
            source.MethodologySq, source.ReuseTermsSq, source.VerificationStatusSq);
""")

COUNT_INDICATOR = text("SELECT COUNT(*) FROM gold.DimIndicator")

MERGE_INDICATOR = text("""
MERGE gold.DimIndicator AS target
USING (SELECT CAST(:code AS NVARCHAR(30))                  AS IndicatorCode,
              CAST(:name_sq AS NVARCHAR(150))              AS IndicatorNameSq,
              CAST(:domain_sq AS NVARCHAR(50))             AS DomainSq,
              CAST(:unit_code AS NVARCHAR(20))             AS UnitCode,
              CAST(:unit_sq AS NVARCHAR(50))               AS UnitSq,
              CAST(:source_indicator_code AS NVARCHAR(30)) AS SourceIndicatorCode,
              CAST(:is_additive AS BIT)                    AS IsAdditive,
              CAST(:decimals AS TINYINT)                   AS Decimals,
              CAST(:sort_order AS TINYINT)                 AS SortOrder) AS source
ON target.IndicatorCode = source.IndicatorCode
WHEN MATCHED THEN
    UPDATE SET IndicatorNameSq = source.IndicatorNameSq,
               DomainSq = source.DomainSq,
               UnitCode = source.UnitCode,
               UnitSq = source.UnitSq,
               SourceIndicatorCode = source.SourceIndicatorCode,
               IsAdditive = source.IsAdditive,
               Decimals = source.Decimals,
               SortOrder = source.SortOrder,
               UpdatedAtUtc = SYSUTCDATETIME()
WHEN NOT MATCHED THEN
    INSERT (IndicatorCode, IndicatorNameSq, DomainSq, UnitCode, UnitSq, SourceIndicatorCode,
            IsAdditive, Decimals, SortOrder)
    VALUES (source.IndicatorCode, source.IndicatorNameSq, source.DomainSq, source.UnitCode, source.UnitSq,
            source.SourceIndicatorCode, source.IsAdditive, source.Decimals, source.SortOrder);
""")

SILVER_WORLD_BANK_INDICATORS = text("""
SELECT DISTINCT indicator_code FROM silver.WorldBankIndicator
""")

# register_id qe ekzistojne ne Silver: secili duhet me qene ne regjister
SILVER_SOURCE_CODES = text("""
SELECT DISTINCT N'silver.AskPopulation' AS source, register_id FROM silver.AskPopulation
UNION
SELECT DISTINCT N'silver.WorldBankIndicator', register_id FROM silver.WorldBankIndicator
UNION
SELECT DISTINCT N'silver.AskLabourMarket', register_id FROM silver.AskLabourMarket
UNION
SELECT DISTINCT N'silver.AskPrices', register_id FROM silver.AskPrices
""")

# vitet qe ekzistojne ne Silver: secili duhet me pas rresht ne DimPeriod
SILVER_YEARS = text("""
SELECT DISTINCT N'silver.AskPopulation' AS source, [year] FROM silver.AskPopulation
UNION
SELECT DISTINCT N'silver.WorldBankIndicator', [year] FROM silver.WorldBankIndicator
UNION
SELECT DISTINCT N'silver.AskLabourMarket', [year] FROM silver.AskLabourMarket
UNION
SELECT DISTINCT N'silver.AskPrices', [year] FROM silver.AskPrices
""")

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


def load_dim_period() -> int:
    period_rows = periods.build_periods()
    logger.info("Periods generated: %s (%s-%s)", period_rows["period_type"].value_counts().to_dict(),
                periods.FIRST_YEAR, periods.LAST_YEAR)

    silver_years = pd.read_sql(SILVER_YEARS, get_engine())
    problems = periods.check_years_covered(period_rows, silver_years)
    if problems:
        raise ValueError("Silver has years outside DimPeriod:\n" + "\n".join(problems))
    logger.info("Check passed: gjitha %s vitet e Silver jan ne DimPeriod", silver_years["year"].nunique())

    rows = [
        {
            "code": row.period_code,
            "period_type": row.period_type,
            "name_sq": row.name_sq,
            "year": int(row.year),
            "quarter": None if pd.isna(row.quarter) else int(row.quarter),
            "month": None if pd.isna(row.month) else int(row.month),
            "start_date": row.start_date,  # datetime.date -> DATE
            "end_date": row.end_date,
            "sort_order": int(row.sort_order),
        }
        for row in period_rows.itertuples()
    ]
    return _merge(MERGE_PERIOD, rows, COUNT_PERIOD, "gold.DimPeriod")


def load_dim_source() -> int:
    register = source_register.load_register()
    logger.info("Source register: %s datasets (%s pa URL shqip)", len(register), int(register["url_sq"].isna().sum()))

    silver_codes = pd.read_sql(SILVER_SOURCE_CODES, get_engine())
    problems = source_register.check_silver_sources(register, silver_codes)
    if problems:
        raise ValueError("Silver has sources missing from the register:\n" + "\n".join(problems))
    logger.info("Check passed: gjitha %s burimet e Silver jan ne regjister", silver_codes["register_id"].nunique())

    rows = [
        {
            "code": row.source_code,
            "domain_sq": row.domain_sq,
            "title_sq": row.title_sq,
            "title_en": row.title_en,
            "publisher_sq": row.publisher_sq,
            "url_sq": None if pd.isna(row.url_sq) else row.url_sq,  # pa link -> NULL
            "url_en": None if pd.isna(row.url_en) else row.url_en,
            "frequency_sq": row.frequency_sq,
            "data_type_sq": row.data_type_sq,
            "unit_sq": row.unit_sq,
            "methodology_sq": row.methodology_sq,
            "reuse_terms_sq": row.reuse_terms_sq,
            "verification_status_sq": row.verification_status_sq,
        }
        for row in register.itertuples()
    ]
    return _merge(MERGE_SOURCE, rows, COUNT_SOURCE, "gold.DimSource")


def load_dim_indicator() -> int:
    reference = indicators.load_indicator_reference()
    logger.info("Indicator list: %s indicators, njesite %s", len(reference), sorted(set(reference["unit_code"])))

    silver_codes = pd.read_sql(SILVER_WORLD_BANK_INDICATORS, get_engine())
    problems = indicators.check_silver_indicators(reference, silver_codes)
    if problems:
        raise ValueError("Silver has indicators missing from the list:\n" + "\n".join(problems))
    logger.info("Check passed: gjitha %s treguesit e World Bank ne Silver jan ne liste", len(silver_codes))

    rows = [
        {
            "code": row.indicator_code,
            "name_sq": row.name_sq,
            "domain_sq": row.domain_sq,
            "unit_code": row.unit_code,
            "unit_sq": row.unit_sq,
            # pandas e kthen None ne NaN; pyodbc do merrte float -> e kthejme ne None (NULL) per POP_COUNT
            "source_indicator_code": None if pd.isna(row.source_indicator_code) else row.source_indicator_code,
            "is_additive": int(row.is_additive),
            "decimals": int(row.decimals),
            "sort_order": int(row.sort_order),
        }
        for row in reference.itertuples()
    ]
    return _merge(MERGE_INDICATOR, rows, COUNT_INDICATOR, "gold.DimIndicator")


# (emri ne audit, funksioni, tabela). Renditja s'ka rendesi: dimensionet nuk varen nga njera-tjetra.
DIMENSIONS = [
    ("DimMunicipality", load_dim_municipality, "gold.DimMunicipality"),
    ("DimSex", load_dim_sex, "gold.DimSex"),
    ("DimAgeGroup", load_dim_age_group, "gold.DimAgeGroup"),
    ("DimPeriod", load_dim_period, "gold.DimPeriod"),
    ("DimSource", load_dim_source, "gold.DimSource"),
    ("DimIndicator", load_dim_indicator, "gold.DimIndicator"),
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
