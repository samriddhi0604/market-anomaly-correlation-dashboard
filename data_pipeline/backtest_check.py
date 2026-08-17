"""Backtest-style sanity check (not a separate pipeline stage -- run manually
after compute_metrics.py): how many of the largest actual single-day price
moves in this dataset were caught by the z-score anomaly definition?

This produces the only number allowed in the README's "how well does this
work" claim -- see the "Honesty note" in CLAUDE.md. It is computed from data
already in this repo, not estimated.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pandas as pd
from sqlalchemy import create_engine

from data_pipeline.config import DATABASE_URL


def main() -> None:
    engine = create_engine(DATABASE_URL)
    anomalies = pd.read_sql(
        "SELECT ticker, date, daily_return, is_anomaly FROM anomaly_flags", engine, parse_dates=["date"]
    )

    for top_pct in (1, 2, 5):
        n_top = max(1, int(len(anomalies) * top_pct / 100))
        top_moves = anomalies.reindex(anomalies["daily_return"].abs().sort_values(ascending=False).index).head(n_top)
        caught = int(top_moves["is_anomaly"].sum())
        print(
            f"Top {top_pct}% largest single-day moves (n={n_top}): "
            f"{caught}/{n_top} ({caught / n_top:.0%}) flagged as anomalies"
        )

    print()
    total_days = len(anomalies)
    total_flagged = int(anomalies["is_anomaly"].sum())
    print(f"Overall: {total_flagged}/{total_days} trading-day observations flagged ({total_flagged / total_days:.1%})")


if __name__ == "__main__":
    main()
