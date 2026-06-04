"""内置因子注册表。"""

from qs.factor.builtin.fundamental_proxy import LiquidityFactor, PriceLevelFactor
from qs.factor.builtin.momentum import MomentumFactor
from qs.factor.builtin.reversal import ReversalFactor
from qs.factor.builtin.technical import BollingerPositionFactor, ROCFactor, RSIFactor
from qs.factor.builtin.volatility import ATRRatioFactor, HistVolatilityFactor
from qs.factor.builtin.volume_price import (
    TurnoverProxyFactor,
    VolumePriceDivergenceFactor,
    VolumeRatioFactor,
)

__all__ = [
    "BUILTIN_FACTORS",
    "ATRRatioFactor",
    "BollingerPositionFactor",
    "HistVolatilityFactor",
    "LiquidityFactor",
    "MomentumFactor",
    "PriceLevelFactor",
    "ROCFactor",
    "RSIFactor",
    "ReversalFactor",
    "TurnoverProxyFactor",
    "VolumePriceDivergenceFactor",
    "VolumeRatioFactor",
]

# 14 个预定义因子实例
BUILTIN_FACTORS = [
    # 动量 (3)
    MomentumFactor(period=20),  # momentum_20d (1M)
    MomentumFactor(period=60),  # momentum_60d (3M)
    MomentumFactor(period=120),  # momentum_120d (6M)
    # 反转 (1)
    ReversalFactor(period=5),  # reversal_5d
    # 波动率 (2)
    HistVolatilityFactor(period=20),  # hist_volatility_20d
    ATRRatioFactor(period=14),  # atr_ratio_14d
    # 量价 (3)
    VolumeRatioFactor(period=20),  # volume_ratio_20d
    TurnoverProxyFactor(period=20),  # turnover_proxy_20d
    VolumePriceDivergenceFactor(period=10),  # vol_price_divergence_10d
    # 技术 (3)
    RSIFactor(period=14),  # rsi_14d
    BollingerPositionFactor(period=20),  # boll_pos_20d
    ROCFactor(period=12),  # roc_12d
    # 基本面代理 (2)
    LiquidityFactor(period=20),  # liquidity_20d
    PriceLevelFactor(period=120),  # price_level_120d
]
