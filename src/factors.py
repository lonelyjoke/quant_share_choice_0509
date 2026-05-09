"""Factor calculation for the learning strategy."""

from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd

sys.path.append(str(Path(__file__).resolve().parents[1]))


def calculate_factors(daily: pd.DataFrame, daily_basic: pd.DataFrame | None = None) -> pd.DataFrame:
    """Calculate simple, transparent factors from daily market data."""
    data = daily.copy().sort_values(["ts_code", "date"]).reset_index(drop=True)
    group = data.groupby("ts_code", group_keys=False)

    # ret_20: 20-trading-day return. Higher values indicate stronger short-term momentum.
    data["ret_20"] = group["close"].pct_change(20)

    # ret_60: 60-trading-day return. Higher values indicate stronger medium-term momentum.
    data["ret_60"] = group["close"].pct_change(60)

    # vol_20: 20-trading-day return volatility. Higher values mean larger price swings and higher risk.
    data["vol_20"] = group["daily_return"].rolling(20, min_periods=10).std().reset_index(level=0, drop=True)

    # amount_mean_20: average traded amount over 20 days. Higher values mean better liquidity.
    data["amount_mean_20"] = group["amount"].rolling(20, min_periods=10).mean().reset_index(level=0, drop=True)

    if daily_basic is not None and not daily_basic.empty:
        keep_cols = [col for col in ["ts_code", "date", "turnover_rate", "pe_ttm", "pb"] if col in daily_basic.columns]
        data = data.merge(daily_basic[keep_cols], on=["ts_code", "date"], how="left")
    else:
        data["turnover_rate"] = pd.NA
        data["pe_ttm"] = pd.NA
        data["pb"] = pd.NA

    factor_cols = ["ret_20", "ret_60", "vol_20", "amount_mean_20", "turnover_rate", "pe_ttm", "pb"]
    for col in factor_cols:
        data[col] = pd.to_numeric(data[col], errors="coerce")

    data[factor_cols] = data.groupby("ts_code")[factor_cols].ffill()
    return data
