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
