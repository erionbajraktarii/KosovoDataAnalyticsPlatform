-- 06_create_views.sql
-- Pamjet (views) qe lexon Power BI. Power BI lidhet VETEM me skemen "report", kurr direkt me tabelat gold.
-- Qdo view eshte nje kontrate: nese ndryshon nje tabel gold, ndryshohet view-i dhe raporti s'prishet.
-- Sigurt per me bo run ma shum se nje her: CREATE OR ALTER e krijon ose e perditeson view-in.
-- Bone run PAS 04 dhe 05 (view-t lexojne tabelat gold).

USE KosovoAnalytics;
GO

IF SCHEMA_ID(N'report') IS NULL EXEC(N'CREATE SCHEMA report');  -- vetem pamje per raportim
GO

-- ---------- Dimensionet ----------

-- komunat: emri zyrtar dhe flamujt. AskCode s'i duhet raportit.
-- IsKosovoTotal = 1 eshte rreshti i ASK per KOSOVA: filtroje ne Power BI qe mos me u numru dy her.
CREATE OR ALTER VIEW report.DimMunicipality AS
SELECT MunicipalityKey,
       MunicipalityCode,
       MunicipalityNameSq,
       IsKosovoTotal,
       IsNorthern
FROM gold.DimMunicipality;
GO

CREATE OR ALTER VIEW report.DimSex AS
SELECT SexKey,
       SexCode,
       SexNameSq,
       IsTotal,
       SortOrder
FROM gold.DimSex;
GO

CREATE OR ALTER VIEW report.DimAgeGroup AS
SELECT AgeGroupKey,
       AgeGroupCode,
       AgeGroupNameSq,
       AgeFrom,
       AgeTo,
       IsTotal,
       SortOrder
FROM gold.DimAgeGroup;
GO

-- periudhat: PeriodType mbetet anglisht (e krahason DAX-i), PeriodTypeSq per lexuesin.
CREATE OR ALTER VIEW report.DimPeriod AS
SELECT PeriodKey,
       PeriodCode,
       PeriodType,
       CASE PeriodType
           WHEN N'Year'    THEN N'Vit'
           WHEN N'Quarter' THEN N'Tremujor'
           WHEN N'Month'   THEN N'Muaj'
       END AS PeriodTypeSq,
       PeriodNameSq,
       [Year],
       [Quarter],
       [Month],
       StartDate,
       EndDate,
       SortOrder
FROM gold.DimPeriod;
GO

-- burimet: gjithcka qe i duhet faqes "Burimet" te dashboard-it (titulli, botuesi, linku, metodologjia).
CREATE OR ALTER VIEW report.DimSource AS
SELECT SourceKey,
       SourceCode,
       DomainSq,
       TitleSq,
       PublisherSq,
       COALESCE(UrlSq, UrlEn) AS UrlForReport,  -- linku shqip, perndryshe ai anglisht (World Bank)
       FrequencySq,
       UnitSq,
       MethodologySq,
       ReuseTermsSq
FROM gold.DimSource;
GO

-- treguesit: IsAdditive = 0 -> masat ne DAX nuk perdorin SUM per kete tregues.
CREATE OR ALTER VIEW report.DimIndicator AS
SELECT IndicatorKey,
       IndicatorCode,
       IndicatorNameSq,
       DomainSq,
       UnitCode,
       UnitSq,
       IsAdditive,
       Decimals,
       SortOrder
FROM gold.DimIndicator;
GO

-- ---------- Faktet ----------

-- popullsia: qelsat, numri dhe flamujt. KURR mos i mbledh POP-01 dhe POP-04 bashke:
-- ne Power BI zgjidhet nje burim (POP-04 per 2024 me vleresime, POP-01 per 2011 vs 2024 te numruar).
CREATE OR ALTER VIEW report.FactPopulation AS
SELECT SourceKey,
       PeriodKey,
       MunicipalityKey,
       SexKey,
       AgeGroupKey,
       IndicatorKey,
       Population,                      -- NULL = s'ka te dhena (2011 ne veri), jo 0
       ObservationType,
       CASE ObservationType
           WHEN N'CensusEnumerated'    THEN N'Numërim i regjistrimit'
           WHEN N'CensusWithEstimates' THEN N'Regjistrim me vlerësime'
       END AS ObservationTypeSq,
       IsEstimate,
       DownloadedAtUtc                  -- "te dhenat e marra me ..." ne dashboard
FROM gold.FactPopulation;
GO

-- ekonomia: vlera ne njesine e treguesit te vet (DimIndicator.UnitSq). KURR SUM mes treguesve.
CREATE OR ALTER VIEW report.FactEconomy AS
SELECT SourceKey,
       PeriodKey,
       IndicatorKey,
       Value,                           -- NULL = burimi s'ka vlere per ate vit
       ObservationType,
       CASE ObservationType
           WHEN N'Compiled'   THEN N'I përpiluar (llogaritë kombëtare)'
           WHEN N'PriceIndex' THEN N'Indeks çmimesh (IHÇK)'
       END AS ObservationTypeSq,
       DownloadedAtUtc
FROM gold.FactEconomy;
GO

-- tregu i punes: perqindje sipas vitit, gjinise dhe treguesit. KURR SUM (as mes gjinive, as mes viteve).
CREATE OR ALTER VIEW report.FactLabourMarket AS
SELECT SourceKey,
       PeriodKey,
       SexKey,
       IndicatorKey,
       Value,                           -- perqindje; NULL = s'ka vlere
       ObservationType,
       CASE ObservationType
           WHEN N'Survey' THEN N'Anketë (Anketa e Fuqisë Punëtore)'
       END AS ObservationTypeSq,
       DownloadedAtUtc
FROM gold.FactLabourMarket;
GO

-- permbledhje: view-t qe ekzistojne ne skemen report (duhet me qene 9)
SELECT s.name AS schema_name, v.name AS view_name
FROM sys.views AS v
JOIN sys.schemas AS s ON s.schema_id = v.schema_id
WHERE s.name = N'report'
ORDER BY v.name;
GO
