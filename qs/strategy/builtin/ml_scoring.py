"""MLScoringStrategy — ML 模型打分策略适配器。

将 ML 模型的预测分数转换为交易信号：
- score > buy_threshold → buy
- score < sell_threshold → sell

这是 ml → strategy 管道的唯一连接点。

依赖约束（architecture §5）：
    strategy 的 ml_scoring 子模块是唯一允许引用 qs.ml 的地方。
"""

from __future__ import annotations

from pathlib import Path

from qs.market.types import MarketData
from qs.ml.predictor import MLPredictor
from qs.ml.types import ModelType
from qs.strategy.base import Strategy

__all__ = ["MLScoringStrategy"]


class MLScoringStrategy(Strategy):
    """ML 打分策略。

    使用预训练的 ML 模型对每根 bar 打分，根据阈值产生信号。

    使用方式::

        strat = MLScoringStrategy(
            model_path=Path("model.lgb"),
            model_type=ModelType.LIGHTGBM,
            feature_cols=["momentum_20d", "rsi_14d"],
            buy_threshold=0.02,
            sell_threshold=-0.02,
        )

    Args:
        model_path:      模型文件路径。
        model_type:      模型类型。
        feature_cols:    特征列名列表。
        buy_threshold:   买入阈值（score > 此值时买入）。
        sell_threshold:  卖出阈值（score < 此值时卖出）。
    """

    def __init__(
        self,
        model_path: Path,
        model_type: ModelType = ModelType.LIGHTGBM,
        feature_cols: list[str] | None = None,
        buy_threshold: float = 0.02,
        sell_threshold: float = -0.02,
    ) -> None:
        super().__init__()
        self._model_path = model_path
        self._model_type = model_type
        self._feature_cols = feature_cols or []
        self._buy_threshold = buy_threshold
        self._sell_threshold = sell_threshold
        self._predictor: MLPredictor | None = None
        self._bar_buffer: list[dict[str, float]] = []
        self._bar_count = 0

    def on_start(self) -> None:
        """加载模型。"""
        self._predictor = MLPredictor(
            model_type=self._model_type,
            feature_cols=self._feature_cols,
        )
        self._predictor.load(self._model_path)

    def on_bar(self, bar: MarketData) -> None:
        """每根 bar 到达时，收集数据并在有足够特征时打分。"""
        if self._predictor is None:
            return

        # 从 bar 中提取特征值（如果 bar 带有额外属性）
        # 实际场景中，因子值会从 FactorEngine 预计算好传入
        # 这里简化处理：假设通过某种方式获取当前因子值
        self._bar_count += 1

        # 模型打分逻辑由外部通过 set_current_score 注入
        # 或者策略自身维护因子计算（此处用简化接口）
        score = self._get_current_score()
        if score is None:
            return

        if score > self._buy_threshold:
            self.buy(f"ML score={score:.4f} > {self._buy_threshold}")
        elif score < self._sell_threshold:
            self.sell(f"ML score={score:.4f} < {self._sell_threshold}")

    def _get_current_score(self) -> float | None:
        """获取当前 ML 打分。

        子类可覆盖此方法实现自定义的特征获取和打分逻辑。
        默认返回 None（需要子类实现或外部注入）。
        """
        return getattr(self, "_current_score", None)

    def set_current_score(self, score: float) -> None:
        """外部注入当前分数（用于测试或因子引擎联动）。"""
        self._current_score = score
