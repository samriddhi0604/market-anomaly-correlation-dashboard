# Market Anomaly & Correlation Dashboard

An end-to-end data pipeline that pulls historical equity prices, stores them in SQL,
computes rolling volatility / correlation / anomaly metrics in Python, and visualizes
the results in an interactive dashboard -- built to demonstrate SQL + Python +
statistical analysis + BI dashboarding, framed as a quantitative-finance screening tool
rather than another generic sales dashboard.

**[Open the live dashboard](dashboards/market_anomaly_dashboard.html)** (self-contained HTML, no install needed) -- or build the companion `.pbix` in Power BI Desktop using [these steps](dashboards/README.md).

## Key results

From the last full pipeline run (2 years of daily data, through 2026-08-17):

- **204 anomalies** flagged across 15 tickers (3.1% of all trading-day observations)
- **Backtest check** (see [Anomaly definition](#anomaly-definition) below for methodology):
  of the 1% largest single-day price moves actually observed in this dataset, the
  z-score rule caught **85%** of them; for the top 2%, **78%**
- **Same-sector pairs correlate ~29x higher** than cross-sector pairs on average
  (0.40 vs. 0.01 trailing 60-day return correlation) -- a clean, intuitive
  diversification signal straight out of the data
- The largest flagged move, UNH at **-22.4%** on 2025-04-17, and NVDA at **-17.0%** on
  2025-01-27, both correspond to real, identifiable market events (a guidance
  suspension and the DeepSeek-driven AI-chip selloff, respectively) -- not statistical
  noise

## Architecture

```mermaid
flowchart LR
    A["yfinance API"] --> B["fetch_prices.py\n(raw OHLCV CSVs)"]
    B --> C["load_to_sql.py"]
    C --> D[("SQL: tickers, prices\n(SQLite / Postgres)")]
    D --> E["compute_metrics.py"]
    E --> F[("SQL: volatility,\ncorrelation, anomaly_flags")]
    F --> G["sql/views.sql\n(latest_anomalies, sector_correlation_matrix,\nrolling_volatility_by_ticker, summary_stats)"]
    G --> H["export_for_powerbi.py"]
    H --> I["Power BI Desktop\n(.pbix)"]
    H --> J["build_dashboard.py\n(HTML/Plotly)"]
```

Raw data pulls are kept strictly separate from computation: `fetch_prices.py` only
fetches, `compute_metrics.py` only computes. Nothing is recomputed on every fetch --
each stage is re-run explicitly so results stay reproducible and debuggable. All SQL
consumed by the dashboard lives in `sql/views.sql`, not built dynamically in Python, so
it's easy to point at and explain.

## Ticker universe

15 large-cap equities spanning 3 sectors, 2 years of daily OHLCV history:

| Technology | Financials | Healthcare |
|---|---|---|
| AAPL -- Apple | JPM -- JPMorgan Chase | JNJ -- Johnson & Johnson |
| MSFT -- Microsoft | BAC -- Bank of America | PFE -- Pfizer |
| GOOGL -- Alphabet | GS -- Goldman Sachs | UNH -- UnitedHealth Group |
| NVDA -- NVIDIA | MS -- Morgan Stanley | MRK -- Merck |
| META -- Meta Platforms | WFC -- Wells Fargo | ABBV -- AbbVie |

Defined once, as data, in [`data_pipeline/config.py`](data_pipeline/config.py) --
every table, view, and chart in this project derives from that single list.

## Anomaly definition

Kept deliberately simple so it's easy to explain out loud:

> A daily return is flagged as an anomaly when its **z-score exceeds +/-2.5**, where the
> z-score is computed against that *same ticker's* trailing **60-day rolling mean and
> standard deviation** of daily returns (the current day is excluded from its own
> baseline to avoid look-ahead bias).

Related definitions used throughout:

- **Rolling volatility**: 20-day rolling standard deviation of daily returns,
  annualized (`* sqrt(252)`).
- **Correlation**: pairwise Pearson correlation of daily returns over the trailing
  60 trading days, snapshotted as of the latest date in the dataset.

**Validating the definition** -- `data_pipeline/backtest_check.py` compares flagged
anomaly dates against the largest actual single-day price moves already present in this
dataset (not an external or invented benchmark):

```
Top 1% largest single-day moves (n=65):  55/65  (85%) flagged as anomalies
Top 2% largest single-day moves (n=131): 102/131 (78%) flagged as anomalies
Top 5% largest single-day moves (n=329): 167/329 (51%) flagged as anomalies

Overall: 204/6585 trading-day observations flagged (3.1%)
```

This is expected and desired behavior for a 2.5-sigma rule: it catches almost all of
the truly extreme moves while staying quiet (3.1% flag rate) the rest of the time --
which is what makes it useful as a screening signal rather than noise. Numbers will
shift slightly on re-fetch as the 2-year rolling window advances; re-run the script to
reproduce them against fresh data.

## Dashboard

Four panels, fed by the same four SQL views regardless of whether they're rendered in
Power BI or the bundled HTML dashboard:

1. **Summary cards** -- total anomalies flagged, tickers affected, most volatile ticker,
   latest data date
2. **Sector correlation heatmap** -- 15x15 matrix, diverging color scale, sector-grouped
3. **Rolling volatility trend** -- per-ticker 20-day annualized volatility, selectable
4. **Anomaly timeline + table** -- every flagged move, sized/colored by z-score

Power BI Desktop wasn't available in the environment this was built in (it's a Windows
GUI app with a binary project format that can't be authored headlessly), so
`dashboards/market_anomaly_dashboard.html` is a fully working Plotly-based stand-in you
can open right now -- see [`dashboards/README.md`](dashboards/README.md) for the exact
click-by-click steps to build the equivalent `.pbix` from the same exported CSVs.

## Project structure

```
data_pipeline/
  config.py                  # ticker universe, sectors, and all analysis parameters
  fetch_prices.py             # pulls 2y daily OHLCV via yfinance -> data/raw/*.csv
  load_to_sql.py               # loads raw CSVs into the tickers/prices schema
  compute_metrics.py           # rolling volatility, correlation snapshot, z-score anomalies
  export_for_powerbi.py        # writes the 4 dashboard-ready views to CSV
  backtest_check.py            # validates the anomaly definition against real large moves
sql/
  schema.sql                   # tickers, prices, volatility, correlation, anomaly_flags
  views.sql                    # latest_anomalies, sector_correlation_matrix,
                                # rolling_volatility_by_ticker, summary_stats
notebooks/
  exploration.ipynb            # scratch sanity-checks against the live DB
dashboards/
  build_dashboard.py           # builds the offline HTML dashboard
  market_anomaly_dashboard.html
  powerbi_data/                # CSV exports Power BI (or the HTML dashboard) reads
  README.md                    # .pbix build steps
tests/
  test_compute_metrics.py      # unit tests for the volatility/correlation/anomaly math
requirements.txt
.env.example
```

## Setup & run

Requires Python 3.11+ (developed and tested on 3.14).

```bash
python -m venv .venv
source .venv/Scripts/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env            # optional: set DATABASE_URL for Postgres, else SQLite is used

python data_pipeline/fetch_prices.py
python data_pipeline/load_to_sql.py
python data_pipeline/compute_metrics.py
python data_pipeline/export_for_powerbi.py
python data_pipeline/backtest_check.py     # optional: prints the validation numbers above
python dashboards/build_dashboard.py       # optional: rebuilds the HTML dashboard

pytest                                     # 6 unit tests, no network required
```

Then open `dashboards/market_anomaly_dashboard.html` in a browser, or
`dashboards/market_anomaly_dashboard.pbix` in Power BI Desktop (see
[`dashboards/README.md`](dashboards/README.md) to build it).

By default the pipeline uses a local SQLite file at `data/market_anomaly.db` -- no
server setup required. To use Postgres instead, `pip install psycopg2-binary` and set
`DATABASE_URL` in `.env` (e.g.
`postgresql+psycopg2://user:pass@localhost:5432/market_anomaly`); the schema and views
are written to be portable across both.

## Tech stack

Python 3.11+ - yfinance - pandas / NumPy - SQLAlchemy - SQLite / PostgreSQL - Plotly -
pytest - Power BI Desktop

## Notes on scope & honesty

- The ticker list (15), sector count (3), and history window (2 years) above are exactly
  what this pipeline pulls and processes -- verifiable by running it.
- The 85%/78%/51% backtest figures come from `backtest_check.py` run against this
  repo's own data, not an external or estimated benchmark.
- This is a portfolio project demonstrating a pipeline pattern, not investment advice or
  a production trading signal.

## License

MIT -- see [LICENSE](LICENSE).
