-- Views consumed directly by Power BI. No aggregation logic lives in Python
-- or DAX -- Power BI just visualizes these pre-shaped tables.
-- Run this after schema.sql and after compute_metrics.py has populated
-- volatility / correlation / anomaly_flags.

DROP VIEW IF EXISTS summary_stats;
DROP VIEW IF EXISTS rolling_volatility_by_ticker;
DROP VIEW IF EXISTS sector_correlation_matrix;
DROP VIEW IF EXISTS latest_anomalies;

-- Every flagged anomaly, most recent first, with ticker/sector context and
-- the direction + magnitude of the move.
CREATE VIEW latest_anomalies AS
SELECT
    a.date,
    a.ticker,
    t.name        AS company_name,
    t.sector,
    a.daily_return,
    a.z_score,
    CASE WHEN a.daily_return >= 0 THEN 'Spike Up' ELSE 'Spike Down' END AS direction
FROM anomaly_flags a
JOIN tickers t ON t.ticker = a.ticker
WHERE a.is_anomaly
ORDER BY a.date DESC;

-- Latest pairwise correlation snapshot (most recent window_end_date only),
-- with each side's sector attached -- feeds the Power BI correlation
-- heatmap matrix visual.
CREATE VIEW sector_correlation_matrix AS
SELECT
    c.ticker_a,
    ta.sector   AS sector_a,
    c.ticker_b,
    tb.sector   AS sector_b,
    c.correlation,
    c.window_end_date
FROM correlation c
JOIN tickers ta ON ta.ticker = c.ticker_a
JOIN tickers tb ON tb.ticker = c.ticker_b
WHERE c.window_end_date = (SELECT MAX(window_end_date) FROM correlation);

-- Full rolling volatility time series per ticker, with sector context, for
-- the ticker-selectable volatility trend chart.
CREATE VIEW rolling_volatility_by_ticker AS
SELECT
    v.date,
    v.ticker,
    t.name    AS company_name,
    t.sector,
    v.daily_return,
    v.rolling_volatility
FROM volatility v
JOIN tickers t ON t.ticker = v.ticker
WHERE v.rolling_volatility IS NOT NULL
ORDER BY v.ticker, v.date;

-- Single-row summary card feed: total anomalies flagged, distinct tickers
-- affected, and the ticker with the highest average rolling volatility.
CREATE VIEW summary_stats AS
SELECT
    (SELECT COUNT(*) FROM anomaly_flags WHERE is_anomaly)                AS total_anomalies,
    (SELECT COUNT(DISTINCT ticker) FROM anomaly_flags WHERE is_anomaly)  AS tickers_with_anomalies,
    (SELECT ticker FROM volatility
        GROUP BY ticker ORDER BY AVG(rolling_volatility) DESC LIMIT 1)   AS most_volatile_ticker,
    (SELECT MAX(date) FROM prices)                                      AS latest_data_date;
