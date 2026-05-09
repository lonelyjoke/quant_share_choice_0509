# 代码讲解

这份文档面向量化和编程初学者，解释项目里每个文件在做什么，以及你以后应该从哪里开始修改。

## 项目整体结构

项目按照一个最小量化流程组织：

1. `config.py` 保存参数。
2. `src/fetch_data.py` 获取或生成数据。
3. `src/factors.py` 计算选股因子。
4. `src/strategy.py` 按因子打分并选股。
5. `src/backtest.py` 模拟每月调仓并生成结果。
6. `src/metrics.py` 计算收益、回撤、夏普等指标。
7. `reports/` 保存解释和回测报告。
8. `results/` 保存 CSV 结果。

## 每个文件的作用

- `README.md`：项目说明书，告诉你如何安装、运行和查看结果。
- `AGENTS.md`：给以后修改本项目的开发助手看的规则。
- `requirements.txt`：项目依赖列表。
- `.gitignore`：避免把 token、本地缓存、大型数据、临时文件提交到 Git。
- `config.py`：所有重要参数集中在这里。
- `src/utils.py`：通用工具函数，比如创建目录、日期格式转换。
- `src/fetch_data.py`：读取 `TUSHARE_TOKEN`，尝试获取 Tushare 数据，失败就生成 sample_data。
- `src/factors.py`：计算动量、波动、流动性和估值因子。
- `src/strategy.py`：把因子转成分数，并选出前 10 只股票。
- `src/backtest.py`：执行月度等权回测，写出结果和报告。
- `src/metrics.py`：计算回测评价指标。

## config.py 参数解释

- `INITIAL_CAPITAL`：初始资金，默认 1,000,000 元。
- `START_DATE` / `END_DATE`：回测开始和结束日期。
- `REBALANCE_FREQUENCY`：调仓频率，目前回测逻辑使用每月一次。
- `TOP_N`：每次持仓股票数量。
- `BUY_FEE_RATE`：买入手续费率。
- `SELL_FEE_RATE`：卖出手续费率。
- `SLIPPAGE_RATE`：滑点，模拟真实成交价比理想价格差一点。
- `MIN_AMOUNT_MEAN_20`：近 20 日平均成交额过滤阈值，默认 10,000。Tushare 日线 `amount` 常按千元计，约等于 1,000 万元成交额。
- `PREFER_TUSHARE`：是否优先尝试真实 Tushare 数据。
- `STOCK_POOL`：默认股票池。现在是 30 只 A 股代表股票，避免一开始请求全市场。
- `FACTOR_WEIGHTS`：策略里每个因子的权重。
- `TRADING_DAYS_PER_YEAR`：一年交易日数量，用于年化和夏普。

## fetch_data.py 如何获取数据

`fetch_data.py` 的核心函数是 `load_market_data()`。

它先读取环境变量 `TUSHARE_TOKEN`，只记录是否读取成功和 token 长度，不打印 token 内容。然后尝试调用 Tushare 的 `daily` 接口获取日线行情，并尝试调用 `daily_basic` 获取换手率、市盈率、市净率等数据。

如果真实数据获取失败，比如 token 没配置、网络不可用、接口权限不足或返回为空，代码不会终止，而是调用 `create_sample_data()` 生成人工样例数据。样例数据只用于学习流程，不代表真实市场表现。

## factors.py 如何计算因子

`calculate_factors()` 会按股票分组，然后计算：

- `ret_20`：近 20 日收益率，代表短期动量。
- `ret_60`：近 60 日收益率，代表中期动量。
- `vol_20`：近 20 日收益波动率，代表风险。
- `amount_mean_20`：近 20 日平均成交额，代表流动性。
- `turnover_rate`：换手率，如果 `daily_basic` 可用。
- `pe_ttm`：滚动市盈率，如果 `daily_basic` 可用。
- `pb`：市净率，如果 `daily_basic` 可用。

缺失值会先保留，再按股票做向前填充。这样做比较简单，适合学习，但真实研究里还要更谨慎地处理停牌和财务数据发布时间。

## strategy.py 如何打分选股

`score_stocks()` 使用横截面排名。所谓横截面，就是在同一个调仓日，把所有股票放在一起比较。

默认逻辑是：

- `ret_20` 越高越好。
- `ret_60` 越高越好。
- `amount_mean_20` 越高越好。
- `vol_20` 越高越差。
- `pe_ttm` 越高越差。
- `pb` 越高越差。

代码会把每个因子转换成 0 到 1 之间的排名分数，再乘以权重求和。估值因子如果缺失，会被自动跳过，剩余因子的权重会重新归一化。

## backtest.py 如何做回测

`run_backtest()` 会遍历每个交易日：

1. 如果当天是每月第一个可交易日，就根据当天因子选股。
2. 选出综合得分最高的 `TOP_N` 只股票。
3. 组合按等权持仓。
4. 调仓时扣除买入手续费、卖出手续费和滑点。
5. 非调仓日按持仓股票的日收益更新组合净值。
6. 最后生成净值曲线、持仓记录、选股记录和指标汇总。

## metrics.py 如何计算指标

`calculate_metrics()` 会计算：

- `total_return`：总收益率。
- `annual_return`：年化收益率。
- `max_drawdown`：最大回撤。
- `sharpe_ratio`：夏普比率。
- `win_rate`：日度胜率。
- `monthly_win_rate`：月度胜率。
- `rebalance_count`：调仓次数。
- `average_holding_count`：平均每期持仓数。
- `best_month_return`：最好单月收益。
- `worst_month_return`：最差单月收益。

如果使用 sample_data 或样本时间太短，这些指标只适合检查代码流程，不适合判断策略真实好坏。

## 想改策略应该先改哪里

优先顺序：

1. 改 `config.py` 里的 `FACTOR_WEIGHTS`，这是最容易的。
2. 改 `config.py` 里的 `TOP_N` 和 `STOCK_POOL`。
3. 在 `src/factors.py` 新增因子。
4. 在 `src/strategy.py` 修改打分方式。
5. 在 `src/backtest.py` 修改调仓频率、成本或持仓规则。

每次修改后都运行：

```bash
python src/backtest.py
```

## 常见报错如何排查

- 提示 `TUSHARE_TOKEN is not configured`：先配置环境变量 `TUSHARE_TOKEN`。
- 提示 Tushare 接口权限不足：这是账号权限问题，可以先用 sample_data 学习框架。
- `ModuleNotFoundError`：运行 `pip install -r requirements.txt`。
- 结果为空：检查 `config.py` 的日期范围、股票池和 `MIN_AMOUNT_MEAN_20` 是否太严格。
- PowerShell profile 执行策略警告：通常不影响 Python 和 Git 命令运行，但可以之后单独调整 PowerShell 执行策略。
