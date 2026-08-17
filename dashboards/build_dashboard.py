"""Build a self-contained, offline-viewable HTML dashboard from the exported
Power BI CSVs (dashboards/powerbi_data/). This is a stand-in for the Power BI
.pbix file -- Power BI Desktop is a Windows GUI application that can't be
authored headlessly, so this script reproduces the same four panels
(summary cards, correlation heatmap, volatility trend, anomaly timeline)
using Plotly so the project is demoable immediately with just a browser.

The actual .pbix should still be built in Power BI Desktop from the same
CSVs -- see dashboards/README.md for exact steps.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pandas as pd
import plotly.graph_objects as go

from data_pipeline.config import POWERBI_EXPORT_DIR, TICKER_UNIVERSE

SECTOR_ORDER = ["Technology", "Financials", "Healthcare"]
SECTOR_COLORS = {"Technology": "#4C78A8", "Financials": "#F58518", "Healthcare": "#54A24B"}

OUT_PATH = Path(__file__).parent / "market_anomaly_dashboard.html"


def ordered_tickers() -> list[str]:
    return sorted(TICKER_UNIVERSE.keys(), key=lambda t: (SECTOR_ORDER.index(TICKER_UNIVERSE[t]["sector"]), t))


def build_stat_cards_html(summary: pd.DataFrame) -> str:
    row = summary.iloc[0]
    cards = [
        (str(int(row["total_anomalies"])), "Anomalies Flagged"),
        (str(int(row["tickers_with_anomalies"])), "Tickers Affected"),
        (str(row["most_volatile_ticker"]), "Most Volatile Ticker"),
        (str(row["latest_data_date"])[:10], "Latest Data Date"),
    ]
    cells = "".join(
        f'<div class="stat"><div class="stat-value">{val}</div>'
        f'<div class="stat-label">{label}</div></div>'
        for val, label in cards
    )
    return f'<div class="stat-row">{cells}</div>'


def build_heatmap(corr: pd.DataFrame) -> go.Figure:
    tickers = ordered_tickers()
    matrix = pd.DataFrame(1.0, index=tickers, columns=tickers)
    for _, r in corr.iterrows():
        if r["ticker_a"] in tickers and r["ticker_b"] in tickers:
            matrix.loc[r["ticker_a"], r["ticker_b"]] = r["correlation"]
            matrix.loc[r["ticker_b"], r["ticker_a"]] = r["correlation"]

    fig = go.Figure(
        data=go.Heatmap(
            z=matrix.values,
            x=tickers,
            y=tickers,
            colorscale="RdBu",
            zmid=0,
            zmin=-1,
            zmax=1,
            colorbar={"title": "Corr"},
            hovertemplate="%{y} vs %{x}<br>correlation: %{z:.2f}<extra></extra>",
        )
    )
    fig.update_layout(
        title="Sector Correlation Heatmap (60-day trailing, daily returns)",
        height=520, margin=dict(l=60, r=20, t=50, b=60),
        xaxis={"tickangle": -45},
    )
    return fig


def build_volatility(vol: pd.DataFrame) -> go.Figure:
    tickers = ordered_tickers()
    fig = go.Figure()
    for i, ticker in enumerate(tickers):
        sub = vol[vol["ticker"] == ticker].sort_values("date")
        sector = TICKER_UNIVERSE[ticker]["sector"]
        fig.add_trace(
            go.Scatter(
                x=sub["date"], y=sub["rolling_volatility"],
                mode="lines", name=ticker,
                line={"color": SECTOR_COLORS[sector]},
                visible=(i == 0),
                hovertemplate=f"{ticker} (%{{x|%Y-%m-%d}})<br>annualized vol: %{{y:.1%}}<extra></extra>",
            )
        )

    buttons = []
    for i, ticker in enumerate(tickers):
        visibility = [j == i for j in range(len(tickers))]
        sector = TICKER_UNIVERSE[ticker]["sector"]
        buttons.append(
            dict(label=f"{ticker} ({sector})", method="update",
                 args=[{"visible": visibility}, {"title": f"20-Day Rolling Volatility (annualized) -- {ticker}"}])
        )

    fig.update_layout(
        title=f"20-Day Rolling Volatility (annualized) -- {tickers[0]}",
        updatemenus=[dict(active=0, buttons=buttons, x=1.0, xanchor="right", y=1.18)],
        height=420, margin=dict(l=60, r=20, t=90, b=40),
        yaxis={"tickformat": ".0%", "title": "Annualized volatility"},
    )
    return fig


def build_anomaly_timeline(anomalies: pd.DataFrame) -> go.Figure:
    tickers = ordered_tickers()
    df = anomalies.copy()
    df["date"] = pd.to_datetime(df["date"])
    fig = go.Figure(
        data=go.Scatter(
            x=df["date"], y=df["ticker"],
            mode="markers",
            marker={
                "size": (df["z_score"].abs() * 3.5 + 6).clip(upper=28),
                "color": df["z_score"],
                "colorscale": "RdBu_r",
                "cmid": 0,
                "colorbar": {"title": "z-score"},
                "line": {"width": 1, "color": "rgba(0,0,0,0.3)"},
            },
            customdata=df[["company_name", "sector", "daily_return", "direction"]],
            hovertemplate=(
                "%{y} -- %{customdata[0]}<br>%{x|%Y-%m-%d} (%{customdata[1]})"
                "<br>return: %{customdata[2]:.1%} | %{customdata[3]}<extra></extra>"
            ),
        )
    )
    fig.update_layout(
        title="Anomaly Timeline (|z-score| > 2.5 vs. 60-day rolling baseline)",
        height=520, margin=dict(l=90, r=20, t=50, b=40),
        yaxis={"categoryorder": "array", "categoryarray": tickers},
    )
    return fig


def build_table(anomalies: pd.DataFrame) -> go.Figure:
    top = anomalies.reindex(anomalies["z_score"].abs().sort_values(ascending=False).index).head(15)
    fig = go.Figure(
        data=go.Table(
            header={"values": ["Date", "Ticker", "Sector", "Return", "z-score", "Direction"],
                    "fill_color": "#2c3e50", "font": {"color": "white"}, "align": "left"},
            cells={
                "values": [
                    pd.to_datetime(top["date"]).dt.strftime("%Y-%m-%d"),
                    top["ticker"], top["sector"],
                    top["daily_return"].map(lambda x: f"{x:+.1%}"),
                    top["z_score"].map(lambda x: f"{x:+.2f}"),
                    top["direction"],
                ],
                "align": "left",
            },
        )
    )
    fig.update_layout(title="Top 15 Anomalies by |z-score|", height=460, margin=dict(l=10, r=10, t=50, b=10))
    return fig


def main() -> None:
    summary = pd.read_csv(POWERBI_EXPORT_DIR / "summary_stats.csv")
    corr = pd.read_csv(POWERBI_EXPORT_DIR / "sector_correlation_matrix.csv")
    vol = pd.read_csv(POWERBI_EXPORT_DIR / "rolling_volatility_by_ticker.csv", parse_dates=["date"])
    anomalies = pd.read_csv(POWERBI_EXPORT_DIR / "latest_anomalies.csv")

    stat_cards_html = build_stat_cards_html(summary)

    figs = {
        "heatmap": build_heatmap(corr),
        "volatility": build_volatility(vol),
        "anomaly": build_anomaly_timeline(anomalies),
        "table": build_table(anomalies),
    }

    parts = {}
    for i, (name, fig) in enumerate(figs.items()):
        include_js = "inline" if i == 0 else False
        parts[name] = fig.to_html(full_html=False, include_plotlyjs=include_js, div_id=f"fig-{name}")

    html = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<title>Market Anomaly & Correlation Dashboard</title>
<style>
  body {{ font-family: -apple-system, Segoe UI, Roboto, Arial, sans-serif; margin: 0; padding: 0 24px 48px;
          background: #f7f8fa; color: #1a1a1a; }}
  header {{ padding: 28px 0 8px; }}
  h1 {{ margin: 0 0 4px; font-size: 1.6rem; }}
  .subtitle {{ color: #555; font-size: 0.95rem; margin-bottom: 18px; }}
  .definitions {{ background: white; border-radius: 10px; padding: 16px 20px; margin-bottom: 24px;
                   border: 1px solid #e2e5e9; font-size: 0.88rem; line-height: 1.5; }}
  .definitions b {{ color: #2c3e50; }}
  .grid {{ display: grid; grid-template-columns: 1fr 1fr; gap: 20px; }}
  .card {{ background: white; border-radius: 10px; padding: 8px 12px 4px; border: 1px solid #e2e5e9; }}
  .full {{ grid-column: 1 / -1; }}
  @media (max-width: 900px) {{ .grid {{ grid-template-columns: 1fr; }} }}
  .stat-row {{ display: flex; gap: 16px; }}
  .stat {{ flex: 1; background: white; border-radius: 10px; border: 1px solid #e2e5e9;
            padding: 18px 12px; text-align: center; }}
  .stat-value {{ font-size: 1.9rem; font-weight: 700; color: #2c3e50; }}
  .stat-label {{ font-size: 0.82rem; color: #666; margin-top: 4px; }}
</style>
</head>
<body>
<header>
  <h1>Market Anomaly &amp; Correlation Dashboard</h1>
  <div class="subtitle">15 large-cap equities across Technology, Financials, and Healthcare -- 2 years of daily OHLCV data</div>
</header>

<div class="definitions">
  <b>Anomaly definition:</b> a daily return with a z-score beyond &plusmn;2.5 standard deviations,
  relative to that ticker's own trailing 60-day rolling mean and standard deviation of daily returns.
  &nbsp;|&nbsp;
  <b>Volatility:</b> 20-day rolling standard deviation of daily returns, annualized (&times; &radic;252).
  &nbsp;|&nbsp;
  <b>Correlation:</b> pairwise Pearson correlation of daily returns over the trailing 60 trading days.
</div>

{stat_cards_html}
<div class="grid" style="margin-top:20px;">
  <div class="card">{parts["heatmap"]}</div>
  <div class="card">{parts["anomaly"]}</div>
  <div class="card full">{parts["volatility"]}</div>
  <div class="card full">{parts["table"]}</div>
</div>

</body>
</html>
"""
    OUT_PATH.write_text(html, encoding="utf-8")
    print(f"Wrote {OUT_PATH} ({OUT_PATH.stat().st_size / 1e6:.1f} MB)")


if __name__ == "__main__":
    main()
