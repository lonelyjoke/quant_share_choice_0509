"""Central project configuration.

Edit this file first when you want to change the backtest period, stock pool,
trading costs, or strategy weights.
"""

from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parent
DATA_DIR = PROJECT_ROOT / "data"
CACHE_DIR = DATA_DIR / "cache"
SAMPLE_DIR = DATA_DIR / "sample"
RESULTS_DIR = PROJECT_ROOT / "results"
REPORTS_DIR = PROJECT_ROOT / "reports"

INITIAL_CAPITAL = 1_000_000.0
START_DATE = "2023-01-01"
END_DATE = "2024-12-31"
REBALANCE_FREQUENCY = "M"
TOP_N = 10
BUY_FEE_RATE = 0.0003
SELL_FEE_RATE = 0.0003
SLIPPAGE_RATE = 0.0005
MIN_AMOUNT_MEAN_20 = 10_000.0
PREFER_TUSHARE = True

# A compact A-share universe for learning. This avoids requesting the whole
# market and keeps Tushare calls relatively quick.
STOCK_POOL = [
    "600000.SH", "600009.SH", "600016.SH", "600031.SH", "600036.SH",
    "600048.SH", "600050.SH", "600104.SH", "600276.SH", "600309.SH",
    "600519.SH", "600585.SH", "600690.SH", "600887.SH", "601012.SH",
    "601088.SH", "601166.SH", "601318.SH", "601398.SH", "601601.SH",
    "601668.SH", "601888.SH", "000001.SZ", "000002.SZ", "000333.SZ",
    "000651.SZ", "000858.SZ", "002415.SZ", "300059.SZ", "300750.SZ",
]

FACTOR_WEIGHTS = {
    "ret_20": 0.30,
    "ret_60": 0.25,
    "amount_mean_20": 0.20,
    "vol_20": -0.15,
    "pe_ttm": -0.05,
    "pb": -0.05,
}

TRADING_DAYS_PER_YEAR = 252
RISK_FREE_RATE = 0.0
