# A 股择股量化学习项目

这是一个从零搭建的轻量级 A 股多因子择股项目，目标是帮助量化和编程初学者理解一个最小可运行量化框架：获取数据、计算因子、选股、回测、输出结果和阅读报告。

## 项目结构

```text
README.md                  项目说明书
AGENTS.md                  后续开发约束
requirements.txt           Python 依赖
.gitignore                 Git 忽略规则
config.py                  全局参数配置
data/cache/                Tushare 数据缓存
data/sample/               自动生成的样例数据
src/fetch_data.py          数据获取和 sample_data 回退
src/factors.py             因子计算
src/strategy.py            多因子打分和选股
src/backtest.py            等权月度调仓回测
src/metrics.py             回测指标
src/utils.py               通用工具函数
reports/                   Markdown 报告
results/                   CSV 结果文件
```

## 配置 Tushare Token

项目只从环境变量 `TUSHARE_TOKEN` 读取 token，不会把 token 写入代码或报告。

PowerShell 示例：

```powershell
$env:TUSHARE_TOKEN="你的 token"
```

如果想长期生效，可以在系统环境变量里添加 `TUSHARE_TOKEN`。运行脚本时，只会输出是否读取成功和 token 长度，不会打印完整 token。

## 安装依赖

```bash
pip install -r requirements.txt
```

## 获取数据

```bash
python src/fetch_data.py
```

脚本会优先尝试 Tushare。如果 token 缺失、网络失败、权限不足或接口返回为空，会自动生成并使用 `data/sample/` 下的样例数据。样例数据是人工模拟数据，只用于学习和验证代码流程。

## 运行回测

```bash
python src/backtest.py
```

回测默认参数在 `config.py` 中集中管理：

- 初始资金：1,000,000 元
- 区间：2023-01-01 至 2024-12-31
- 调仓：每月第一个可交易日
- 持仓：综合得分最高的 10 只股票
- 权重：等权持仓
- 成本：买入手续费、卖出手续费和滑点

## 查看 results 文件

运行回测后会生成：

- `results/equity_curve.csv`：每日组合净值、日收益、回撤
- `results/positions.csv`：每次调仓后的持仓权重和得分
- `results/selected_stocks.csv`：每次调仓入选股票的因子和排名
- `results/metrics_summary.csv`：核心回测指标

## 查看 reports 文件

- `reports/backtest_report.md`：数据来源、策略逻辑、参数、结果、缺陷和改进方向
- `reports/code_explanation.md`：面向初学者的代码结构和逻辑讲解

## 修改策略参数

优先修改 `config.py`：

- `STOCK_POOL`：股票池
- `START_DATE` / `END_DATE`：回测区间
- `TOP_N`：持仓数量
- `FACTOR_WEIGHTS`：因子权重
- `MIN_AMOUNT_MEAN_20`：最低流动性过滤阈值，默认 10,000，对应 Tushare `amount` 的千元单位
- `BUY_FEE_RATE` / `SELL_FEE_RATE` / `SLIPPAGE_RATE`：交易成本

如果要改选股逻辑，优先看 `src/strategy.py`。如果要新增因子，优先看 `src/factors.py`。

## 注意事项

1. sample_data 不是真实市场数据，不能代表真实收益。
2. Tushare 的 `daily_basic` 可能因为权限不足而获取失败，代码会自动跳过估值因子或使用样例数据。
3. 当前回测没有处理停牌、涨跌停、实际成交约束、行业中性和财务数据发布时间滞后。
4. 每次修改策略后，请运行 `python src/backtest.py` 并重新阅读 `reports/backtest_report.md`。
