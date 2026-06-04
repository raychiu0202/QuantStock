"""因子 CLI 命令 — qs factor compute / qs factor analyze。

依赖约束：execution 可依赖所有模块。
"""

from __future__ import annotations

import click

from qs.commons.types import Symbol

__all__ = ["factor"]


@click.group("factor")
def factor() -> None:
    """因子计算与分析。"""


@factor.command("compute")
@click.option("--symbol", required=True, help="标的代码")
@click.option("--timeframe", default="day", help="K 线周期（默认 day）")
@click.option("--output", "output_dir", default=None, type=click.Path(), help="输出目录")
def compute(symbol: str, timeframe: str, output_dir: str | None) -> None:
    """计算所有内置因子并保存。"""
    from pathlib import Path

    from qs.factor.builtin import BUILTIN_FACTORS
    from qs.factor.engine import FactorEngine
    from qs.factor.store import FactorStore
    from qs.storage.parquet_store import ParquetStore
    from qs.storage.paths import StoragePath

    sym = Symbol(symbol)
    paths = StoragePath()
    store = ParquetStore()

    # 加载原始数据
    raw_path = paths.raw_parquet(sym, timeframe)
    if not raw_path.exists():
        raise click.ClickException(f"数据不存在: {raw_path}，请先 qs download")

    click.echo(f"加载 {raw_path} ...")
    df = store.load(raw_path)

    # 计算所有因子
    engine = FactorEngine(BUILTIN_FACTORS)
    click.echo(f"计算 {len(BUILTIN_FACTORS)} 个因子 ...")
    result = engine.compute(df)

    # 保存
    base_dir = Path(output_dir) if output_dir else paths.factors_dir
    fs = FactorStore(base_dir)
    saved_path = fs.save(result, sym, timeframe)
    click.echo(f"因子计算完成，保存到 {saved_path}")
    click.echo(f"  因子列: {engine.factor_names}")


@factor.command("analyze")
@click.option("--symbol", required=True, help="标的代码")
@click.option("--timeframe", default="day", help="K 线周期（默认 day）")
@click.option("--output", "output_path", default=None, type=click.Path(), help="报告输出路径")
def analyze(symbol: str, timeframe: str, output_path: str | None) -> None:
    """分析因子有效性并生成报告。"""
    from pathlib import Path

    from qs.factor.analysis.correlation import FactorCorrelation
    from qs.factor.analysis.ic import ICAnalyzer
    from qs.factor.analysis.quantile import QuantileAnalyzer
    from qs.factor.analysis.report import FactorAnalysisReporter
    from qs.factor.store import FactorStore
    from qs.storage.paths import StoragePath

    sym = Symbol(symbol)
    paths = StoragePath()

    # 加载因子数据
    fs = FactorStore(paths.factors_dir)
    if not fs.exists(sym, timeframe):
        raise click.ClickException(f"因子数据不存在，请先运行 qs factor compute --symbol {symbol}")
    df = fs.load(sym, timeframe)

    click.echo(f"分析 {len(df.columns) - 1} 个因子 ...")

    # 识别因子列（排除 date 和 OHLCV）
    ohlcv_cols = {"date", "open", "high", "low", "close", "volume", "amount"}
    factor_cols = [c for c in df.columns if c not in ohlcv_cols]

    # IC 分析
    ic_analyzer = ICAnalyzer(forward_period=20)
    ic_results = []
    for col in factor_cols:
        if "close" not in df.columns:
            continue
        ic = ic_analyzer.analyze(df[col], df["close"])
        ic_results.append(ic)

    # 分层分析
    qa = QuantileAnalyzer(n_quantiles=5, forward_period=20)
    quantile_results = []
    for col in factor_cols:
        qr = qa.analyze(df[col], df["close"])
        quantile_results.append(qr)

    # 相关性分析
    fc = FactorCorrelation(threshold=0.7)
    factor_df = df[factor_cols].dropna()
    redundant = fc.find_redundant(factor_df) if len(factor_cols) > 1 else []

    # 生成报告
    reporter = FactorAnalysisReporter()
    out = Path(output_path) if output_path else paths.reports_dir / f"factor_{symbol}.html"
    reporter.generate_html(ic_results, quantile_results, redundant, out)

    click.echo(f"因子分析报告 → {out}")
    for ic in ic_results:
        click.echo(f"  {ic.factor_name:<25} IC={ic.mean:+.4f} IR={ic.ir:+.4f} 评级={ic.grade}")


@factor.command("analyze-cross")
@click.option(
    "--universe",
    "universe_name",
    default="hs300",
    help="股票池: hs300 / zz500（默认 hs300）",
)
@click.option("--symbols", default=None, help="自定义标的列表，逗号分隔（优先于 --universe）")
@click.option("--timeframe", default="day", help="K 线周期（默认 day）")
@click.option("--forward-period", default=20, type=int, help="前瞻收益窗口（默认 20）")
def analyze_cross(
    universe_name: str,
    symbols: str | None,
    timeframe: str,
    forward_period: int,
) -> None:
    """截面因子分析（多股截面 IC/分层）。"""
    from qs.factor.analysis.cross_sectional import CrossSectionalAnalyzer
    from qs.factor.pipeline import FactorPipeline
    from qs.factor.store import FactorStore
    from qs.market.universe import HS300, ZZ500
    from qs.storage.paths import StoragePath

    paths = StoragePath()
    fs = FactorStore(paths.factors_dir)

    # 确定标的列表
    if symbols:
        sym_list = [s.strip() for s in symbols.split(",")]
    else:
        universe_map = {"hs300": HS300, "zz500": ZZ500}
        factory = universe_map.get(universe_name)
        if factory is None:
            raise click.BadParameter(
                f"未知股票池: {universe_name}",
                param_hint="--universe",
            )
        uv = factory()
        sym_list = [str(s) for s in uv.symbols()]
        click.echo(f"股票池: {uv.name}，共 {len(sym_list)} 只")

    # 加载面板数据
    pipeline = FactorPipeline(fs)
    panel = pipeline.load_panel(sym_list, timeframe, forward_period=forward_period)

    if panel.n_rows == 0:
        raise click.ClickException("无有效因子数据，请先对目标标的运行 qs factor compute")

    click.echo(f"面板数据: {panel.n_symbols} 只股票, {panel.n_dates} 个日期, {panel.n_rows} 行")

    # 截面 IC 分析
    analyzer = CrossSectionalAnalyzer(min_stocks=min(10, panel.n_symbols))
    results = analyzer.analyze_all(panel.df, panel.factor_names)

    click.echo(f"\n截面因子分析结果（前 {len(results)} 个因子）:")
    click.echo(f"{'因子':<25} {'IC均值':>8} {'IR':>8} {'胜率':>6} {'截面数':>6} {'评级':>4}")
    click.echo("-" * 65)
    for r in results:
        click.echo(
            f"{r.factor_name:<25} {r.ic_mean:>+8.4f} {r.ir:>+8.4f} "
            f"{r.win_rate:>5.1f}% {r.n_periods:>6} {r.grade:>4}"
        )
