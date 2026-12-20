-- gold_dimensions_checks.sql
-- Kontrollet e dimensioneve Gold. Vetem SELECT: nuk ndryshon asgje, mund te bohet run sa her te dush.
-- Bone run pas `python -m src.pipeline.run_gold_dimensions` (mire eshte dy her rresht, per idempotency).
-- Qdo rresht qe s'ka Result = 'OK' duhet me u shiku.

USE KosovoAnalytics;
GO

-- 1. Sa rreshta ka qdo dimension. Rows = ExpectedRows + kodet UNIQUE = asnje rresht i dyfishte.
--    MaxKey tregohet vetem per informacion: SQL Server i rezervon numrat IDENTITY ne blloqe 1000 dhe
--    pas nje restarti te serverit i kapercen (p.sh. DimIndicator 5..17 -> 1002..1014). Qelsat duhet me
--    qene unike, jo pa vrima. Prova e idempotences eshte run-i i dyte: "0 inserted" ne log.
SELECT Dim, ExpectedRows, Rows, MaxKey,
       CASE WHEN Rows = ExpectedRows THEN N'OK' ELSE N'CHECK' END AS Result
FROM (
              SELECT N'DimMunicipality' AS Dim, 39  AS ExpectedRows, COUNT(*) AS Rows, MAX(MunicipalityKey) AS MaxKey FROM gold.DimMunicipality
    UNION ALL SELECT N'DimSex',              3,   COUNT(*), MAX(SexKey)      FROM gold.DimSex
    UNION ALL SELECT N'DimAgeGroup',         19,  COUNT(*), MAX(AgeGroupKey) FROM gold.DimAgeGroup
    UNION ALL SELECT N'DimPeriod',           527, COUNT(*), MAX(PeriodKey)   FROM gold.DimPeriod
    UNION ALL SELECT N'DimSource',           34,  COUNT(*), MAX(SourceKey)   FROM gold.DimSource
    UNION ALL SELECT N'DimIndicator',        17,  COUNT(*), MAX(IndicatorKey) FROM gold.DimIndicator
) AS counts;
-- Shenim: ExpectedRows ndryshon kur e zgjerojme nje liste (p.sh. LAST_YEAR ne periods.py,
-- rreshta te ri ne regjister). Atehere ndrysho numrin ketu, ne te njejtin commit.
GO

-- 2. Flamujt dhe rregullat e veqanta.
SELECT CheckName, Expected, Actual,
       CASE WHEN Expected = Actual THEN N'OK' ELSE N'CHECK' END AS Result
FROM (
    -- vetem nje rresht i Kosoves (totali i ASK), 4 komuna veriore
              SELECT N'Municipality: Kosovo total rows' AS CheckName, 1 AS Expected,
                     SUM(CAST(IsKosovoTotal AS INT)) AS Actual FROM gold.DimMunicipality
    UNION ALL SELECT N'Municipality: northern rows', 4, SUM(CAST(IsNorthern AS INT)) FROM gold.DimMunicipality
    -- nje rresht "Gjithsej" ne qdo dimension demografik
    UNION ALL SELECT N'Sex: total rows', 1, SUM(CAST(IsTotal AS INT)) FROM gold.DimSex
    UNION ALL SELECT N'AgeGroup: total rows', 1, SUM(CAST(IsTotal AS INT)) FROM gold.DimAgeGroup
    -- vetem grupi i fundit (85+) eshte i hapur; Gjithsej s'ka kufij
    UNION ALL SELECT N'AgeGroup: open-ended groups', 1,
                     SUM(CASE WHEN AgeTo IS NULL AND AgeFrom IS NOT NULL THEN 1 ELSE 0 END) FROM gold.DimAgeGroup
    -- periudhat per lloj (2000-2030 = 31 vite)
    UNION ALL SELECT N'Period: Year rows', 31, SUM(CASE WHEN PeriodType = N'Year' THEN 1 ELSE 0 END) FROM gold.DimPeriod
    UNION ALL SELECT N'Period: Quarter rows', 124, SUM(CASE WHEN PeriodType = N'Quarter' THEN 1 ELSE 0 END) FROM gold.DimPeriod
    UNION ALL SELECT N'Period: Month rows', 372, SUM(CASE WHEN PeriodType = N'Month' THEN 1 ELSE 0 END) FROM gold.DimPeriod
    -- burimet e Banka Boterore s'kane URL shqip
    UNION ALL SELECT N'Source: rows without UrlSq', 8,
                     SUM(CASE WHEN UrlSq IS NULL THEN 1 ELSE 0 END) FROM gold.DimSource
    -- perqindjet nuk mblidhen kurre: asnje tregues Percent me IsAdditive = 1
    UNION ALL SELECT N'Indicator: additive percentages', 0,
                     SUM(CASE WHEN UnitCode = N'Percent' AND IsAdditive = 1 THEN 1 ELSE 0 END) FROM gold.DimIndicator
    -- vetem POP_COUNT s'ka kod te jashtem
    UNION ALL SELECT N'Indicator: rows without SourceIndicatorCode', 1,
                     SUM(CASE WHEN SourceIndicatorCode IS NULL THEN 1 ELSE 0 END) FROM gold.DimIndicator
) AS checks;
GO

-- 3. A jane shkronjat shqipe ruajt mire (NVARCHAR)? Duhet me u pa "ë" dhe "ç", jo "?".
SELECT N'DimMunicipality' AS Dim, MunicipalityNameSq AS Text FROM gold.DimMunicipality WHERE MunicipalityCode = N'DEC'
UNION ALL SELECT N'DimPeriod', PeriodNameSq FROM gold.DimPeriod WHERE PeriodCode = N'2024-M11'
UNION ALL SELECT N'DimSource', TitleSq FROM gold.DimSource WHERE SourceCode = N'POP-01'
UNION ALL SELECT N'DimIndicator', IndicatorNameSq FROM gold.DimIndicator WHERE IndicatorCode = N'GDP_GROWTH_PCT';
GO

-- 4. Run-et e fundit ne audit per dimensionet: te gjitha duhet me qene 'Succeeded'.
SELECT TOP (10) RunId, SourceId, Status, RowsRead, StartedAtUtc, ErrorMessage
FROM audit.PipelineRun
WHERE PipelineName = N'gold_dimensions'
ORDER BY RunId DESC;
GO
