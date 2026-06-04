# domain_model.md — 领域模型文档
# 状态：✅ 已确认（Phase 1~6 全部完成）

> 本文档定义系统的**核心概念**（领域对象）及其**职责、边界、关系**。
> 这一阶段不写代码，只画"骨架"——后续所有代码都按这个骨架来组织。
> 完成后**停止**，等待用户确认后再进入第四阶段（架构设计）。

---

> 专业术语请查阅 [术语与知识库](glossary.md)。

---

## 1. 总览：10 个核心领域对象

> 按 Phase 1 必需的范围定义；Phase 2~4 才需要的字段标 ⏳ 表示"占位，Phase 1 不实现"。

| # | 对象 | 一句话职责 | Phase 1 状态 |
|---|---|---|---|
| 1 | **MarketData** | 表达"市场上发生了什么"——主要是一根根 Bar | ✅ 必做 |
| 2 | **DataFeed** | 把历史数据从本地文件喂给引擎（"递 K 线"的人） | ✅ 必做 |
| 3 | **Signal** | 策略发出的买卖意向（"我想买"，还没成单） | ✅ 必做 |
| 4 | **Order** | 经过风控检查后的正式订单 | ✅ 必做 |
| 5 | **Trade** | 订单实际成交的结果 | ✅ 必做 |
| 6 | **Position** | 当前持仓状态 | ✅ 必做 |
| 7 | **Portfolio** | 总账（现金 + 所有持仓） | ⚠️ Phase 1 极简版（单品种） |
| 8 | **Broker** | 接收订单、模拟成交、回报成交结果 | ✅ 必做（仅 SimulatedBroker） |
| 9 | **RiskManager** | 在订单发出前做合规检查 | ✅ 必做（基础版） |
| 10 | **Strategy** | 用户写的策略，根据行情做决策 | ✅ 必做 |
| 11 | **BacktestEngine** | 整个流程的指挥官——驱动事件循环 | ✅ 必做 |
| 12 | **Clock** | 时间服务（回测里时间是人造的，需要一个统一时钟） | ✅ 必做 |
| 13 | **Indicator** | 技术指标（MA、RSI、MACD 等），策略可调用 | ✅ 必做 |
| 14 | **Reporter** | 生成 HTML 绩效报告（基于 QuantStats） | ✅ 必做 |

> 治理文档要求 10 个核心对象，本项目实际拆得更细一些（多了 DataFeed、Clock、Indicator、Reporter），原因：单一职责，便于测试。新增的 4 个都是"工具型"对象，不是新增业务领域。

---

## 2. 静态关系图（谁认识谁）

```
                          ┌──────────────────┐
                          │  BacktestEngine  │ ← 总指挥
                          └────────┬─────────┘
                                   │ 持有 / 驱动
                ┌──────────────────┼──────────────────┐
                │                  │                  │
        ┌───────▼──────┐   ┌───────▼──────┐   ┌───────▼──────┐
        │   DataFeed   │   │   Strategy   │   │    Broker    │
        │ (递 K 线)    │   │ (用户决策)    │   │ (模拟成交)   │
        └───────┬──────┘   └───────┬──────┘   └───────┬──────┘
                │                  │                  │
                │  MarketData      │ Signal           │ Trade
                │  (一根 K 线)     │ ↓                │ (成交回报)
                │                  ▼                  │
                │          ┌──────────────┐           │
                │          │ RiskManager  │ ← 风控检查 │
                │          └──────┬───────┘           │
                │                 │ Order             │
                │                 └───────────────────┤
                │                                     │
                │           ┌─────────────────────────┘
                │           │
                │           ▼
                │     ┌──────────┐         ┌────────────┐
                └────►│ Position │ ◄───────│  Portfolio │
                      │ (单标的仓)│         │ (现金+持仓)│
                      └──────────┘         └──────┬─────┘
                                                  │
                                            ┌─────▼─────┐
                                            │  Reporter │
                                            │ (出报告)  │
                                            └───────────┘

横切关注点（所有对象都用）：
  ┌─────────┬─────────┬───────────┐
  │  Clock  │ Logger  │  Config   │
  │ (时间)  │ (日志)  │  (配置)   │
  └─────────┴─────────┴───────────┘
```

---

## 3. 动态数据流（一次 bar 推进发生什么）

> 这是整个系统最重要的图，看懂它就懂了事件驱动回测的精髓。

