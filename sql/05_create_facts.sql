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
