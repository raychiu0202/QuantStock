"""权重分配方案 — 等权 / 反波动率 / 风险平价。

三种经典权重分配策略，输入价格序列，输出归一化权重。

依赖约束（architecture §5）：
    portfolio 可依赖 commons + market，不依赖其他业务模块。

使用方式::

    from qs.portfolio.weights import equal_weight, inverse_volatility, risk_parity

    # 等权
    w = equal_weight([sym_a, sym_b, sym_c])  # {sym: 0.333...}

    # 反波动率
    w = inverse_volatility({sym_a: prices_a, sym_b: prices_b})

    # 风险平价（等风险贡献）
    w = risk_parity({sym_a: prices_a, sym_b: prices_b, sym_c: prices_c})
"""

from __future__ import annotations

from qs.commons.types import Symbol

__all__ = ["equal_weight", "inverse_volatility", "risk_parity"]


def _daily_returns(prices: list[float]) -> list[float]:
    """将价格序列转为日收益率。"""
    if len(prices) < 2:
        return []
    return [(prices[i] / prices[i - 1] - 1) for i in range(1, len(prices))]


def _mean(values: list[float]) -> float:
    if not values:
        return 0.0
    return sum(values) / len(values)


def _std(values: list[float]) -> float:
    if len(values) < 2:
        return 0.0
    m = _mean(values)
    return float((sum((v - m) ** 2 for v in values) / len(values)) ** 0.5)


def equal_weight(symbols: list[Symbol]) -> dict[Symbol, float]:
    """等权分配 — 每个品种获得 1/N 权重。

    Args:
        symbols: 品种列表。

    Returns:
        品种 → 权重（总和 1.0）。
    """
    if not symbols:
        return {}
    n = len(symbols)
    return {sym: 1.0 / n for sym in symbols}


def inverse_volatility(prices: dict[Symbol, list[float]]) -> dict[Symbol, float]:
    """反波动率加权 — 波动率越低，权重越高。

    每个品种的权重与其年化波动率的倒数成正比。
    适合「低波动优先」的保守型配置。

    Args:
        prices: 每个品种的价格序列。

    Returns:
        品种 → 归一化权重（总和 1.0）。
    """
    if not prices:
        return {}

    syms = sorted(prices.keys())
    if len(syms) == 1:
        return {syms[0]: 1.0}

    # 计算各品种年化波动率
    volatilities: dict[Symbol, float] = {}
    for sym in syms:
        rets = _daily_returns(prices[sym])
        daily_std = _std(rets)
        # 年化（乘 √245）
        volatilities[sym] = daily_std * (245**0.5) if daily_std > 0 else 1e-10

    # 反波动率权重
    inv_vols = {sym: 1.0 / volatilities[sym] for sym in syms}
    total = sum(inv_vols.values())
    if total == 0:
        return equal_weight(syms)

    return {sym: inv_vols[sym] / total for sym in syms}


def risk_parity(prices: dict[Symbol, list[float]]) -> dict[Symbol, float]:
    """风险平价 — 每个品种对组合风险的贡献相等。

    通过迭代法求解：每个品种的风险贡献（边际风险贡献 × 权重）相等。
    这是最经典的组合优化方法之一（Bridgewater All Weather 的核心思想）。

    算法步骤：
    1. 计算协方差矩阵
    2. 初始化等权
    3. 迭代调整权重直到各品种风险贡献收敛到 1/N
    4. 归一化

    Args:
        prices: 每个品种的价格序列。

    Returns:
        品种 → 归一化权重（总和 1.0）。
    """
    if not prices:
        return {}

    syms = sorted(prices.keys())
    n = len(syms)
    if n == 1:
        return {syms[0]: 1.0}

    # 计算日收益率
    rets = {sym: _daily_returns(prices[sym]) for sym in syms}

    # 对齐长度
    min_len = min(len(r) for r in rets.values())
    if min_len < 2:
        return equal_weight(syms)
    rets = {sym: rets[sym][:min_len] for sym in syms}

    # 计算协方差矩阵
    means = {sym: _mean(rets[sym]) for sym in syms}
    cov = _covariance_matrix(rets, syms, min_len, means)

    # 迭代求解风险平价
    w = _solve_risk_parity(cov, n)
    return {syms[i]: w[i] for i in range(n)}


def _covariance_matrix(
    rets: dict[Symbol, list[float]],
    syms: list[Symbol],
    length: int,
    means: dict[Symbol, float],
) -> list[list[float]]:
    """计算协方差矩阵。"""
    n = len(syms)
    cov = [[0.0] * n for _ in range(n)]
    for i in range(n):
        for j in range(i, n):
            ra = rets[syms[i]]
            rb = rets[syms[j]]
            val = (
                sum((ra[k] - means[syms[i]]) * (rb[k] - means[syms[j]]) for k in range(length))
                / length
            )
            cov[i][j] = val
            cov[j][i] = val
    return cov


def _solve_risk_parity(cov: list[list[float]], n: int, max_iter: int = 500) -> list[float]:
    """Spinu (2013) 方法求解风险平价权重。

    求解凸优化问题：
        min  (1/2) y^T Σ y - (1/N) Σ ln(y_i)
    其中 y > 0，最优点满足 y_i * (Σy)_i = 1/N（等风险贡献）。
    权重 w = y / Σy。

    使用梯度下降 + 对数变换确保正定性：
        y_i = exp(z_i)
        ∂F/∂z_i = y_i * (Σy)_i - 1/N
    """
    import math

    budget = 1.0 / n

    # 初始化：逆波动率（接近风险平价的近似解）
    z = [0.0] * n
    for i in range(n):
        if cov[i][i] > 0:
            z[i] = -0.5 * math.log(cov[i][i])
        else:
            z[i] = 0.0

    # 学习率
    lr = 0.01

    for _ in range(max_iter):
        # y = exp(z)
        y = [math.exp(zi) for zi in z]

        # Σy
        sigma_y = [sum(cov[i][j] * y[j] for j in range(n)) for i in range(n)]

        # 梯度：∂F/∂z_i = y_i * (Σy)_i - budget
        grad = [y[i] * sigma_y[i] - budget for i in range(n)]

        # 检查收敛
        grad_norm = max(abs(g) for g in grad)
        if grad_norm < 1e-8:
            break

        # 自适应学习率（确保不越界）
        step = lr
        for i in range(n):
            if grad[i] != 0:
                max_step = 0.5 * abs(y[i] * sigma_y[i]) / abs(grad[i])
                step = min(step, max_step)

        step = max(step, 1e-10)

        # 梯度下降
        z = [z[i] - step * grad[i] for i in range(n)]

    # y → w（归一化）
    y = [math.exp(zi) for zi in z]
    total = sum(y)
    return [yi / total for yi in y]
