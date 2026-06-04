"""LiveBroker — 实盘 Broker Mock 实现。

接口与真实券商网关一致，内部用模拟撮合逻辑。
Phase 3 预留：后续接入真实券商 SDK 时只需替换此实现。

依赖约束（architecture §5）：
    broker 可依赖 commons + market + portfolio，不依赖其他业务模块。

使用方式::

    from qs.broker.live_broker import LiveBroker
    from qs.broker.fees import FeeModel
    from qs.broker.slippage import FixedSlippage

    broker = LiveBroker(
        slippage=FixedSlippage(rate=0.001),
        fees=FeeModel(commission_rate=0.0003, stamp_duty_rate=0.001),
    )
    trade = broker.submit(order, bar)
    broker.cancel(1)
    positions = broker.query_positions()
    balance = broker.query_balance()
"""

from __future__ import annotations

from qs.broker.broker import Broker
from qs.broker.fees import FeeModel
from qs.broker.order import Order, OrderStatus
from qs.broker.slippage import SlippageModel
from qs.commons.types import Symbol
from qs.market.types import MarketData
from qs.portfolio.position import Position
from qs.portfolio.trade import Trade

__all__ = ["LiveBroker"]


class LiveBroker(Broker):
    """实盘 Broker Mock：模拟撮合 + 订单管理 + 持仓/资金查询。

    与 PaperBroker 的区别：
    - 支持 cancel() 取消订单
    - 支持 query_positions() / query_balance() 查询
    - 维护内部持仓和资金状态
    - 后续接入真实券商时只需替换此类
    """

    def __init__(
        self,
        slippage: SlippageModel,
        fees: FeeModel,
        *,
        initial_cash: float = 100000.0,
    ) -> None:
        self._slippage = slippage
        self._fees = fees
        self._initial_cash = initial_cash
        self._cash = initial_cash
        self._positions: dict[Symbol, Position] = {}
        self._orders: dict[int, Order] = {}

    def submit(self, order: Order, bar: MarketData) -> Trade:
        """提交订单并返回成交回报。

        Args:
            order: 订单。
            bar: 当前行情。

        Returns:
            成交回报 Trade。
        """
        base_price = bar.close
        fill_price = self._slippage.apply(base_price, order.side)
        fee_result = self._fees.calculate(fill_price, order.quantity, order.side)

        # 更新内部资金
        if order.side == "buy":
            self._cash -= fill_price * order.quantity + fee_result.commission
        else:
            self._cash += (
                fill_price * order.quantity - fee_result.commission - fee_result.stamp_duty
            )

        # 更新内部持仓
        sym = order.symbol
        if sym not in self._positions:
            self._positions[sym] = Position(symbol=sym)
        trade = Trade(
            order_id=order.id,
            timestamp=order.timestamp,
            symbol=order.symbol,
            side=order.side,
            price=fill_price,
            quantity=order.quantity,
            commission=fee_result.commission,
            stamp_duty=fee_result.stamp_duty,
        )
        self._positions[sym].apply_trade(trade)

        # 记录为 FILLED
        filled_order = order.with_status(
            OrderStatus.FILLED,
            filled_quantity=order.quantity,
            filled_price=fill_price,
        )
        self._orders[order.id] = filled_order

        return trade

    def cancel(self, order_id: int) -> bool:
        """取消订单。

        Args:
            order_id: 订单 ID。

        Returns:
            True 表示取消成功，False 表示订单不存在或已成交。
        """
        order = self._orders.get(order_id)
        if order is None:
            return False
        if order.status == OrderStatus.FILLED:
            return False
        self._orders[order_id] = order.with_status(OrderStatus.CANCELLED)
        return True

    def query_positions(self) -> dict[Symbol, Position]:
        """查询当前持仓（返回副本）。"""
        return dict(self._positions)

    def query_balance(self) -> float:
        """查询可用资金。"""
        return self._cash
