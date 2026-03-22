"""
MEXC Exchange API Client
REST API v3 wrapper for MEXC Spot trading
"""

import hashlib
import hmac
import time
import urllib.parse
from typing import Optional

import requests


class MEXCClient:
    BASE_URL = "https://api.mexc.com"

    def __init__(self, api_key: str, secret_key: str):
        self.api_key = api_key
        self.secret_key = secret_key
        self.session = requests.Session()
        self.session.headers.update({
            "X-MEXC-APIKEY": self.api_key,
            "Content-Type": "application/json",
        })

    def _sign(self, params: dict) -> str:
        query_string = urllib.parse.urlencode(params)
        return hmac.new(
            self.secret_key.encode("utf-8"),
            query_string.encode("utf-8"),
            hashlib.sha256,
        ).hexdigest()

    def _get_timestamp(self) -> int:
        return int(time.time() * 1000)

    def _request(self, method: str, endpoint: str, params: dict = None, signed: bool = False) -> dict:
        params = params or {}
        if signed:
            params["timestamp"] = self._get_timestamp()
            params["signature"] = self._sign(params)

        url = f"{self.BASE_URL}{endpoint}"
        response = self.session.request(method, url, params=params if method == "GET" else None, json=params if method != "GET" else None)
        response.raise_for_status()
        return response.json()

    # --- Market Data ---

    def get_server_time(self) -> dict:
        return self._request("GET", "/api/v3/time")

    def get_exchange_info(self, symbol: Optional[str] = None) -> dict:
        params = {}
        if symbol:
            params["symbol"] = symbol
        return self._request("GET", "/api/v3/exchangeInfo", params)

    def get_ticker(self, symbol: str) -> dict:
        """Get latest price for a symbol."""
        return self._request("GET", "/api/v3/ticker/price", {"symbol": symbol})

    def get_24h_ticker(self, symbol: str) -> dict:
        """Get 24h price change statistics."""
        return self._request("GET", "/api/v3/ticker/24hr", {"symbol": symbol})

    def get_orderbook(self, symbol: str, limit: int = 20) -> dict:
        """Get order book depth."""
        return self._request("GET", "/api/v3/depth", {"symbol": symbol, "limit": limit})

    def get_klines(self, symbol: str, interval: str, limit: int = 200,
                   start_time: Optional[int] = None, end_time: Optional[int] = None) -> list:
        """
        Get candlestick/kline data.
        Intervals: 1m, 5m, 15m, 30m, 1h, 4h, 1d, 1W, 1M
        """
        params = {"symbol": symbol, "interval": interval, "limit": limit}
        if start_time:
            params["startTime"] = start_time
        if end_time:
            params["endTime"] = end_time
        return self._request("GET", "/api/v3/klines", params)

    def get_recent_trades(self, symbol: str, limit: int = 100) -> list:
        return self._request("GET", "/api/v3/trades", {"symbol": symbol, "limit": limit})

    # --- Account ---

    def get_account(self) -> dict:
        """Get account information including balances."""
        return self._request("GET", "/api/v3/account", signed=True)

    def get_balance(self, asset: str) -> dict:
        """Get balance for a specific asset."""
        account = self.get_account()
        for balance in account.get("balances", []):
            if balance["asset"] == asset:
                return {
                    "asset": asset,
                    "free": float(balance["free"]),
                    "locked": float(balance["locked"]),
                }
        return {"asset": asset, "free": 0.0, "locked": 0.0}

    # --- Orders ---

    def place_order(self, symbol: str, side: str, order_type: str,
                    quantity: Optional[float] = None, price: Optional[float] = None,
                    quote_order_qty: Optional[float] = None) -> dict:
        """
        Place an order.
        side: BUY or SELL
        order_type: LIMIT or MARKET
        """
        params = {
            "symbol": symbol,
            "side": side,
            "type": order_type,
        }
        if quantity:
            params["quantity"] = quantity
        if price:
            params["price"] = price
        if quote_order_qty:
            params["quoteOrderQty"] = quote_order_qty
        if order_type == "LIMIT":
            params["timeInForce"] = "GTC"

        return self._request("POST", "/api/v3/order", params, signed=True)

    def cancel_order(self, symbol: str, order_id: int) -> dict:
        return self._request("DELETE", "/api/v3/order",
                             {"symbol": symbol, "orderId": order_id}, signed=True)

    def get_order(self, symbol: str, order_id: int) -> dict:
        return self._request("GET", "/api/v3/order",
                             {"symbol": symbol, "orderId": order_id}, signed=True)

    def get_open_orders(self, symbol: Optional[str] = None) -> list:
        params = {}
        if symbol:
            params["symbol"] = symbol
        return self._request("GET", "/api/v3/openOrders", params, signed=True)

    def get_all_orders(self, symbol: str, limit: int = 50) -> list:
        return self._request("GET", "/api/v3/allOrders",
                             {"symbol": symbol, "limit": limit}, signed=True)

    def cancel_all_orders(self, symbol: str) -> list:
        return self._request("DELETE", "/api/v3/openOrders", {"symbol": symbol}, signed=True)
