-- gold_facts_checks.sql
-- Kontrollet e tabelave te fakteve Gold. Vetem SELECT: nuk ndryshon asgje, mund te bohet run sa her te dush.
-- Bone run pas `python -m src.pipeline.run_gold_facts` (mire eshte dy her rresht, per idempotency).
-- Kontrollet 4-5 (FactEconomy) japin CHECK derisa te krijohet dhe ngarkohet gold.FactEconomy.
-- Qdo rresht qe s'ka Result = 'OK' duhet me u shiku.

USE KosovoAnalytics;
GO

-- 1. Rreshtat per burim dhe vit, rreshtat NULL dhe rreshtat me vleresime.
--    2011: 4 komunat veriore s'u numruan -> 4 x 3 gjini x 19 grupmosha = 228 NULL.
--    POP-04: 4 komunat veriore + KOSOVA permbajne vleresime -> 5 x 3 x 19 = 285.
SELECT e.SourceCode, e.[Year],
       e.ExpectedRows, COUNT(f.SourceKey) AS Rows,
       e.ExpectedNull, SUM(CASE WHEN f.SourceKey IS NOT NULL AND f.Population IS NULL THEN 1 ELSE 0 END) AS NullRows,
       e.ExpectedEstimate, SUM(CASE WHEN f.IsEstimate = 1 THEN 1 ELSE 0 END) AS EstimateRows,
       CASE WHEN COUNT(f.SourceKey) = e.ExpectedRows
             AND SUM(CASE WHEN f.SourceKey IS NOT NULL AND f.Population IS NULL THEN 1 ELSE 0 END) = e.ExpectedNull
             AND SUM(CASE WHEN f.IsEstimate = 1 THEN 1 ELSE 0 END) = e.ExpectedEstimate
            THEN N'OK' ELSE N'CHECK' END AS Result
FROM (VALUES (N'POP-01', 2011, 2223, 228, 0),
             (N'POP-01', 2024, 2223, 0,   0),
             (N'POP-04', 2024, 2223, 0,   285)) AS e (SourceCode, [Year], ExpectedRows, ExpectedNull, ExpectedEstimate)
JOIN gold.DimSource AS s ON s.SourceCode = e.SourceCode
JOIN gold.DimPeriod AS p ON p.PeriodType = N'Year' AND p.[Year] = e.[Year]
LEFT JOIN gold.FactPopulation AS f ON f.SourceKey = s.SourceKey AND f.PeriodKey = p.PeriodKey
GROUP BY e.SourceCode, e.[Year], e.ExpectedRows, e.ExpectedNull, e.ExpectedEstimate
ORDER BY e.SourceCode, e.[Year];
GO

-- 2. Totalet e Kosoves (Gjithsej gjini, Gjithsej mosha) duhet me qene sakt ato qe publikoi ASK.
--    POP-04 2024 = POP-01 2024 + 16,949 (vleresimet per 4 komunat veriore).
SELECT e.SourceCode, e.[Year], e.Expected, f.Population AS Actual,
       CASE WHEN f.Population = e.Expected THEN N'OK' ELSE N'CHECK' END AS Result
FROM (VALUES (N'POP-01', 2011, 1739825),
             (N'POP-01', 2024, 1585566),
             (N'POP-04', 2024, 1602515)) AS e (SourceCode, [Year], Expected)
JOIN gold.DimSource       AS s  ON s.SourceCode = e.SourceCode
JOIN gold.DimPeriod       AS p  ON p.PeriodType = N'Year' AND p.[Year] = e.[Year]
JOIN gold.DimMunicipality AS m  ON m.IsKosovoTotal = 1
JOIN gold.DimSex          AS sx ON sx.IsTotal = 1
JOIN gold.DimAgeGroup     AS a  ON a.IsTotal = 1
LEFT JOIN gold.FactPopulation AS f
       ON f.SourceKey = s.SourceKey AND f.PeriodKey = p.PeriodKey AND f.MunicipalityKey = m.MunicipalityKey
      AND f.SexKey = sx.SexKey AND f.AgeGroupKey = a.AgeGroupKey
