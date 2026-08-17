"""Compute rolling volatility, a rolling pairwise correlation snapshot, and
z-score anomaly flags from the `prices` table, and write the results into
`volatility`, `correlation`, and `anomaly_flags`.

Definitions (see README for the plain-language version):
  - daily_return        : simple close-to-close pct change
  - rolling_volatility  : {VOLATILITY_WINDOW}-day rolling std of daily_return,
                           annualized by * sqrt(TRADING_DAYS_PER_YEAR)
  - correlation          : pairwise Pearson correlation of daily_return over
                           the trailing {CORRELATION_WINDOW} trading days,
                           snapshotted as of the latest available date
  - anomaly (is_anomaly) : |z_score| > ANOMALY_ZSCORE_THRESHOLD, where
                           z_score = (daily_return - rolling_mean_60d) / rolling_std_60d
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import numpy as np
import pandas as pd
from sqlalchemy import create_engine

from data_pipeline.config import (
    ANOMALY_ZSCORE_THRESHOLD,
    ANOMALY_ZSCORE_WINDOW,
    CORRELATION_WINDOW,
    DATABASE_URL,
    ROOT_DIR,
    TRADING_DAYS_PER_YEAR,
    VOLATILITY_WINDOW,
    split_sql_statements,
)


def compute_daily_returns(prices: pd.DataFrame) -> pd.DataFrame:
    """prices: columns [ticker, date, close] (any grouping order) ->
    adds a `daily_return` column, computed per-ticker on sorted dates."""
    prices = prices.sort_values(["ticker", "date"]).copy()
    prices["daily_return"] = prices.groupby("ticker")["close"].pct_change()
    return prices


def compute_rolling_volatility(
    returns: pd.DataFrame, window: int = VOLATILITY_WINDOW
) -> pd.DataFrame:
    """returns: columns [ticker, date, daily_return] -> adds
    `rolling_volatility`, the annualized rolling std of daily_return."""
    returns = returns.sort_values(["ticker", "date"]).copy()
    returns["rolling_volatility"] = returns.groupby("ticker")["daily_return"].transform(
        lambda s: s.rolling(window=window, min_periods=window).std() * np.sqrt(TRADING_DAYS_PER_YEAR)
    )
    return returns


def compute_anomaly_flags(
    returns: pd.DataFrame,
    window: int = ANOMALY_ZSCORE_WINDOW,
    threshold: float = ANOMALY_ZSCORE_THRESHOLD,
) -> pd.DataFrame:
    """returns: columns [ticker, date, daily_return] -> per-ticker rolling
    mean/std of daily_return (excluding the current day, to avoid the point
    influencing its own baseline) and a z-score anomaly flag."""
    returns = returns.sort_values(["ticker", "date"]).copy()

    shifted = returns.groupby("ticker")["daily_return"].shift(1)
    returns["rolling_mean_60d"] = shifted.groupby(returns["ticker"]).transform(
        lambda s: s.rolling(window=window, min_periods=window).mean()
    )
    returns["rolling_std_60d"] = shifted.groupby(returns["ticker"]).transform(
        lambda s: s.rolling(window=window, min_periods=window).std()
    )
    returns["z_score"] = (
        (returns["daily_return"] - returns["rolling_mean_60d"]) / returns["rolling_std_60d"]
    )
    returns["is_anomaly"] = returns["z_score"].abs() > threshold
    return returns


def compute_correlation_snapshot(
    returns: pd.DataFrame, window: int = CORRELATION_WINDOW
) -> pd.DataFrame:
    """returns: columns [ticker, date, daily_return] (wide-pivotable) ->
    long-form pairwise Pearson correlation of the trailing `window` trading
    days of daily_return, as of the latest common date. One row per
    unordered pair (ticker_a < ticker_b)."""
    wide = returns.pivot(index="date", columns="ticker", values="daily_return")
    wide = wide.sort_index()
    window_slice = wide.tail(window)
    corr = window_slice.corr(min_periods=max(5, window // 2))
    window_end_date = wide.index.max()

    rows = []
    tickers = list(corr.columns)
    for i, a in enumerate(tickers):
        for b in tickers[i + 1 :]:
            value = corr.loc[a, b]
            if pd.notna(value):
                rows.append(
                    {
                        "ticker_a": a,
                        "ticker_b": b,
                        "window_end_date": window_end_date,
                        "correlation": float(value),
                    }
                )
    return pd.DataFrame(rows)


def main() -> None:
    print(f"Connecting to {DATABASE_URL}")
    engine = create_engine(DATABASE_URL)

    print("Reading prices...")
    prices = pd.read_sql("SELECT ticker, date, close FROM prices", engine, parse_dates=["date"])
    if prices.empty:
        raise RuntimeError("`prices` table is empty. Run fetch_prices.py and load_to_sql.py first.")

    returns = compute_daily_returns(prices)

    print(f"Computing {VOLATILITY_WINDOW}-day rolling volatility...")
    vol = compute_rolling_volatility(returns[["ticker", "date", "daily_return"]])

    print(f"Computing {ANOMALY_ZSCORE_WINDOW}-day z-score anomaly flags (threshold={ANOMALY_ZSCORE_THRESHOLD})...")
    anomalies = compute_anomaly_flags(returns[["ticker", "date", "daily_return"]])

    print(f"Computing {CORRELATION_WINDOW}-day pairwise correlation snapshot...")
    corr = compute_correlation_snapshot(returns[["ticker", "date", "daily_return"]])

    with engine.begin() as conn:
        conn.exec_driver_sql("DELETE FROM volatility")
        conn.exec_driver_sql("DELETE FROM anomaly_flags")
        conn.exec_driver_sql("DELETE FROM correlation")

    vol_out = vol.dropna(subset=["daily_return"])[["ticker", "date", "daily_return", "rolling_volatility"]]
    vol_out.to_sql("volatility", engine, if_exists="append", index=False)
    print(f"  wrote {len(vol_out)} rows to volatility")

    anomaly_out = anomalies.dropna(
        subset=["rolling_mean_60d", "rolling_std_60d", "z_score"]
    )[["ticker", "date", "daily_return", "rolling_mean_60d", "rolling_std_60d", "z_score", "is_anomaly"]]
    anomaly_out.to_sql("anomaly_flags", engine, if_exists="append", index=False)
    n_flagged = int(anomaly_out["is_anomaly"].sum())
    print(f"  wrote {len(anomaly_out)} rows to anomaly_flags ({n_flagged} flagged as anomalies)")

    corr.to_sql("correlation", engine, if_exists="append", index=False)
    print(f"  wrote {len(corr)} rows to correlation")

    print("Applying views (sql/views.sql)...")
    views_sql = (ROOT_DIR / "sql" / "views.sql").read_text()
    with engine.begin() as conn:
        for statement in split_sql_statements(views_sql):
            conn.exec_driver_sql(statement)

    print("Done.")


if __name__ == "__main__":
    main()