```
时间 t = 第 N 个交易日
│
▼
[1] BacktestEngine 让 Clock 推进到 t
│
▼
[2] DataFeed 取出 t 这一天的 Bar（一根 K 线）
    └─ 通过事件 on_bar(bar) 通知 Strategy
│
▼
[3] Strategy.on_bar(bar) 被调用
    ├─ 用 bar 计算指标（MA5、MA20）
    ├─ 比对指标，判断是否触发买卖条件
    └─ 如触发：调用 self.buy() / self.sell() → 产生 Signal
│
▼
[4] Signal 进入 RiskManager.check(signal)
    ├─ 检查仓位上限：是否超过单笔最大投入？
    ├─ 检查日内止损：今天亏损是否已达 -5%？
    ├─ 检查最大回撤：总资产回撤是否已达 -20%？
    └─ 通过 → 转成 Order；不通过 → 拒绝并记录原因
│
▼
[5] Order 进入 Broker.submit(order)
    ├─ 模拟成交：以 bar.close × (1 + 滑点) 成交
    ├─ 计算佣金（万分之三）和印花税（卖出千分之一）
    └─ 产生 Trade 回报
│
▼
[6] Trade 回到 Portfolio
    ├─ 更新 Position（数量、平均成本）
    ├─ 更新现金（扣钱或加钱）
    └─ 记录到交易日志
│
▼
[7] Portfolio 把"当前权益"快照写入权益曲线
│
▼
[8] 回到 [1]，处理下一天，直到数据结束
│
▼
[回测结束]
[9] Reporter 读取权益曲线 + 交易日志 → 生成 HTML 报告
```

---

## 4. 各对象详细定义

> 每个对象的定义都包含：**大白话职责 / 关键属性 / 关键方法 / 边界（不做什么）/ Phase 标记**。

### 4.1 MarketData — 行情数据

**大白话：** 一根 K 线。描述"某个标的在某段时间内"的开/高/低/收/量。

**关键属性：**
| 字段 | 类型 | 说明 |
|---|---|---|
| symbol | str | 标的代码，如 `"510300"` |
| timestamp | datetime | 这根 K 线的结束时刻（带时区，Asia/Shanghai） |
| timeframe | enum | `Day` 或 `Week`（Phase 1 只支持这两种） |
| open / high / low / close | float | OHLC 价格 |
| volume | float | 成交量 |
| amount | float | 成交额（可选，akshare 提供） |
| adjusted_close | float? | 复权收盘价（可选，默认不复权） |

**关键方法：**
- 自身是**不可变值对象**（frozen dataclass），没有"方法"，只有字段。

**边界（不做什么）：**
- ❌ 不存历史数据（历史数据是 DataFeed 的事）
- ❌ 不计算指标（指标是 Indicator 的事）
- ❌ 不在自身做数据校验（校验在数据入库时做，见 §4.2）

**Phase 标记：** ✅ Phase 1 必做。

---

### 4.2 DataFeed — 数据馈送器

**大白话：** 像"放幻灯片"一样，按时间顺序一根一根地把 K 线递给引擎。回测时从文件读，未来实盘时从交易所读——但接口一样。

**关键属性：**
| 字段 | 说明 |
|---|---|
| symbol | 要喂哪个标的 |
| timeframe | Day / Week |
| start / end | 起止时间 |
| data_source | Parquet 文件路径（Phase 1）；⏳ 实盘数据源（Phase 3+） |

**关键方法：**
- `__iter__() → Iterator[MarketData]`：实现迭代器协议，按时间顺序一根根 yield 出 K 线
- `preload() → None`：可选，把所有数据预加载到内存（小数据量推荐）

**边界（不做什么）：**
- ❌ 不做策略决策（那是 Strategy 的事）
- ❌ 不存"剩余数据"的状态——迭代器协议自己管
- ❌ 不下载网络数据（下载是 DataDownloader 的事，是另一个工具函数，不属于领域核心）

**Phase 标记：** ✅ Phase 1 必做。

---

### 4.3 Signal — 交易信号

**大白话：** 策略"动了念头"，说"我想买/卖这个标的、大概多少数量"。但还没经过风控，不保证能成单。

**为什么需要这个中间步骤：** 把"策略意图"和"实际下单"解耦。风控可以拒绝、可以修改数量、可以拆单——这些都基于 Signal 改造，不污染策略代码。

