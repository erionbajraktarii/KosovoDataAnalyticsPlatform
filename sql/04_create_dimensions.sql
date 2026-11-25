-- 04_create_dimensions.sql
-- tabelat e dimensionit gold. Sigurt per me bo run ma shum se nje her

USE KosovoAnalytics;
GO

-- nje rresht per komune, plus ni rresht per kosoven e pergjithshme (IsKosovoTotal = 1).
IF OBJECT_ID(N'gold.DimMunicipality', N'U') IS NULL
BEGIN
    CREATE TABLE gold.DimMunicipality (
        MunicipalityKey     INT IDENTITY(1, 1) NOT NULL,  -- surrogate key: faktet tregojn ktu
        MunicipalityCode    NVARCHAR(10)       NOT NULL,  -- kodi yn stabil, p.sh PRI
        MunicipalityNameSq  NVARCHAR(100)      NOT NULL,  -- emri zyrtar shqip (Law 03/L-041)
        AskCode             NVARCHAR(10)       NULL,      -- kodi i pozicionit se ASK ne censusat e saj
        IsKosovoTotal       BIT                NOT NULL,
        IsNorthern          BIT                NOT NULL,
        UpdatedAtUtc        DATETIME2(0)       NOT NULL
            CONSTRAINT DF_DimMunicipality_UpdatedAtUtc DEFAULT SYSUTCDATETIME(),
        CONSTRAINT PK_DimMunicipality PRIMARY KEY (MunicipalityKey),
        CONSTRAINT UQ_DimMunicipality_Code UNIQUE (MunicipalityCode)
    );
    PRINT 'Table gold.DimMunicipality created.';
END
ELSE
    PRINT 'Table gold.DimMunicipality already exists.';
GO

-- Secili kod i ASK mund ti perket vetem nje komuneje(NULLs lejojet per burimet qe nuk jan ASK).
IF NOT EXISTS (
    SELECT 1 FROM sys.indexes
    WHERE name = N'UX_DimMunicipality_AskCode' AND object_id = OBJECT_ID(N'gold.DimMunicipality')
)
BEGIN
    CREATE UNIQUE INDEX UX_DimMunicipality_AskCode
        ON gold.DimMunicipality (AskCode)
        WHERE AskCode IS NOT NULL;
    PRINT 'Index UX_DimMunicipality_AskCode created.';
END
GO

-- gjinia: nje rresht per Gjithsej, Meshkuj, Femra (config/sexes.csv).
IF OBJECT_ID(N'gold.DimSex', N'U') IS NULL
BEGIN
    CREATE TABLE gold.DimSex (
        SexKey        INT IDENTITY(1, 1) NOT NULL,  -- surrogate key
        SexCode       NVARCHAR(10)       NOT NULL,  -- kodi yn stabil: T, M, F
        SexNameSq     NVARCHAR(50)       NOT NULL,  -- emri qe shfaqet ne dashboard
        AskCode       NVARCHAR(10)       NULL,      -- kodi i ASK (Gjinia) ne POP-01/POP-04
        IsTotal       BIT                NOT NULL,  -- 1 = Gjithsej (mos e mbledh me M + F)
        SortOrder     TINYINT            NOT NULL,  -- renditja ne Power BI
        UpdatedAtUtc  DATETIME2(0)       NOT NULL
            CONSTRAINT DF_DimSex_UpdatedAtUtc DEFAULT SYSUTCDATETIME(),
        CONSTRAINT PK_DimSex PRIMARY KEY (SexKey),
        CONSTRAINT UQ_DimSex_Code UNIQUE (SexCode)
    );
    PRINT 'Table gold.DimSex created.';
END
ELSE
    PRINT 'Table gold.DimSex already exists.';
GO

IF NOT EXISTS (
    SELECT 1 FROM sys.indexes
    WHERE name = N'UX_DimSex_AskCode' AND object_id = OBJECT_ID(N'gold.DimSex')
)
BEGIN
    CREATE UNIQUE INDEX UX_DimSex_AskCode
        ON gold.DimSex (AskCode)
        WHERE AskCode IS NOT NULL;
    PRINT 'Index UX_DimSex_AskCode created.';
