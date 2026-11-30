# 实战信号服务 Spec

> 模块：`qs/signal/`（新模块）
> 依赖：commons + market + strategy + risk + storage + factor + ml
> 不依赖：backtest + broker + execution + reporting + web + simulation
> 文件预算：3 个文件，约 400 行生产代码 + 350 行测试

---

## 1. 目标

为用户提供"今天该做什么"的实战信号服务。不是回测，不是研究——是每天跑一次、告诉用户具体操作建议的模块。

核心场景：

```
$ qs signal daily

📊 实战信号 — 2026-06-06

大盘状态: → 震荡（MA60 斜率 -0.3%, MA120 +0.1%）
建议仓位: 30%（震荡市降低仓位）

🔴 卖出信号:
  600519 贵州茅台  跌破移动止损线（最高 1850 → 当前 1780，回撤 3.8%）
  → 建议：明日开盘卖出全部持仓

🟢 买入信号:
  000858 五粮液    ML 评分排名 #3（得分 0.72），趋势向上，成交量放大
  → 建议：以开盘价买入，仓位 15%（ATR 仓位管理），止损设在 120.50

📋 持仓监控:
  601318 中国平安  盈利 +8.2%  止损线: 48.50  当前: 52.30  ✅ 安全
  000001 平安银行  盈利 -2.1%  止损线: 11.80  当前: 11.95  ⚠️ 接近止损线

💾 信号已保存到: data/signals/2026-06-06.json
```

---

## 2. 输入

| 输入 | 来源 | 说明 |
|------|------|------|
| 用户持仓 | `signal/portfolio.json`（用户手动维护的持仓文件） | 持仓股代码、买入价、买入日期、数量 |
| 大盘数据 | BaoStock 实时拉取 | 指数日线（000300 沪深300） |
| 个股数据 | 本地 Parquet + BaoStock 增量 | 已下载的 K 线数据 |
| 因子数据 | `factor/` 模块计算 | ML 评分所需的因子值 |
| ML 模型 | `ml/` 模块训练好的模型 | 预训练模型或自动训练 |
| 止损配置 | `signal/config.json` | 止损比例、仓位比例等用户配置 |

---

## 3. 输出

### 3.1 标准输出（终端）

结构化的文字报告，包含：
- 大盘状态 + 操作建议
- 买入信号列表（含理由、建议仓位、止损价）
- 卖出信号列表（含理由）
- 持仓监控状态

### 3.2 JSON 文件

`data/signals/YYYY-MM-DD.json`，结构：

```json
{
  "date": "2026-06-06",
  "market_regime": "ranging",
  "suggested_position_pct": 0.3,
  "buy_signals": [
    {
      "symbol": "000858",
      "name": "五粮液",
      "score": 0.72,
      "rank": 3,
      "reason": "ML评分排名#3，趋势向上，量能放大",
      "suggested_quantity": 300,
      "suggested_price": 128.50,
      "stop_loss_price": 120.50,
      "position_pct": 0.15
    }
  ],
  "sell_signals": [
    {
      "symbol": "600519",
      "name": "贵州茅台",
      "reason": "跌破移动止损线（最高1850→当前1780，回撤3.8%）",
      "quantity": 100,
      "current_price": 1780.0,
      "entry_price": 1800.0,
      "pnl_pct": -0.011
    }
  ],
  "holdings_status": [
    {
      "symbol": "601318",
      "name": "中国平安",
      "entry_price": 48.30,
      "current_price": 52.30,
      "pnl_pct": 0.082,
      "stop_loss_price": 48.50,
      "status": "safe"
    }
  ]
}
```

### 3.3 CLI 命令

```bash
# 每日信号（主命令）
qs signal daily

# 查看当前持仓状态
qs signal portfolio

# 添加持仓
qs signal add --symbol 600519 --price 1800 --quantity 100 --date 2026-05-15

# 移除持仓
qs signal remove --symbol 600519

# 查看历史信号
qs signal history --days 7
```

---

## 4. 约束

### 4.1 依赖规则

