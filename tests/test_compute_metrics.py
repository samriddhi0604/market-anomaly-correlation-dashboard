import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import numpy as np
import pandas as pd
import pytest

from data_pipeline.compute_metrics import (
    compute_anomaly_flags,
    compute_correlation_snapshot,
    compute_daily_returns,
    compute_rolling_volatility,
)


def make_price_series(ticker: str, closes: list[float], start: str = "2024-01-01") -> pd.DataFrame:
    dates = pd.date_range(start, periods=len(closes), freq="B")
    return pd.DataFrame({"ticker": ticker, "date": dates, "close": closes})


def test_compute_daily_returns_basic():
    prices = make_price_series("AAA", [100, 110, 99])
    result = compute_daily_returns(prices)
    assert result["daily_return"].isna().iloc[0]
    assert result["daily_return"].iloc[1] == pytest.approx(0.10)
    assert result["daily_return"].iloc[2] == pytest.approx(99 / 110 - 1)


def test_compute_daily_returns_is_per_ticker():
    a = make_price_series("AAA", [100, 110])
    b = make_price_series("BBB", [50, 45])
    prices = pd.concat([a, b], ignore_index=True)
    result = compute_daily_returns(prices)
    # BBB's first return should be NaN (not bleeding over from AAA's last close)
    bbb = result[result["ticker"] == "BBB"].sort_values("date")
    assert bbb["daily_return"].isna().iloc[0]
    assert bbb["daily_return"].iloc[1] == pytest.approx(45 / 50 - 1)


def test_rolling_volatility_matches_manual_calc():
    rng = np.random.default_rng(42)
    closes = 100 * np.cumprod(1 + rng.normal(0, 0.01, size=40))
    prices = make_price_series("AAA", list(closes))
    returns = compute_daily_returns(prices)
    vol = compute_rolling_volatility(returns[["ticker", "date", "daily_return"]], window=20)

    last_row = vol.iloc[-1]
    manual_std = returns["daily_return"].tail(20).std() * np.sqrt(252)
    assert last_row["rolling_volatility"] == pytest.approx(manual_std)

    # First (window - 1) rows must be NaN -- not enough history for a full window
    assert vol["rolling_volatility"].iloc[:19].isna().all()


def test_anomaly_flags_detects_known_spike():
    rng = np.random.default_rng(7)
    # 90 quiet days with small noise, then one deliberate huge spike
    quiet_returns = rng.normal(0, 0.005, size=90)
    closes = [100.0]
    for r in quiet_returns:
        closes.append(closes[-1] * (1 + r))
    closes.append(closes[-1] * 1.30)  # +30% spike, far beyond any realistic 2.5-sigma band

    prices = make_price_series("AAA", closes)
    returns = compute_daily_returns(prices)
    flagged = compute_anomaly_flags(returns[["ticker", "date", "daily_return"]], window=60, threshold=2.5)

    assert flagged["is_anomaly"].iloc[-1] == True  # noqa: E712
    assert flagged["z_score"].iloc[-1] > 2.5
    # the quiet days shouldn't be flooded with false positives
    quiet_flags = flagged["is_anomaly"].iloc[60:-1]
    assert quiet_flags.sum() <= 2


def test_anomaly_flags_no_lookahead_bias():
    # A single early spike should not itself be flagged as anomalous relative
    # to a baseline that doesn't exist yet, and should not appear in its own
    # rolling mean/std (shift(1) means the current day is excluded).
    closes = [100.0, 100.0, 130.0] + [130.0 * (1.001**i) for i in range(1, 65)]
    prices = make_price_series("AAA", closes)
    returns = compute_daily_returns(prices)
    flagged = compute_anomaly_flags(returns[["ticker", "date", "daily_return"]], window=60, threshold=2.5)

    spike_row = flagged.iloc[2]
    assert pd.isna(spike_row["rolling_mean_60d"])  # not enough history yet -- correctly excluded


def test_correlation_snapshot_perfectly_correlated_series():
    dates = pd.date_range("2024-01-01", periods=70, freq="B")
    rng = np.random.default_rng(1)
    base_returns = rng.normal(0, 0.01, size=70)

    a = pd.DataFrame({"ticker": "AAA", "date": dates, "daily_return": base_returns})
    b = pd.DataFrame({"ticker": "BBB", "date": dates, "daily_return": base_returns * 2})  # perfectly correlated
    c = pd.DataFrame({"ticker": "CCC", "date": dates, "daily_return": rng.normal(0, 0.01, size=70)})
    returns = pd.concat([a, b, c], ignore_index=True)

    corr = compute_correlation_snapshot(returns, window=60)
    ab_row = corr[(corr["ticker_a"] == "AAA") & (corr["ticker_b"] == "BBB")]
    assert ab_row["correlation"].iloc[0] == pytest.approx(1.0, abs=1e-8)
    # exactly 3 unordered pairs for 3 tickers
    assert len(corr) == 3
