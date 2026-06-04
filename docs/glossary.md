# 量化交易术语与知识库

> 项目术语集中索引，每个术语含大白话解释、项目中的对应概念、案例。
> 新术语出现时持续补充。

---

## 交易基础

### 标的 / 品种（Symbol）
- **大白话**：你要交易的具体股票或 ETF。比如"贵州茅台"的代码是 600519，"五粮液"是 000858。
- **项目中**：`qs.commons.types.Symbol`，值对象，如 `Symbol("600519")`。
- **案例**：A 股代码规则——6 开头是上海主板（600xxx），0 开头是深圳主板（000xxx），3 开头是创业板（300xxx）。

### K 线 / Bar
- **大白话**：一根记录"开盘价、最高价、最低价、收盘价、成交量"的柱子。日 K = 一天一根，周 K = 一周一根。
- **项目中**：`qs.market.types.MarketData`，frozen dataclass。
- **案例**：2024-01-02 贵州茅台：开盘 1680，最高 1695，最低 1670，收盘 1688，成交量 25000 手。

### 做多 / 做空（Long / Short）
- **大白话**：做多 = 先买后卖，赌涨；做空 = 先卖后买，赌跌。A 股普通账户只能做多（融券做空门槛高，本项目不涉及）。
- **项目中**：Signal.direction = "long"，quantity > 0 表示买入，< 0 表示卖出。

### 仓位 / 持仓（Position）
- **大白话**：你手里持有的某只股票的数量和成本。买了 1000 股茅台，均价 1700，这就是你的持仓。
- **项目中**：`qs.portfolio.position.Position`，跟踪 quantity、average_cost、market_value。

### 投资组合（Portfolio）
- **大白话**：你所有持仓 + 现金的总和。比如 10 万现金 + 5 万茅台 + 3 万五粮液 = 18 万组合。
- **项目中**：`qs.portfolio.portfolio.Portfolio`，管理 cash + dict[Symbol, Position]。

---

## 回测

### 回测（Backtest）
- **大白话**：拿历史行情数据"假装"按策略交易一遍，看过去几年如果这么做能赚多少钱。完全不涉及真钱。
- **项目中**：`qs.backtest.engine.BacktestEngine`，事件驱动，逐 bar 推进。

### 事件驱动（Event-Driven）
- **大白话**：程序像"排队取号"——时间一到（比如每天收盘）就处理一件事。每次只看当天的数据，不能偷看未来。
- **项目中**：引擎 `for bar in feed:` 循环，逐根 K 线喂给策略。

### 前视偏差（Look-Ahead Bias）
- **大白话**：回测时无意中用了"未来的信息"做决策，导致回测结果虚高。比如用 2024 年的年报数据做 2023 年的决策。
- **项目中**：ParquetDataFeed 按时间顺序迭代，天然避免。Phase 2 需关注 PIT 数据。

### 滑点（Slippage）
- **大白话**：你想在 10 元买入，实际成交价 10.01 元，多出的 0.01 就是滑点。回测必须模拟，否则结果太乐观。
- **项目中**：`qs.broker.slippage.FixedSlippage`，默认 0.1%。

### 佣金 / 手续费（Commission）
- **大白话**：券商收的交易费。买入和卖出都收，通常万三（0.03%）。卖出还有印花税（千分之一）。
- **项目中**：`qs.broker.fees.FeeModel`，可配置佣金和印花税率。

### 复权（Adjustment）
- **大白话**：股票分红、送股后价格会跳变，复权就是把历史价格调整成连续可比较的。"前复权"是从当前价往回调整。
- **项目中**：`ParquetDataFeed.apply_adjust=True` 时自动应用前复权因子。

### 停牌（Suspension）
- **大白话**：某只股票因重大事项暂停交易。停牌日没有成交数据。
- **项目中**：`ParquetDataFeed.skip_suspended=True` 时跳过 volume=0 的 bar。

---

## 策略与指标

### 策略（Strategy）
- **大白话**：一套买卖规则。比如"5 日均线上穿 20 日均线就买，下穿就卖"。
- **项目中**：继承 `qs.strategy.base.Strategy`，实现 `on_bar()` 方法，通过 `buy()`/`sell()` 产生信号。

### 均线 / 移动平均线（MA / SMA / EMA）
- **大白话**：把过去 N 天的收盘价加起来除以 N，得到一个平滑的趋势线。SMA 是简单平均，EMA 是指数加权（越近的权重越大）。
- **项目中**：`qs.strategy.indicators.sma.SMA`、`qs.strategy.indicators.ema.EMA`。
- **案例**：5 日均线 = (今 + 昨 + 前 + 大前 + 大大前) / 5。价格在均线上方 = 上涨趋势。