END
GO

-- grupmoshat: Gjithsej + 18 grupe 5-vjeqare (config/age_groups.csv).
-- AgeTo NULL = grup i hapur (85+). Gjithsej ka AgeFrom dhe AgeTo NULL.
IF OBJECT_ID(N'gold.DimAgeGroup', N'U') IS NULL
BEGIN
    CREATE TABLE gold.DimAgeGroup (
        AgeGroupKey     INT IDENTITY(1, 1) NOT NULL,  -- surrogate key
        AgeGroupCode    NVARCHAR(10)       NOT NULL,  -- kodi yn stabil: TOTAL, 00-04 ... 85+
        AgeGroupNameSq  NVARCHAR(50)       NOT NULL,  -- emri qe shfaqet ne dashboard
        AskCode         NVARCHAR(10)       NULL,      -- kodi i ASK (Grup-Mosha/Grupmosha) ne POP-01/POP-04
        AgeFrom         TINYINT            NULL,
        AgeTo           TINYINT            NULL,
        IsTotal         BIT                NOT NULL,  -- 1 = Gjithsej (mos e mbledh me grupet)
        SortOrder       TINYINT            NOT NULL,  -- "5-9" para "10-14" ne Power BI
        UpdatedAtUtc    DATETIME2(0)       NOT NULL
            CONSTRAINT DF_DimAgeGroup_UpdatedAtUtc DEFAULT SYSUTCDATETIME(),
        CONSTRAINT PK_DimAgeGroup PRIMARY KEY (AgeGroupKey),
        CONSTRAINT UQ_DimAgeGroup_Code UNIQUE (AgeGroupCode),
        CONSTRAINT CK_DimAgeGroup_Range CHECK (AgeTo IS NULL OR AgeFrom <= AgeTo)
    );
    PRINT 'Table gold.DimAgeGroup created.';
END
ELSE
    PRINT 'Table gold.DimAgeGroup already exists.';
GO

IF NOT EXISTS (
    SELECT 1 FROM sys.indexes
    WHERE name = N'UX_DimAgeGroup_AskCode' AND object_id = OBJECT_ID(N'gold.DimAgeGroup')
)
BEGIN
    CREATE UNIQUE INDEX UX_DimAgeGroup_AskCode
        ON gold.DimAgeGroup (AskCode)
        WHERE AskCode IS NOT NULL;
    PRINT 'Index UX_DimAgeGroup_AskCode created.';
END
GO

-- periudhat: nje rresht per vit, tremujor dhe muaj (gjenerohen ne src/gold/periods.py).
-- PeriodType krahasohet nga kodi: Year / Quarter / Month - KURR mos i perkthe.
IF OBJECT_ID(N'gold.DimPeriod', N'U') IS NULL
BEGIN
    CREATE TABLE gold.DimPeriod (
        PeriodKey     INT IDENTITY(1, 1) NOT NULL,  -- surrogate key
        PeriodCode    NVARCHAR(10)       NOT NULL,  -- kodi yn: 2024, 2024-Q1, 2024-M05
        PeriodType    NVARCHAR(10)       NOT NULL,  -- Year / Quarter / Month
        PeriodNameSq  NVARCHAR(30)       NOT NULL,  -- ne dashboard: 2024, 2024 T1, Maj 2024
        [Year]        SMALLINT           NOT NULL,
        [Quarter]     TINYINT            NULL,      -- 1-4 per tremujor dhe muaj, NULL per vit
        [Month]       TINYINT            NULL,      -- 1-12 vetem per muaj
        StartDate     DATE               NOT NULL,  -- dita e pare e periudhes
        EndDate       DATE               NOT NULL,  -- dita e fundit e periudhes
        SortOrder     INT                NOT NULL,  -- kronologjik dhe unik (Power BI "Sort by column")
        UpdatedAtUtc  DATETIME2(0)       NOT NULL
            CONSTRAINT DF_DimPeriod_UpdatedAtUtc DEFAULT SYSUTCDATETIME(),
        CONSTRAINT PK_DimPeriod PRIMARY KEY (PeriodKey),
        CONSTRAINT UQ_DimPeriod_Code UNIQUE (PeriodCode),
        CONSTRAINT UQ_DimPeriod_SortOrder UNIQUE (SortOrder),
        CONSTRAINT CK_DimPeriod_Type CHECK (PeriodType IN (N'Year', N'Quarter', N'Month')),
        CONSTRAINT CK_DimPeriod_Dates CHECK (StartDate <= EndDate),
        -- secili lloj i ka fushat e veta: viti pa tremujor/muaj, tremujori pa muaj, muaji me te dyja
        CONSTRAINT CK_DimPeriod_Parts CHECK (
               (PeriodType = N'Year'    AND [Quarter] IS NULL     AND [Month] IS NULL)
            OR (PeriodType = N'Quarter' AND [Quarter] BETWEEN 1 AND 4 AND [Month] IS NULL)
            OR (PeriodType = N'Month'   AND [Quarter] BETWEEN 1 AND 4 AND [Month] BETWEEN 1 AND 12)
        )
    );
    PRINT 'Table gold.DimPeriod created.';