**关键属性：**
| 字段 | 说明 |
|---|---|
| timestamp | 信号发出的时间 |
| symbol | 标的 |
| direction | `Long`（买/开多）/ `Short`（卖/平仓）。**Phase 1 只做多头**，A 股普通账户无做空 |
| strength | 信号强度（可选，0~1，用于仓位决策） |
| reason | str，决策原因，如 `"MA5 crossed above MA20"`。**必填**，写入交易日志便于调试 |

**关键方法：**
- 自身是值对象。

**边界：**
- ❌ 不带价格（价格由 Broker 在成交时决定）
- ❌ 不带精确数量（数量可以由 Portfolio 根据当前资金和 strength 算出来）

**Phase 标记：** ✅ Phase 1 必做。

---

### 4.4 Order — 订单

**大白话：** 经过风控检查后的、正式的、要送给 Broker 执行的订单。

**关键属性：**
| 字段 | 说明 |
|---|---|
| id | 全局唯一订单 ID（自增整数即可） |
| timestamp | 创建时间 |
| symbol | 标的 |
| side | `Buy` / `Sell` |
| order_type | `Market`（市价单）。Phase 1 **只支持市价单**；⏳ `Limit`（限价单）Phase 2+ |
| quantity | 数量（必须是 100 的整数倍，A 股一手 = 100 股） |
| signal_reason | 关联的 Signal.reason，便于追溯 |

**关键方法：**
- 自身是值对象（一旦创建不可改）。

**边界：**
- ❌ 不计算成交价（Broker 算）
- ❌ 不修改持仓（Portfolio 改）

**Phase 标记：** ✅ Phase 1 必做（仅市价单）。

---

### 4.5 Trade — 成交回报

**大白话：** 订单实际成交后的结果。

**关键属性：**
| 字段 | 说明 |
|---|---|
| order_id | 对应哪个 Order |
| timestamp | 成交时间 |
| symbol | 标的 |
| side | Buy / Sell |
| price | 实际成交价（含滑点） |
| quantity | 实际成交数量 |
| commission | 佣金（已扣） |
| stamp_duty | 印花税（卖出时，已扣） |
| slippage_cost | 滑点成本（参考用） |

**关键方法：**
- 自身是值对象。

**边界：**
- ❌ 不直接修改 Position 或 Portfolio（成交回报是事件，由 Portfolio 监听后更新自己）

**Phase 标记：** ✅ Phase 1 必做。

---

### 4.6 Position — 持仓

**大白话：** 当前手里这只标的持有多少股、平均成本是多少、浮盈浮亏多少。

> **聚合根：** Position 是"持仓聚合"的根，内部可能包含多个子对象（如多次买入的批次记录）。Phase 1 简化为单一对象即可。

**关键属性：**
| 字段 | 说明 |
|---|---|
| symbol | 标的 |
| quantity | 当前持仓数量（≥ 0，Phase 1 不允许负值即做空） |
| average_cost | 平均成本价（含佣金和滑点） |
| realized_pnl | 已实现盈亏（累计） |
| last_price | 最新市价（每根 Bar 更新） |
| market_value | 市值 = quantity × last_price |

**关键方法：**
- `apply_trade(trade: Trade) → None`：根据成交记录更新自己（数量、平均成本、已实现盈亏）
- `update_market_price(price: float) → None`：每根 Bar 更新市价，重算市值与浮动盈亏
- `is_empty() → bool`：是否空仓

**业务规则（重要）：**
- 买入：`新平均成本 = (旧持仓市值 + 新成交金额) / 新总数量`
- 卖出：平均成本不变；`已实现盈亏 += (成交价 - 平均成本) × 卖出数量 - 卖出费用`
- 数量为 0 时，平均成本清零，准备下一次建仓

**边界：**
- ❌ 不管现金（现金在 Portfolio）
- ❌ 不做风控（风控在 RiskManager）

**Phase 标记：** ✅ Phase 1 必做。

---

### 4.7 Portfolio — 投资组合 / 总账

**大白话：** 整个账户的"总账"——当前有多少现金、有多少持仓、加起来总资产多少。Phase 1 因为单品种，只持有一个 Position；Phase 2 多品种时持有多个。

