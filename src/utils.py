"""Small shared helpers used by the project."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pandas as pd

import config


def ensure_directories() -> None:
    """Create project folders that code expects to exist."""
    for path in [
        config.DATA_DIR,
        config.CACHE_DIR,
        config.SAMPLE_DIR,
        config.RESULTS_DIR,
        config.REPORTS_DIR,
    ]:
        path.mkdir(parents=True, exist_ok=True)


def to_tushare_date(date_text: str) -> str:
    """Convert YYYY-MM-DD to the YYYYMMDD format used by Tushare."""
    return pd.Timestamp(date_text).strftime("%Y%m%d")


def normalize_trade_date(series: pd.Series) -> pd.Series:
    """Convert Tushare trade_date strings into pandas datetime values."""
    return pd.to_datetime(series.astype(str), format="%Y%m%d", errors="coerce")


def write_json(path: Path, payload: dict[str, Any]) -> None:
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")


def read_json(path: Path) -> dict[str, Any]:
    if not path.exists():
        return {}
    return json.loads(path.read_text(encoding="utf-8"))
