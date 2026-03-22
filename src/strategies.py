"""
Trading Strategies
Each strategy returns a Signal: BUY, SELL, or HOLD
"""

from dataclasses import dataclass
from enum import Enum
from typing import Optional

import numpy as np
import pandas as pd


class Signal(Enum):
    BUY = "BUY"
    SELL = "SELL"
    HOLD = "HOLD"


@dataclass
class StrategyResult:
    signal: Signal
    reason: str
    confidence: float  # 0.0 - 1.0
    price: float
    indicators: dict


def klines_to_dataframe(klines: list) -> pd.DataFrame:
    """Convert MEXC kline list to DataFrame."""
    columns = ["open_time", "open", "high", "low", "close", "volume",
               "close_time", "quote_volume", "trades", "taker_buy_base",
               "taker_buy_quote", "ignore"]
    df = pd.DataFrame(klines, columns=columns)
    for col in ["open", "high", "low", "close", "volume"]:
        df[col] = df[col].astype(float)
    df["open_time"] = pd.to_datetime(df["open_time"], unit="ms")
    df.set_index("open_time", inplace=True)
    return df


# --- SMA Crossover Strategy ---

class SMACrossStrategy:
    """
    Simple Moving Average Crossover.
    BUY when fast SMA crosses above slow SMA.
    SELL when fast SMA crosses below slow SMA.
    """

    def __init__(self, fast_period: int = 9, slow_period: int = 21):
        self.fast_period = fast_period
        self.slow_period = slow_period

    def analyze(self, klines: list) -> StrategyResult:
        df = klines_to_dataframe(klines)
        close = df["close"]
        current_price = close.iloc[-1]

        sma_fast = close.rolling(self.fast_period).mean()
        sma_slow = close.rolling(self.slow_period).mean()

        fast_cur = sma_fast.iloc[-1]
        fast_prev = sma_fast.iloc[-2]
        slow_cur = sma_slow.iloc[-1]
        slow_prev = sma_slow.iloc[-2]

        indicators = {
            "sma_fast": round(fast_cur, 6),
            "sma_slow": round(slow_cur, 6),
        }

        # Golden cross: fast crosses above slow
        if fast_prev <= slow_prev and fast_cur > slow_cur:
            return StrategyResult(
                signal=Signal.BUY,
                reason=f"Golden cross: SMA{self.fast_period} crossed above SMA{self.slow_period}",
                confidence=0.7,
                price=current_price,
                indicators=indicators,
            )

        # Death cross: fast crosses below slow
        if fast_prev >= slow_prev and fast_cur < slow_cur:
            return StrategyResult(
                signal=Signal.SELL,
                reason=f"Death cross: SMA{self.fast_period} crossed below SMA{self.slow_period}",
                confidence=0.7,
                price=current_price,
                indicators=indicators,
            )

        return StrategyResult(
            signal=Signal.HOLD,
            reason="No crossover detected",
            confidence=0.5,
            price=current_price,
            indicators=indicators,
        )


# --- RSI Strategy ---

class RSIStrategy:
    """
    Relative Strength Index strategy.
    BUY when RSI crosses above oversold threshold.
    SELL when RSI crosses below overbought threshold.
    """

    def __init__(self, period: int = 14, oversold: float = 30.0, overbought: float = 70.0):
        self.period = period
        self.oversold = oversold
        self.overbought = overbought

    def _calc_rsi(self, close: pd.Series) -> pd.Series:
        delta = close.diff()
        gain = delta.clip(lower=0)
        loss = -delta.clip(upper=0)
        avg_gain = gain.rolling(self.period).mean()
        avg_loss = loss.rolling(self.period).mean()
        # When avg_loss is 0, RSI is 100 (fully overbought)
        rsi = np.where(avg_loss == 0, 100.0, 100 - (100 / (1 + avg_gain / avg_loss.replace(0, np.nan))))
        return pd.Series(rsi, index=close.index)

    def analyze(self, klines: list) -> StrategyResult:
        df = klines_to_dataframe(klines)
        close = df["close"]
        current_price = close.iloc[-1]

        rsi = self._calc_rsi(close)
        rsi_cur = rsi.iloc[-1]
        rsi_prev = rsi.iloc[-2]

        indicators = {"rsi": round(rsi_cur, 2)}

        if rsi_prev <= self.oversold and rsi_cur > self.oversold:
            return StrategyResult(
                signal=Signal.BUY,
                reason=f"RSI crossed above oversold ({self.oversold}): {rsi_cur:.1f}",
                confidence=0.65,
                price=current_price,
                indicators=indicators,
            )

        if rsi_prev >= self.overbought and rsi_cur < self.overbought:
            return StrategyResult(
                signal=Signal.SELL,
                reason=f"RSI crossed below overbought ({self.overbought}): {rsi_cur:.1f}",
                confidence=0.65,
                price=current_price,
                indicators=indicators,
            )

        return StrategyResult(
            signal=Signal.HOLD,
            reason=f"RSI neutral: {rsi_cur:.1f}",
            confidence=0.4,
            price=current_price,
            indicators=indicators,
        )


# --- MACD Strategy ---

class MACDStrategy:
    """
    MACD (Moving Average Convergence Divergence) strategy.
    BUY on MACD line crossing above signal line.
    SELL on MACD line crossing below signal line.
    """

    def __init__(self, fast: int = 12, slow: int = 26, signal: int = 9):
        self.fast = fast
        self.slow = slow
        self.signal_period = signal

    def analyze(self, klines: list) -> StrategyResult:
        df = klines_to_dataframe(klines)
        close = df["close"]
        current_price = close.iloc[-1]

        ema_fast = close.ewm(span=self.fast, adjust=False).mean()
        ema_slow = close.ewm(span=self.slow, adjust=False).mean()
        macd_line = ema_fast - ema_slow
        signal_line = macd_line.ewm(span=self.signal_period, adjust=False).mean()
        histogram = macd_line - signal_line

        macd_cur = macd_line.iloc[-1]
        macd_prev = macd_line.iloc[-2]
        sig_cur = signal_line.iloc[-1]
        sig_prev = signal_line.iloc[-2]

        indicators = {
            "macd": round(macd_cur, 6),
            "signal": round(sig_cur, 6),
            "histogram": round(histogram.iloc[-1], 6),
        }

        if macd_prev <= sig_prev and macd_cur > sig_cur:
            return StrategyResult(
                signal=Signal.BUY,
                reason=f"MACD crossed above signal line",
                confidence=0.7,
                price=current_price,
                indicators=indicators,
            )

        if macd_prev >= sig_prev and macd_cur < sig_cur:
            return StrategyResult(
                signal=Signal.SELL,
                reason=f"MACD crossed below signal line",
                confidence=0.7,
                price=current_price,
                indicators=indicators,
            )

        return StrategyResult(
            signal=Signal.HOLD,
            reason="No MACD crossover",
            confidence=0.4,
            price=current_price,
            indicators=indicators,
        )


def get_strategy(name: str):
    """Factory function to get strategy by name."""
    strategies = {
        "SMA_CROSS": SMACrossStrategy(),
        "RSI": RSIStrategy(),
        "MACD": MACDStrategy(),
    }
    if name not in strategies:
        raise ValueError(f"Unknown strategy: {name}. Available: {list(strategies.keys())}")
    return strategies[name]
