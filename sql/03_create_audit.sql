-- 03_create_audit.sql
-- nje rresht per collector run: qfar u bo run, kur, dhe kur perfundoj. Sigurt per me bo run ma shum se nje here

USE KosovoAnalytics;
GO

IF OBJECT_ID(N'audit.PipelineRun', N'U') IS NULL
BEGIN
    CREATE TABLE audit.PipelineRun (
        RunId          INT IDENTITY(1, 1) NOT NULL,
        PipelineName   NVARCHAR(100)      NOT NULL,  -- p.sh world_bank, ask_population
        SourceId       NVARCHAR(20)       NULL,      -- register id, p.sh ECO-08
        StartedAtUtc   DATETIME2(0)       NOT NULL,
        FinishedAtUtc  DATETIME2(0)       NULL,      -- NULL kur run eshte i nisur
        Status         NVARCHAR(20)       NOT NULL,
        RowsRead       INT                NULL,
        OutputFile     NVARCHAR(400)      NULL,      -- file bronze qe eshte shkruar
        ErrorMessage   NVARCHAR(MAX)      NULL,
        CONSTRAINT PK_PipelineRun PRIMARY KEY (RunId),
        CONSTRAINT CK_PipelineRun_Status CHECK (Status IN (N'Running', N'Succeeded', N'Failed'))
    );
    PRINT 'Table audit.PipelineRun created.';
END
ELSE
    PRINT 'Table audit.PipelineRun already exists.';
GO