ORDER BY e.SourceCode, e.[Year];
GO

-- 3. POP-01 dhe POP-04 (2024) duhet me qene identike per 34 komunat jo-veriore, ne qdo gjini dhe grupmoshe:
--    POP-04 ndryshon vetem veriun (dhe KOSOVEN qe i perfshin). 34 x 3 x 19 = 1938 rreshta te krahasuar.
SELECT N'POP-01 = POP-04 outside the north' AS CheckName,
       1938 AS ExpectedCompared, COUNT(*) AS Compared,
       SUM(CASE WHEN p1.Population = p4.Population THEN 0 ELSE 1 END) AS Different,
       CASE WHEN COUNT(*) = 1938 AND SUM(CASE WHEN p1.Population = p4.Population THEN 0 ELSE 1 END) = 0
            THEN N'OK' ELSE N'CHECK' END AS Result
FROM gold.FactPopulation AS p1
JOIN gold.DimSource      AS s1 ON s1.SourceKey = p1.SourceKey AND s1.SourceCode = N'POP-01'
JOIN gold.FactPopulation AS p4
     ON p4.PeriodKey = p1.PeriodKey AND p4.MunicipalityKey = p1.MunicipalityKey
    AND p4.SexKey = p1.SexKey AND p4.AgeGroupKey = p1.AgeGroupKey AND p4.IndicatorKey = p1.IndicatorKey
JOIN gold.DimSource      AS s4 ON s4.SourceKey = p4.SourceKey AND s4.SourceCode = N'POP-04'
JOIN gold.DimMunicipality AS m ON m.MunicipalityKey = p1.MunicipalityKey
WHERE m.IsNorthern = 0 AND m.IsKosovoTotal = 0;
GO

