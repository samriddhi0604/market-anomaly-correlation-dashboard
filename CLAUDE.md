# CLAUDE.md

Guidance for Claude Code when working in this repository.

## Project

**Market Anomaly & Correlation Dashboard** — an end-to-end data pipeline that pulls historical
equity price data, stores it in SQL, computes rolling volatility/correlation/anomaly metrics in
Python, and visualizes the results in an interactive Power BI dashboard.

This is a portfolio project built to demonstrate SQL + Python + statistical analysis + BI
dashboarding skills for data analyst job applications, with a quantitative-finance framing that
differentiates it from a generic sales/customer dashboard. Prioritize a working, demoable,
well-documented pipeline over exhaustive feature coverage -- the goal is a few focused hours of
build time producing something real and explainable in an interview, not a sprawling
half-finished analysis.

## Tech Stack

- **Language:** Python 3.11+
- **Data source:** `yfinance` (free historical price data -- no API key required)
- **Database:** PostgreSQL for the main pipeline; SQLite acceptable for local/offline dev
- **Data manipulation:** Pandas, NumPy
- **Stats:** SciPy / statsmodels for rolling volatility, correlation, z-score anomaly detection
- **BI layer:** Power BI Desktop (connects to Postgres/SQLite, or imports a CSV/Parquet export
  if a live DB connection isn't practical during the build)
- **Scheduling (optional/stretch):** a simple script or cron job to refresh data; not required
  for v1

## Project Structure

```
data_pipeline/
  fetch_prices.py            # pulls historical OHLCV data via yfinance for a defined ticker list
  load_to_sql.py             # loads raw price data into Postgres/SQLite tables
  compute_metrics.py         # rolling volatility, rolling correlation matrix, z-score anomalies
  export_for_powerbi.py      # writes clean, dashboard-ready tables/views (CSV or DB views)
sql/
  schema.sql                 # table definitions: prices, tickers, sectors, anomaly_flags
  views.sql                  # SQL views used directly by Power BI (e.g. latest_anomalies,
                              # sector_correlation_matrix, rolling_volatility_by_ticker)
notebooks/
  exploration.ipynb          # scratch analysis: sanity-check metrics before wiring into SQL/BI
dashboards/
  market_anomaly_dashboard.pbix   # the Power BI file (built in Power BI Desktop, not code)
tests/
  test_compute_metrics.py    # unit tests for volatility/z-score calculations
requirements.txt
.env.example
README.md
```

## Data Scope (decide and document these explicitly -- they drive your resume bullet)

- **Universe:** pick a fixed, defensible list of tickers, e.g. 15 large-cap equities spanning
  3 sectors (tech, financials, healthcare -- or whatever mix you choose). Write the exact list
  and sector mapping into `sql/schema.sql` or a `tickers.csv` reference file so it's reproducible.
- **History window:** e.g. 2 years of daily OHLCV data -- enough for meaningful rolling-window
  statistics without making the pipeline slow to build/run.
- **Anomaly definition:** be explicit and simple -- e.g. "daily return z-score beyond +/-2.5
  standard deviations relative to a 60-day rolling mean/std" -- write this definition in the
  README so it's easy to explain in an interview.

## Core Pipeline Steps

1. `fetch_prices.py` -- pull daily OHLCV for the chosen ticker list via `yfinance`, save raw
   data (CSV or directly to SQL staging table).
2. `load_to_sql.py` -- load into a normalized schema: `tickers` (ticker, name, sector),
   `prices` (ticker, date, open, high, low, close, volume).
3. `compute_metrics.py`:
   - rolling volatility (e.g. 20-day rolling std of daily returns) per ticker
   - rolling pairwise correlation matrix per sector and/or across the full universe
   - z-score anomaly flags per ticker/day based on the anomaly definition above
   - write results into `volatility`, `correlation`, and `anomaly_flags` tables/views
4. `export_for_powerbi.py` / `sql/views.sql` -- expose clean, pre-aggregated views so Power BI
   does visualization, not heavy computation.
5. Power BI Desktop -- connect to the DB (or import the exported tables) and build:
   - a sector correlation heatmap
   - a rolling volatility time series (selectable by ticker)
   - an anomaly timeline/table (date, ticker, magnitude, sector)
   - a summary card row (e.g. total anomalies flagged, most volatile ticker in period)

## Commands

```bash
# setup
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env   # fill in DATABASE_URL

# run the pipeline end-to-end
python data_pipeline/fetch_prices.py
python data_pipeline/load_to_sql.py
python data_pipeline/compute_metrics.py
python data_pipeline/export_for_powerbi.py

# run tests
pytest
```

Then open `dashboards/market_anomaly_dashboard.pbix` in Power BI Desktop and refresh the data
source to pull the latest computed tables.

## Conventions

- Keep raw data pulls (`fetch_prices.py`) separate from computation (`compute_metrics.py`) --
  don't recompute stats on every fetch; re-run computation explicitly so results are
  reproducible and debuggable.
- All SQL used by Power BI should live in `sql/views.sql`, not be built dynamically in Python --
  this makes it easy to show/explain the actual SQL in an interview.
- Document the anomaly definition and ticker universe in the README in plain language -- a
  hiring manager reading the resume bullet may ask "how did you define an anomaly?" and the
  answer should be immediate and simple, not something you have to dig through code to recall.
- Prefer small, working increments: get one ticker's price data loaded and one volatility
  metric computed correctly before scaling up to the full universe and building the full
  dashboard.

## Honesty note for resume use

The ticker count, sector count, and time window in the resume bullet ("15 large-cap equities
spanning 3 sectors") must match what this pipeline actually pulls and processes -- update the
bullet if the final scope differs. Any *performance* claim (e.g. "flagged anomalies ahead of
X% of major price moves") must come from an actual backtest-style check in this repo -- for
example, comparing `anomaly_flags` dates against known large single-day price moves in the same
dataset -- not an estimated or invented number. If that comparison hasn't been run, leave the
performance claim out of the resume entirely rather than guessing at it.