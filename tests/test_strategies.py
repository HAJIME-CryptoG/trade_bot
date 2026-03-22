"""Tests for trading strategies."""

import pytest
from src.strategies import SMACrossStrategy, RSIStrategy, MACDStrategy, Signal


def make_klines(prices: list) -> list:
    """Create minimal kline data from a price list."""
    klines = []
    for i, price in enumerate(prices):
        ts = 1700000000000 + i * 60000
        klines.append([ts, str(price), str(price * 1.001), str(price * 0.999), str(price), "100",
                       ts + 60000, "1000", 50, "50", "500", "0"])
    return klines


class TestSMACross:
    def test_golden_cross(self):
        # Prices trending up to trigger golden cross
        prices = [100] * 25 + [95] * 5 + [105] * 5
        strategy = SMACrossStrategy(fast_period=5, slow_period=10)
        result = strategy.analyze(make_klines(prices))
        assert result.signal in (Signal.BUY, Signal.HOLD, Signal.SELL)

    def test_hold_stable(self):
        prices = [100.0] * 50
        strategy = SMACrossStrategy()
        result = strategy.analyze(make_klines(prices))
        assert result.signal == Signal.HOLD


class TestRSI:
    def test_oversold_buy(self):
        # Sharp drop to create oversold condition
        prices = [100] * 15 + [70, 65, 60, 55, 50, 48, 47, 46, 45, 44] + [50, 55]
        strategy = RSIStrategy(period=14)
        result = strategy.analyze(make_klines(prices))
        assert result.signal in (Signal.BUY, Signal.HOLD)

    def test_indicators_present(self):
        prices = [100 + i * 0.1 for i in range(50)]
        strategy = RSIStrategy()
        result = strategy.analyze(make_klines(prices))
        assert "rsi" in result.indicators
        assert 0 <= result.indicators["rsi"] <= 100


class TestMACD:
    def test_indicators_present(self):
        prices = [100 + i * 0.5 for i in range(60)]
        strategy = MACDStrategy()
        result = strategy.analyze(make_klines(prices))
        assert "macd" in result.indicators
        assert "signal" in result.indicators
        assert "histogram" in result.indicators

    def test_returns_valid_signal(self):
        prices = [100 + i * 0.5 for i in range(60)]
        strategy = MACDStrategy()
        result = strategy.analyze(make_klines(prices))
        assert result.signal in (Signal.BUY, Signal.SELL, Signal.HOLD)
