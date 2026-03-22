"""
Main Trading Bot
Orchestrates MEXC API, strategy, and risk management.
"""

import logging
import time
from typing import Optional

from .mexc_client import MEXCClient
from .risk_manager import Position, RiskManager
from .strategies import Signal, StrategyResult, get_strategy

logger = logging.getLogger("trade_bot")


class TradingBot:
    def __init__(
        self,
        api_key: str,
        secret_key: str,
        symbol: str,
        strategy_name: str,
        trade_amount_usdt: float,
        stop_loss_pct: float,
        take_profit_pct: float,
        max_daily_loss: float,
        max_open_orders: int,
        interval: str = "15m",
        dry_run: bool = True,
    ):
        self.client = MEXCClient(api_key, secret_key)
        self.symbol = symbol.upper()
        self.strategy = get_strategy(strategy_name)
        self.trade_amount_usdt = trade_amount_usdt
        self.interval = interval
        self.dry_run = dry_run

        self.risk = RiskManager(
            stop_loss_pct=stop_loss_pct,
            take_profit_pct=take_profit_pct,
            max_daily_loss=max_daily_loss,
            max_open_orders=max_open_orders,
        )

        self._running = False

        mode = "[DRY RUN]" if dry_run else "[LIVE]"
        logger.info(f"{mode} TradingBot initialized")
        logger.info(f"  Symbol:   {self.symbol}")
        logger.info(f"  Strategy: {strategy_name}")
        logger.info(f"  Interval: {self.interval}")
        logger.info(f"  Trade:    {self.trade_amount_usdt} USDT")
        logger.info(f"  SL/TP:    {stop_loss_pct}% / {take_profit_pct}%")

    # --- Internal helpers ---

    def _get_current_price(self) -> float:
        ticker = self.client.get_ticker(self.symbol)
        return float(ticker["price"])

    def _place_buy(self, price: float) -> Optional[dict]:
        quantity = self.risk.get_position_size(self.trade_amount_usdt, price)
        # Round to reasonable precision
        quantity = round(quantity, 6)
        if self.dry_run:
            order = {
                "orderId": int(time.time() * 1000),
                "symbol": self.symbol,
                "side": "BUY",
                "type": "MARKET",
                "origQty": str(quantity),
                "price": str(price),
                "status": "FILLED",
            }
            logger.info(f"[DRY RUN] BUY {quantity} {self.symbol} @ {price}")
            return order
        return self.client.place_order(
            symbol=self.symbol,
            side="BUY",
            order_type="MARKET",
            quote_order_qty=self.trade_amount_usdt,
        )

    def _place_sell(self, quantity: float, price: float) -> Optional[dict]:
        quantity = round(quantity, 6)
        if self.dry_run:
            order = {
                "orderId": int(time.time() * 1000),
                "symbol": self.symbol,
                "side": "SELL",
                "type": "MARKET",
                "origQty": str(quantity),
                "price": str(price),
                "status": "FILLED",
            }
            logger.info(f"[DRY RUN] SELL {quantity} {self.symbol} @ {price}")
            return order
        return self.client.place_order(
            symbol=self.symbol,
            side="SELL",
            order_type="MARKET",
            quantity=quantity,
        )

    # --- Core loop ---

    def _tick(self):
        """Single iteration of the trading loop."""
        try:
            current_price = self._get_current_price()

            # Check exit conditions for open positions
            exits = self.risk.check_exit_signals(current_price)
            for position, reason in exits:
                logger.info(f"Exit signal [{reason}]: {position.symbol} @ {current_price}")
                order = self._place_sell(position.quantity, current_price)
                if order:
                    pnl = position.pnl(current_price)
                    self.risk.remove_position(position.order_id, pnl)
                    logger.info(f"Closed position. PnL: {pnl:+.4f} USDT ({position.pnl_percent(current_price):+.2f}%)")

            # Fetch klines and run strategy
            klines = self.client.get_klines(self.symbol, self.interval, limit=100)
            result: StrategyResult = self.strategy.analyze(klines)

            logger.info(
                f"Price: {current_price} | Signal: {result.signal.value} "
                f"({result.confidence:.0%}) | {result.reason} | "
                f"Indicators: {result.indicators}"
            )

            # Act on signal
            if result.signal == Signal.BUY:
                allowed, reason = self.risk.can_open_position()
                if allowed:
                    order = self._place_buy(current_price)
                    if order:
                        qty = float(order.get("origQty", 0)) or self.risk.get_position_size(self.trade_amount_usdt, current_price)
                        position = Position(
                            symbol=self.symbol,
                            side="BUY",
                            entry_price=current_price,
                            quantity=qty,
                            order_id=order["orderId"],
                        )
                        self.risk.add_position(position)
                else:
                    logger.warning(f"Cannot open position: {reason}")

            elif result.signal == Signal.SELL:
                # Close any open BUY positions
                for pos in self.risk.open_positions:
                    if pos.side == "BUY":
                        order = self._place_sell(pos.quantity, current_price)
                        if order:
                            pnl = pos.pnl(current_price)
                            self.risk.remove_position(pos.order_id, pnl)
                            logger.info(f"Strategy SELL. PnL: {pnl:+.4f} USDT ({pos.pnl_percent(current_price):+.2f}%)")

        except Exception as e:
            logger.error(f"Error in trading tick: {e}", exc_info=True)

    def run(self, poll_interval_seconds: int = 60):
        """Start the trading bot loop."""
        self._running = True
        logger.info(f"Bot started. Polling every {poll_interval_seconds}s")
        try:
            while self._running:
                self._tick()
                time.sleep(poll_interval_seconds)
        except KeyboardInterrupt:
            logger.info("Bot stopped by user.")
        finally:
            self._running = False

    def stop(self):
        self._running = False

    def status(self) -> dict:
        """Return current bot status."""
        try:
            price = self._get_current_price()
        except Exception:
            price = None

        positions = []
        for pos in self.risk.open_positions:
            entry = {
                "symbol": pos.symbol,
                "side": pos.side,
                "entry_price": pos.entry_price,
                "quantity": pos.quantity,
                "stop_loss": pos.stop_loss,
                "take_profit": pos.take_profit,
            }
            if price:
                entry["pnl_usdt"] = round(pos.pnl(price), 4)
                entry["pnl_pct"] = round(pos.pnl_percent(price), 2)
            positions.append(entry)

        return {
            "symbol": self.symbol,
            "current_price": price,
            "dry_run": self.dry_run,
            "daily_loss_usdt": self.risk.daily_loss,
            "open_positions": positions,
        }
