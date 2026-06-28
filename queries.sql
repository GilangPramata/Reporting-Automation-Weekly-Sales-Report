-- ============================================================
-- Reporting Automation — PostgreSQL Views
-- Portfolio 4 · Superstore weekly report
--
-- These VIEWS are the "single source of truth" the dashboard /
-- Power BI refreshes against. Create them once; every refresh just
-- re-queries them — no manual re-aggregation.
-- ============================================================

-- Base table (load from the cleaned Superstore extract)
-- CREATE TABLE superstore (...);  -- see Portfolio 1 schema
-- \copy superstore FROM 'superstore_clean.csv' WITH (FORMAT csv, HEADER true);


-- ------------------------------------------------------------
-- 1. WEEKLY KPI VIEW — Sales / Profit / Orders / Units per week
-- ------------------------------------------------------------
CREATE OR REPLACE VIEW v_weekly_kpi AS
SELECT
    DATE_TRUNC('week', order_date)::date          AS week_start,
    ROUND(SUM(sales), 2)                          AS sales,
    ROUND(SUM(profit), 2)                          AS profit,
    COUNT(DISTINCT order_id)                       AS orders,
    SUM(quantity)                                  AS units
FROM superstore
GROUP BY DATE_TRUNC('week', order_date)
ORDER BY week_start;


-- ------------------------------------------------------------
-- 2. WEEK-OVER-WEEK VIEW — current vs prior week with deltas
-- ------------------------------------------------------------
CREATE OR REPLACE VIEW v_weekly_wow AS
SELECT
    week_start,
    sales,
    profit,
    orders,
    units,
    LAG(sales)  OVER (ORDER BY week_start)                                   AS prev_sales,
    ROUND( (sales  - LAG(sales)  OVER (ORDER BY week_start))
           / NULLIF(LAG(sales)  OVER (ORDER BY week_start), 0) * 100, 1)     AS sales_wow_pct,
    ROUND( (profit - LAG(profit) OVER (ORDER BY week_start))
           / NULLIF(LAG(profit) OVER (ORDER BY week_start), 0) * 100, 1)     AS profit_wow_pct
FROM v_weekly_kpi;


-- ------------------------------------------------------------
-- 3. CURRENT-WEEK BREAKDOWNS (region / category)
--    Parameterise the week or default to the latest week present.
-- ------------------------------------------------------------
CREATE OR REPLACE VIEW v_current_week_by_region AS
SELECT region,
       ROUND(SUM(sales), 2)  AS sales,
       ROUND(SUM(profit), 2) AS profit
FROM superstore
WHERE DATE_TRUNC('week', order_date)
      = (SELECT MAX(DATE_TRUNC('week', order_date)) FROM superstore)
GROUP BY region
ORDER BY sales DESC;

CREATE OR REPLACE VIEW v_current_week_by_category AS
SELECT category,
       ROUND(SUM(sales), 2)  AS sales,
       ROUND(SUM(profit), 2) AS profit
FROM superstore
WHERE DATE_TRUNC('week', order_date)
      = (SELECT MAX(DATE_TRUNC('week', order_date)) FROM superstore)
GROUP BY category
ORDER BY sales DESC;


-- ------------------------------------------------------------
-- 4. INVENTORY VELOCITY VIEW — real units sold per week, last 12 weeks
--    (Reorder logic is applied downstream against stock-on-hand.)
-- ------------------------------------------------------------
CREATE OR REPLACE VIEW v_inventory_velocity AS
WITH recent AS (
    SELECT *
    FROM superstore
    WHERE order_date >= (SELECT MAX(order_date) FROM superstore) - INTERVAL '12 weeks'
)
SELECT
    sub_category,
    ROUND(SUM(quantity)::numeric / 12, 1)  AS weekly_velocity,
    SUM(quantity)                          AS units_last_12w
FROM recent
GROUP BY sub_category
ORDER BY weekly_velocity DESC;


-- ------------------------------------------------------------
-- 5. YTD SNAPSHOT (current year)
-- ------------------------------------------------------------
CREATE OR REPLACE VIEW v_ytd AS
SELECT
    EXTRACT(YEAR FROM order_date)::int  AS year,
    ROUND(SUM(sales), 2)                AS sales,
    ROUND(SUM(profit), 2)               AS profit,
    COUNT(DISTINCT order_id)            AS orders,
    SUM(quantity)                       AS units
FROM superstore
GROUP BY EXTRACT(YEAR FROM order_date)
ORDER BY year;

-- Usage: the BI tool / dashboard simply runs:
--   SELECT * FROM v_weekly_wow ORDER BY week_start DESC LIMIT 26;
--   SELECT * FROM v_current_week_by_region;
-- A scheduled refresh re-executes these — the report is never rebuilt by hand.
