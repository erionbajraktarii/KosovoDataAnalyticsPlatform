-- 01_create_database.sql
-- Krijon databazen.

IF DB_ID(N'KosovoAnalytics') IS NULL
BEGIN
    CREATE DATABASE KosovoAnalytics;
    PRINT 'Databaza KosovoAnalytics u krijua.';
END
ELSE
    PRINT 'Databaza KosovoAnalytics veqse ekziston.';
GO