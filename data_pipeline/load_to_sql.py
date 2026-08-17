"""Load raw per-ticker CSVs (from fetch_prices.py) into the normalized SQL
schema defined in sql/schema.sql: `tickers` and `prices`.

Idempotent: re-running rebuilds both tables from scratch from the current
raw CSVs, so the pipeline stays reproducible.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pandas as pd
from sqlalchemy import create_engine, text

from data_pipeline.config import (
    DATABASE_URL,
    RAW_DIR,
    ROOT_DIR,
    TICKER_UNIVERSE,
    TICKERS,
    split_sql_statements,
)


def apply_schema(engine) -> None:
    schema_sql = (ROOT_DIR / "sql" / "schema.sql").read_text()
    with engine.begin() as conn:
        for statement in split_sql_statements(schema_sql):
            conn.execute(text(statement))


def load_tickers(engine) -> None:
    rows = [
        {"ticker": t, "name": info["name"], "sector": info["sector"]}
        for t, info in TICKER_UNIVERSE.items()
    ]
    pd.DataFrame(rows).to_sql("tickers", engine, if_exists="append", index=False)


def load_prices(engine) -> int:
    frames = []
    missing = []
    for ticker in TICKERS:
        csv_path = RAW_DIR / f"{ticker}.csv"
        if not csv_path.exists():
            missing.append(ticker)
            continue
        frames.append(pd.read_csv(csv_path, parse_dates=["date"]))

    if missing:
        raise FileNotFoundError(
            f"Missing raw CSVs for {missing}. Run fetch_prices.py first."
        )

    prices = pd.concat(frames, ignore_index=True)
    prices["date"] = prices["date"].dt.date.astype(str)
    prices.to_sql("prices", engine, if_exists="append", index=False)
    return len(prices)


def main() -> None:
    print(f"Connecting to {DATABASE_URL}")
    engine = create_engine(DATABASE_URL)

    print("Applying schema (sql/schema.sql)...")
    apply_schema(engine)

    print(f"Loading {len(TICKERS)} tickers into `tickers` table...")
    load_tickers(engine)

    print("Loading raw OHLCV CSVs into `prices` table...")
    n_rows = load_prices(engine)
    print(f"Loaded {n_rows} price rows.")

    print("Done.")


if __name__ == "__main__":
    main()
