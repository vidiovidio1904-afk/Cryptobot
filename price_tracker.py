#!/usr/bin/env python3
"""
Real-time Crypto Price Tracker for Top 100 Coins
Using CoinGecko Free API (no key required)
"""

import asyncio
import logging
import time
from collections import deque
from dataclasses import dataclass, field
from typing import Deque, Dict, List, Optional, Tuple
from datetime import datetime

import aiohttp

# Rate limiting constants
API_CALL_INTERVAL = 0.1  # Minimum interval between API calls (100ms)
LAST_API_CALL_TIME = 0.0

logger = logging.getLogger(__name__)

COINGECKO_BASE_URL = "https://api.coingecko.com/api/v3"
CACHE_DURATION = 60  # seconds

# Extended cache duration for error conditions
ERROR_CACHE_DURATION = 120  # seconds - longer cache when API is failing


@dataclass
class CryptoPrice:
    """Data class to store cryptocurrency price information"""
    id: str
    name: str
    symbol: str
    price: float
    price_change_24h: float
    price_change_percentage_24h: float
    market_cap: float
    volume_24h: float
    high_24h: float
    low_24h: float
    rank: int
    last_updated: str = ""


@dataclass
class CacheEntry:
    """Cache entry with timestamp"""
    data: List[CryptoPrice]
    timestamp: float = field(default_factory=time.time)
    is_error_cache: bool = False  # Flag to indicate if this is a cache used during error conditions

    def is_valid(self, duration: int = None) -> bool:
        if duration is None:
            duration = ERROR_CACHE_DURATION if self.is_error_cache else CACHE_DURATION
        return (time.time() - self.timestamp) < duration


# Global variable to track last API call time
_last_api_call_time = 0.0

def enforce_rate_limit():
    """Enforce minimum delay between API calls to avoid rate limits"""
    global _last_api_call_time
    current_time = time.time()
    elapsed = current_time - _last_api_call_time
    
    if elapsed < API_CALL_INTERVAL:
        sleep_time = API_CALL_INTERVAL - elapsed
        time.sleep(sleep_time)
    
    _last_api_call_time = time.time()

