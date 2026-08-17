# Dashboards

## `market_anomaly_dashboard.html` -- ready now

A self-contained, offline HTML dashboard built with Plotly, reproducing the same four
panels the Power BI file below describes: summary stats, a sector correlation heatmap,
a per-ticker rolling volatility trend, and an anomaly timeline + table. Just open it in
any browser -- no install, no server, no internet connection required.

Rebuild it any time after re-running the pipeline:

```bash
python dashboards/build_dashboard.py
```

## `market_anomaly_dashboard.pbix` -- build steps

This repo does not ship a `.pbix` file. Power BI Desktop is a Windows GUI application
with a binary project format, so it can't be authored by a script -- it has to be built
interactively. `dashboards/powerbi_data/*.csv` already contains the exact, pre-shaped
tables described below; building the dashboard is a ~15-minute exercise in Power BI
Desktop:

1. **Get Data -> Text/CSV**, import all four files from `dashboards/powerbi_data/`:
   - `latest_anomalies.csv`
   - `sector_correlation_matrix.csv`
   - `rolling_volatility_by_ticker.csv`
   - `summary_stats.csv`

   (Or **Get Data -> SQLite database** / **PostgreSQL database** pointed at
   `data/market_anomaly.db` and import the four views directly from `sql/views.sql` --
   this keeps the dashboard refreshable by simply re-running the pipeline.)

2. **Summary card row**: four Card visuals bound to `summary_stats` --
   `total_anomalies`, `tickers_with_anomalies`, `most_volatile_ticker`, `latest_data_date`.

3. **Sector correlation heatmap**: a Matrix visual (or the Correlation Heatmap /
   "Chiclet Slicer"-style custom visual) with `ticker_a` on rows, `ticker_b` on columns,
   `correlation` as the value, conditional-formatted with a diverging color scale
   (red-white-blue, midpoint 0).

4. **Rolling volatility trend**: a Line Chart from `rolling_volatility_by_ticker`, `date`
   on the x-axis, `rolling_volatility` on the y-axis, with `ticker` as a slicer/legend so
   a single ticker (or several) can be selected.

5. **Anomaly timeline/table**: a Table or Scatter visual from `latest_anomalies` --
   `date`, `ticker`, `sector`, `daily_return`, `z_score`, `direction` -- sorted by date
   descending.

6. Save as `dashboards/market_anomaly_dashboard.pbix`.

Definitions to keep front-of-mind while building (see the root README for the full
writeup): volatility is a 20-day rolling annualized std of daily returns; correlation is
a 60-day trailing Pearson correlation of daily returns; an anomaly is a daily return
whose z-score (vs. that ticker's own 60-day rolling mean/std) exceeds +/-2.5.
