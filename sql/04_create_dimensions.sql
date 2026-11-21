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
