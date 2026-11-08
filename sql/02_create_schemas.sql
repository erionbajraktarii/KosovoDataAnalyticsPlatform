-- 02_create_schemas.sql
-- Krijon 4 hapat kryesor apo grupet si ndahen datat (bronze, silver, gold, audit)

USE KosovoAnalytics;
GO

IF SCHEMA_ID(N'bronze') IS NULL EXEC(N'CREATE SCHEMA bronze');  -- datat raw me gabime etj
IF SCHEMA_ID(N'silver') IS NULL EXEC(N'CREATE SCHEMA silver');  -- data te pastra te klasifikuara
IF SCHEMA_ID(N'gold')   IS NULL EXEC(N'CREATE SCHEMA gold');    -- skema startuse per Power BI
IF SCHEMA_ID(N'audit')  IS NULL EXEC(N'CREATE SCHEMA audit');   -- pipeline runs and errors
GO

SELECT name AS schema_name
FROM sys.schemas
WHERE name IN (N'bronze', N'silver', N'gold', N'audit')
ORDER BY name;