END
ELSE
    PRINT 'Table gold.DimPeriod already exists.';
GO

-- burimet: nje rresht per qdo dataset te regjistrit (docs/regjistri_i_burimeve.csv).
-- Vetem pershkrim (titull, botues, URL, metodologji). Lloji i vezhgimit (regjistrim / anketë /
-- vleresim) shkon te faktet (ObservationType, IsEstimate), sepse POP-04 i perzien brenda nje tabele.
IF OBJECT_ID(N'gold.DimSource', N'U') IS NULL
BEGIN
    CREATE TABLE gold.DimSource (
        SourceKey             INT IDENTITY(1, 1) NOT NULL,  -- surrogate key
        SourceCode            NVARCHAR(10)       NOT NULL,  -- id e regjistrit: POP-01, ECO-08
        DomainSq              NVARCHAR(50)       NOT NULL,  -- fusha: Popullsia, Punësimi, Ekonomia
        TitleSq               NVARCHAR(300)      NOT NULL,
        TitleEn               NVARCHAR(300)      NOT NULL,  -- titulli zyrtar anglisht (per citim)
        PublisherSq           NVARCHAR(150)      NOT NULL,
        UrlSq                 NVARCHAR(500)      NULL,      -- NULL kur burimi s'ka version shqip
        UrlEn                 NVARCHAR(500)      NULL,
        FrequencySq           NVARCHAR(100)      NOT NULL,
        DataTypeSq            NVARCHAR(200)      NOT NULL,  -- tekst i lire per lexuesin, jo kod
        UnitSq                NVARCHAR(100)      NOT NULL,
        MethodologySq         NVARCHAR(1000)     NOT NULL,  -- metodologjia dhe kufizimet
        ReuseTermsSq          NVARCHAR(500)      NOT NULL,  -- kushtet e riperdorimit (atribuimi)
        VerificationStatusSq  NVARCHAR(100)      NOT NULL,
        UpdatedAtUtc          DATETIME2(0)       NOT NULL
            CONSTRAINT DF_DimSource_UpdatedAtUtc DEFAULT SYSUTCDATETIME(),
        CONSTRAINT PK_DimSource PRIMARY KEY (SourceKey),
        CONSTRAINT UQ_DimSource_Code UNIQUE (SourceCode),
        CONSTRAINT CK_DimSource_Urls CHECK (
            (UrlSq IS NULL OR UrlSq LIKE N'https://%') AND (UrlEn IS NULL OR UrlEn LIKE N'https://%')
        )
    );
    PRINT 'Table gold.DimSource created.';
END
ELSE
    PRINT 'Table gold.DimSource already exists.';
GO
