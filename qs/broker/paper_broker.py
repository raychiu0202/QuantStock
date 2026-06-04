"""PaperBroker — 模拟盘撮合器。

用实时行情价格模拟撮合，产出与 SimulatedBroker 相同的 Trade。
Phase 3 为后续扩展（部分成交、延时成交）预留接口。

依赖约束（architecture §5）：
    broker 可依赖 commons + market + portfolio，不依赖其他业务模块。

使用方式::

    from qs.broker.paper_broker import PaperBroker
    from qs.broker.fees import FeeModel
    from qs.broker.slippage import FixedSlippage

    broker = PaperBroker(
        slippage=FixedSlippage(rate=0.001),
        fees=FeeModel(commission_rate=0.0003, stamp_duty_rate=0.001),
    )
    trade = broker.submit(order, bar)
"""

from __future__ import annotations

from qs.broker.broker import Broker
from qs.broker.fees import FeeModel
from qs.broker.order import Order, OrderStatus
from qs.broker.slippage import SlippageModel
from qs.market.types import MarketData
from qs.portfolio.trade import Trade

__all__ = ["PaperBroker"]


class PaperBroker(Broker):
    """模拟盘撮合器：用实时行情价格模拟成交。

    与 SimulatedBroker 的区别：
    - 接口相同，但语义为"模拟盘"而非"回测模拟"
    - 预留部分成交、延时成交等扩展点
    - submit() 同时更新 Order 状态为 FILLED
    """

    def __init__(self, slippage: SlippageModel, fees: FeeModel) -> None:
        self._slippage = slippage
        self._fees = fees
        self._order_history: list[Order] = []

    def submit(self, order: Order, bar: MarketData) -> Trade:
        """用实时行情价格撮合。

        Args:
            order: 订单。
            bar: 当前实时行情。

        Returns:
            成交回报 Trade。
        """
        base_price = bar.close
        fill_price = self._slippage.apply(base_price, order.side)
        fee_result = self._fees.calculate(fill_price, order.quantity, order.side)

        # 记录已成交订单
        filled_order = order.with_status(
            OrderStatus.FILLED,
            filled_quantity=order.quantity,
            filled_price=fill_price,
        )
        self._order_history.append(filled_order)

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

    @property
    def order_history(self) -> list[Order]:
        """已成交订单历史。"""
        return list(self._order_history)
