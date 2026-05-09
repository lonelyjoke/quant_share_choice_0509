"""Simple cross-sectional multi-factor stock selection."""

from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd

sys.path.append(str(Path(__file__).resolve().parents[1]))

import config


def _normalize_weights(frame: pd.DataFrame, weights: dict[str, float]) -> dict[str, float]:
    available = {
        factor: weight
        for factor, weight in weights.items()
        if factor in frame.columns and frame[factor].notna().any()
    }
    total_abs = sum(abs(weight) for weight in available.values())
    if total_abs == 0:
        return {}
    return {factor: weight / total_abs for factor, weight in available.items()}


def score_stocks(
    factor_snapshot: pd.DataFrame,
    weights: dict[str, float] | None = None,
    min_amount_mean_20: float = config.MIN_AMOUNT_MEAN_20,
) -> pd.DataFrame:
    """Score stocks with cross-sectional ranks.

    Positive weights reward high ranks. Negative weights penalize high ranks,
    so expensive valuation or high volatility lowers the final score.
    """
    frame = factor_snapshot.copy()
    weights = weights or config.FACTOR_WEIGHTS
    if "amount_mean_20" in frame.columns:
        frame = frame[frame["amount_mean_20"].fillna(0) >= min_amount_mean_20]
    normalized_weights = _normalize_weights(frame, weights)
    if frame.empty or not normalized_weights:
        frame["total_score"] = pd.Series(dtype=float)
        frame["rank"] = pd.Series(dtype=float)
        return frame

    frame["total_score"] = 0.0
    for factor, weight in normalized_weights.items():
        values = pd.to_numeric(frame[factor], errors="coerce")
        if values.notna().sum() < 2:
            continue
        rank_score = values.rank(pct=True, ascending=True)
        frame[f"{factor}_rank_score"] = rank_score
        frame["total_score"] += rank_score.fillna(rank_score.mean()) * weight

    frame = frame.sort_values("total_score", ascending=False).reset_index(drop=True)
    frame["rank"] = range(1, len(frame) + 1)
    return frame


def select_top_stocks(scored: pd.DataFrame, top_n: int = config.TOP_N) -> pd.DataFrame:
    return scored.head(top_n).copy()
