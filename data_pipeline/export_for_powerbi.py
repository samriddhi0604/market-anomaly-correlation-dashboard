"""Export the Power-BI-facing SQL views to clean CSVs in
dashboards/powerbi_data/, so Power BI can import them directly even without
a live DB connection.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pandas as pd
from sqlalchemy import create_engine

from data_pipeline.config import DATABASE_URL, POWERBI_EXPORT_DIR

VIEWS = [
    "latest_anomalies",
    "sector_correlation_matrix",
    "rolling_volatility_by_ticker",
    "summary_stats",
]


def main() -> None:
    print(f"Connecting to {DATABASE_URL}")
    engine = create_engine(DATABASE_URL)

    for view in VIEWS:
        df = pd.read_sql(f"SELECT * FROM {view}", engine)
        out_path = POWERBI_EXPORT_DIR / f"{view}.csv"
        df.to_csv(out_path, index=False)
        print(f"  {view}: {len(df)} rows -> {out_path}")

    print("Done. Import these CSVs into Power BI, or connect Power BI directly to the DB.")


if __name__ == "__main__":
    main()
