"""Tests for risk management."""

import pytest
from src.risk_manager import RiskManager, Position


def make_position(**kwargs):
    defaults = dict(symbol="BTCUSDT", side="BUY", entry_price=50000.0, quantity=0.001)
    defaults.update(kwargs)
    return Position(**defaults)


class TestRiskManager:
    def test_can_open_position(self):
        rm = RiskManager(max_open_orders=3)
        allowed, reason = rm.can_open_position()
        assert allowed is True

    def test_max_orders_limit(self):
        rm = RiskManager(max_open_orders=2)
        for i in range(2):
            pos = make_position(order_id=i)
            rm.add_position(pos)
        allowed, reason = rm.can_open_position()
        assert allowed is False
        assert "Max open orders" in reason

    def test_stop_loss_calculation(self):
        rm = RiskManager(stop_loss_pct=2.0)
        sl = rm.calc_stop_loss(100.0, "BUY")
        assert sl == pytest.approx(98.0)

    def test_take_profit_calculation(self):
        rm = RiskManager(take_profit_pct=3.0)
        tp = rm.calc_take_profit(100.0, "BUY")
        assert tp == pytest.approx(103.0)

    def test_exit_on_stop_loss(self):
        rm = RiskManager(stop_loss_pct=2.0)
        pos = make_position(order_id=1, entry_price=100.0, quantity=1.0)
        rm.add_position(pos)
        exits = rm.check_exit_signals(97.0)  # below SL of 98.0
        assert len(exits) == 1
        assert exits[0][1] == "STOP_LOSS"

    def test_exit_on_take_profit(self):
        rm = RiskManager(take_profit_pct=3.0)
        pos = make_position(order_id=1, entry_price=100.0, quantity=1.0)
        rm.add_position(pos)
        exits = rm.check_exit_signals(104.0)  # above TP of 103.0
        assert len(exits) == 1
        assert exits[0][1] == "TAKE_PROFIT"

    def test_pnl_calculation(self):
        pos = make_position(entry_price=50000.0, quantity=0.01)
        assert pos.pnl(51000.0) == pytest.approx(10.0)
        assert pos.pnl(49000.0) == pytest.approx(-10.0)

    def test_daily_loss_accumulation(self):
        rm = RiskManager(max_daily_loss=100.0)
        pos = make_position(order_id=1, entry_price=100.0, quantity=1.0)
        rm.add_position(pos)
        rm.remove_position(1, realized_pnl=-30.0)
        assert rm.daily_loss == pytest.approx(30.0)

    def test_daily_loss_blocks_trading(self):
        rm = RiskManager(max_daily_loss=20.0)
        pos = make_position(order_id=1, entry_price=100.0, quantity=1.0)
        rm.add_position(pos)
        rm.remove_position(1, realized_pnl=-25.0)
        allowed, reason = rm.can_open_position()
        assert allowed is False
        assert "Daily loss limit" in reason
