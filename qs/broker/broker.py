"""T3.2.3: Broker 抽象 + SimulatedBroker。

SimulatedBroker 用收盘价撮合（D2: 全量成交），含滑点和费用。

依赖约束（architecture §5）：
    broker 可依赖 commons + market + portfolio，不依赖其他业务模块。
"""

from __future__ import annotations

from abc import ABC, abstractmethod

from qs.broker.fees import FeeModel
from qs.broker.order import Order
from qs.broker.slippage import SlippageModel
from qs.market.types import MarketData
from qs.portfolio.trade import Trade

__all__ = ["Broker", "SimulatedBroker"]


class Broker(ABC):
    """撮合器抽象基类。"""

    @abstractmethod
    def submit(self, order: Order, bar: MarketData) -> Trade:
        """提交订单并返回成交回报。"""


class SimulatedBroker(Broker):
    """模拟撮合器：用收盘价成交，含滑点和费用。

    使用方式::

        broker = SimulatedBroker(slippage=FixedSlippage(), fees=FeeModel())
        trade = broker.submit(order, bar)
    """

    def __init__(self, slippage: SlippageModel, fees: FeeModel) -> None:
        self._slippage = slippage
        self._fees = fees

    def submit(self, order: Order, bar: MarketData) -> Trade:
        """用收盘价撮合（D2: 全量成交）。

        Args:
            order: 订单。
            bar: 当前 K 线（取 close 作为基准价）。

        Returns:
            成交回报 Trade。
        """
        # 基准价 = 收盘价
        base_price = bar.close

        # 应用滑点
        fill_price = self._slippage.apply(base_price, order.side)

        # 计算费用
        fee_result = self._fees.calculate(fill_price, order.quantity, order.side)

        return Trade(
            order_id=order.id,
            timestamp=order.timestamp,
            symbol=order.symbol,
            side=order.side,
            price=fill_price,
            quantity=order.quantity,
            commission=fee_result.commission,
            stamp_duty=fee_result.stamp_duty,
        )