**关键属性：**
| 字段 | 说明 |
|---|---|
| cash | 当前现金 |
| positions | `dict[symbol, Position]`（Phase 1 最多一个条目） |
| initial_cash | 初始资金（用于计算收益） |
| equity_curve | `list[EquitySnapshot]`，每日权益快照 |
| trades | `list[Trade]`，全部成交记录 |

**关键方法：**
- `apply_trade(trade: Trade) → None`：扣/加现金、更新对应 Position
- `snapshot(timestamp) → EquitySnapshot`：拍一张当前权益快照（现金 + 持仓市值）
- `current_equity() → float`：当前总权益
- `total_pnl() → float`：从初始到现在的总盈亏
- `drawdown() → float`：当前回撤（历史最高权益 vs 当前权益）

**边界：**
- ❌ 不管决策（Strategy 的事）
- ❌ 不算指标（Reporter 的事）

**Phase 标记：** ⚠️ Phase 1 极简版（单 Position）；完整版 Phase 2。

---

### 4.8 Broker — 经纪商 / 撮合器

**大白话：** 接收订单、模拟成交、回报结果。Phase 1 只有 SimulatedBroker（用收盘价 + 滑点模拟成交）。

**接口（抽象基类）：**
```python
class Broker(Protocol):
    def submit(self, order: Order) -> Trade | None:
        """提交订单，返回成交结果（或被拒绝时返回 None）"""
        ...
```

**SimulatedBroker 关键属性：**
| 字段 | 说明 |
|---|---|
| slippage_model | 滑点模型（Phase 1：固定 0.1%） |
| commission_rate | 佣金率（默认 0.0003） |
| stamp_duty_rate | 印花税率（默认 0.001，仅卖出） |
| next_bar_provider | 提供下一根 Bar 用于决定成交价 |

**撮合规则（Phase 1）：**
- 成交价 = `bar.close`
- 买入实际支付价 = `bar.close × (1 + slippage)`
- 卖出实际收到价 = `bar.close × (1 - slippage)`
- 佣金 = `成交金额 × commission_rate`
- 印花税（仅卖出）= `成交金额 × stamp_duty_rate`
- 数量必须 ≥ 100 股（A 股一手），且为 100 的整数倍

**边界：**
- ❌ 不管仓位够不够卖（这是 RiskManager 检查的）
- ❌ 不持有资金或持仓（那是 Portfolio 的事）

**未来扩展（不在 Phase 1）：**
- ⏳ Phase 3：RealBroker（实盘）—— 同样实现 Broker 接口，对接券商

**Phase 标记：** ✅ Phase 1 必做（仅 SimulatedBroker）。

---

### 4.9 RiskManager — 风控

**大白话：** 在 Signal → Order 之间设一道"安检"。把不合规的信号拦下来。

**接口：**
```python
class RiskManager(Protocol):
    def check(self, signal: Signal, context: Portfolio) -> Order | None:
        """检查信号是否合规，合规则返回 Order，否则返回 None 并记录原因"""
        ...
```

**基础风控规则（Phase 1，F10 升 P0 后必做）：**
| 规则 | 默认值 | 触发后行为 |
|---|---|---|
| 单笔最大投入比例 | 100%（Phase 1 单品种，全仓允许） | 超过则按上限调整数量 |
| 单日最大亏损止损 | -5% | 触发后当日不再生成 Order |
| 最大回撤止损 | -20% | 触发后**停止整个回测**，记录"风控终止"事件 |
| 卖出数量校验 | 不能超过当前持仓 | 拒绝并记录原因 |
| 数量手数校验 | 必须是 100 的整数倍 | 自动调整到最近的 100 整数倍；不足 100 直接拒绝 |

**边界：**
- ❌ 不做策略层风控（如"跌破均线就卖"是策略自己决定）
- ❌ 不实际改仓位（仓位改是 Portfolio 在 apply_trade 里改）

**Phase 标记：** ✅ Phase 1 必做（基础版）。

---

### 4.10 Strategy — 策略基类

**大白话：** 用户继承这个类来写自己的策略。框架在每个 Bar 到达时调用 `on_bar()`，用户在里面写决策逻辑。

**接口（抽象基类）：**
```python
class Strategy(ABC):
    def on_bar(self, bar: MarketData) -> None:
        """每根新 K 线到达时被调用。子类必须实现。"""
        ...

    def on_start(self) -> None:
        """回测开始前调用一次，用于初始化指标。默认空实现。"""
        ...

    def on_finish(self) -> None:
        """回测结束后调用一次，用于收尾。默认空实现。"""
        ...

    # 便利方法（由引擎注入，子类直接调用）
    def buy(self, reason: str, quantity: int | None = None) -> None: ...
    def sell(self, reason: str, quantity: int | None = None) -> None: ...
    def position_size(self) -> int: ...
```

