"""Lightweight equal-weight monthly rebalance backtest.

Run:
    python src/backtest.py
"""

from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd

sys.path.append(str(Path(__file__).resolve().parents[1]))

import config
from src.factors import calculate_factors
from src.fetch_data import load_market_data
from src.metrics import calculate_metrics, metrics_to_frame
from src.strategy import score_stocks, select_top_stocks
from src.utils import ensure_directories


def get_rebalance_dates(daily: pd.DataFrame) -> list[pd.Timestamp]:
    calendar = pd.Series(pd.to_datetime(sorted(daily["date"].dropna().unique())))
    months = calendar.dt.to_period("M")
    return calendar.groupby(months).first().tolist()


def run_backtest() -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame, pd.DataFrame, dict[str, str | bool | int]]:
    ensure_directories()
    daily, daily_basic, status = load_market_data(prefer_tushare=config.PREFER_TUSHARE)
    factors = calculate_factors(daily, daily_basic)
    dates = [pd.Timestamp(date) for date in sorted(factors["date"].dropna().unique())]
    rebalance_dates = set(get_rebalance_dates(factors))

    portfolio_value = config.INITIAL_CAPITAL
    holdings: dict[str, float] = {}
    equity_rows = []
    position_rows = []
    selected_rows = []
    rebalance_count = 0

    returns_by_date = {
        date: frame.set_index("ts_code")["daily_return"].to_dict()
        for date, frame in factors.groupby("date")
    }

    for date in dates:
        if date in rebalance_dates:
            snapshot = factors[factors["date"] == date].copy()
            scored = score_stocks(snapshot)
            selected = select_top_stocks(scored)
            if not selected.empty:
                selected_codes = selected["ts_code"].tolist()
                target_weight = 1.0 / len(selected_codes)
                target_holdings = {code: target_weight for code in selected_codes}
                sold_weight = sum(weight for code, weight in holdings.items() if code not in target_holdings)
                bought_weight = sum(
                    max(target_holdings.get(code, 0.0) - holdings.get(code, 0.0), 0.0)
                    for code in target_holdings
                )
                cost = portfolio_value * (
                    sold_weight * (config.SELL_FEE_RATE + config.SLIPPAGE_RATE)
                    + bought_weight * (config.BUY_FEE_RATE + config.SLIPPAGE_RATE)
                )
                portfolio_value -= cost
                holdings = target_holdings
                rebalance_count += 1

                for row in selected.itertuples(index=False):
                    position_rows.append(
                        {
                            "rebalance_date": pd.Timestamp(date).strftime("%Y-%m-%d"),
                            "ts_code": row.ts_code,
                            "weight": target_weight,
                            "score": row.total_score,
                        }
                    )
                    selected_rows.append(
                        {
                            "rebalance_date": pd.Timestamp(date).strftime("%Y-%m-%d"),
                            "ts_code": row.ts_code,
                            "ret_20": getattr(row, "ret_20", None),
                            "ret_60": getattr(row, "ret_60", None),
                            "vol_20": getattr(row, "vol_20", None),
                            "amount_mean_20": getattr(row, "amount_mean_20", None),
                            "turnover_rate": getattr(row, "turnover_rate", None),
                            "pe_ttm": getattr(row, "pe_ttm", None),
                            "pb": getattr(row, "pb", None),
                            "total_score": row.total_score,
                            "rank": row.rank,
                        }
                    )

        date_returns = returns_by_date.get(date, {})
        daily_return = sum(weight * date_returns.get(code, 0.0) for code, weight in holdings.items())
        portfolio_value *= 1 + daily_return
        equity_rows.append(
            {
                "date": pd.Timestamp(date).strftime("%Y-%m-%d"),
                "portfolio_value": portfolio_value,
                "daily_return": daily_return,
            }
        )

    equity = pd.DataFrame(equity_rows)
    equity["drawdown"] = equity["portfolio_value"] / equity["portfolio_value"].cummax() - 1
    positions = pd.DataFrame(position_rows, columns=["rebalance_date", "ts_code", "weight", "score"])
    selected = pd.DataFrame(
        selected_rows,
        columns=[
            "rebalance_date", "ts_code", "ret_20", "ret_60", "vol_20", "amount_mean_20",
            "turnover_rate", "pe_ttm", "pb", "total_score", "rank",
        ],
    )
    metrics = metrics_to_frame(calculate_metrics(equity, positions, rebalance_count))
    return equity, positions, selected, metrics, status