signal 模块可依赖：
- `qs/commons` — 类型、日志
- `qs/market` — 数据加载、大盘择时
- `qs/strategy` — 策略执行（用策略的 on_bar 跑最近 N 天数据获取信号）
- `qs/risk` — 止损止盈检查、仓位管理
- `qs/storage` — 数据路径
- `qs/factor` — 因子计算（用于 ML 评分）
- `qs/ml` — ML 预测

signal 模块**不可**依赖：
- `qs/backtest` — 不是回测
- `qs/broker` — 不执行交易
- `qs/execution` — 不用 BacktestRunner
- `qs/reporting` — 不出 HTML 报告
- `qs/web` — 不需要 Web
- `qs/simulation` — 不是模拟盘

需要在 `pyproject.toml` 的 `[tool.importlinter]` 中新增合约。

### 4.2 代码规范

- 单文件 ≤ 400 行
- 单函数 ≤ 50 行
- mypy strict
- 全部有 docstring

### 4.3 数据目录

```
data/signals/          ← 信号 JSON 文件（git ignore）
signal/config.json     ← 用户配置（git ignore）
signal/portfolio.json  ← 用户持仓（git ignore）
```

---

## 5. 模块内部结构

```
qs/signal/
├── __init__.py           # 对外暴露 SignalService
├── service.py            # SignalService 主类（~200行）
├── portfolio.py          # 用户持仓管理（~80行）
└── types.py              # 数据类型定义（~60行）
```

### 5.1 `types.py`

```python
@dataclass(frozen=True)
class BuySignal:
    symbol: str
    name: str
    score: float
    rank: int
    reason: str
    suggested_quantity: int
    suggested_price: float
    stop_loss_price: float
    position_pct: float

@dataclass(frozen=True)
class SellSignal:
    symbol: str
    name: str
    reason: str
    quantity: int
    current_price: float
    entry_price: float
    pnl_pct: float

@dataclass(frozen=True)
class HoldingStatus:
    symbol: str
    name: str
    entry_price: float
    current_price: float
    pnl_pct: float
    stop_loss_price: float
    status: str  # "safe" / "warning" / "danger"

@dataclass(frozen=True)
class DailySignalReport:
    date: str
    market_regime: str
    suggested_position_pct: float
    buy_signals: list[BuySignal]
    sell_signals: list[SellSignal]
    holdings_status: list[HoldingStatus]
```

### 5.2 `portfolio.py`

```python
class PortfolioManager:
    """用户持仓管理——读写 signal/portfolio.json。"""

    def load() -> list[Holding]
    def add(symbol, price, quantity, date) -> None
    def remove(symbol) -> None
    def save(holdings) -> None
```

### 5.3 `service.py`

```python
class SignalService:
    """每日实战信号服务。"""

    def __init__(self, config_path: Path | None = None)

    def daily(self) -> DailySignalReport
    # 内部流程：
    #   1. 读取用户持仓（portfolio.json）
    #   2. 拉取大盘数据 → 判断市场状态（market_regime）
    #   3. 对持仓逐只检查止损止盈（StopLossManager）
    #   4. 用 ML 模型对全市场打分，选出 Top-N（CrossSectionalTrainer）
    #   5. 综合输出 DailySignalReport
    #   6. 保存 JSON 到 data/signals/
```

### 5.4 CLI 命令注册

在 `qs/execution/cli/signal_cmd.py`（约 120 行）中注册，由 main.py 调用 `register_signal_commands(cli)`。

---

## 6. 核心流程详解

### `SignalService.daily()` 的 5 步流程

**Step 1：读取持仓**

从 `signal/portfolio.json` 读取用户当前持仓。文件不存在或为空则表示空仓。

**Step 2：判断大盘状态**

```python
from qs.market.market_regime import detect_regime

# 拉取沪深300近期日线
index_data = _fetch_index_data("000300")
regime_result = detect_regime(index_data["close"])

# 根据状态映射建议仓位
position_map = {
    "bullish": 0.8,
    "ranging": 0.3,
    "bearish": 0.0,
}
```

**Step 3：持仓止损止盈检查**