-- 4. FactEconomy per tregues: 26 vite (2000-2025), vitet pa vlere jane NULL (World Bank s'ka te dhena
--    per Kosoven para 2008; rritja fillon nje vit me vone sepse viti i pare s'ka me qka me u krahasu).
SELECT e.IndicatorCode, e.ExpectedRows, COUNT(f.IndicatorKey) AS Rows,
       e.ExpectedNull, SUM(CASE WHEN f.IndicatorKey IS NOT NULL AND f.Value IS NULL THEN 1 ELSE 0 END) AS NullRows,
       e.ExpectedFirstYear, MIN(CASE WHEN f.Value IS NOT NULL THEN p.[Year] END) AS FirstYearWithValue,
       CASE WHEN COUNT(f.IndicatorKey) = e.ExpectedRows
             AND SUM(CASE WHEN f.IndicatorKey IS NOT NULL AND f.Value IS NULL THEN 1 ELSE 0 END) = e.ExpectedNull
             AND MIN(CASE WHEN f.Value IS NOT NULL THEN p.[Year] END) = e.ExpectedFirstYear
            THEN N'OK' ELSE N'CHECK' END AS Result
FROM (VALUES (N'GDP_USD', 26, 8, 2008),
             (N'GDP_PER_CAPITA_USD', 26, 8, 2008),
             (N'GDP_GROWTH_PCT', 26, 9, 2009)) AS e (IndicatorCode, ExpectedRows, ExpectedNull, ExpectedFirstYear)
JOIN gold.DimIndicator AS i ON i.IndicatorCode = e.IndicatorCode
LEFT JOIN gold.FactEconomy AS f ON f.IndicatorKey = i.IndicatorKey
LEFT JOIN gold.DimPeriod AS p ON p.PeriodKey = f.PeriodKey
GROUP BY e.IndicatorCode, e.ExpectedRows, e.ExpectedNull, e.ExpectedFirstYear
ORDER BY e.IndicatorCode;
GO

-- 5. Gold = Silver sakt (pa rrumbullaksim): rreshtat e Silver qe s'gjejne vlere identike ne FactEconomy.
SELECT N'FactEconomy equals Silver' AS CheckName, 0 AS Expected, COUNT(*) AS Different,
       CASE WHEN COUNT(*) = 0 THEN N'OK' ELSE N'CHECK' END AS Result
FROM (
    SELECT w.register_id, w.indicator_code, w.[year], w.value FROM silver.WorldBankIndicator AS w
    EXCEPT
    SELECT s.SourceCode, i.SourceIndicatorCode, p.[Year], f.Value
    FROM gold.FactEconomy AS f
    JOIN gold.DimSource    AS s ON s.SourceKey = f.SourceKey
    JOIN gold.DimIndicator AS i ON i.IndicatorKey = f.IndicatorKey
    JOIN gold.DimPeriod    AS p ON p.PeriodKey = f.PeriodKey
) AS missing_or_different;
GO

-- 6. IHCK (ECO-01) ne FactEconomy: rreshta mujore per tregues. Indeksi ndahet ne dy baza:
--    2015=100 deri 2026M03, 2025=100 nga 2026M04 (ASK e ndryshoi bazen pa ndryshu etiketen).
SELECT e.IndicatorCode, e.ExpectedRows, COUNT(f.IndicatorKey) AS Rows, MIN(p.PeriodCode) AS FirstMonth, MAX(p.PeriodCode) AS LastMonth,
       CASE WHEN COUNT(f.IndicatorKey) = e.ExpectedRows AND MIN(p.PeriodCode) = e.ExpectedFirst AND MAX(p.PeriodCode) = e.ExpectedLast
            THEN N'OK' ELSE N'CHECK' END AS Result
FROM (VALUES (N'HICP_INDEX_2015', 291, N'2002-M01', N'2026-M03'),
             (N'HICP_INDEX_2025', 8,   N'2026-M04', N'2026-M11'),
             (N'HICP_MOM_PCT',    299, N'2002-M01', N'2026-M11'),
             (N'HICP_YOY_PCT',    299, N'2002-M01', N'2026-M11')) AS e (IndicatorCode, ExpectedRows, ExpectedFirst, ExpectedLast)
JOIN gold.DimIndicator AS i ON i.IndicatorCode = e.IndicatorCode
LEFT JOIN gold.FactEconomy AS f ON f.IndicatorKey = i.IndicatorKey
LEFT JOIN gold.DimPeriod AS p ON p.PeriodKey = f.PeriodKey AND p.PeriodType = N'Month'
GROUP BY e.IndicatorCode, e.ExpectedRows, e.ExpectedFirst, e.ExpectedLast
ORDER BY e.IndicatorCode;
GO

-- 7. FactLabourMarket: 9 tregues x 13 vite (2012-2024) x 3 gjini = 351; vlerat 0-100; shkalla e papunesise
--    2024 (Gjithsej) si e publikoi ASK: 10.8 %.
SELECT N'FactLabourMarket rows' AS CheckName, CAST(351 AS FLOAT) AS Expected, CAST(COUNT(*) AS FLOAT) AS Actual,
       CASE WHEN COUNT(*) = 351 THEN N'OK' ELSE N'CHECK' END AS Result
FROM gold.FactLabourMarket
UNION ALL
SELECT N'Unemployment 2024, total (%)', 10.8, ROUND(f.Value, 1),
       CASE WHEN f.Value = 10.8 THEN N'OK' ELSE N'CHECK' END
FROM gold.FactLabourMarket AS f
JOIN gold.DimIndicator AS i ON i.IndicatorKey = f.IndicatorKey AND i.IndicatorCode = N'LFS_UNEMPLOYMENT_15_64'
JOIN gold.DimSex       AS sx ON sx.SexKey = f.SexKey AND sx.SexCode = N'T'
JOIN gold.DimPeriod    AS p ON p.PeriodKey = f.PeriodKey AND p.[Year] = 2024;
GO

-- 8. Run-et e fundit ne audit per faktet: te gjitha duhet me qene 'Succeeded'.
SELECT TOP (10) RunId, SourceId, Status, RowsRead, StartedAtUtc, ErrorMessage
FROM audit.PipelineRun
WHERE PipelineName = N'gold_facts'
ORDER BY RunId DESC;
GO