### RSI（相对强弱指标）
- **大白话**：衡量最近涨多还是跌多。范围 0~100。> 70 通常认为超买（涨太多该卖了），< 30 超卖（跌太多该买了）。
- **项目中**：`qs.strategy.indicators.rsi.RSI`，默认 14 日周期。
- **案例**：RSI = 28.4 → 超卖区域，布林带均值回归策略会考虑买入。

### 布林带（Bollinger Bands）
- **大白话**：在均线基础上画两条"波动带"——上轨 = 均线 + 2 倍标准差，下轨 = 均线 - 2 倍标准差。价格触及下轨可能超卖，触及上轨可能超买。
- **项目中**：`qs.strategy.indicators.bollinger_bands.BollingerBands`。
- **案例**：价格跌破下轨 + RSI < 30 → 超跌反弹信号。

### ATR（平均真实波幅）
- **大白话**：衡量股票每天波动的"激烈程度"。ATR 大说明波动大、风险高，ATR 小说明波动小。
- **项目中**：`qs.strategy.indicators.atr.ATR`。
- **用途**：仓位管理——ATR 大的股票买少点，ATR 小的买多点，让每笔交易承担相同风险。

### ROC（变化率）
- **大白话**：今天的价格比 N 天前涨了多少百分比。ROC = 5 表示涨了 5%。
- **项目中**：`qs.strategy.indicators.roc.ROC`。
- **用途**：动量策略的核心指标——ROC > 阈值说明上涨动能强。

---

## 风险与评估

### 回撤（Drawdown）
- **大白话**：从历史最高点跌下来的幅度。比如账户最高 12 万，现在 10 万，回撤 = (12-10)/12 = 16.7%。
- **项目中**：`Portfolio.drawdown`，0~1 的比例。BacktestEvaluator 中 max_drawdown 是关键指标。

### 夏普比率（Sharpe Ratio）
- **大白话**：每承担 1 单位风险能换多少收益。值越大越好。> 1 算不错，> 2 很好。
- **项目中**：`qs.execution.evaluator.BacktestEvaluator` 计算的 `sharpe_ratio`。
- **公式**：(年化收益 - 无风险利率) / 年化波动率。

### 胜率（Win Rate）
- **大白话**：盈利的交易笔数 / 总交易笔数。50% 胜率意味着一半交易赚钱一半亏钱。
- **项目中**：`BacktestEvaluator.win_rate`。

### Walk-Forward 验证
- **大白话**：把历史数据切成多段，每段用前一段训练参数，后一段验证效果。模拟"策略在未知数据上的真实表现"。
- **项目中**：`qs.execution.walk_forward.WalkForwardValidator`。
- **案例**：24 月训练 + 6 月测试，滚动 6 步，看策略在不同时期是否都有效。

### ABCD 评级
- **大白话**：项目自创的评级体系。A级 = 年化>10%且回撤<15%（可实战），D级 = 年化<0（不可用）。
- **项目中**：`qs.execution.evaluator.BacktestEvaluator.evaluate()`。

---

## Phase 2 新增术语

### 多品种组合（Multi-Symbol Portfolio）
- **大白话**：同时持有多只股票，共享一个资金池。比如 10 万资金买 3 只股票，各分配约 3 万。
- **项目中**：`qs.market.multi_feed.MultiDataFeed` + `qs.strategy.portfolio_strategy.PortfolioStrategy`。

### 相关性（Correlation）
- **大白话**：两只股票涨跌的同步程度。相关性 1 = 完全同步，0 = 无关，-1 = 完全相反。选相关性低的股票可以分散风险。
- **案例**：茅台和五粮液相关性高（同涨同跌），茅台和中国石化相关性低（分散效果好）。

### 行业暴露（Sector Exposure）
- **大白话**：组合中某个行业占比多少。如果 10 只股票有 7 只是白酒，行业暴露太集中——白酒行业出问题，整个组合都受影响。
- **项目中**：Phase 2 Sprint 2 将实现行业分类和集中度限制。

### 风险平价（Risk Parity）
- **大白话**：不是平均分配资金，而是按风险分配。波动大的少买，波动小的多买，让每只股票对组合风险的贡献相等。
- **项目中**：Phase 2 Sprint 5 的权重分配方案之一。

---

*最后更新：2026-06-03*
