"""
MEXC Crypto Trading Bot - Entry Point
"""

import argparse
import json
import os
import sys

from dotenv import load_dotenv

# Add project root to path
sys.path.insert(0, os.path.dirname(__file__))

from src.bot import TradingBot
from src.logger import setup_logger


def load_config() -> dict:
    load_dotenv()
    return {
        "api_key": os.getenv("MEXC_API_KEY", ""),
        "secret_key": os.getenv("MEXC_SECRET_KEY", ""),
        "symbol": os.getenv("TRADING_SYMBOL", "BTCUSDT"),
        "strategy": os.getenv("STRATEGY", "SMA_CROSS"),
        "trade_amount_usdt": float(os.getenv("TRADE_AMOUNT_USDT", "10.0")),
        "stop_loss_pct": float(os.getenv("STOP_LOSS_PERCENT", "2.0")),
        "take_profit_pct": float(os.getenv("TAKE_PROFIT_PERCENT", "3.0")),
        "max_daily_loss": float(os.getenv("MAX_DAILY_LOSS_USDT", "50.0")),
        "max_open_orders": int(os.getenv("MAX_OPEN_ORDERS", "3")),
        "dry_run": os.getenv("DRY_RUN", "true").lower() == "true",
        "log_level": os.getenv("LOG_LEVEL", "INFO"),
        "interval": os.getenv("KLINE_INTERVAL", "15m"),
        "poll_seconds": int(os.getenv("POLL_INTERVAL_SECONDS", "60")),
    }


def main():
    parser = argparse.ArgumentParser(description="MEXC Crypto Trading Bot")
    parser.add_argument("--status", action="store_true", help="Print bot status and exit")
    parser.add_argument("--live", action="store_true", help="Enable live trading (overrides DRY_RUN=true)")
    parser.add_argument("--symbol", type=str, help="Override trading symbol (e.g. ETHUSDT)")
    parser.add_argument("--strategy", type=str, choices=["SMA_CROSS", "RSI", "MACD"], help="Override strategy")
    args = parser.parse_args()

    cfg = load_config()
    logger = setup_logger(level=cfg["log_level"])

    # CLI overrides
    if args.live:
        cfg["dry_run"] = False
    if args.symbol:
        cfg["symbol"] = args.symbol.upper()
    if args.strategy:
        cfg["strategy"] = args.strategy

    if not cfg["api_key"] or not cfg["secret_key"]:
        logger.error("MEXC_API_KEY and MEXC_SECRET_KEY must be set in .env file")
        sys.exit(1)

    bot = TradingBot(
        api_key=cfg["api_key"],
        secret_key=cfg["secret_key"],
        symbol=cfg["symbol"],
        strategy_name=cfg["strategy"],
        trade_amount_usdt=cfg["trade_amount_usdt"],
        stop_loss_pct=cfg["stop_loss_pct"],
        take_profit_pct=cfg["take_profit_pct"],
        max_daily_loss=cfg["max_daily_loss"],
        max_open_orders=cfg["max_open_orders"],
        interval=cfg["interval"],
        dry_run=cfg["dry_run"],
    )

    if args.status:
        status = bot.status()
        print(json.dumps(status, indent=2, ensure_ascii=False))
        return

    bot.run(poll_interval_seconds=cfg["poll_seconds"])


if __name__ == "__main__":
    main()
