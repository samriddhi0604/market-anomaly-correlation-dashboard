-- Market Anomaly & Correlation Dashboard -- schema
--
-- Portable across PostgreSQL and SQLite (the pipeline defaults to SQLite for
-- zero-setup local dev; set DATABASE_URL to point at Postgres instead).
--
-- Ticker universe: 15 large-cap equities spanning 3 sectors
--   Technology : AAPL, MSFT, GOOGL, NVDA, META
--   Financials : JPM, BAC, GS, MS, WFC
--   Healthcare : JNJ, PFE, UNH, MRK, ABBV
-- History window: 2 years of daily OHLCV data.

DROP TABLE IF EXISTS anomaly_flags;
DROP TABLE IF EXISTS correlation;
DROP TABLE IF EXISTS volatility;
DROP TABLE IF EXISTS prices;
DROP TABLE IF EXISTS tickers;

CREATE TABLE tickers (
    ticker  TEXT PRIMARY KEY,
    name    TEXT NOT NULL,
    sector  TEXT NOT NULL
);

CREATE TABLE prices (
    ticker  TEXT NOT NULL REFERENCES tickers(ticker),
    date    DATE NOT NULL,
    open    REAL NOT NULL,
    high    REAL NOT NULL,
    low     REAL NOT NULL,
    close   REAL NOT NULL,
    volume  BIGINT NOT NULL,
    PRIMARY KEY (ticker, date)
);

-- Daily return + rolling volatility per ticker/day.
-- daily_return         = simple close-to-close pct change
-- rolling_volatility   = 20-trading-day rolling std of daily_return, annualized (* sqrt(252))
CREATE TABLE volatility (
    ticker              TEXT NOT NULL REFERENCES tickers(ticker),
    date                DATE NOT NULL,
    daily_return        REAL,
    rolling_volatility  REAL,
    PRIMARY KEY (ticker, date)
);

-- Snapshot pairwise correlation matrix of daily returns over the trailing
-- CORRELATION_WINDOW (60 trading days) as of window_end_date. Symmetric
-- pairs are stored once (ticker_a < ticker_b); self-pairs are not stored.
CREATE TABLE correlation (
    ticker_a        TEXT NOT NULL REFERENCES tickers(ticker),
    ticker_b        TEXT NOT NULL REFERENCES tickers(ticker),
    window_end_date DATE NOT NULL,
    correlation     REAL NOT NULL,
    PRIMARY KEY (ticker_a, ticker_b, window_end_date)
);

-- Anomaly definition: daily return z-score beyond +/-2.5 std relative to a
-- 60-day rolling mean/std of that ticker's own daily returns.
CREATE TABLE anomaly_flags (
    ticker          TEXT NOT NULL REFERENCES tickers(ticker),
    date            DATE NOT NULL,
    daily_return    REAL NOT NULL,
    rolling_mean_60d REAL NOT NULL,
    rolling_std_60d REAL NOT NULL,
    z_score         REAL NOT NULL,
    is_anomaly      BOOLEAN NOT NULL,
    PRIMARY KEY (ticker, date)
);

CREATE INDEX idx_prices_date ON prices(date);
CREATE INDEX idx_volatility_date ON volatility(date);
CREATE INDEX idx_anomaly_flags_date ON anomaly_flags(date);
CREATE INDEX idx_anomaly_flags_is_anomaly ON anomaly_flags(is_anomaly);