**约束：**
- 用户**只能继承 + 重写 `on_bar`**，不能访问 Engine 内部
- 用户**不能**直接修改 Portfolio / Position，必须通过 `buy()` / `sell()` 便利方法
- 用户**可以**读取 Portfolio 当前状态（只读视图），用于"加仓"或"止损"决策

**内置演示策略（Phase 1）：**
- `MACrossStrategy(fast=5, slow=20)`：双均线交叉

**边界：**
- ❌ 不能调用 Broker（必须通过 Signal → RiskManager → Order 走流程）
- ❌ 不能修改 Engine 时钟

**Phase 标记：** ✅ Phase 1 必做。

---

### 4.11 BacktestEngine — 回测引擎

**大白话：** 总指挥。负责把所有组件串起来，驱动整个事件循环。

**关键属性：**
| 字段 | 说明 |
|---|---|
| data_feed | DataFeed 实例 |
| strategy | Strategy 实例 |
| risk_manager | RiskManager 实例 |
| broker | Broker 实例 |
| portfolio | Portfolio 实例 |
| clock | Clock 实例（虚拟时钟） |
| logger | 日志器 |

**关键方法：**
- `run() → BacktestResult`：主循环
- `step() → None`：推进一个 Bar（用于调试和单步测试）

**主循环伪代码：**
```python
def run(self):
    self.strategy.on_start()
    for bar in self.data_feed:
        self.clock.advance_to(bar.timestamp)
        self.portfolio.update_market_price(bar)
        self.strategy.on_bar(bar)
        # 处理策略产生的 signal
        for signal in self.strategy.drain_signals():
            order = self.risk_manager.check(signal, self.portfolio)
            if order is None:
                continue
            trade = self.broker.submit(order, bar)
            if trade is None:
                continue
            self.portfolio.apply_trade(trade)
        self.portfolio.snapshot(bar.timestamp)
        if self.risk_manager.should_stop(self.portfolio):
            self.logger.warning("Risk stop triggered")
            break
    self.strategy.on_finish()
    return BacktestResult(...)
```

**边界：**
- ❌ 不做策略决策（Strategy 的事）
- ❌ 不做撮合（Broker 的事）
- ❌ 不做风控判断（RiskManager 的事）
- ✅ **只做协调与流程驱动**——这就是它全部的职责

**Phase 标记：** ✅ Phase 1 必做。

---

### 4.12 Clock — 时钟

**大白话：** 时间服务。回测里时间是"假装推进"的，不能让代码用 `datetime.now()`，否则回测和实盘就不一致了。所有时间相关的查询都通过 Clock。

**关键方法：**
- `now() → datetime`：当前回测时间
- `advance_to(dt) → None`：推进到指定时间（仅 Engine 调用）

**实现差异：**
- 回测：Clock 跟着 Bar 走，每根 Bar 来就 advance 一次
- ⏳ 实盘（Phase 3+）：Clock 用真实系统时间

**Phase 标记：** ✅ Phase 1 必做。

---

### 4.13 Indicator — 技术指标

**大白话：** 均线、RSI、MACD 这些技术指标的计算工具。策略可调用。

**接口：**
```python
class Indicator(ABC):
    def update(self, value: float) -> None: ...
    def value(self) -> float | None: ...
    def is_ready(self) -> bool: ...
```

**Phase 1 内置指标：**
- `SMA(period)` 简单均线
- `EMA(period)` 指数均线
- `RSI(period)`
- `MACD(fast, slow, signal)`

**约束：**
- 增量计算（每根新 Bar 来一次 `update`，不重新算历史）
- 不到 warm-up 期时 `is_ready() == False`，策略不应使用

**Phase 标记：** ✅ Phase 1 必做（至少 SMA、EMA、RSI）。

---

### 4.14 Reporter — 报告生成器

**大白话：** 回测结束后，把权益曲线和交易日志交给 QuantStats，生成一份 HTML 报告。

**关键方法：**
- `generate(portfolio: Portfolio, output_path: Path) → None`