```python
from qs.risk.stop_loss import StopLossManager, StopLossConfig

manager = StopLossManager(StopLossConfig(...))
for holding in holdings:
    manager.on_buy(holding.symbol, holding.entry_price, holding.quantity)
    trigger = manager.check(holding.symbol, current_high, current_low)
    if trigger:
        → 加入 sell_signals
    else:
        → 加入 holdings_status（含止损线距离）
```

**Step 4：ML 选股（仅牛市/震荡市且有资金时）**

```python
if regime != "bearish" and has_available_capital:
    from qs.ml.cross_sectional_trainer import CrossSectionalTrainer
    # 用已有因子数据 + 预训练模型打分
    scores = trainer.score(panel_df, top_n=n_stocks)
    → 过滤掉已持有的 → 加入 buy_signals
```

如果无预训练模型或无因子数据，跳过此步（降级为仅持仓监控模式）。

**Step 5：输出报告**

- 终端格式化输出
- JSON 保存到 `data/signals/YYYY-MM-DD.json`

---

## 7. 用户配置文件

`signal/config.json`（首次运行自动创建默认值）：

```json
{
  "universe": "hs300",
  "n_stocks": 5,
  "stop_loss_pct": 0.05,
  "trailing_stop_pct": 0.03,
  "take_profit_pct": 0.15,
  "position_sizing_method": "fixed_pct",
  "fixed_position_pct": 0.15,
  "total_position_limit": 0.8,
  "model_type": "lightgbm",
  "index_code": "000300"
}
```

---

## 8. 边界条件

| 场景 | 处理 |
|------|------|
| 无持仓文件 | 空仓模式，只输出买入建议 |
| 无因子数据 | 降级模式：跳过 ML 选股，只做持仓监控 |
| 无 ML 模型 | 降级模式：跳过 ML 选股 |
| 大盘数据拉取失败 | 使用本地缓存，若无则报错退出 |
| 熊市 | 建议仓位 0%，只输出卖出信号和持仓监控 |
| 所有持仓已触发止损 | 全部列入卖出信号，不推荐新买入 |
| 数据目录不存在 | 自动创建 `data/signals/` 和 `signal/` |

---

## 9. 验收标准

| # | 标准 | 验证方式 |
|---|------|---------|
| 1 | `qs signal daily` 能输出结构化信号报告 | 手动运行，检查输出格式 |
| 2 | `qs signal add/remove` 能管理持仓 | 添加→查看→删除→确认清空 |
| 3 | 空仓模式下只输出买入建议 | 删除 portfolio.json 后运行 |
| 4 | 熊市下建议仓位 0%，不推荐买入 | mock 大盘数据为下跌趋势 |
| 5 | 止损触发时出现在卖出信号中 | 设置一个已触发止损的持仓 |
| 6 | JSON 文件正确保存 | 检查 data/signals/ 下的文件结构 |
| 7 | import-linter 合约通过 | 新增 signal 合约，lint-imports 通过 |
| 8 | mypy strict 通过 | 所有新文件类型完整 |
| 9 | 单元测试覆盖 ≥ 85% | pytest --cov=qs/signal |
| 10 | 降级模式（无因子/无模型）正常工作 | 不加载模型运行 |

---

## 10. 测试文件

```
tests/unit/signal/
├── __init__.py
├── test_service.py       # SignalService 核心逻辑测试（~150行）
├── test_portfolio.py     # PortfolioManager CRUD 测试（~80行）
└── test_types.py         # 数据类型测试（~30行）
```

测试策略：
- 大盘数据：mock `detect_regime()` 返回预设状态
- 持仓：用 `tmp_path` fixture 创建临时 portfolio.json
- ML 评分：mock `CrossSectionalTrainer.score()` 返回预设结果
- 止损检查：构造已知触发/不触发的持仓数据

---

## 11. 不做什么

- ❌ 不做自动交易执行（只给建议，不替用户下单）
- ❌ 不做实时推送（后续 Phase 9+ 考虑）
- ❌ 不做短信/微信通知（后续 Phase 9+ 考虑）
- ❌ 不做多策略组合信号（只选最优策略）
- ❌ 不做 Web 页面（后续）

---

**Spec 版本：** v1.0
**预估工期：** 1 Sprint（5~7 个 Task）