class CryptoPriceTracker:
    """
    Async tracker for real-time cryptocurrency prices.
    Uses CoinGecko Free API with built-in caching.

    Additionally tracks historical volume values to support volume-change alerts
    over time intervals (30m, 1h).
    """

    def __init__(self):
        self.session: Optional[aiohttp.ClientSession] = None
        self._cache: Optional[CacheEntry] = None
        self._lock = asyncio.Lock()
        # Store (timestamp, volume_24h) history per symbol
        self._volume_history: Dict[str, Deque[Tuple[float, float]]] = {}

    async def start(self):
        """Initialize HTTP session"""
        if self.session is None or self.session.closed:
            self.session = aiohttp.ClientSession(
                headers={
                    "Accept": "application/json",
                    "User-Agent": "CryptoPriceTrackerBot/1.0"
                }
            )

    def _update_volume_history(self, coins: List[CryptoPrice]) -> None:
        """Store recent volume_24h values for volume-change alerts."""
        now = time.time()
        # Keep about 2 hours of history (for 1h and 30m calculations)
        max_age = 60 * 60 * 2
        for coin in coins:
            dq = self._volume_history.setdefault(coin.symbol, deque())
            dq.append((now, coin.volume_24h))
            while dq and now - dq[0][0] > max_age:
                dq.popleft()

    def get_volume_change(self, symbol: str, period_seconds: int) -> Optional[float]:
        """Return percent volume change over the specified period.

        Returns:
            percent change (positive for increase, negative for decrease), or None if
            insufficient history.
        """
        symbol = symbol.upper()
        dq = self._volume_history.get(symbol)
        if not dq or len(dq) < 2:
            return None

        now = time.time()
        target_ts = now - period_seconds
        past_value = None
        for ts, val in reversed(dq):
            if ts <= target_ts:
                past_value = val
                break
        if past_value is None:
            return None

        current_value = dq[-1][1]
        if past_value == 0:
            return None
        return (current_value - past_value) / past_value * 100

    async def stop(self):
        """Close HTTP session"""
        if self.session and not self.session.closed:
            await self.session.close()

    async def __aenter__(self):
        await self.start()
        return self

    async def __aexit__(self, exc_type, exc_val, exc_tb):
        await self.stop()

    async def _fetch_markets(self, limit: int = 100) -> List[CryptoPrice]:
        """Fetch market data from CoinGecko API"""
        # Enforce rate limit before making API call
        enforce_rate_limit()
        
        url = f"{COINGECKO_BASE_URL}/coins/markets"
        params = {
            "vs_currency": "usd",
            "order": "market_cap_desc",
            "per_page": limit,
            "page": 1,
            "sparkline": "false",
            "price_change_percentage": "24h",
        }

        try:
            async with self.session.get(url, params=params, timeout=aiohttp.ClientTimeout(total=15)) as resp:
                if resp.status == 429:
                    logger.warning("CoinGecko rate limit hit, waiting...")
                    # Увеличиваем время ожидания при превышении лимита
                    await asyncio.sleep(30)
                    return self._cache.data if self._cache else []

                if resp.status != 200:
                    logger.error(f"CoinGecko API error: HTTP {resp.status}")
                    # Возвращаем кэшированные данные при любой ошибке, если они есть
                    if self._cache:
                        logger.info("Returning cached data due to API error")
                        return self._cache.data
                    else:
                        # Если кэша нет, пробуем использовать старые данные с предупреждением
                        logger.warning("No cached data available, returning empty list")
                        return []

                raw = await resp.json()
                coins = []
                for idx, d in enumerate(raw, 1):
                    try:
                        coins.append(CryptoPrice(
                            id=d.get("id", ""),
                            name=d.get("name", "Unknown"),
                            symbol=d.get("symbol", "???").upper(),
                            price=float(d.get("current_price") or 0),
                            price_change_24h=float(d.get("price_change_24h") or 0),
                            price_change_percentage_24h=float(d.get("price_change_percentage_24h") or 0),
                            market_cap=float(d.get("market_cap") or 0),
                            volume_24h=float(d.get("total_volume") or 0),
                            high_24h=float(d.get("high_24h") or 0),
                            low_24h=float(d.get("low_24h") or 0),
                            rank=idx,
                            last_updated=d.get("last_updated", ""),
                        ))
                    except (KeyError, TypeError, ValueError) as e:
                        logger.warning(f"Skipping coin due to parse error: {e}")
                return coins

        except asyncio.TimeoutError:
            logger.error("CoinGecko request timed out")
            # Возвращаем кэшированные данные при таймауте, если они есть
            if self._cache:
                logger.info("Returning cached data due to timeout")
                return self._cache.data
            else:
                logger.warning("No cached data available, returning empty list")
                return []
        except Exception as e:
            logger.error(f"Error fetching market data: {e}")
            # Возвращаем кэшированные данные при любой другой ошибке, если они есть
            if self._cache:
                logger.info("Returning cached data due to error")
                return self._cache.data
            else:
                logger.warning("No cached data available, returning empty list")
                return []

    async def get_top_coins(self, limit: int = 100) -> List[CryptoPrice]:
        """
        Get top N coins by market cap with caching.

        Args:
            limit: Number of coins to return (max 100)

        Returns:
            List of CryptoPrice objects
        """
        limit = min(limit, 100)
        async with self._lock:
            if self._cache and self._cache.is_valid():
                return self._cache.data[:limit]

            # Enforce rate limit before making API call
            enforce_rate_limit()
            
            coins = await self._fetch_markets(100)
            if coins:
                self._cache = CacheEntry(data=coins)
                self._update_volume_history(coins)
            return coins[:limit]

    async def get_coin_by_symbol(self, symbol: str) -> Optional[CryptoPrice]:
        """
        Find a coin by its ticker symbol (case-insensitive).

        Args:
            symbol: Ticker symbol (e.g. 'BTC', 'eth')

        Returns:
            CryptoPrice or None if not found
        """
        coins = await self.get_top_coins(100)
        symbol_upper = symbol.upper()
        for coin in coins:
            if coin.symbol == symbol_upper:
                return coin
        return None

    async def get_coin_by_name(self, name: str) -> Optional[CryptoPrice]:
        """
        Find a coin by its name (partial match, case-insensitive).

        Args:
            name: Coin name (e.g. 'bitcoin', 'ethereum')

        Returns:
            CryptoPrice or None if not found
        """
        coins = await self.get_top_coins(100)
        name_lower = name.lower()
        for coin in coins:
            if name_lower in coin.name.lower() or name_lower in coin.symbol.lower():
                return coin
        return None

    async def search_coin(self, query: str) -> Optional[CryptoPrice]:
        """
        Search coin by symbol or name.

        Args:
            query: Search query (symbol or name)

        Returns:
            CryptoPrice or None if not found
        """
        # Try symbol first
        result = await self.get_coin_by_symbol(query)
        if result:
            return result
        # Then try name
        return await self.get_coin_by_name(query)

    async def get_gainers(self, limit: int = 10) -> List[CryptoPrice]:
        """
        Get top gainers in the last 24h.

        Args:
            limit: Number of coins to return

        Returns:
            List of CryptoPrice sorted by 24h gain descending
        """
        coins = await self.get_top_coins(100)
        sorted_coins = sorted(coins, key=lambda c: c.price_change_percentage_24h, reverse=True)
        return sorted_coins[:limit]

    async def get_losers(self, limit: int = 10) -> List[CryptoPrice]:
        """
        Get top losers in the last 24h.

        Args:
            limit: Number of coins to return

        Returns:
            List of CryptoPrice sorted by 24h loss descending
        """
        coins = await self.get_top_coins(100)
        sorted_coins = sorted(coins, key=lambda c: c.price_change_percentage_24h)
        return sorted_coins[:limit]

    async def get_price_alerts(self, threshold: float = 5.0) -> List[CryptoPrice]:
        """
        Get coins with significant price changes.

        Args:
            threshold: Minimum absolute % change to include

        Returns:
            List of CryptoPrice with abs(change) >= threshold, sorted by abs change
        """
        coins = await self.get_top_coins(100)
        alerts = [c for c in coins if abs(c.price_change_percentage_24h) >= threshold]
        return sorted(alerts, key=lambda c: abs(c.price_change_percentage_24h), reverse=True)

    async def force_refresh(self) -> List[CryptoPrice]:
        """Force refresh cache from API"""
        async with self._lock:
            self._cache = None
        return await self.get_top_coins(100)

    def get_cache_age(self) -> Optional[float]:
        """Return cache age in seconds, or None if no cache"""
        if self._cache:
            return time.time() - self._cache.timestamp
        return None


# ─── Standalone test ────────────────────────────────────────────────────────

async def _demo():
    """Quick demo / smoke test"""
    async with CryptoPriceTracker() as tracker:
        print("📡 Fetching top 10 coins from CoinGecko...\n")
        top10 = await tracker.get_top_coins(10)
        for coin in top10:
            arrow = "📈" if coin.price_change_percentage_24h >= 0 else "📉"
            print(
                f"{coin.rank:2d}. {coin.name} ({coin.symbol}): "
                f"${coin.price:,.4f} {arrow}{coin.price_change_percentage_24h:+.2f}%"
            )

        print("\n📈 Top 5 Gainers:")
        for coin in (await tracker.get_gainers(5)):
            print(f"  {coin.symbol}: +{coin.price_change_percentage_24h:.2f}%")

        print("\n📉 Top 5 Losers:")
        for coin in (await tracker.get_losers(5)):
            print(f"  {coin.symbol}: {coin.price_change_percentage_24h:.2f}%")


if __name__ == "__main__":
    import asyncio
    asyncio.run(_demo())
