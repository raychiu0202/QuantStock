# qs — A 股量化回测系统

个人 A 股量化交易系统（Phase 1：单品种研究）。支持日/周线数据下载、策略编写、回测运行和 HTML 报告生成。

## 安装

```bash
# 克隆项目
git clone <repo-url> && cd quantitative

# 创建虚拟环境
python -m venv .venv
source .venv/bin/activate  # Windows: .venv\Scripts\activate

# 安装依赖（含开发工具）
pip install -e ".[dev]"

# 安装 pre-commit hooks
pre-commit install
```

要求：Python 3.11~3.14

## 快速开始

```bash
# 1. 下载沪深 300 ETF 日线数据
qs download --symbol 510300 --start 2020-01-01 --end 2024-12-31

# 2. 运行双均线策略回测
qs run-backtest --symbol 510300 --start 2020-01-01 --end 2024-12-31 --fast 5 --slow 20

# 3. 打开报告
open data/reports/510300_2020-01-01_2024-12-31/report.html
```

## 在 Python 中使用

```python
from qs.execution.runner import BacktestRunner
from qs.strategy.builtin.ma_cross import MACrossStrategy

result = (
    BacktestRunner("510300", "2024-01-01", "2024-12-31")
    .strategy(MACrossStrategy(fast_period=5, slow_period=20))
    .cash(100000.0)
    .run(feed)
)

print(f"回测完成：{result.bars_processed} 根 bar")
print(f"最终权益：{result.portfolio.current_equity:.2f}")
```

## 目录结构

```
qs/
├── backtest/       # 回测引擎
├── broker/         # 撮合器 + 滑点 + 手续费
├── commons/        # 基础设施（时钟、日志、配置、类型）
├── execution/      # CLI + BacktestRunner
├── market/         # 行情数据 + akshare 下载
├── portfolio/      # 持仓 + 账户 + Trade
├── reporting/      # CSV + QuantStats HTML 报告
├── risk/           # 风控规则
├── storage/        # Parquet 存储 + 路径约定
└── strategy/       # 策略基类 + 指标 + 双均线示例
```

## 技术栈

- **数据源**: akshare（A 股免费行情）
- **存储**: Parquet（pyarrow）
- **回测引擎**: 自研事件驱动
- **报告**: QuantStats（HTML）+ CSV
- **CLI**: Click
- **代码质量**: ruff + mypy (strict) + pre-commit

## 测试

```bash
# 跑全部测试
pytest

# 跑单元测试
pytest tests/unit/

# 跑集成测试
pytest tests/integration/

# 查看覆盖率
pytest --cov=qs --cov-report=term-missing
```

## License

Proprietary
