"""Pull 2 years of daily OHLCV data for the ticker universe via yfinance and
save raw per-ticker CSVs to data/raw/. This step only fetches -- it does not
compute anything, so re-running it is cheap and safe.
"""
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pandas as pd
import yfinance as yf

from data_pipeline.config import HISTORY_PERIOD, RAW_DIR, TICKERS


def fetch_ticker(ticker: str, retries: int = 3) -> pd.DataFrame:
    last_err = None
    for attempt in range(1, retries + 1):
        try:
            df = yf.Ticker(ticker).history(period=HISTORY_PERIOD, interval="1d", auto_adjust=False)
            if df.empty:
                raise ValueError(f"no data returned for {ticker}")
            df = df.reset_index()
            df = df.rename(columns={c: c.replace(" ", "_").lower() for c in df.columns})
            df["date"] = pd.to_datetime(df["date"]).dt.date
            df["ticker"] = ticker
            cols = ["ticker", "date", "open", "high", "low", "close", "volume"]
            return df[cols]
        except Exception as e:  # noqa: BLE001 -- want to retry on any transient fetch error
            last_err = e
            print(f"  [{ticker}] attempt {attempt}/{retries} failed: {e}")
            time.sleep(1.5 * attempt)
    raise RuntimeError(f"failed to fetch {ticker} after {retries} attempts") from last_err


def main() -> None:
    print(f"Fetching {HISTORY_PERIOD} of daily OHLCV for {len(TICKERS)} tickers...")
    failures = []
    for ticker in TICKERS:
        try:
            df = fetch_ticker(ticker)
        except RuntimeError as e:
            print(f"  [{ticker}] FAILED: {e}")
            failures.append(ticker)
            continue
        out_path = RAW_DIR / f"{ticker}.csv"
        df.to_csv(out_path, index=False)
        print(f"  [{ticker}] {len(df)} rows -> {out_path}")

    if failures:
        print(f"\nCompleted with {len(failures)} failure(s): {failures}", file=sys.stderr)
        sys.exit(1)
    print("\nDone. Raw data saved to data/raw/.")


if __name__ == "__main__":
    main()
