"""Central configuration for the market anomaly pipeline.

Every other script imports the ticker universe and analysis parameters from
here so the pipeline, SQL layer, and README all describe the same scope.
"""
import os
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

ROOT_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT_DIR / "data"
RAW_DIR = DATA_DIR / "raw"
POWERBI_EXPORT_DIR = ROOT_DIR / "dashboards" / "powerbi_data"

RAW_DIR.mkdir(parents=True, exist_ok=True)
POWERBI_EXPORT_DIR.mkdir(parents=True, exist_ok=True)

# 15 large-cap equities spanning 3 sectors. This exact list drives every
# downstream table -- keep it in sync with any resume/README claims.
TICKER_UNIVERSE = {
    # Technology
    "AAPL": {"name": "Apple Inc.", "sector": "Technology"},
    "MSFT": {"name": "Microsoft Corp.", "sector": "Technology"},
    "GOOGL": {"name": "Alphabet Inc.", "sector": "Technology"},
    "NVDA": {"name": "NVIDIA Corp.", "sector": "Technology"},
    "META": {"name": "Meta Platforms Inc.", "sector": "Technology"},
    # Financials
    "JPM": {"name": "JPMorgan Chase & Co.", "sector": "Financials"},
    "BAC": {"name": "Bank of America Corp.", "sector": "Financials"},
    "GS": {"name": "Goldman Sachs Group Inc.", "sector": "Financials"},
    "MS": {"name": "Morgan Stanley", "sector": "Financials"},
    "WFC": {"name": "Wells Fargo & Co.", "sector": "Financials"},
    # Healthcare
    "JNJ": {"name": "Johnson & Johnson", "sector": "Healthcare"},
    "PFE": {"name": "Pfizer Inc.", "sector": "Healthcare"},
    "UNH": {"name": "UnitedHealth Group Inc.", "sector": "Healthcare"},
    "MRK": {"name": "Merck & Co. Inc.", "sector": "Healthcare"},
    "ABBV": {"name": "AbbVie Inc.", "sector": "Healthcare"},
}
TICKERS = sorted(TICKER_UNIVERSE.keys())

# History window: 2 years of daily OHLCV.
HISTORY_PERIOD = "2y"

# Rolling volatility: 20-day rolling std of daily returns, annualized.
VOLATILITY_WINDOW = 20
TRADING_DAYS_PER_YEAR = 252

# Rolling correlation: 60-day pairwise correlation of daily returns.
CORRELATION_WINDOW = 60

# Anomaly definition: daily return z-score beyond +/-2.5 std relative to a
# 60-day rolling mean/std of that ticker's own daily returns.
ANOMALY_ZSCORE_WINDOW = 60
ANOMALY_ZSCORE_THRESHOLD = 2.5

DEFAULT_SQLITE_PATH = DATA_DIR / "market_anomaly.db"
DATABASE_URL = os.getenv("DATABASE_URL") or f"sqlite:///{DEFAULT_SQLITE_PATH.as_posix()}"


def split_sql_statements(sql_text: str) -> list[str]:
    """Strip full-line `--` comments (which may contain semicolons in their
    prose) and split the remainder into individual statements on `;`."""
    code_lines = [
        line for line in sql_text.splitlines() if not line.strip().startswith("--")
    ]
    code = "\n".join(code_lines)
    return [stmt.strip() for stmt in code.split(";") if stmt.strip()]
