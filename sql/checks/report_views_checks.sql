-- report_views_checks.sql
-- Kontrollet e pamjeve (views) qe lexon Power BI. Vetem SELECT: mund te bohet run sa her te dush.
-- Bone run pas 06_create_views.sql. Qdo rresht qe s'ka Result = 'OK' duhet me u shiku.

USE KosovoAnalytics;
GO

-- 1. Te 9 view-t ekzistojne ne skemen report.
SELECT N'Views in schema report' AS CheckName, 9 AS Expected, COUNT(*) AS Actual,
       CASE WHEN COUNT(*) = 9 THEN N'OK' ELSE N'CHECK' END AS Result
FROM sys.views AS v
JOIN sys.schemas AS s ON s.schema_id = v.schema_id
WHERE s.name = N'report';
GO

-- 2. Qdo view ka sakt aq rreshta sa tabela e vet gold (view-t s'filtrojne asgje, vetem zgjedhin kolona).
SELECT ViewName, TableRows, ViewRows,
       CASE WHEN TableRows = ViewRows THEN N'OK' ELSE N'CHECK' END AS Result
FROM (
              SELECT N'DimMunicipality' AS ViewName, (SELECT COUNT(*) FROM gold.DimMunicipality) AS TableRows, (SELECT COUNT(*) FROM report.DimMunicipality) AS ViewRows
    UNION ALL SELECT N'DimSex',         (SELECT COUNT(*) FROM gold.DimSex),         (SELECT COUNT(*) FROM report.DimSex)
    UNION ALL SELECT N'DimAgeGroup',    (SELECT COUNT(*) FROM gold.DimAgeGroup),    (SELECT COUNT(*) FROM report.DimAgeGroup)
    UNION ALL SELECT N'DimPeriod',      (SELECT COUNT(*) FROM gold.DimPeriod),      (SELECT COUNT(*) FROM report.DimPeriod)
    UNION ALL SELECT N'DimSource',      (SELECT COUNT(*) FROM gold.DimSource),      (SELECT COUNT(*) FROM report.DimSource)
    UNION ALL SELECT N'DimIndicator',   (SELECT COUNT(*) FROM gold.DimIndicator),   (SELECT COUNT(*) FROM report.DimIndicator)
    UNION ALL SELECT N'FactPopulation', (SELECT COUNT(*) FROM gold.FactPopulation), (SELECT COUNT(*) FROM report.FactPopulation)
    UNION ALL SELECT N'FactEconomy',    (SELECT COUNT(*) FROM gold.FactEconomy),    (SELECT COUNT(*) FROM report.FactEconomy)
    UNION ALL SELECT N'FactLabourMarket', (SELECT COUNT(*) FROM gold.FactLabourMarket), (SELECT COUNT(*) FROM report.FactLabourMarket)
) AS counts;
GO

-- 3. Asnje etikete shqip e zbrazet. Nese dikush shton nje ObservationType te ri pa e shtu ne CASE
--    te view-it, etiketa del NULL ne dashboard - ky kontroll e kap.
SELECT CheckName, Actual,
       CASE WHEN Actual = 0 THEN N'OK' ELSE N'CHECK' END AS Result
FROM (
              SELECT N'FactPopulation: ObservationTypeSq NULL' AS CheckName,
                     (SELECT COUNT(*) FROM report.FactPopulation WHERE ObservationTypeSq IS NULL) AS Actual
    UNION ALL SELECT N'FactEconomy: ObservationTypeSq NULL',
                     (SELECT COUNT(*) FROM report.FactEconomy WHERE ObservationTypeSq IS NULL)
    UNION ALL SELECT N'FactLabourMarket: ObservationTypeSq NULL',
                     (SELECT COUNT(*) FROM report.FactLabourMarket WHERE ObservationTypeSq IS NULL)
    UNION ALL SELECT N'DimPeriod: PeriodTypeSq NULL',
                     (SELECT COUNT(*) FROM report.DimPeriod WHERE PeriodTypeSq IS NULL)
    UNION ALL SELECT N'DimSource: UrlForReport NULL',
                     (SELECT COUNT(*) FROM report.DimSource WHERE UrlForReport IS NULL)
) AS labels;
GO