def write_reports(metrics: pd.DataFrame, status: dict[str, str | bool | int]) -> None:
    metrics_map = dict(zip(metrics["metric"], metrics["value"])) if not metrics.empty else {}
    source = "真实 Tushare 数据" if status.get("used_tushare") else "sample_data 人工样例数据"
    short_sample_warning = "本次样本覆盖 2023-01-01 至 2024-12-31，仍然偏短，指标只适合学习框架，不适合作为实盘依据。"
    report = f"""# 回测报告

## 数据来源

- 数据来源：{source}
- 是否使用真实 Tushare 数据：{status.get("used_tushare")}
- 是否使用 sample_data：{status.get("used_sample_data")}
- Tushare 失败原因：{status.get("failure_reason") or "无"}

## 策略逻辑

策略每月第一个可交易日调仓。它先计算动量、波动、流动性和估值因子，再用横截面排名打分，选择综合得分最高的前 {config.TOP_N} 只股票，并做等权持仓。

## 参数设置

- 初始资金：{config.INITIAL_CAPITAL:,.0f} 元
- 回测区间：{config.START_DATE} 至 {config.END_DATE}
- 调仓频率：每月一次
- 持仓数量：{config.TOP_N} 只
- 买入手续费：{config.BUY_FEE_RATE:.4%}
- 卖出手续费：{config.SELL_FEE_RATE:.4%}
- 滑点：{config.SLIPPAGE_RATE:.4%}
- 最低 20 日平均成交额：{config.MIN_AMOUNT_MEAN_20:,.0f}

## 回测结果

| 指标 | 数值 |
| --- | ---: |
| 总收益率 | {metrics_map.get("total_return", 0):.2%} |
| 年化收益率 | {metrics_map.get("annual_return", 0):.2%} |
| 最大回撤 | {metrics_map.get("max_drawdown", 0):.2%} |
| 夏普比率 | {metrics_map.get("sharpe_ratio", 0):.4f} |
| 日度胜率 | {metrics_map.get("win_rate", 0):.2%} |
| 月度胜率 | {metrics_map.get("monthly_win_rate", 0):.2%} |
| 调仓次数 | {metrics_map.get("rebalance_count", 0):.0f} |
| 平均持仓数 | {metrics_map.get("average_holding_count", 0):.2f} |
| 最好单月收益 | {metrics_map.get("best_month_return", 0):.2%} |
| 最差单月收益 | {metrics_map.get("worst_month_return", 0):.2%} |

## 指标解释

- 总收益率：期末资产相对期初资产的涨跌幅。
- 年化收益率：把整个回测收益折算成一年的收益。
- 最大回撤：从历史高点跌到低点的最大跌幅，越接近 0 风险越小。
- 夏普比率：单位波动带来的收益，越高越好。
- 胜率：收益为正的交易日或月份占比。

## 策略缺陷

- 使用的是简单排名模型，没有行业中性、市值中性或风险模型。
- 月初调仓可能受到单日价格异常影响。
- 样例数据不是真实市场，不能代表真实盈利能力。
- 未考虑涨跌停、停牌、真实成交冲击和财务数据发布时间滞后。

## 下一步改进方向

- 接入更完整的真实数据后，扩大股票池并做行业分组。
- 加入止损、最大单股权重、换手率约束。
- 把样例策略和沪深 300 或中证 500 指数基准做比较。
- 增加单元测试，验证因子计算和回测边界条件。

## 样本可靠性提示

{short_sample_warning}
"""
    (config.REPORTS_DIR / "backtest_report.md").write_text(report, encoding="utf-8")


def main() -> None:
    ensure_directories()
    equity, positions, selected, metrics, status = run_backtest()
    equity.to_csv(config.RESULTS_DIR / "equity_curve.csv", index=False, encoding="utf-8-sig")
    positions.to_csv(config.RESULTS_DIR / "positions.csv", index=False, encoding="utf-8-sig")
    selected.to_csv(config.RESULTS_DIR / "selected_stocks.csv", index=False, encoding="utf-8-sig")
    metrics.to_csv(config.RESULTS_DIR / "metrics_summary.csv", index=False, encoding="utf-8-sig")
    write_reports(metrics, status)

    print(f"Backtest finished. Used Tushare: {status.get('used_tushare')}; sample data: {status.get('used_sample_data')}")
    if status.get("failure_reason"):
        print(f"Tushare failure reason: {status.get('failure_reason')}")
    print(f"Equity rows: {len(equity)}; rebalance rows: {len(positions)}")
    print(metrics.to_string(index=False))


if __name__ == "__main__":
    main()
