# qs — A 股量化交易系统

个人 A 股量化交易系统。支持数据管理、因子分析、ML 选股、轮动回测和 Web 可视化界面。

## 安装

```bash
# 克隆项目
git clone <repo-url> && cd quantitative

# 使用 uv 安装（推荐）
uv sync

# 安装 pre-commit hooks
pre-commit install
```

要求：Python 3.11~3.14，uv 包管理器

## 快速开始

### CLI 方式

```bash
# 1. 下载单股日线数据
qs download --symbol 600519 --start 2020-01-01 --end 2025-12-31

# 2. 运行双均线策略回测
qs run-backtest --symbol 600519 --start 2020-01-01 --end 2025-12-31 --fast 5 --slow 20

# 3. 计算因子
qs factor compute --symbol 600519

# 4. 因子分析（IC 评级）
qs factor analyze --symbol 600519

# 5. ML 训练
qs ml train --symbol 600519 --model lightgbm

# 6. 批量下载沪深300
qs batch-download --universe hs300 --start 2020-01-01 --end 2025-12-31
```

### Web 界面方式

```bash
# 启动 Web 服务
uv run uvicorn qs.web.app:app --port 8000 --reload

# 浏览器打开 http://localhost:8000
```

Web 界面提供完整的数据管理、回测、因子分析、ML 训练和轮动回测功能。

## 目录结构

```
qs/
├── backtest/          # 回测引擎（单股 + 截面 + Walk-forward）
├── broker/            # 撮合器 + 滑点 + 手续费
├── commons/           # 基础设施（时钟、日志、配置、类型）
├── execution/         # CLI + BacktestRunner + 优化器
├── factor/            # 因子计算 + IC 分析 + 存储
├── market/            # 行情数据 + akshare/BaoStock 下载 + 批量加载
├── ml/                # ML 选股（LightGBM/XGBoost）+ 数据集构建
├── portfolio/         # 持仓 + 账户 + Trade + 权重分配
├── reporting/         # CSV + QuantStats HTML 报告
├── risk/              # 风控规则
├── simulation/        # 模拟盘
├── storage/           # Parquet 存储 + 路径约定 + 数据校验
├── strategy/          # 策略基类 + 指标（EMA/SMA/RSI）+ ML 评分策略
└── web/               # FastAPI Web 界面（数据/因子/ML/轮动回测/行情）
```

## 技术栈

- **数据源**: akshare（主）+ BaoStock（备用）
- **存储**: Parquet（pyarrow）
- **回测引擎**: 自研事件驱动 + 截面轮动
- **因子**: 14 个 A 股因子（动量/波动/量价/技术指标）
- **ML**: LightGBM + XGBoost + scikit-learn
- **实验管理**: MLflow
- **Web 界面**: FastAPI + uvicorn
- **报告**: QuantStats（HTML）+ CSV
- **CLI**: Click
- **代码质量**: ruff + mypy (strict) + pre-commit + import-linter

## 测试

```bash
# 跑全部测试（906 个测试）
uv run pytest

# 跑单元测试
uv run pytest tests/unit/

# 查看覆盖率
uv run pytest --cov=qs --cov-report=term-missing
```

## License

Proprietary
