-- 05_create_facts.sql
-- tabelat e fakteve gold. Sigurt per me bo run ma shum se nje her.
-- Bone run PAS 04_create_dimensions.sql: faktet kane FOREIGN KEY te dimensionet.

USE KosovoAnalytics;
GO

-- popullsia: nje rresht per burim x periudhe x komune x gjini x grupmoshe x tregues.
-- Ngarkohet nga silver.AskPopulation (POP-01 dhe POP-04) me src/pipeline/run_gold_facts.py.
IF OBJECT_ID(N'gold.FactPopulation', N'U') IS NULL
BEGIN
    CREATE TABLE gold.FactPopulation (
        SourceKey        INT           NOT NULL,  -- POP-01 ose POP-04
        PeriodKey        INT           NOT NULL,  -- viti i regjistrimit (PeriodType = Year)
        MunicipalityKey  INT           NOT NULL,  -- perfshin rreshtin e Kosoves (IsKosovoTotal = 1)
        SexKey           INT           NOT NULL,  -- perfshin Gjithsej (IsTotal = 1)
        AgeGroupKey      INT           NOT NULL,  -- perfshin Gjithsej (IsTotal = 1)
        IndicatorKey     INT           NOT NULL,  -- POP_COUNT
        Population       INT           NULL,      -- NULL = ASK s'ka te dhena ("."), KURR 0
        ObservationType  NVARCHAR(30)  NOT NULL,  -- CensusEnumerated / CensusWithEstimates - KURR mos i perkthe
        IsEstimate       BIT           NOT NULL,  -- 1 = vlera permban vleresimet e ASK (POP-04: veriu dhe KOSOVA)
        SourceFile       NVARCHAR(400) NOT NULL,  -- skedari bronze prej nga erdh
        DownloadedAtUtc  DATETIME2(0)  NOT NULL,  -- kur e dergoi ASK
        LoadedAtUtc      DATETIME2(0)  NOT NULL
            CONSTRAINT DF_FactPopulation_LoadedAtUtc DEFAULT SYSUTCDATETIME(),  -- kur u fut ne Gold
        UpdatedAtUtc     DATETIME2(0)  NULL,      -- kur u ndryshua per her te fundit (NULL = kurr)
        -- qelsi primar = granulariteti: e njejta kombinim s'mund te futet dy her
        CONSTRAINT PK_FactPopulation PRIMARY KEY
            (SourceKey, PeriodKey, MunicipalityKey, SexKey, AgeGroupKey, IndicatorKey),
        CONSTRAINT FK_FactPopulation_Source       FOREIGN KEY (SourceKey)       REFERENCES gold.DimSource (SourceKey),
        CONSTRAINT FK_FactPopulation_Period       FOREIGN KEY (PeriodKey)       REFERENCES gold.DimPeriod (PeriodKey),
        CONSTRAINT FK_FactPopulation_Municipality FOREIGN KEY (MunicipalityKey) REFERENCES gold.DimMunicipality (MunicipalityKey),
        CONSTRAINT FK_FactPopulation_Sex          FOREIGN KEY (SexKey)          REFERENCES gold.DimSex (SexKey),
        CONSTRAINT FK_FactPopulation_AgeGroup     FOREIGN KEY (AgeGroupKey)     REFERENCES gold.DimAgeGroup (AgeGroupKey),
        CONSTRAINT FK_FactPopulation_Indicator    FOREIGN KEY (IndicatorKey)    REFERENCES gold.DimIndicator (IndicatorKey),
        CONSTRAINT CK_FactPopulation_ObservationType
            CHECK (ObservationType IN (N'CensusEnumerated', N'CensusWithEstimates')),
        CONSTRAINT CK_FactPopulation_Population CHECK (Population IS NULL OR Population >= 0)
    );
    PRINT 'Table gold.FactPopulation created.';
END
ELSE
    PRINT 'Table gold.FactPopulation already exists.';
GO