**输出：**
- HTML 报告（QuantStats 默认输出，含收益曲线、回撤、夏普、月度热力图等）
- 交易明细 CSV
- 权益曲线 CSV

**边界：**
- ❌ 不自己计算绩效指标（QuantStats 算）
- ❌ 不做可视化（QuantStats 出图）

**Phase 标记：** ✅ Phase 1 必做。

---

## 5. 关键业务规则汇总

> 这些是"写代码时容易踩坑"的规则，集中列在这里作为后续开发的参考。

| # | 规则 | 来源 |
|---|---|---|
| R1 | A 股买入数量必须是 100 的整数倍（1 手 = 100 股） | A 股交易规则 |
| R2 | 卖出持仓数量不能超过当前持仓 | 通用 |
| R3 | 印花税仅在卖出时收取（千分之一） | A 股交易规则 |
| R4 | 佣金买卖都收（万分之三） | 默认假设 |
| R5 | 滑点：买入价 × (1+滑点)；卖出价 × (1-滑点) | 模型简化 |
| R6 | Phase 1 不允许做空（持仓数量 ≥ 0） | 项目硬约束 |
| R7 | 同一份输入数据 + 同一份策略 → 完全相同的回测结果 | 可复现性 |
| R8 | 复权方式必须显式声明，不能默认隐式 | 数据可信 |
| R9 | 跨周期数据对齐：周线策略在某天决策时，必须用"该周末的 K 线" | 时间一致性 |
| R10 | 时区统一为 Asia/Shanghai | A 股硬约束 |

---

## 6. 与 Backtrader 的对比（验证借鉴是否到位）

| 概念 | Backtrader | 本项目 | 差异原因 |
|---|---|---|---|
| Strategy | `next()` 方法 + `lines` 索引 | `on_bar(bar)` 方法，bar 是显式参数 | 显式参数更易理解、可类型标注 |
| Indicator | 通过 `lines` 与 Strategy 绑定 | 独立类，策略自己持有点用 | 解耦，便于单测 |
| Order | 自有 Order 类型，支持繁多类型 | 简化为 Market + ⏳ Limit 两类 | Phase 1 不需要复杂订单类型 |
| Broker | 抽象 + 多个实现 | 同样抽象，Phase 1 仅 SimulatedBroker | 一致 |
| Position | 嵌入 Strategy | 独立对象，由 Portfolio 持有 | 解耦，多策略时可共享 |

---

## 7. Phase 1 业务规则决策（已确认 ✅）

> 以下决策由用户在 2026-06-02 全部采纳建议值确认，作为 Phase 1 的硬约束。

| # | 决策项 | 已确认值 | 对代码的具体影响 |
|---|---|---|---|
| **D1** | **做空支持** | **不留空头接口** | `Signal.direction` 只有 `Long`；`Position.quantity ≥ 0`；做空相关代码、字段、注释 Phase 1 一律不出现 |
| **D2** | **部分成交** | **不模拟** | 日 K 回测里所有市价单当日全量成交；`Broker.submit()` 永远返回完整 `Trade`，不返回部分成交对象 |
| **D3** | **停牌 / 涨跌停** | **停牌跳过该 Bar，涨跌停按收盘价成交** | DataFeed 在 yield Bar 前检查 `volume == 0` 则视为停牌并跳过；涨跌停不做特殊处理（Phase 2 可换精细规则） |
| **D4** | **复权方式** | **前复权**（默认） | 数据下载时**存储不复权价 + 复权因子**；DataFeed 加载时按需应用前复权；切换复权方式只改 DataFeed 参数 |
| **D5** | **策略访问持仓** | **只读视图 `PortfolioView`** | Strategy 只能通过 `self.portfolio_view` 访问只读快照（持仓数量、平均成本、当前权益、回撤等），无法调用任何修改方法 |
| **D6** | **多周期指标** | **Phase 1 不支持** | Indicator 只接受单一 timeframe 的数据流；策略要跨周期需等 Phase 2 |

### 7.1 由上述决策派生的设计要点

1. **Position 的 quantity 字段类型用 `int`**，且永远 ≥ 0；任何减法操作前必须先校验"减完是否 ≥ 0"，否则拒绝。
2. **Trade 不支持 `partial_fill` 字段**——结构里就不出现这个概念，避免代码污染。
3. **DataFeed 加载阶段做停牌检测**：
   ```python
   if bar.volume == 0:
       logger.debug(f"Symbol {bar.symbol} suspended on {bar.timestamp}, skipped")
       continue  # 不 yield，Strategy 看不到停牌日的 Bar
   ```
