"""Fetch A-share daily data from Tushare, with a sample-data fallback.

Run:
    python src/fetch_data.py
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.append(str(Path(__file__).resolve().parents[1]))

import config
from src.utils import ensure_directories, normalize_trade_date, to_tushare_date, write_json


DAILY_CACHE = config.CACHE_DIR / "daily.csv"
BASIC_CACHE = config.CACHE_DIR / "daily_basic.csv"
SAMPLE_DAILY = config.SAMPLE_DIR / "sample_daily.csv"
SAMPLE_BASIC = config.SAMPLE_DIR / "sample_daily_basic.csv"
META_FILE = config.CACHE_DIR / "data_status.json"


def get_token_status() -> tuple[str | None, bool, int]:
    """Read the token from the environment without printing the token itself."""
    token = os.getenv("TUSHARE_TOKEN")
    return token, bool(token), len(token or "")


def _fetch_one_stock(pro, ts_code: str, start_date: str, end_date: str) -> pd.DataFrame:
    daily = pro.daily(ts_code=ts_code, start_date=start_date, end_date=end_date)
    if daily.empty:
        return daily
    daily["ts_code"] = ts_code
    return daily


def fetch_tushare_data(
    stock_pool: list[str] | None = None,
    start_date: str = config.START_DATE,
    end_date: str = config.END_DATE,
) -> tuple[pd.DataFrame, pd.DataFrame, str | None]:
    """Try to fetch real Tushare data. Return an error string when it fails."""
    token, has_token, _ = get_token_status()
    if not has_token:
        return pd.DataFrame(), pd.DataFrame(), "TUSHARE_TOKEN is not configured"

    try:
        import tushare as ts

        pro = ts.pro_api(token)
        pool = stock_pool or config.STOCK_POOL
        start = to_tushare_date(start_date)
        end = to_tushare_date(end_date)

        daily_frames = []
        basic_frames = []
        for ts_code in pool:
            daily = _fetch_one_stock(pro, ts_code, start, end)
            if not daily.empty:
                daily_frames.append(daily)
            try:
                basic = pro.daily_basic(
                    ts_code=ts_code,
                    start_date=start,
                    end_date=end,
                    fields="ts_code,trade_date,turnover_rate,pe_ttm,pb,total_mv,circ_mv",
                )
                if not basic.empty:
                    basic_frames.append(basic)
            except Exception:
                # Some Tushare accounts do not have daily_basic permission.
                pass

        if not daily_frames:
            return pd.DataFrame(), pd.DataFrame(), "Tushare returned no daily rows for the configured stock pool"

        daily_all = pd.concat(daily_frames, ignore_index=True)
        basic_all = pd.concat(basic_frames, ignore_index=True) if basic_frames else pd.DataFrame()
        _save_market_data(daily_all, basic_all, DAILY_CACHE, BASIC_CACHE)
        return daily_all, basic_all, None
    except Exception as exc:
        return pd.DataFrame(), pd.DataFrame(), f"{type(exc).__name__}: {exc}"


def create_sample_data(
    stock_pool: list[str] | None = None,
    start_date: str = config.START_DATE,
    end_date: str = config.END_DATE,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Create deterministic sample market data for learning and test runs.

    The generated prices are artificial. They are only used to verify that the
    code path works when real Tushare access is unavailable.
    """
    ensure_directories()
    pool = stock_pool or config.STOCK_POOL
    dates = pd.bdate_range(start=start_date, end=end_date)
    rng = np.random.default_rng(20260509)
    daily_rows = []
    basic_rows = []

    for idx, ts_code in enumerate(pool):
        base_price = 8.0 + idx * 1.8
        drift = 0.00015 + (idx % 5) * 0.00004
        volatility = 0.012 + (idx % 7) * 0.001
        returns = rng.normal(drift, volatility, size=len(dates))
        prices = base_price * np.cumprod(1 + returns)
        prev_close = np.r_[base_price, prices[:-1]]
        volume = rng.integers(80_000, 900_000, size=len(dates)).astype(float)
        amount = volume * prices / 1000.0

        for date, close, prev, ret, vol, amt in zip(dates, prices, prev_close, returns, volume, amount):
            open_price = prev * (1 + ret * 0.35)
            high = max(open_price, close) * (1 + abs(rng.normal(0.002, 0.003)))
            low = min(open_price, close) * (1 - abs(rng.normal(0.002, 0.003)))
            trade_date = date.strftime("%Y%m%d")
            daily_rows.append(
                {
                    "ts_code": ts_code,
                    "trade_date": trade_date,
                    "open": round(open_price, 3),
                    "high": round(high, 3),
                    "low": round(low, 3),
                    "close": round(close, 3),
                    "pre_close": round(prev, 3),
                    "change": round(close - prev, 3),
                    "pct_chg": round((close / prev - 1) * 100, 4),
                    "vol": round(vol, 2),
                    "amount": round(amt, 2),
                }
            )
            basic_rows.append(
                {
                    "ts_code": ts_code,
                    "trade_date": trade_date,
                    "turnover_rate": round(float(rng.uniform(0.3, 4.5)), 4),
                    "pe_ttm": round(float(rng.uniform(8, 45) + idx % 4), 4),
                    "pb": round(float(rng.uniform(0.8, 6.5)), 4),
                    "total_mv": round(float(rng.uniform(800_000, 9_000_000)), 2),
                    "circ_mv": round(float(rng.uniform(500_000, 7_000_000)), 2),
                }
            )

    daily_df = pd.DataFrame(daily_rows)
    basic_df = pd.DataFrame(basic_rows)
    _save_market_data(daily_df, basic_df, SAMPLE_DAILY, SAMPLE_BASIC)
    return daily_df, basic_df


