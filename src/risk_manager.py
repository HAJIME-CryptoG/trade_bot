"""
Risk Management Module
Handles stop-loss, take-profit, position sizing, and daily loss limits.
"""

import logging
from dataclasses import dataclass, field
from datetime import date
from typing import Optional

logger = logging.getLogger(__name__)


@dataclass
class Position:
    symbol: str
    side: str          # BUY or SELL
    entry_price: float
    quantity: float
    order_id: Optional[int] = None
    stop_loss: Optional[float] = None
    take_profit: Optional[float] = None

    @property
    def value(self) -> float:
        return self.entry_price * self.quantity

    def pnl(self, current_price: float) -> float:
        if self.side == "BUY":
            return (current_price - self.entry_price) * self.quantity
        return (self.entry_price - current_price) * self.quantity

    def pnl_percent(self, current_price: float) -> float:
        return self.pnl(current_price) / self.value * 100


@dataclass
class RiskManager:
    stop_loss_pct: float = 2.0
    take_profit_pct: float = 3.0
    max_daily_loss: float = 50.0
    max_open_orders: int = 3

    _daily_loss: float = field(default=0.0, init=False)
    _last_reset_date: date = field(default_factory=date.today, init=False)
    _positions: dict = field(default_factory=dict, init=False)

    def _reset_daily_if_needed(self):
        today = date.today()
        if today != self._last_reset_date:
            logger.info(f"Daily reset. Previous daily loss: {self._daily_loss:.2f} USDT")
            self._daily_loss = 0.0
            self._last_reset_date = today

    def can_open_position(self) -> tuple[bool, str]:
        """Check if a new position can be opened."""
        self._reset_daily_if_needed()

        if self._daily_loss >= self.max_daily_loss:
            return False, f"Daily loss limit reached: {self._daily_loss:.2f}/{self.max_daily_loss:.2f} USDT"

        if len(self._positions) >= self.max_open_orders:
            return False, f"Max open orders reached: {len(self._positions)}/{self.max_open_orders}"

        return True, "OK"

    def calc_stop_loss(self, entry_price: float, side: str) -> float:
        if side == "BUY":
            return entry_price * (1 - self.stop_loss_pct / 100)
        return entry_price * (1 + self.stop_loss_pct / 100)

    def calc_take_profit(self, entry_price: float, side: str) -> float:
        if side == "BUY":
            return entry_price * (1 + self.take_profit_pct / 100)
        return entry_price * (1 - self.take_profit_pct / 100)

    def add_position(self, position: Position):
        position.stop_loss = self.calc_stop_loss(position.entry_price, position.side)
        position.take_profit = self.calc_take_profit(position.entry_price, position.side)
        self._positions[position.order_id] = position
        logger.info(
            f"Position added: {position.symbol} {position.side} "
            f"qty={position.quantity} @ {position.entry_price} "
            f"SL={position.stop_loss:.4f} TP={position.take_profit:.4f}"
        )

    def remove_position(self, order_id: int, realized_pnl: float):
        if order_id in self._positions:
            del self._positions[order_id]
            if realized_pnl < 0:
                self._daily_loss += abs(realized_pnl)
            logger.info(f"Position closed. PnL: {realized_pnl:+.4f} USDT | Daily loss: {self._daily_loss:.2f} USDT")

    def check_exit_signals(self, current_price: float) -> list[tuple[Position, str]]:
        """Returns list of (position, reason) that should be closed."""
        exits = []
        for pos in self._positions.values():
            if pos.side == "BUY":
                if pos.stop_loss and current_price <= pos.stop_loss:
                    exits.append((pos, "STOP_LOSS"))
                elif pos.take_profit and current_price >= pos.take_profit:
                    exits.append((pos, "TAKE_PROFIT"))
            elif pos.side == "SELL":
                if pos.stop_loss and current_price >= pos.stop_loss:
                    exits.append((pos, "STOP_LOSS"))
                elif pos.take_profit and current_price <= pos.take_profit:
                    exits.append((pos, "TAKE_PROFIT"))
        return exits

    def get_position_size(self, budget_usdt: float, price: float) -> float:
        """Calculate quantity based on USDT budget."""
        return budget_usdt / price

    @property
    def open_positions(self) -> list[Position]:
        return list(self._positions.values())

    @property
    def daily_loss(self) -> float:
        self._reset_daily_if_needed()
        return self._daily_loss