4. **复权因子存储约定**：
   - Parquet 文件存原始 OHLCV + 额外列 `adjust_factor`
   - 加载时前复权价 = 原始价 × adjust_factor / 最新 adjust_factor
   - 复权因子也通过 akshare 获取（akshare 提供复权数据接口）
5. **PortfolioView 接口**：
   ```python
   class PortfolioView:
       @property
       def cash(self) -> float: ...
       @property
       def position_quantity(self) -> int: ...
       @property
       def position_avg_cost(self) -> float: ...
       @property
       def market_value(self) -> float: ...
       @property
       def total_equity(self) -> float: ...
       @property
       def drawdown(self) -> float: ...
       # 没有 setter，没有 modify 方法
   ```
6. **未来扩展点（Phase 2+）**保留位置但不实现：
   - Signal.direction 增加 `Short`（D1 解禁后）
   - Order.order_type 增加 `Limit`（D2 部分成交解禁后）
   - DataFeed 支持 `multi_timeframe=True` 参数（D6 解禁后）

---

## 8. Phase 2~6 新增领域对象

> Phase 1 的 14 个核心对象（§1~§7）保持不变。以下记录 Phase 2~6 新增的领域对象。

### 8.1 Phase 2：多品种组合

| # | 对象 | 职责 | 模块 |
|---|---|---|---|
| 15 | **MultiDataFeed** | 多标的数据馈送器，同步推进多个 DataFeed | `market` |
| 16 | **PortfolioStrategy** | 组合策略基类，on_bar 接收 dict[symbol, MarketData] | `strategy` |
| 17 | **SectorClassifier** | 行业分类（基于 akshare 行业数据） | `market` |

### 8.2 Phase 4：因子 + ML

| # | 对象 | 职责 | 模块 |
|---|---|---|---|
| 18 | **FactorABC** | 因子抽象基类：`compute(df) → Series` | `factor` |
| 19 | **FactorEngine** | 因子计算引擎：批量计算多个因子 | `factor` |
| 20 | **FactorStore** | 因子数据存储（Parquet） | `factor` |
| 21 | **FactorAnalyzer** | 因子分析（IC/IR/分层/相关性） | `factor.analysis` |
| 22 | **MLConfig** | ML 配置（模型类型/参数/特征） | `ml` |
| 23 | **CrossSectionalTrainer** | 截面训练器（LightGBM/XGBoost） | `ml` |
| 24 | **StockScore** | 股票打分结果（symbol + score） | `ml` |
| 25 | **MLScoringStrategy** | ML→Strategy 适配器 | `ml` |
| 26 | **ExperimentTracker** | MLflow 实验追踪封装 | `ml.tracking` |

### 8.3 Phase 5：多股轮动

| # | 对象 | 职责 | 模块 |
|---|---|---|---|
| 27 | **UniverseManager** | 股票池管理（HS300/ZZ500） | `market.universe` |
| 28 | **FactorPipeline** | 面板数据构建（多股 + 多因子 + close） | `factor` |
| 29 | **CrossSectionalEngine** | 多股截面轮动回测引擎 | `backtest` |
| 30 | **RotationResult** | 轮动回测结果（收益率/回撤/夏普/评级） | `backtest` |

### 8.4 Phase 6：Web 可视化

| # | 对象 | 职责 | 模块 |
|---|---|---|---|
| 31 | **WebApp** | FastAPI 应用主体 | `web` |
| 32 | **NavBuilder** | 统一导航栏生成 | `web` |

---

## 9. 产出总结

✅ 已完成：
1. 14 个核心领域对象定义（Phase 1）
2. 18 个新增领域对象（Phase 2~6，见 §8）
3. 静态关系图（谁认识谁）
4. 动态数据流图（一次 Bar 推进的 8 个步骤）
5. 每个对象的：职责 / 关键属性 / 关键方法 / 边界（不做什么）/ Phase 标记
6. 10 条关键业务规则
7. 与 Backtrader 的对比表
8. **Phase 1 业务规则决策（D1~D6）已全部确认 + 派生设计要点（§7.1）**

---

**文档版本：** v2.0
**最后更新：** 2026-06-04
**当前状态：** Phase 1~6 全部完成，32 个领域对象