-- ekonomia: nje rresht per burim x vit x tregues (treguesit kombetare, pa komune).
-- Ngarkohet nga silver.WorldBankIndicator (ECO-08/09/10) me src/pipeline/run_gold_facts.py.
-- Njesia vjen nga DimIndicator (USD / Percent): KURR mos i mbledh vlerat e treguesve te ndryshem.
IF OBJECT_ID(N'gold.FactEconomy', N'U') IS NULL
BEGIN
    CREATE TABLE gold.FactEconomy (
        SourceKey        INT           NOT NULL,  -- ECO-08 / ECO-09 / ECO-10
        PeriodKey        INT           NOT NULL,  -- viti (PeriodType = Year)
        IndicatorKey     INT           NOT NULL,  -- GDP_USD, GDP_PER_CAPITA_USD, GDP_GROWTH_PCT
        Value            FLOAT         NULL,      -- vlera e burimit pa rrumbullaksim; NULL = burimi s'ka vlere, KURR 0
        ObservationType  NVARCHAR(30)  NOT NULL,  -- Compiled (llogarite kombetare) - KURR mos e perkthe
        SourceFile       NVARCHAR(400) NOT NULL,
        DownloadedAtUtc  DATETIME2(0)  NOT NULL,
        LoadedAtUtc      DATETIME2(0)  NOT NULL
            CONSTRAINT DF_FactEconomy_LoadedAtUtc DEFAULT SYSUTCDATETIME(),
        UpdatedAtUtc     DATETIME2(0)  NULL,
        CONSTRAINT PK_FactEconomy PRIMARY KEY (SourceKey, PeriodKey, IndicatorKey),
        CONSTRAINT FK_FactEconomy_Source    FOREIGN KEY (SourceKey)    REFERENCES gold.DimSource (SourceKey),
        CONSTRAINT FK_FactEconomy_Period    FOREIGN KEY (PeriodKey)    REFERENCES gold.DimPeriod (PeriodKey),
        CONSTRAINT FK_FactEconomy_Indicator FOREIGN KEY (IndicatorKey) REFERENCES gold.DimIndicator (IndicatorKey),
        CONSTRAINT CK_FactEconomy_ObservationType CHECK (ObservationType IN (N'Compiled'))
    );
    PRINT 'Table gold.FactEconomy created.';
END
ELSE
    PRINT 'Table gold.FactEconomy already exists.';
GO

-- FactEconomy pranon edhe IHCK-ne e ASK (ECO-01, mujore): ObservationType 'PriceIndex'.
-- Nje CHECK nuk ndryshohet me ALTER: fshihet dhe krijohet prap. Idempotent: vetem kur s'e njeh ende 'PriceIndex'.
IF EXISTS (
    SELECT 1 FROM sys.check_constraints
    WHERE name = N'CK_FactEconomy_ObservationType'
      AND parent_object_id = OBJECT_ID(N'gold.FactEconomy')
      AND definition NOT LIKE N'%PriceIndex%'
)
BEGIN
    ALTER TABLE gold.FactEconomy DROP CONSTRAINT CK_FactEconomy_ObservationType;
    ALTER TABLE gold.FactEconomy ADD CONSTRAINT CK_FactEconomy_ObservationType
        CHECK (ObservationType IN (N'Compiled', N'PriceIndex'));
    PRINT 'CK_FactEconomy_ObservationType now allows PriceIndex.';
END
GO

-- tregu i punes: nje rresht per burim x vit x gjini x tregues (Anketa e Fuqise Punetore, EMP-01).
-- Vlerat jane perqindje (DimIndicator.UnitCode = Percent): KURR SUM, as mes gjinive.
IF OBJECT_ID(N'gold.FactLabourMarket', N'U') IS NULL
BEGIN
    CREATE TABLE gold.FactLabourMarket (
        SourceKey        INT           NOT NULL,  -- EMP-01
        PeriodKey        INT           NOT NULL,  -- viti (PeriodType = Year)
        SexKey           INT           NOT NULL,  -- Gjithsej / Meshkuj / Femra
        IndicatorKey     INT           NOT NULL,  -- LFS_*
        Value            FLOAT         NULL,      -- perqindje si i publikoi ASK; NULL = s'ka vlere, KURR 0
        ObservationType  NVARCHAR(30)  NOT NULL,  -- Survey (AFP) - KURR mos e perkthe
        SourceFile       NVARCHAR(400) NOT NULL,
        DownloadedAtUtc  DATETIME2(0)  NOT NULL,
        LoadedAtUtc      DATETIME2(0)  NOT NULL
            CONSTRAINT DF_FactLabourMarket_LoadedAtUtc DEFAULT SYSUTCDATETIME(),
        UpdatedAtUtc     DATETIME2(0)  NULL,
        CONSTRAINT PK_FactLabourMarket PRIMARY KEY (SourceKey, PeriodKey, SexKey, IndicatorKey),
        CONSTRAINT FK_FactLabourMarket_Source    FOREIGN KEY (SourceKey)    REFERENCES gold.DimSource (SourceKey),
        CONSTRAINT FK_FactLabourMarket_Period    FOREIGN KEY (PeriodKey)    REFERENCES gold.DimPeriod (PeriodKey),
        CONSTRAINT FK_FactLabourMarket_Sex       FOREIGN KEY (SexKey)       REFERENCES gold.DimSex (SexKey),
        CONSTRAINT FK_FactLabourMarket_Indicator FOREIGN KEY (IndicatorKey) REFERENCES gold.DimIndicator (IndicatorKey),
        CONSTRAINT CK_FactLabourMarket_ObservationType CHECK (ObservationType IN (N'Survey')),
        CONSTRAINT CK_FactLabourMarket_Value CHECK (Value IS NULL OR Value BETWEEN 0 AND 100)
    );
    PRINT 'Table gold.FactLabourMarket created.';
END
ELSE
    PRINT 'Table gold.FactLabourMarket already exists.';
GO