def _save_market_data(daily: pd.DataFrame, basic: pd.DataFrame, daily_path: Path, basic_path: Path) -> None:
    ensure_directories()
    daily.to_csv(daily_path, index=False, encoding="utf-8-sig")
    if not basic.empty:
        basic.to_csv(basic_path, index=False, encoding="utf-8-sig")


def load_market_data(prefer_tushare: bool = config.PREFER_TUSHARE) -> tuple[pd.DataFrame, pd.DataFrame, dict[str, str | bool | int]]:
    """Load cached real data when possible, otherwise generate sample data."""
    ensure_directories()
    token, has_token, token_length = get_token_status()
    status: dict[str, str | bool | int] = {
        "token_read": has_token,
        "token_length": token_length,
        "used_tushare": False,
        "used_sample_data": False,
        "failure_reason": "",
        "data_source": "",
    }

    if prefer_tushare and DAILY_CACHE.exists():
        daily = pd.read_csv(DAILY_CACHE)
        basic = pd.read_csv(BASIC_CACHE) if BASIC_CACHE.exists() else pd.DataFrame()
        status.update({"used_tushare": True, "data_source": "data/cache"})
        write_json(META_FILE, status)
        return prepare_market_data(daily, basic), prepare_basic_data(basic), status

    if prefer_tushare:
        daily, basic, error = fetch_tushare_data()
        if error is None:
            status.update({"used_tushare": True, "data_source": "Tushare"})
            write_json(META_FILE, status)
            return prepare_market_data(daily, basic), prepare_basic_data(basic), status
        status["failure_reason"] = error

    if not SAMPLE_DAILY.exists():
        create_sample_data()
    daily = pd.read_csv(SAMPLE_DAILY)
    basic = pd.read_csv(SAMPLE_BASIC) if SAMPLE_BASIC.exists() else pd.DataFrame()
    status.update({"used_sample_data": True, "data_source": "data/sample"})
    write_json(META_FILE, status)
    return prepare_market_data(daily, basic), prepare_basic_data(basic), status


def prepare_market_data(daily: pd.DataFrame, basic: pd.DataFrame | None = None) -> pd.DataFrame:
    daily = daily.copy()
    daily["date"] = normalize_trade_date(daily["trade_date"])
    daily = daily.sort_values(["ts_code", "date"]).reset_index(drop=True)
    numeric_cols = ["open", "high", "low", "close", "pre_close", "change", "pct_chg", "vol", "amount"]
    for col in numeric_cols:
        if col in daily.columns:
            daily[col] = pd.to_numeric(daily[col], errors="coerce")
    daily["daily_return"] = daily.groupby("ts_code")["close"].pct_change().fillna(0.0)
    return daily


def prepare_basic_data(basic: pd.DataFrame) -> pd.DataFrame:
    if basic.empty:
        return basic
    basic = basic.copy()
    basic["date"] = normalize_trade_date(basic["trade_date"])
    for col in ["turnover_rate", "pe_ttm", "pb", "total_mv", "circ_mv"]:
        if col in basic.columns:
            basic[col] = pd.to_numeric(basic[col], errors="coerce")
    return basic.sort_values(["ts_code", "date"]).reset_index(drop=True)


def main() -> None:
    ensure_directories()
    daily, basic, status = load_market_data(prefer_tushare=config.PREFER_TUSHARE)
    print(f"TUSHARE_TOKEN read: {status['token_read']}; token length: {status['token_length']}")
    print(f"Real Tushare data used: {status['used_tushare']}")
    if not status["used_tushare"]:
        print(f"Tushare failure reason: {status['failure_reason'] or 'not requested'}")
    print(f"Sample data used/generated: {status['used_sample_data']}")
    print(f"Daily rows: {len(daily)}; daily_basic rows: {len(basic)}")


if __name__ == "__main__":
    main()
