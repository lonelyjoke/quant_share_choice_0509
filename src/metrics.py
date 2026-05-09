"""Backtest performance metrics."""

from __future__ import annotations

import numpy as np
import pandas as pd

import config


def calculate_metrics(
    equity_curve: pd.DataFrame,
    positions: pd.DataFrame,
    rebalance_count: int,
) -> dict[str, float]:
    if equity_curve.empty:
        return {}

    curve = equity_curve.copy()
    curve["date"] = pd.to_datetime(curve["date"])
    daily_returns = curve["daily_return"].fillna(0.0)
    start_value = curve["portfolio_value"].iloc[0]
    end_value = curve["portfolio_value"].iloc[-1]
    total_return = end_value / start_value - 1
    days = max((curve["date"].iloc[-1] - curve["date"].iloc[0]).days, 1)
    annual_return = (1 + total_return) ** (365 / days) - 1
    max_drawdown = curve["drawdown"].min()
    excess_daily = daily_returns - config.RISK_FREE_RATE / config.TRADING_DAYS_PER_YEAR
    sharpe_ratio = 0.0
    if excess_daily.std(ddof=0) > 0:
        sharpe_ratio = float(np.sqrt(config.TRADING_DAYS_PER_YEAR) * excess_daily.mean() / excess_daily.std(ddof=0))

    monthly_returns = curve.set_index("date")["portfolio_value"].resample("ME").last().pct_change().dropna()
    average_holding_count = 0.0
    if not positions.empty:
        average_holding_count = float(positions.groupby("rebalance_date")["ts_code"].count().mean())

    return {
        "total_return": float(total_return),
        "annual_return": float(annual_return),
        "max_drawdown": float(max_drawdown),
        "sharpe_ratio": sharpe_ratio,
        "win_rate": float((daily_returns > 0).mean()),
        "monthly_win_rate": float((monthly_returns > 0).mean()) if len(monthly_returns) else 0.0,
        "rebalance_count": float(rebalance_count),
        "average_holding_count": average_holding_count,
        "best_month_return": float(monthly_returns.max()) if len(monthly_returns) else 0.0,
        "worst_month_return": float(monthly_returns.min()) if len(monthly_returns) else 0.0,
    }


def metrics_to_frame(metrics: dict[str, float]) -> pd.DataFrame:
    return pd.DataFrame([{"metric": key, "value": value} for key, value in metrics.items()])
