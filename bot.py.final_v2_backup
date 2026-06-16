#!/usr/bin/env python3
"""
Crypto Price Tracker Bot — Aiogram 3.x
Tracks real-time prices of top 100 cryptocurrencies via CoinGecko API.
"""

from __future__ import annotations
from chart_utils import send_chart_signal


import asyncio
import aiohttp
import emoji
import json
import logging
import os
import re
import statistics
import time
import urllib.parse
import urllib.request
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any, Dict, List, Literal, Optional, Set, Tuple

from aiogram import Bot, Dispatcher, F, Router
from aiogram.exceptions import TelegramBadRequest
from aiogram.filters import Command, CommandObject
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.types import (
    CallbackQuery,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    MenuButtonCommands,
    Message,
    ReplyKeyboardRemove,
)
from config import settings
from keyboards import (
    subscribe_only_keyboard,
)

# Inline Keyboard для уведомлений
def get_notification_keyboard(is_subscribed: bool) -> InlineKeyboardMarkup:
    """Создаёт Inline Keyboard с кнопкой вкл/выкл уведомлений"""
    keyboard = InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text="🔔 УВЕДОМЛЕНИЯ ВКЛ" if is_subscribed else "🔕 УВЕДОМЛЕНИЯ ВЫКЛ",
                    callback_data="toggle_notifications"
                )
            ]
        ]
    )
    return keyboard


def get_empty_keyboard() -> InlineKeyboardMarkup:
    """Пустая клавиатура (для удаления)"""
    return InlineKeyboardMarkup(inline_keyboard=[])
from price_tracker import CryptoPriceTracker
from ai_trend_analyzer import ai_analyzer
from ai_controller import ai_controller, AIController
from scalping_intraday_signals import (
    generate_scalping_signal,
    generate_intraday_signal,
    format_signal_message as format_si_signal_message,
    TradingSignal,
)
from swing_signals import generate_swing_signal, format_swing_signal_message, SwingSignal
from luxalgo_signals import (
    generate_luxalgo_signal,
    format_luxalgo_signal,
    format_luxalgo_batch,
    LuxAlgoSignal,
)
from scalping_intraday_config import SCALPING_SUMMARY, INTRADAY_SUMMARY

# ─── Logging ────────────────────────────────────────────────────────────────

# Создаём handler для записи в файл
file_handler = logging.FileHandler('/root/CryptoBot/bot.log', encoding='utf-8')
file_handler.setLevel(logging.INFO)
file_handler.setFormatter(logging.Formatter(
    fmt="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S"
))

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
    handlers=[file_handler, logging.StreamHandler()]  # Вывод в файл и консоль
)
logger = logging.getLogger(__name__)

# ─── Global instances ────────────────────────────────────────────────────────

tracker = CryptoPriceTracker()
router = Router()

# ─── Block all non-command messages ──────────────────────────────────────────

@router.message()
async def block_non_command_messages(message: Message):
    """Блокирует все сообщения, не являющиеся командами"""
    pass  # Игнорируем все обычные сообщения

# ─── Persistent data storage ─────────────────────────────────────────────────

def _load_json(path: str, default: Any) -> Any:
    try:
        if os.path.exists(path):
            with open(path, "r", encoding="utf-8") as f:
                data = json.load(f)
                
                # Validate loaded data structure
                if data is None:
                    logger.warning(f"Loaded data from {path} is None, using default")
                    return default
                
                # For alerts file, validate structure
                if path == settings.ALERTS_FILE:
                    if not isinstance(data, dict):
                        logger.warning(f"Invalid alerts data structure in {path}, using default")
                        return default
                    # Validate individual alerts
                    for user_id, alerts in list(data.items()):
                        if not isinstance(alerts, list):
                            logger.warning(f"Invalid alerts format for user {user_id}, removing")
                            del data[user_id]
                            continue
                        for alert in list(alerts):
                            if not isinstance(alert, dict) or 'symbol' not in alert or 'target_value' not in alert or 'direction' not in alert:
                                logger.warning(f"Invalid alert format, removing: {alert}")
                                alerts.remove(alert)
                
                # For subscribers file, validate structure
                elif path in [settings.SUBSCRIBERS_FILE, settings.LIQUIDATION_SUBSCRIBERS_FILE, settings.SIGNAL_SUBSCRIBERS_FILE]:
                    if not isinstance(data, list):
                        logger.warning(f"Invalid subscribers data structure in {path}, using default")
                        return default
                    # Ensure all elements are integers (user IDs)
                    data = [uid for uid in data if isinstance(uid, int)]
                    
                # For signals file, validate structure
                elif path == settings.SIGNALS_FILE:
                    if not isinstance(data, dict):
                        logger.warning(f"Invalid signals data structure in {path}, using default")
                        return default
                    # Validate individual signals
                    for user_id, signals in list(data.items()):
                        if not isinstance(signals, list):
                            logger.warning(f"Invalid signals format for user {user_id}, removing")
                            del data[user_id]
                            continue
                        for signal in list(signals):
                            if not isinstance(signal, dict) or 'symbol' not in signal or 'entry' not in signal:
                                logger.warning(f"Invalid signal format, removing: {signal}")
                                signals.remove(signal)
                                
                return data
    except json.JSONDecodeError as e:
        logger.error(f"JSON decode error in {path}: {e}, using default")
        return default
    except Exception as e:
        logger.error(f"Could not load {path}: {e}, using default")
        return default


def _save_json(path: str, data: Any) -> None:
    try:
        # Create a temporary file in the same directory
        temp_path = path + '.tmp'
        with open(temp_path, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        # Atomically replace the original file
        import shutil
        shutil.move(temp_path, path)
    except Exception as e:
        logger.error(f"Could not save {path}: {e}")


# user_alerts: {user_id (str): [{symbol, target_value, direction, metric}]}
user_alerts: Dict[str, List[Dict]] = _load_json(settings.ALERTS_FILE, {})

# user signals: {user_id (str): [{symbol, entry, tp, sl, ts} ]}
user_signals: Dict[str, List[Dict]] = _load_json(settings.SIGNALS_FILE, {})

# subscribers: set of user_ids
_subscribers_raw: List[int] = _load_json(settings.SUBSCRIBERS_FILE, [])
subscribers: Set[int] = set(_subscribers_raw)
logger.info(f"Loaded {len(subscribers)} subscribers from {settings.SUBSCRIBERS_FILE}")

# liquidation subscribers: users who want liquidation updates
_liquidation_subscribers_raw: List[int] = _load_json(settings.LIQUIDATION_SUBSCRIBERS_FILE, [])
liquidation_subscribers: Set[int] = set(_liquidation_subscribers_raw)
logger.info(f"Loaded {len(liquidation_subscribers)} liquidation subscribers")

# signal subscribers: users who want auto signals (1h/30m)
_signal_subscribers_raw: List[int] = _load_json(settings.SIGNAL_SUBSCRIBERS_FILE, [])
signal_subscribers: Set[int] = set(_signal_subscribers_raw)
logger.info(f"Loaded {len(signal_subscribers)} signal subscribers from {settings.SIGNAL_SUBSCRIBERS_FILE}")

# scalping subscribers: users who want scalping signals
_scalping_subscribers_raw: List[int] = _load_json(settings.SCALPING_SUBSCRIBERS_FILE, [])
scalping_subscribers: Set[int] = set(_scalping_subscribers_raw)
logger.info(f"Loaded {len(scalping_subscribers)} scalping subscribers from {settings.SCALPING_SUBSCRIBERS_FILE}")

# intraday subscribers: users who want intraday signals
_intraday_subscribers_raw: List[int] = _load_json(settings.INTRADAY_SUBSCRIBERS_FILE, [])
intraday_subscribers: Set[int] = set(_intraday_subscribers_raw)
logger.info(f"Loaded {len(intraday_subscribers)} intraday subscribers from {settings.INTRADAY_SUBSCRIBERS_FILE}")

# swing subscribers: users who want swing signals
_swing_subscribers_raw: List[int] = _load_json(settings.SWING_SUBSCRIBERS_FILE, [])
swing_subscribers: Set[int] = set(_swing_subscribers_raw)
logger.info(f"Loaded {len(swing_subscribers)} swing subscribers from {settings.SWING_SUBSCRIBERS_FILE}")

# Price tracking for signal triggers
_last_prices: Dict[str, float] = {}  # symbol -> last price
_last_signal_time: Dict[str, float] = {}  # symbol -> last signal timestamp


import tempfile
import shutil

def save_alerts():
    """Safely save alerts to file with temporary file approach"""
    try:
        # Create a temporary file in the same directory
        temp_path = settings.ALERTS_FILE + '.tmp'
        with open(temp_path, 'w', encoding='utf-8') as f:
            json.dump(user_alerts, f, ensure_ascii=False, indent=2)
        # Atomically replace the original file
        shutil.move(temp_path, settings.ALERTS_FILE)
    except Exception as e:
        logger.error(f"Could not save alerts to {settings.ALERTS_FILE}: {e}")


def save_subscribers():
    """Safely save subscribers to file with temporary file approach"""
    try:
        # Create a temporary file in the same directory
        temp_path = settings.SUBSCRIBERS_FILE + '.tmp'
        with open(temp_path, 'w', encoding='utf-8') as f:
            json.dump(list(subscribers), f, ensure_ascii=False, indent=2)
        # Atomically replace the original file
        shutil.move(temp_path, settings.SUBSCRIBERS_FILE)
    except Exception as e:
        logger.error(f"Could not save subscribers to {settings.SUBSCRIBERS_FILE}: {e}")


def save_liquidation_subscribers():
    """Safely save liquidation subscribers to file with temporary file approach"""
    try:
        # Create a temporary file in the same directory
        temp_path = settings.LIQUIDATION_SUBSCRIBERS_FILE + '.tmp'
        with open(temp_path, 'w', encoding='utf-8') as f:
            json.dump(list(liquidation_subscribers), f, ensure_ascii=False, indent=2)
        # Atomically replace the original file
        shutil.move(temp_path, settings.LIQUIDATION_SUBSCRIBERS_FILE)
    except Exception as e:
        logger.error(f"Could not save liquidation subscribers to {settings.LIQUIDATION_SUBSCRIBERS_FILE}: {e}")


def save_signal_subscribers():
    """Safely save signal subscribers to file with temporary file approach"""
    try:
        # Create a temporary file in the same directory
        temp_path = settings.SIGNAL_SUBSCRIBERS_FILE + '.tmp'
        with open(temp_path, 'w', encoding='utf-8') as f:
            json.dump(list(signal_subscribers), f, ensure_ascii=False, indent=2)
        # Atomically replace the original file
        shutil.move(temp_path, settings.SIGNAL_SUBSCRIBERS_FILE)
    except Exception as e:
        logger.error(f"Could not save signal subscribers to {settings.SIGNAL_SUBSCRIBERS_FILE}: {e}")


def save_scalping_subscribers():
    """Safely save scalping subscribers to file with temporary file approach"""
    try:
        # Create a temporary file in the same directory
        temp_path = settings.SCALPING_SUBSCRIBERS_FILE + '.tmp'
        with open(temp_path, 'w', encoding='utf-8') as f:
            json.dump(list(scalping_subscribers), f, ensure_ascii=False, indent=2)
        # Atomically replace the original file
        shutil.move(temp_path, settings.SCALPING_SUBSCRIBERS_FILE)
    except Exception as e:
        logger.error(f"Could not save scalping subscribers to {settings.SCALPING_SUBSCRIBERS_FILE}: {e}")


def save_intraday_subscribers():
    """Safely save intraday subscribers to file with temporary file approach"""
    try:
        # Create a temporary file in the same directory
        temp_path = settings.INTRADAY_SUBSCRIBERS_FILE + '.tmp'
        with open(temp_path, 'w', encoding='utf-8') as f:
            json.dump(list(intraday_subscribers), f, ensure_ascii=False, indent=2)
        # Atomically replace the original file
        shutil.move(temp_path, settings.INTRADAY_SUBSCRIBERS_FILE)
    except Exception as e:
        logger.error(f"Could not save intraday subscribers to {settings.INTRADAY_SUBSCRIBERS_FILE}: {e}")


def save_swing_subscribers():
    """Safely save swing subscribers to file with temporary file approach"""
    try:
        # Create a temporary file in the same directory
        temp_path = settings.SWING_SUBSCRIBERS_FILE + '.tmp'
        with open(temp_path, 'w', encoding='utf-8') as f:
            json.dump(list(swing_subscribers), f, ensure_ascii=False, indent=2)
        # Atomically replace the original file
        shutil.move(temp_path, settings.SWING_SUBSCRIBERS_FILE)
    except Exception as e:
        logger.error(f"Could not save swing subscribers to {settings.SWING_SUBSCRIBERS_FILE}: {e}")


def save_signals():
    """Safely save signals to file with temporary file approach"""
    try:
        # Create a temporary file in the same directory
        temp_path = settings.SIGNALS_FILE + '.tmp'
        with open(temp_path, 'w', encoding='utf-8') as f:
            json.dump(user_signals, f, ensure_ascii=False, indent=2)
        # Atomically replace the original file
        shutil.move(temp_path, settings.SIGNALS_FILE)
    except Exception as e:
        logger.error(f"Could not save signals to {settings.SIGNALS_FILE}: {e}")


# ─── FSM States ──────────────────────────────────────────────────────────────

class AlertStates(StatesGroup):
    waiting_for_metric = State()
    waiting_for_symbol = State()
    waiting_for_price = State()


class PriceStates(StatesGroup):
    waiting_for_symbol = State()


class ForecastStates(StatesGroup):
    waiting_for_symbol = State()


# ─── Formatting helpers ──────────────────────────────────────────────────────

async def send_with_flood_control(bot: Bot, chat_id: int, text: str, parse_mode: str = "HTML") -> bool:
    """Send message with flood control handling. Returns True if sent successfully."""
    import re
    
    max_retries = 3
    for attempt in range(max_retries):
        try:
            await bot.send_message(chat_id, text, parse_mode=parse_mode)
            return True
        except Exception as e:
            error_str = str(e).lower()
            
            # Flood control - wait and retry
            if ("flood control exceeded" in error_str or "too many requests" in error_str):
                match = re.search(r'retry in (\d+)', str(e))
                if match:
                    retry_after = int(match.group(1))
                    # Cap the wait time to 60 seconds between retries
                    wait_time = min(retry_after, 60)
                    logger.warning(f"Flood control for {chat_id}: waiting {wait_time}s (attempt {attempt + 1}/{max_retries})")
                    if attempt < max_retries - 1:
                        await asyncio.sleep(wait_time)
                        continue
                logger.error(f"Flood control retry limit exceeded for {chat_id}")
                return False
            
            # Permanent errors - don't retry
            if ("bot was blocked" in error_str or
                "user is deactivated" in error_str or
                "chat not found" in error_str or
                "chat_id is invalid" in error_str or
                "user_is_bot" in error_str):
                logger.warning(f"Permanent error for {chat_id}: {e}")
                return False
            
            # Other errors - log and return
            logger.warning(f"Send failed for {chat_id}: {e}")
            return False
    
    return False


def fmt_price(price: float) -> str:
    """Format price with appropriate decimal places"""
    if price >= 1000:
        return f"${price:,.2f}"
    elif price >= 1:
        return f"${price:,.4f}"
    elif price >= 0.01:
        return f"${price:.6f}"
    else:
        return f"${price:.8f}"


def fmt_large(value: float) -> str:
    """Format large numbers (market cap, volume)"""
    if value >= 1_000_000_000_000:
        return f"${value / 1_000_000_000_000:.2f}T"
    elif value >= 1_000_000_000:
        return f"${value / 1_000_000_000:.2f}B"
    elif value >= 1_000_000:
        return f"${value / 1_000_000:.2f}M"
    else:
        return f"${value:,.0f}"


def fmt_change(pct: float) -> str:
    """Format percentage change with emoji"""
    arrow = "📈" if pct >= 0 else "📉"
    sign = "+" if pct >= 0 else ""
    return f"{arrow} {sign}{pct:.2f}%"


# Cache map from symbol -> coin id (used to build CryptoLogos URLs)
_logo_slug_map: Dict[str, str] = {}


def get_coin_logo_url(symbol: str, size: int = 200) -> str:
    """Return a URL to a crypto logo.

    Prefer CryptoLogos.cc for known coins (by slug/id) and fall back to Cryptoicons.org.
    """

    sym = symbol.strip().upper()
    if not sym:
        sym = "BTC"

    # Some common coins have well-known CryptoLogos slugs.
    slug_map = {
        "BTC": "bitcoin",
        "ETH": "ethereum",
        "USDT": "tether",
        "USDC": "usd-coin",
        "BNB": "binance-coin",
        "XRP": "ripple",
        "ADA": "cardano",
        "SOL": "solana",
        "DOGE": "dogecoin",
        "DOT": "polkadot",
        "MATIC": "polygon",
        "SHIB": "shiba-inu",
        "TRX": "tron",
        "AVAX": "avalanche",
        "UNI": "uniswap",
        "LINK": "chainlink",
        "LTC": "litecoin",
        "BCH": "bitcoin-cash",
        "XLM": "stellar",
        "ETC": "ethereum-classic",
        "FIL": "filecoin",
        "VET": "vechain",
        "ICP": "internet-computer",
        "AXS": "axie-infinity",
        "ATOM": "cosmos",
        "MANA": "decentraland",
        "SAND": "the-sandbox",
        "LDO": "lido-dao",
        "HBAR": "hedera-hashgraph",
        "FTM": "fantom",
        "XMR": "monero",
        "EOS": "eos",
        "KSM": "kusama",
        "ALGO": "algorand",
        "COMP": "compound",
        "AAVE": "aave",
    }

    slug = slug_map.get(sym) or _logo_slug_map.get(sym)
    if slug:
        # CryptoLogos expects: /logos/{slug}-{symbol}-logo.png
        return f"https://cryptologos.cc/logos/{slug}-{sym.lower()}-logo.png"

    # Fallback to Cryptoicons if we don't have a known slug
    return f"https://cryptoicons.org/api/icon/{sym.lower()}/{size}"


async def populate_logo_slug_map():
    """Populate the in-memory symbol->slug map from the price tracker (CoinGecko IDs)."""
    global _logo_slug_map
    try:
        coins = await tracker.get_top_coins(100)
        for coin in coins:
            # CoinGecko id usually matches CryptoLogos slug
            _logo_slug_map[coin.symbol] = coin.id

        # Persist map for inspection/debugging
        try:
            with open("logo_slug_map.json", "w", encoding="utf-8") as f:
                json.dump(_logo_slug_map, f, ensure_ascii=False, indent=2)
            logger.info(f"Saved logo slug map for {len(_logo_slug_map)} symbols to logo_slug_map.json")
        except Exception as e:
            logger.warning(f"Could not write logo_slug_map.json: {e}")

    except Exception:
        # If something fails (e.g., no network), we just keep the manual map
        pass


# Liquidation tracking state / helpers
_last_liquidation_time: Dict[str, int] = {}


async def fetch_liquidations(symbol: str, limit: int = 20) -> List[Dict[str, Any]]:
    """Fetch recent liquidation orders for a symbol from Binance Futures."""
    if not tracker.session:
        await tracker.start()

    url = "https://fapi.binance.com/fapi/v1/forceOrders"
    params = {"symbol": symbol.upper(), "limit": limit}

    try:
        async with tracker.session.get(url, params=params, timeout=10) as resp:
            if resp.status != 200:
                logger.warning(f"Binance liquidation API returned {resp.status} for {symbol}")
                return []
            data = await resp.json()
            if isinstance(data, list):
                return data
            return []
    except Exception as e:
        logger.warning(f"Error fetching liquidations for {symbol}: {e}")
        return []


def format_liquidations(symbol: str, events: List[Dict[str, Any]]) -> str:
    """Format a list of liquidation events into a message."""
    if not events:
        return f"🔎 Нет новых ликвидаций для {symbol}."

    lines = [f"💥 <b>Ликвидации {symbol}</b> (последние {len(events)}):\n"]
    for ev in events:
        side = ev.get("side") or "N/A"
        price = ev.get("price") or ev.get("avgPrice") or 0
        qty = ev.get("quantity") or ev.get("origQty") or ev.get("vol") or 0
        time_ms = ev.get("time") or ev.get("timestamp")
        when = "?"
        if isinstance(time_ms, (int, float)):
            when = datetime.fromtimestamp(time_ms / 1000, tz=timezone.utc).strftime("%H:%M:%S UTC")
        lines.append(
            f"• {side} {qty} @ {price} ({when})"
        )
    lines.append("\n⚠️ Данные из Binance Futures (force orders)")
    return "\n".join(lines)


async def fetch_binance_klines(symbol: str, interval: str, limit: int = 50) -> List[List[Any]]:
    """Fetch recent candlesticks from Binance Futures API."""

    if not tracker.session:
        await tracker.start()

    # Используем Futures API вместо Spot
    url = "https://fapi.binance.com/fapi/v1/klines"
    params = {
        "symbol": symbol.upper(),
        "interval": interval,
        "limit": limit,
    }

    try:
        async with tracker.session.get(url, params=params, timeout=10) as resp:
            if resp.status != 200:
                logger.warning(f"Binance Futures klines API returned {resp.status} for {symbol} {interval}")
                return []
            data = await resp.json()
            if isinstance(data, list):
                return data
            return []
    except Exception as e:
        logger.warning(f"Error fetching Futures klines for {symbol} {interval}: {e}")
        return []


async def fetch_binance_ticker_price(symbol: str) -> Optional[float]:
    """Fetch current price from Binance Futures ticker (more accurate than candle close)."""
    if not tracker.session:
        await tracker.start()

    url = "https://fapi.binance.com/fapi/v1/ticker/price"
    params = {"symbol": symbol.upper()}

    try:
        async with tracker.session.get(url, params=params, timeout=aiohttp.ClientTimeout(total=5)) as resp:
            if resp.status != 200:
                logger.debug(f"Ticker API status {resp.status} for {symbol}")
                return None
            data = await resp.json()
            if isinstance(data, dict) and "price" in data:
                price = float(data["price"])
                logger.debug(f"Ticker {symbol}: {price}")
                return price
            logger.debug(f"Ticker API invalid response for {symbol}: {data}")
            return None
    except asyncio.TimeoutError:
        logger.debug(f"Ticker API timeout for {symbol}")
        return None
    except Exception as e:
        logger.debug(f"Error fetching ticker price for {symbol}: {e}")
        return None


def compute_sma(values: List[float], period: int) -> Optional[float]:
    """Simple moving average."""
    if not values or len(values) < period:
        return None
    return sum(values[-period:]) / period



# helper to call synchronous forecast code without blocking the loop
async def _get_forecast(symbol: str, interval: str):
    loop = asyncio.get_running_loop()
    return await loop.run_in_executor(None, get_forecast, symbol, interval)


async def compute_indicator_signal(symbol: str, interval: str):
    """Fetch candles and return (direction, price, detail) based on RSI/MACD.

    Direction is one of "LONG", "SHORT" or "FLAT".
    """
    candles = await fetch_binance_klines(symbol, interval, limit=250)
    if not candles:
        raise RuntimeError("no candle data")
    closes = [float(c[4]) for c in candles if len(c) > 4]
    last = closes[-1] if closes else None
    if last is None:
        raise RuntimeError("no close prices")

    rsi = _rsi(closes, 14)
    macd_vals = _macd_hist(closes)
    if macd_vals is None:
        raise RuntimeError("not enough data for MACD")
    macd_line, signal_line, hist = macd_vals

    # Relaxed rules for more frequent signals:
    # LONG: MACD histogram positive OR (RSI > 50 and rising momentum)
    # SHORT: MACD histogram negative OR (RSI < 50 and falling momentum)
    if hist > 0 or (rsi > 50 and rsi < 70):
        direction = "LONG"
    elif hist < 0 or (rsi < 50 and rsi > 30):
        direction = "SHORT"
    else:
        direction = "FLAT"

    details = (f"RSI14={rsi:.2f}, MACD={macd_line:.2f}, "
               f"Signal={signal_line:.2f}, Hist={hist:.4f}")
    return direction, last, details


async def build_auto_signal_message() -> str:
    """Construct auto-signal text using RSI+MACD indicators.

    For each symbol/timeframe the helper `compute_indicator_signal` is called.
    It returns a direction (`LONG`/`SHORT`/`FLAT`), last price and a detail
    string containing RSI and MACD values. Only non-`FLAT` signals are
    included in the output, which is grouped by timeframe.

    This replaces the previous SMA-based forecast logic with a more
    indicator-focused approach to meet user request.
    """

    lines = [
        "📡 <b>Автосигналы (Binance)</b>",
        f"⏱ Временные рамки: {', '.join(settings.AUTO_SIGNAL_TIMEFRAMES)}",
        f"💎 Монеты: {', '.join(settings.AUTO_SIGNAL_SYMBOLS)}",
        "",
    ]

    for tf in settings.AUTO_SIGNAL_TIMEFRAMES:
        lines.append(f"<b>⏳ Таймфрейм: {tf}</b>")
        for sym in settings.AUTO_SIGNAL_SYMBOLS:
            try:
                direction, entry, details = await compute_indicator_signal(sym, tf)
            except Exception as e:
                lines.append(f"{sym}: ошибка индикатора ({e})")
                continue

            if direction == "FLAT":
                lines.append(f"{sym}: нет сигнала")
                continue

            if direction == "LONG":
                tp1 = entry * 1.01
                tp2 = entry * 1.02
                tp3 = entry * 1.03
                sl = entry * 0.99
                trend_label = "Лонг"
                trend_emoji = "🟢"
            else:
                tp1 = entry * 0.99
                tp2 = entry * 0.98
                tp3 = entry * 0.97
                sl = entry * 1.01
                trend_label = "Шорт"
                trend_emoji = "🔴"

            # format signal with entry / take profit (3 levels) / stop loss as requested by user
            lines.append(
                f"{trend_emoji} {trend_label} {sym} — точка входа {fmt_price(entry)}, "
                f"тейк профит 1 {fmt_price(tp1)}, тейк профит 2 {fmt_price(tp2)}, тейк профит 3 {fmt_price(tp3)}, "
                f"стоп лос {fmt_price(sl)}"
            )
        lines.append("")

    lines.append(f"🕒 Авторассылка каждые {settings.AUTO_SIGNAL_INTERVAL} сек.")
    return "\n".join(lines)


@router.message(Command("signals_tf"))
async def cmd_signals_tf(message: Message, state: FSMContext):
    """Command handler that simply shows the current auto‑signal message.

    The complex logic is already encapsulated in `build_auto_signal_message`, so
    the handler merely clears the FSM state, builds the message, and responds
    with the appropriate subscription keyboard.
    """

    await state.clear()
    text = await build_auto_signal_message()
    is_sub = message.from_user.id in signal_subscribers
    await message.answer(
        text,
        parse_mode="HTML",
        reply_markup=signal_subscribe_keyboard(is_sub),
    )


def coin_icon(symbol: str) -> str:
    """Return a small emoji/icon for a given coin symbol.

    For a fixed set of popular coins we provide custom emojis (using emoji aliases).
    For others, we fall back to a deterministic per-letter emoji so every coin has an icon.
    """

    icon_map = {
        "BTC": ":bitcoin:",
        "ETH": ":ethereum:",
        "USDT": ":green_square:",
        "USDC": ":blue_square:",
        "BNB": ":yellow_square:",
        "XRP": ":droplet:",
        "ADA": ":purple_circle:",
        "SOL": ":sunny:",
        "DOGE": ":dog:",
        "DOT": ":black_circle:",
        "MATIC": ":purple_square:",
        "SHIB": ":fox_face:",
        "TRX": ":red_triangle_pointed_up:",
        "AVAX": ":snowflake:",
        "UNI": ":dna:",
        "LINK": ":link:",
        "LTC": ":sparkle:",
        "BCH": ":green_heart:",
        "XLM": ":star2:",
        "ETC": ":pick:",
        "FIL": ":file_folder:",
        "VET": ":package:",
        "ICP": ":brain:",
        "AXS": ":video_game:",
        "ATOM": ":shamrock:",
        "MANA": ":compass:",
        "SAND": ":beach_umbrella:",
        "LDO": ":parachute:",
        "HBAR": ":herb:",
        "MIOTA": ":cyclone:",
        "FTM": ":ghost:",
        "XMR": ":male_detective:",
        "EOS": ":magic_wand:",
        "KSM": ":pushpin:",
        "ALGO": ":large_blue_diamond:",
        "MKR": ":gear:",
        "CRV": ":cyclone:",
        "INJ": ":rocket:",
        "LRC": ":thread:",
        "NEAR": ":globe_with_meridians:",
        "ZEC": ":shield:",
        "ZIL": ":gem:",
        "SNX": ":gear:",
        "QNT": ":brain:",
        "COMP": ":classical_building:",
        "DCR": ":coin:",
        "OKB": ":orange_circle:",
        "FTT": ":bar_chart:",
        "RUNE": ":dagger:",
        "GRT": ":spider_web:",
        "RPL": ":wrench:",
        "AR": ":file_cabinet:",
        "CHZ": ":meat_on_bone:",
        "ENJ": ":video_game:",
        "BAT": ":bat:",
        "RSR": ":chart_with_downwards_trend:",
        "UMA": ":paperclip:",
        "REN": ":link:",
        "1INCH": ":mechanical_arm:",
        "AAVE": ":ghost:",
        "SUSHI": ":fish_cake:",
        "CELO": ":cherries:",
        "NEO": ":green_circle:",
        "STX": ":rock:",
        "DGB": ":bricks:",
        "KAVA": ":shield:",
        "CHSB": ":credit_card:",
        "GMT": ":earth_americas:",
        "GALA": ":joystick:",
        "RARI": ":unicorn_face:",
        "MASK": ":performing_arts:",
        "DYDX": ":scales:",
        "OP": ":puzzle_piece:",
        "CELR": ":satellite:",
        "ANKR": ":satellite_orbital:",
        "PAXG": ":first_place_medal:",
        "USDP": ":green_circle:",
        "ARBI": ":bricks:",
        "ARB": ":bricks:",
        "SUI": ":magic_wand:",
        "APT": ":compass:",
        "LUNA": ":crescent_moon:",
        "FLR": ":cherry_blossom:",
        "OCEAN": ":ocean:",
        "NEXO": ":bank:",
        "GNO": ":blue_book:",
        "OXT": ":satellite:",
        "FXS": ":hammer_and_wrench:",
        "RENB": ":link:",
        "ROSE": ":rose:",
        "COTI": ":credit_card:",
        "AGIX": ":robot:",
        "KNC": ":crossed_swords:",
        "JST": ":green_circle:",
        "ILLU": ":sparkles:",
        "BAL": ":scales:",
        "FORTH": ":triangular_flag_on_post:",
        "SXP": ":currency_exchange:",
        "RAD": ":magnet:",
        "PHB": ":magnifying_glass_tilted_left:",
    }

    symbol = symbol.strip().upper()
    if not symbol:
        return "🪙"

    if symbol in icon_map:
        return emoji.emojize(icon_map[symbol], language="alias")

    # If it starts with a digit, use the corresponding number emoji
    digit_emoji = {
        "0": "0️⃣",
        "1": "1️⃣",
        "2": "2️⃣",
        "3": "3️⃣",
        "4": "4️⃣",
        "5": "5️⃣",
        "6": "6️⃣",
        "7": "7️⃣",
        "8": "8️⃣",
        "9": "9️⃣",
    }
    first = symbol[0]
    if first in digit_emoji:
        return digit_emoji[first]

    # Fallback: use regional indicator letter emoji (so every symbol has an icon)
    if "A" <= first <= "Z":
        return chr(0x1F1E6 + (ord(first) - ord("A")))

    return "🪙"


async def answer_photo_safe(message: Message, photo: str, caption: str, **kwargs) -> None:
    """Send photo with fallback to text if Telegram can't fetch the URL."""
    try:
        await message.answer_photo(photo=photo, caption=caption, **kwargs)
    except TelegramBadRequest as e:
        if "failed to get HTTP URL content" in str(e):
            await message.answer(caption, **kwargs)
        else:
            raise


def liquidation_subscribe_keyboard(is_subscribed: bool) -> InlineKeyboardMarkup:
    """Keyboard for subscribing/unsubscribing to liquidation alerts."""
    buttons = []
    if is_subscribed:
        buttons.append([
            InlineKeyboardButton(
                text="🔕 Отписаться от ликвидаций",
                callback_data="liquidation_unsubscribe",
            )
        ])
    else:
        buttons.append([
            InlineKeyboardButton(
                text="🔔 Подписаться на ликвидации",
                callback_data="liquidation_subscribe",
            )
        ])
    buttons.append([
        InlineKeyboardButton(text="◀️ Назад", callback_data="back_to_menu"),
    ])
    return InlineKeyboardMarkup(inline_keyboard=buttons)


def signal_subscribe_keyboard(is_subscribed: bool) -> InlineKeyboardMarkup:
    """Keyboard for subscribing/unsubscribing to auto signal broadcasts."""
    buttons = []
    if is_subscribed:
        buttons.append([
            InlineKeyboardButton(
                text="🔕 Отписаться от автосигналов",
                callback_data="signal_unsubscribe",
            )
        ])
    else:
        buttons.append([
            InlineKeyboardButton(
                text="🔔 Подписаться на автосигналы",
                callback_data="signal_subscribe",
            )
        ])
    buttons.append([
        InlineKeyboardButton(text="◀️ Назад", callback_data="back_to_menu"),
    ])
    return InlineKeyboardMarkup(inline_keyboard=buttons)


@router.message(Command("liquidations"))
async def cmd_liquidations(message: Message, state: FSMContext):
    await state.clear()

    parts = message.text.split(maxsplit=1)
    symbols = settings.LIQUIDATION_SYMBOLS
    if len(parts) > 1 and parts[1].strip():
        symbols = [parts[1].strip().upper()]

    all_lines = []
    for sym in symbols:
        events = await fetch_liquidations(sym, limit=20)
        formatted = format_liquidations(sym, events)
        all_lines.append(formatted)

    is_sub = message.from_user.id in liquidation_subscribers
    await message.answer(
        "\n\n".join(all_lines),
        reply_markup=liquidation_subscribe_keyboard(is_sub),
        parse_mode="HTML",
    )


@router.message(Command("signal_subscribe"))
async def cmd_signal_subscribe(message: Message, state: FSMContext):
    await state.clear()
    uid = message.from_user.id
    signal_subscribers.add(uid)
    save_signal_subscribers()
    await message.answer(
        "✅ Вы подписаны на автосигналы (1ч/30м/5м).",
        reply_markup=signal_subscribe_keyboard(True),
        parse_mode="HTML",
    )


@router.message(Command("signal_unsubscribe"))
async def cmd_signal_unsubscribe(message: Message, state: FSMContext):
    await state.clear()
    uid = message.from_user.id
    signal_subscribers.discard(uid)
    save_signal_subscribers()
    await message.answer(
        "🔕 Вы отписаны от автосигналов.",
        reply_markup=signal_subscribe_keyboard(False),
        parse_mode="HTML",
    )


@router.callback_query(F.data == "liquidation_subscribe")
async def cb_liquidation_subscribe(callback: CallbackQuery):
    uid = callback.from_user.id
    liquidation_subscribers.add(uid)
    save_liquidation_subscribers()
    await callback.message.edit_reply_markup(reply_markup=liquidation_subscribe_keyboard(True))
    await callback.answer("✅ Подписка на ликвидации оформлена!")


@router.callback_query(F.data == "liquidation_unsubscribe")
async def cb_liquidation_unsubscribe(callback: CallbackQuery):
    uid = callback.from_user.id
    liquidation_subscribers.discard(uid)
    save_liquidation_subscribers()
    await callback.message.edit_reply_markup(reply_markup=liquidation_subscribe_keyboard(False))
    await callback.answer("🔕 Подписка на ликвидации отменена")


@router.callback_query(F.data == "signal_subscribe")
async def cb_signal_subscribe(callback: CallbackQuery):
    uid = callback.from_user.id
    signal_subscribers.add(uid)
    save_signal_subscribers()
    await callback.message.edit_reply_markup(reply_markup=signal_subscribe_keyboard(True))
    await callback.answer("✅ Подписка на автосигналы оформлена!")


@router.callback_query(F.data == "signal_unsubscribe")
async def cb_signal_unsubscribe(callback: CallbackQuery):
    uid = callback.from_user.id
    signal_subscribers.discard(uid)
    save_signal_subscribers()
    await callback.message.edit_reply_markup(reply_markup=signal_subscribe_keyboard(False))
    await callback.answer("🔕 Подписка на автосигналы отменена")


@router.message(Command("signal"))
async def cmd_signal(message: Message, state: FSMContext):
    await state.clear()
    parts = message.text.split(maxsplit=6)
    if len(parts) < 6:
        await message.answer(
            "📌 Использование: /signal <символ> <вход> <tp1> <tp2> <tp3> <sl>\n"
            "Пример: /signal BTCUSDT 62000 63000 64000 65000 60000",
        )
        return

    _, symbol, entry, tp1, tp2, tp3, sl = parts
    symbol = symbol.upper()

    # Save user signal with 3 take profit levels
    uid = str(message.from_user.id)
    user_signals.setdefault(uid, []).append(
        {
            "symbol": symbol,
            "entry": entry,
            "tp1": tp1,
            "tp2": tp2,
            "tp3": tp3,
            "sl": sl,
            "ts": int(time.time()),
        }
    )
    save_signals()

    logo_url = get_coin_logo_url(symbol, size=200)
    icon = coin_icon(symbol)

    text = (
        f"🟢 <b>Сигнал</b> — <code>{symbol}</code> {icon}\n\n"
        f"📌 <b>Точка входа:</b> <code>{entry}</code>\n"
        f"🎯 <b>Take Profit 1:</b> <code>{tp1}</code>\n"
        f"🎯 <b>Take Profit 2:</b> <code>{tp2}</code>\n"
        f"🎯 <b>Take Profit 3:</b> <code>{tp3}</code>\n"
        f"🛑 <b>Stop Loss:</b> <code>{sl}</code>\n\n"
        f"🕒 <i>{now_msk()}</i>"
    )

    await answer_photo_safe(
        message,
        photo=logo_url,
        caption=text,
        parse_mode="HTML",
    )


@router.message(Command("ai"))
async def cmd_ai_trend(message: Message):
    """Show AI trend analysis summary"""
    try:
        summary = ai_analyzer.get_trend_summary()
        
        # Add error analysis
        error_reports = ai_analyzer.analyze_errors()
        if error_reports:
            summary += "\n\n⚠️ <b>Ошибки бота:</b>"
            for report in error_reports[:3]:  # Top 3 errors
                summary += f"\n• {report.error_type}: {report.suggestion}"
        
        await message.answer(summary, parse_mode="HTML")
    except Exception as e:
        logger.error(f"AI trend command error: {e}")
        await message.answer("🤖 AI анализ временно недоступен")


@router.message(Command("aitrends"))
async def cmd_ai_trends(message: Message):
    """Show AI trend change alerts"""
    try:
        alerts = ai_controller.get_trend_alerts()
        
        if not alerts:
            await message.answer("ℹ️ <b>Нет уведомлений о смене тренда</b>\n\nAI отслеживает рынок и уведомит при изменении тренда.")
            return
        
        lines = ["🚨 <b>AI Уведомления о тренде</b>", "━━━━━━━━━━━━━━━━━━━━"]
        
        for alert in reversed(alerts):  # Новые сверху
            time_ago = int(time.time() - alert.timestamp)
            if time_ago < 60:
                time_str = f"{time_ago} сек назад"
            elif time_ago < 3600:
                time_str = f"{time_ago // 60} мин назад"
            else:
                time_str = f"{time_ago // 3600} ч назад"
            
            lines.append(f"\n{alert.message}")
            lines.append(f"<i>{time_str}</i>")
        
        await message.answer("\n".join(lines), parse_mode="HTML")
    except Exception as e:
        logger.error(f"AI trends command error: {e}")
        await message.answer("🤖 AI уведомления временно недоступны")


@router.message(Command("aistatus"))
async def cmd_ai_status(message: Message):
    """Show full AI controller status"""
    try:
        report = ai_controller.get_status_report()
        await message.answer(report, parse_mode="HTML")
    except Exception as e:
        logger.error(f"AI status command error: {e}")
        await message.answer("🤖 AI статус временно недоступен")


@router.message(Command("signals"))
async def cmd_signals(message: Message, state: FSMContext):
    await state.clear()
    uid = str(message.from_user.id)
    signals = user_signals.get(uid, [])

    if not signals:
        await message.answer(
            "📭 У вас нет сохранённых сигналов. Создайте их командой /signal.",
            parse_mode="HTML",
        )
        return

    lines = ["📌 <b>Ваши сигналы:</b>\n"]
    for i, s in enumerate(signals[-20:], start=1):
        ts = s.get("ts")
        when = "?"
        if isinstance(ts, (int, float)):
            when = datetime.fromtimestamp(ts, tz=timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
        
        # Get TP values (support both old and new format)
        tp1 = s.get("tp1") or s.get("tp")
        tp2 = s.get("tp2", "—")
        tp3 = s.get("tp3", "—")
        
        lines.append(
            f"{i}. <b>{s.get('symbol')}</b> — вход {s.get('entry')}, "
            f"TP1: {tp1}, TP2: {tp2}, TP3: {tp3}, SL: {s.get('sl')} \n   "
            f"<i>{when}</i>"
        )

    await message.answer("\n".join(lines), parse_mode="HTML")


def now_msk() -> str:
    """Return current time in MSK timezone"""
    utc_now = datetime.now(timezone.utc)
    msk_offset = 3 * 3600
    msk_ts = utc_now.timestamp() + msk_offset
    msk_dt = datetime.utcfromtimestamp(msk_ts)
    return msk_dt.strftime("%H:%M:%S МСК")


# ─── Message formatters ──────────────────────────────────────────────────────

COINS_PER_PAGE = 10


def format_top_coins_page(
    coins,
    page: int,
    count: int,
    include_timestamp: bool = True,
) -> str:
    """Format a page of the top coins list

    Args:
        coins: list of coin objects
        page: zero-based page index
        count: how many coins overall to consider (usually 10/25/50/100)
        include_timestamp: whether to append the "Обновлено" line (auto-updates omit it)
    """
    start = page * COINS_PER_PAGE
    end = min(start + COINS_PER_PAGE, len(coins))
    page_coins = coins[start:end]
    total_pages = (len(coins) + COINS_PER_PAGE - 1) // COINS_PER_PAGE

    lines = [
        f"👥 Подписчиков: <b>{len(subscribers)}</b>\n",
        f"📊 <b>Топ {count} криптовалют по капитализации</b>\n"
        f"<i>Страница {page + 1}/{total_pages}</i>\n",
    ]

    for coin in page_coins:
        change_str = fmt_change(coin.price_change_percentage_24h)
        icon = coin_icon(coin.symbol)
        lines.append(
            f"<b>{coin.rank:2d}. {icon} {coin.name} ({coin.symbol})</b>\n"
            f"   💰 {fmt_price(coin.price)} | {change_str}\n"
            f"   Cap: {fmt_large(coin.market_cap)} | Vol: {fmt_large(coin.volume_24h)}\n"
        )

    if include_timestamp:
        lines.append(f"🕐 <i>Обновлено: {now_msk()}</i>")
    return "\n".join(lines)


def format_coin_detail(coin) -> str:
    """Format detailed info for a single coin"""
    change_str = fmt_change(coin.price_change_percentage_24h)
    return (
        f"<b>{coin_icon(coin.symbol)} {coin.name} ({coin.symbol})</b>\n\n"
        f"💰 <b>Цена:</b> {fmt_price(coin.price)}\n"
        f"📊 <b>Изменение 24ч:</b> {change_str}\n"
        f"📈 <b>Макс 24ч:</b> {fmt_price(coin.high_24h)}\n"
        f"📉 <b>Мин 24ч:</b> {fmt_price(coin.low_24h)}\n"
        f"🏆 <b>Рейтинг:</b> #{coin.rank}\n"
        f"💎 <b>Капитализация:</b> {fmt_large(coin.market_cap)}\n"
        f"📊 <b>Объём 24ч:</b> {fmt_large(coin.volume_24h)}\n\n"
        f"🕐 <i>Обновлено: {now_msk()}</i>"
    )


def format_gainers_losers(coins, mode: str) -> str:
    """Format gainers or losers list"""
    title = "📈 <b>Топ 10 Растущих монет (24ч)</b>" if mode == "gainers" else "📉 <b>Топ 10 Падающих монет (24ч)</b>"
    lines = [f"{title}\n"]
    for i, coin in enumerate(coins, 1):
        change_str = fmt_change(coin.price_change_percentage_24h)
        lines.append(
            f"{i:2d}. <b>{coin.symbol}</b> {fmt_price(coin.price)} | {change_str}"
        )
    lines.append(f"\n🕐 <i>Обновлено: {now_msk()}</i>")
    return "\n".join(lines)


def format_user_alerts(uid: int) -> str:
    """Format user's alert list"""
    alerts = user_alerts.get(str(uid), [])
    if not alerts:
        return "🔕 <b>У вас нет активных алертов.</b>\n\nИспользуйте кнопку «Добавить алерт»."

    lines = ["🔔 <b>Ваши активные алерты:</b>\n"]
    for i, alert in enumerate(alerts, 1):
        direction_label = "выше" if alert["direction"] == "above" else "ниже"
        metric = alert.get("metric", "price")
        formatted = fmt_large(alert["target_value"]) if metric == "volume" else fmt_price(alert["target_value"])
        label = "объёма" if metric == "volume" else "цены"

        icon = coin_icon(alert['symbol'])
        lines.append(
            f"{i}. <b>{icon} {alert['symbol']}</b> {direction_label} {label} {formatted}"
        )
    return "\n".join(lines)


def format_subscribe_status(uid: int) -> str:
    """Format subscription status message"""
    is_sub = uid in subscribers
    status = "✅ <b>Вы подписаны</b> на обновления цен." if is_sub else "❌ <b>Вы не подписаны</b> на обновления цен."
    interval_min = settings.SUBSCRIBE_INTERVAL // 60
    return (
        f"📡 <b>Подписка на обновления</b>\n\n"
        f"{status}\n\n"
        f"📊 При подписке вы будете получать топ-10 монет "
        f"каждые {interval_min} мин."
    )


# ─── Forecast helper (from original Crypto bot) ──────────────────────────────

Direction = Literal["UP", "DOWN", "FLAT"]


@dataclass
class Forecast:
    symbol: str
    interval: str
    direction: Direction
    confidence: float
    price: float
    score: float
    timestamp_utc: str
    details: str


def _ema(values: List[float], period: int) -> float:
    if len(values) < period:
        raise ValueError(f"Not enough data for EMA({period})")
    mult = 2 / (period + 1)
    ema_val = statistics.fmean(values[:period])
    for v in values[period:]:
        ema_val = (v - ema_val) * mult + ema_val
    return ema_val


def _rsi(values: List[float], period: int = 14) -> float:
    if len(values) < period + 1:
        raise ValueError(f"Not enough data for RSI({period})")
    gains = losses = 0.0
    for i in range(-period, 0):
        change = values[i] - values[i - 1]
        if change > 0:
            gains += change
        else:
            losses -= change
    avg_gain = gains / period
    avg_loss = losses / period
    if avg_loss == 0:
        return 100.0
    rs = avg_gain / avg_loss
    return 100 - (100 / (1 + rs))


def _momentum(values: List[float], lookback: int = 5) -> float:
    if len(values) < lookback + 1:
        raise ValueError(f"Not enough data for Momentum({lookback})")
    old = values[-1 - lookback]
    return 0.0 if old == 0 else (values[-1] - old) / old


def _macd_hist(values: List[float]) -> Optional[Tuple[float, float, float]]:
    """Compute last MACD line, signal line and histogram.

    Uses standard periods (12,26,9). Returns None if not enough data.
    """
    n = len(values)
    if n < 26 + 9:
        return None

    macd_series: List[float] = []
    # compute EMA12 and EMA26 for each prefix starting at length 26
    for i in range(26, n + 1):
        try:
            ema12_val = _ema(values[:i], 12)
            ema26_val = _ema(values[:i], 26)
        except ValueError:
            continue
        macd_series.append(ema12_val - ema26_val)

    if len(macd_series) < 9:
        return None

    signal_line = _ema(macd_series, 9)
    macd_line = macd_series[-1]
    hist = macd_line - signal_line
    return macd_line, signal_line, hist


def get_forecast(symbol: str, interval: str = "15m") -> Forecast:
    """Fetch klines from Binance and compute forecast"""
    base_url = "https://api.binance.com"
    query = urllib.parse.urlencode({"symbol": symbol.upper(), "interval": interval, "limit": 250})
    url = f"{base_url}/api/v3/klines?{query}"

    with urllib.request.urlopen(url, timeout=20) as resp:
        if resp.status != 200:
            raise RuntimeError(f"Binance API error: HTTP {resp.status}")
        data = json.loads(resp.read().decode("utf-8"))

    if not isinstance(data, list) or len(data) == 0:
        raise RuntimeError("Empty klines response from Binance")

    closes = [float(k[4]) for k in data]
    price = closes[-1]

    ema_fast = _ema(closes, 12)
    ema_slow = _ema(closes, 26)
    # 🎯 BB+MTF STRATEGY INJECTION
    try:
        import pandas as pd
        # 1. Ищем сырые данные (списки списков)
        raw_1h = locals().get('candles_1h')
        raw_4h = locals().get('candles_4h')
        
        d1 = d4 = None
        
        # 2. Конвертируем в DataFrame, если нашли списки
        if raw_1h and isinstance(raw_1h[0], (list, tuple)):
            cols = ['time', 'open', 'high', 'low', 'close', 'volume']
            d1 = pd.DataFrame([r[:6] for r in raw_1h], columns=cols)
            d1['close'] = pd.to_numeric(d1['close'])
            d1['volume'] = pd.to_numeric(d1['volume'])
        
        if raw_4h and isinstance(raw_4h[0], (list, tuple)):
            cols = ['time', 'open', 'high', 'low', 'close', 'volume']
            d4 = pd.DataFrame([r[:6] for r in raw_4h], columns=cols)
            d4['close'] = pd.to_numeric(d4['close'])
            
        # 3. Запускаем стратегию
        if d1 is not None and d4 is not None:
            d1, d4 = calculate_bb_mtf_indicators(d1, d4)
            sig = get_bb_signal(d1, d4)
            if sig:
                direction = sig['direction']
                confidence = sig['confidence']
                entry, sl, tp1, tp2, reasons = sig['entry'], sig['sl'], sig['tp1'], sig['tp2'], sig['reasons']
                score = confidence / 100.0
    except Exception:
        pass  # ⬇️ Fallback на оригинальную логику

    confidence = min(99.0, max(1.0, abs(score) * 10000))

    return Forecast(
        symbol=symbol.upper(),
        interval=interval,
        direction=direction,
        confidence=confidence,
        price=price,
        score=score,
        timestamp_utc=datetime.now(timezone.utc).isoformat(timespec="seconds"),
        details=f"EMA12={ema_fast:.2f}, EMA26={ema_slow:.2f}, RSI14={rsi:.2f}, MOM5={mom:.5f}",
    )


# ─── Router & Handlers ────────────────────────────────────────────────────────


# ── /start ────────────────────────────────────────────────────────────────────

def get_main_menu_text() -> str:
    """Main menu header text with current subscriber count."""
    return (
        "👋 <b>Crypto Price Tracker</b> — сигналы на основе индикаторов\n"
        "────────────────────────\n"
        f"👥 Подписчиков: <b>{len(subscribers)}</b>\n"
        f"🕒 Обновление каждые {settings.UPDATE_INTERVAL} сек."
    )


@router.message(Command("start"))
async def cmd_start(message: Message, state: FSMContext):
    await state.clear()
    is_sub = message.from_user.id in subscribers

    # Отправляем приветствие с картинкой
    try:
        with open("/root/YadrenoVPN/welcome_image.png", "rb") as f:
            await message.answer_photo(
                photo=f,
                caption=get_main_menu_text(),
                reply_markup=subscribe_only_keyboard(is_sub)
            )
    except FileNotFoundError:
        logger.warning("Welcome image not found, sending text only")
        await message.answer(
            get_main_menu_text(),
            reply_markup=subscribe_only_keyboard(is_sub)
        )


@router.callback_query(F.data == "toggle_notifications")
async def handle_notification_button(callback: CallbackQuery):
    """Обработчик кнопки вкл/выкл уведомлений"""
    uid = callback.from_user.id
    is_sub = uid in subscribers

    if is_sub:
        # Выключаем уведомления
        subscribers.discard(uid)
        save_subscribers()
        await callback.message.edit_reply_markup(
            reply_markup=subscribe_only_keyboard(False)
        )
        await callback.answer("🔕 Уведомления ВЫКЛЮЧЕНЫ", show_alert=True)
    else:
        # Включаем уведомления
        subscribers.add(uid)
        save_subscribers()
        await callback.message.edit_reply_markup(
            reply_markup=subscribe_only_keyboard(True)
        )
        await callback.answer("✅ Уведомления ВКЛЮЧЕНЫ", show_alert=True)


@router.callback_query(F.data == "subscribe")
async def handle_subscribe(callback: CallbackQuery):
    """Обработчик кнопки подписки"""
    uid = callback.from_user.id
    subscribers.add(uid)
    save_subscribers()
    await callback.message.edit_reply_markup(
        reply_markup=subscribe_only_keyboard(True)
    )
    await callback.answer("✅ Уведомления ВКЛЮЧЕНЫ", show_alert=True)


@router.callback_query(F.data == "unsubscribe")
async def handle_unsubscribe(callback: CallbackQuery):
    """Обработчик кнопки отписки"""
    uid = callback.from_user.id
    subscribers.discard(uid)
    save_subscribers()
    await callback.message.edit_reply_markup(
        reply_markup=subscribe_only_keyboard(False)
    )
    await callback.answer("🔕 Уведомления ВЫКЛЮЧЕНЫ", show_alert=True)


# ── /help ─────────────────────────────────────────────────────────────────────

HELP_TEXT = (
    "📖 <b>Crypto Price Tracker Bot — Справка</b>\n\n"
    "<b>Команды:</b>\n"
    "/start — Главное меню\n"
    "/top — Топ монет по капитализации\n"
    "/price <символ> — Цена монеты (например /price BTC)\n"
    "/gainers — Топ-10 растущих монет за 24ч\n"
    "/losers — Топ-10 падающих монет за 24ч\n"
    "/alerts — Управление ценовыми алертами\n"
    "/signals — Показать ваши сигналы\n"
    "/signal <символ> <вход> <tp1> <tp2> <tp3> <sl> — Торговый сигнал (3 тейк-профита)\n"
    "/signals_tf — Сигналы (1ч/30м/5м) для BTC/ETH/ASTR/SOL\n"
    "/signal_subscribe — Подписаться на автосигналы\n"
    "/signal_unsubscribe — Отписаться от автосигналов\n"
    "/liquidations [символ] — Ликвидации (Binance Futures)\n"
    "/subscribe — Подписаться на обновления\n"
    "/unsubscribe — Отписаться от обновлений\n"
    "/forecast <символ> — Прогноз цены (например /forecast BTCUSDT)\n"
    "/ai — AI анализ трендов\n"
    "/aitrends — AI уведомления о смене тренда\n"
    "/aistatus — Полный статус AI контроллера\n"
    "/help — Эта справка\n\n"
    "<b>Источник данных:</b> CoinGecko Free API\n"
    "<b>Обновление:</b> каждые 60 секунд\n\n"
    "⚠️ <i>Информация носит ознакомительный характер и не является финансовым советом.</i>"
)


@router.message(Command("help"))
async def cmd_help(message: Message, state: FSMContext):
    await state.clear()
    await message.answer(HELP_TEXT, parse_mode="HTML")


# ── /top ──────────────────────────────────────────────────────────────────────

async def _get_top_coins_response(count: int, page: int = 0):
    coins = await tracker.get_top_coins(count)
    if not coins:
        return None, None

    total_pages = (len(coins) + COINS_PER_PAGE - 1) // COINS_PER_PAGE
    text = format_top_coins_page(coins, page, count)
    keyboard = top_coins_page_keyboard(page, total_pages, count)
    return text, keyboard


@router.message(Command("top"))
async def cmd_top(message: Message, state: FSMContext):
    await state.clear()
    await message.answer(
        "📊 <b>Выберите, сколько монет показать:</b>",
        reply_markup=top_coins_count_keyboard(),
        parse_mode="HTML",
    )


@router.callback_query(F.data == "menu_top")
async def cb_menu_top(callback: CallbackQuery, state: FSMContext):
    await state.clear()
    await callback.message.edit_text(
        "📊 <b>Выберите, сколько монет показать:</b>",
        reply_markup=top_coins_count_keyboard(),
        parse_mode="HTML",
    )
    await callback.answer()


@router.callback_query(F.data.startswith("top:"))
async def cb_top_count(callback: CallbackQuery):
    count = int(callback.data.split(":")[1])
    await callback.message.edit_text("⏳ Загружаю данные...", parse_mode="HTML")

    coins = await tracker.get_top_coins(count)
    if not coins:
        await callback.message.edit_text(
            "❌ Не удалось получить данные. Попробуйте позже.",
            reply_markup=back_keyboard(),
        )
        await callback.answer()
        return

    total_pages = (len(coins) + COINS_PER_PAGE - 1) // COINS_PER_PAGE
    text = format_top_coins_page(coins, 0, count)
    await callback.message.edit_text(
        text,
        reply_markup=top_coins_page_keyboard(0, total_pages, count),
        parse_mode="HTML",
    )
    await callback.answer()


@router.callback_query(F.data.startswith("top_page:"))
async def cb_top_page(callback: CallbackQuery):
    _, count_str, page_str = callback.data.split(":")
    count, page = int(count_str), int(page_str)

    coins = await tracker.get_top_coins(count)
    total_pages = (len(coins) + COINS_PER_PAGE - 1) // COINS_PER_PAGE

    if not coins:
        await callback.answer("❌ Ошибка получения данных", show_alert=True)
        return

    text = format_top_coins_page(coins, page, count)
    await callback.message.edit_text(
        text,
        reply_markup=top_coins_page_keyboard(page, total_pages, count),
        parse_mode="HTML",
    )
    await callback.answer()


@router.callback_query(F.data.startswith("top_refresh:"))
async def cb_top_refresh(callback: CallbackQuery):
    count = int(callback.data.split(":")[1])
    await callback.answer("🔄 Обновляю...")
    await tracker.force_refresh()
    coins = await tracker.get_top_coins(count)

    if not coins:
        await callback.message.edit_text(
            "❌ Не удалось получить данные.",
            reply_markup=back_keyboard(),
            parse_mode="HTML",
        )
        return

    total_pages = (len(coins) + COINS_PER_PAGE - 1) // COINS_PER_PAGE
    text = format_top_coins_page(coins, 0, count)
    await callback.message.edit_text(
        text,
        reply_markup=top_coins_page_keyboard(0, total_pages, count),
        parse_mode="HTML",
    )


# ── /price ────────────────────────────────────────────────────────────────────

@router.message(Command("price"))
async def cmd_price(message: Message, state: FSMContext):
    await state.clear()
    parts = message.text.split(maxsplit=1)
    if len(parts) < 2:
        await state.set_state(PriceStates.waiting_for_symbol)
        await message.answer(
            "💰 Введите символ монеты (например: <code>BTC</code>, <code>ETH</code>, <code>SOL</code>):",
            parse_mode="HTML",
            reply_markup=back_keyboard(),
        )
        return
    await _show_price(message, parts[1].strip(), state)


@router.callback_query(F.data == "menu_price")
async def cb_menu_price(callback: CallbackQuery, state: FSMContext):
    await state.set_state(PriceStates.waiting_for_symbol)
    await callback.message.edit_text(
        "💰 Введите символ монеты (например: <code>BTC</code>, <code>ETH</code>, <code>SOL</code>):",
        parse_mode="HTML",
        reply_markup=back_keyboard(),
    )
    await callback.answer()


@router.message(PriceStates.waiting_for_symbol)
async def price_symbol_input(message: Message, state: FSMContext):
    await state.clear()
    await _show_price(message, message.text.strip(), state)


async def _show_price(message: Message, query: str, state: FSMContext):
    wait = await message.answer("⏳ Ищу монету...")
    coin = await tracker.search_coin(query)
    try:
        await wait.delete()
    except Exception:
        pass

    if not coin:
        await message.answer(
            f"❌ Монета <b>{query.upper()}</b> не найдена в топ-100.\n\n"
            f"Проверьте символ и попробуйте снова.",
            reply_markup=back_keyboard(),
            parse_mode="HTML",
        )
        return

    text = format_coin_detail(coin)
    logo_url = get_coin_logo_url(coin.symbol)

    await answer_photo_safe(
        message,
        photo=logo_url,
        caption=text,
        reply_markup=coin_detail_keyboard(coin.symbol),
        parse_mode="HTML",
    )


@router.callback_query(F.data.startswith("price_refresh:"))
async def cb_price_refresh(callback: CallbackQuery):
    symbol = callback.data.split(":")[1]
    await callback.answer("🔄 Обновляю...")
    await tracker.force_refresh()
    coin = await tracker.get_coin_by_symbol(symbol)
    if not coin:
        await callback.message.edit_text(
            f"❌ Монета {symbol} не найдена в текущем топ-100.",
            reply_markup=back_keyboard(),
            parse_mode="HTML",
        )
        return

    text = format_coin_detail(coin)
    try:
        await callback.message.edit_caption(
            text,
            reply_markup=coin_detail_keyboard(coin.symbol),
            parse_mode="HTML",
        )
    except Exception:
        # Fallback: if message is not a photo, edit as text
        await callback.message.edit_text(
            text,
            reply_markup=coin_detail_keyboard(coin.symbol),
            parse_mode="HTML",
        )


# ── /gainers & /losers ────────────────────────────────────────────────────────

@router.message(Command("gainers"))
async def cmd_gainers(message: Message, state: FSMContext):
    await state.clear()
    await _show_gainers_losers(message, "gainers")


@router.message(Command("losers"))
async def cmd_losers(message: Message, state: FSMContext):
    await state.clear()
    await _show_gainers_losers(message, "losers")


@router.callback_query(F.data == "menu_gainers")
async def cb_menu_gainers(callback: CallbackQuery, state: FSMContext):
    await state.clear()
    await _show_gainers_losers_cb(callback, "gainers")


@router.callback_query(F.data == "menu_losers")
async def cb_menu_losers(callback: CallbackQuery, state: FSMContext):
    await state.clear()
    await _show_gainers_losers_cb(callback, "losers")


@router.callback_query(F.data == "refresh_gainers")
async def cb_refresh_gainers(callback: CallbackQuery):
    await callback.answer("🔄 Обновляю...")
    await tracker.force_refresh()
    await _show_gainers_losers_cb(callback, "gainers")


@router.callback_query(F.data == "refresh_losers")
async def cb_refresh_losers(callback: CallbackQuery):
    await callback.answer("🔄 Обновляю...")
    await tracker.force_refresh()
    await _show_gainers_losers_cb(callback, "losers")


async def _show_gainers_losers(message: Message, mode: str):
    wait = await message.answer("⏳ Загружаю данные...")
    if mode == "gainers":
        coins = await tracker.get_gainers(10)
    else:
        coins = await tracker.get_losers(10)
    try:
        await wait.delete()
    except Exception:
        pass

    if not coins:
        await message.answer("❌ Не удалось получить данные.", reply_markup=back_keyboard())
        return
    await message.answer(
        format_gainers_losers(coins, mode),
        reply_markup=gainers_losers_keyboard(mode),
        parse_mode="HTML",
    )


async def _show_gainers_losers_cb(callback: CallbackQuery, mode: str):
    if mode == "gainers":
        coins = await tracker.get_gainers(10)
    else:
        coins = await tracker.get_losers(10)

    if not coins:
        await callback.message.edit_text("❌ Не удалось получить данные.", reply_markup=back_keyboard())
        return
    await callback.message.edit_text(
        format_gainers_losers(coins, mode),
        reply_markup=gainers_losers_keyboard(mode),
        parse_mode="HTML",
    )


# ── /alerts ───────────────────────────────────────────────────────────────────

def format_user_alerts_for_admin(uid: int) -> str:
    """Format alerts for a specific user (admin view)."""
    alerts = user_alerts.get(str(uid), [])
    if not alerts:
        return f"🔕 У пользователя <b>{uid}</b> нет активных алертов."

    lines = [f"🔔 <b>Алерты пользователя {uid}:</b>\n"]
    for i, alert in enumerate(alerts, 1):
        direction_label = "выше" if alert["direction"] == "above" else "ниже"
        metric = alert.get("metric", "price")
        formatted = fmt_large(alert["target_value"]) if metric == "volume" else fmt_price(alert["target_value"])
        label = "объёма" if metric == "volume" else "цены"
        lines.append(
            f"{i}. <b>{alert['symbol']}</b> {direction_label} {label} {formatted}"
        )
    return "\n".join(lines)


@router.message(Command("alerts"))
async def cmd_alerts(message: Message, state: FSMContext):
    await state.clear()
    uid = message.from_user.id
    is_admin = uid in settings.ADMIN_IDS
    await message.answer(
        format_user_alerts(uid),
        reply_markup=alerts_menu_keyboard(is_admin=is_admin),
        parse_mode="HTML",
    )


@router.callback_query(F.data == "menu_alerts")
async def cb_menu_alerts(callback: CallbackQuery, state: FSMContext):
    await state.clear()
    uid = callback.from_user.id
    is_admin = uid in settings.ADMIN_IDS
    await callback.message.edit_text(
        format_user_alerts(uid),
        reply_markup=alerts_menu_keyboard(is_admin=is_admin),
        parse_mode="HTML",
    )
    await callback.answer()


@router.callback_query(F.data == "alert_admin_list")
async def cb_alert_admin_list(callback: CallbackQuery):
    uid = callback.from_user.id
    if uid not in settings.ADMIN_IDS:
        await callback.answer("Доступ запрещен", show_alert=True)
        return

    if not user_alerts:
        await callback.message.edit_text(
            "🔕 Нет зарегистрированных алертов.",
            reply_markup=alerts_menu_keyboard(is_admin=True),
            parse_mode="HTML",
        )
        await callback.answer()
        return

    user_ids = sorted(user_alerts.keys(), key=int)
    lines = ["👥 <b>Пользователи с алертами:</b>\n"]
    for i, u in enumerate(user_ids, 1):
        lines.append(f"{i}. <b>{u}</b> — {len(user_alerts[u])} алертов")

    # Limit list to avoid too large keyboards
    max_buttons = 20
    markup = InlineKeyboardMarkup(inline_keyboard=[])
    for u in user_ids[:max_buttons]:
        markup.inline_keyboard.append([
            InlineKeyboardButton(
                text=f"{u} ({len(user_alerts[u])})",
                callback_data=f"alert_admin_user:{u}",
            )
        ])

    if len(user_ids) > max_buttons:
        markup.inline_keyboard.append([
            InlineKeyboardButton(text="... ещё", callback_data="alert_admin_list")
        ])

    markup.inline_keyboard.append([
        InlineKeyboardButton(text="◀️ Назад", callback_data="menu_alerts"),
    ])

    await callback.message.edit_text(
        "\n".join(lines),
        reply_markup=markup,
        parse_mode="HTML",
    )
    await callback.answer()


@router.callback_query(F.data.startswith("alert_admin_user:"))
async def cb_alert_admin_user(callback: CallbackQuery):
    uid = callback.from_user.id
    if uid not in settings.ADMIN_IDS:
        await callback.answer("Доступ запрещен", show_alert=True)
        return

    target_uid = callback.data.split(":", 1)[1]
    text = format_user_alerts_for_admin(int(target_uid))

    markup = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="◀️ Назад", callback_data="alert_admin_list")],
        [InlineKeyboardButton(text="🏠 В главное меню", callback_data="back_to_menu")],
    ])

    await callback.message.edit_text(
        text,
        reply_markup=markup,
        parse_mode="HTML",
    )
    await callback.answer()


@router.callback_query(F.data == "alert_add")
async def cb_alert_add(callback: CallbackQuery, state: FSMContext):
    await state.set_state(AlertStates.waiting_for_metric)
    await callback.message.edit_text(
        "🔔 <b>Создание алерта</b>\n\n"
        "Выберите тип алерта:",
        parse_mode="HTML",
        reply_markup=alert_metric_keyboard(),
    )
    await callback.answer()


@router.callback_query(F.data.startswith("alert_metric:"))
async def cb_alert_metric(callback: CallbackQuery, state: FSMContext):
    metric = callback.data.split(":")[1]
    await state.update_data(alert_metric=metric)
    await state.set_state(AlertStates.waiting_for_symbol)
    await callback.message.edit_text(
        "🔔 <b>Создание алерта</b>\n\n"
        "Введите символ монеты (например: <code>BTC</code>, <code>ETH</code>):",
        parse_mode="HTML",
        reply_markup=back_keyboard(),
    )
    await callback.answer()


# Also allow creating alert from coin detail view
@router.callback_query(F.data.startswith("alert_create:"))
async def cb_alert_create_from_detail(callback: CallbackQuery, state: FSMContext):
    symbol = callback.data.split(":")[1]
    await state.update_data(alert_symbol=symbol)
    await state.set_state(AlertStates.waiting_for_price)
    coin = await tracker.get_coin_by_symbol(symbol)
    current = fmt_price(coin.price) if coin else "неизвестно"
    await callback.message.edit_text(
        f"🔔 <b>Создание алерта для {symbol}</b>\n\n"
        f"Текущая цена: <b>{current}</b>\n\n"
        f"Введите целевую цену (только число, например: <code>100000</code>):",
        parse_mode="HTML",
        reply_markup=back_keyboard(),
    )
    await callback.answer()


@router.message(AlertStates.waiting_for_symbol)
async def alert_symbol_input(message: Message, state: FSMContext):
    symbol = message.text.strip().upper()
    coin = await tracker.search_coin(symbol)
    if not coin:
        await message.answer(
            f"❌ Монета <b>{symbol}</b> не найдена в топ-100.\nВведите другой символ:",
            parse_mode="HTML",
        )
        return

    data = await state.get_data()
    metric = data.get("alert_metric", "price")

    await state.update_data(alert_symbol=coin.symbol)
    await state.set_state(AlertStates.waiting_for_price)

    if metric == "volume":
        current = fmt_large(coin.volume_24h)
        prompt = (
            f"📊 Текущий объём 24ч <b>{coin.symbol}</b>: {current}\n\n"
            f"Введите порог объёма (только число, например: <code>1000000</code>):"
        )

    elif metric in ("vol_30m", "vol_1h"):
        period = 1800 if metric == "vol_30m" else 3600
        change = await tracker.get_volume_change(coin.symbol, period)
        if change is None:
            prompt = (
                f"⚠️ Недостаточно данных для расчета изменения объёма за {period // 60} мин.\n"
                "Попробуйте через несколько минут."
            )
        else:
            sign = "+" if change >= 0 else ""
            prompt = (
                f"📊 Изменение объёма за {period // 60} мин для <b>{coin.symbol}</b>: <b>{sign}{change:.1f}%</b>\n\n"
                f"Введите порог % изменения (например: <code>10</code> = 10%):"
            )

    else:
        current = fmt_price(coin.price)
        prompt = (
            f"💰 Текущая цена <b>{coin.symbol}</b>: {current}\n\n"
            f"Введите целевую цену (только число, например: <code>100000</code>):"
        )

    await message.answer(
        prompt,
        parse_mode="HTML",
        reply_markup=back_keyboard(),
    )


@router.message(AlertStates.waiting_for_price)
async def alert_price_input(message: Message, state: FSMContext):
    raw = message.text.strip().replace(",", ".").replace("$", "")
    try:
        target_value = float(raw)
        if target_value <= 0:
            raise ValueError
    except ValueError:
        await message.answer(
            "❌ Неверный формат. Введите число, например: <code>100000</code>",
            parse_mode="HTML",
        )
        return

    data = await state.get_data()
    symbol = data.get("alert_symbol", "BTC")
    metric = data.get("alert_metric", "price")

    await state.update_data(alert_target_value=target_value)
    await state.set_state(None)

    coin = await tracker.get_coin_by_symbol(symbol)
    current = None
    if coin:
        if metric == "volume":
            current = coin.volume_24h
        elif metric == "vol_30m":
            current = await tracker.get_volume_change(symbol, 1800)
        elif metric == "vol_1h":
            current = await tracker.get_volume_change(symbol, 3600)
        else:
            current = coin.price

        if current is None:
            direction = "above"
        else:
            direction = "above" if target_value > current else "below"
    else:
        direction = "above"

    metric_label = "объёма" if metric == "volume" else "цены"
    formatted_value = fmt_large(target_value) if metric == "volume" else fmt_price(target_value)

    await message.answer(
        f"🔔 <b>Подтвердите создание алерта</b>\n\n"
        f"Монета: <b>{symbol}</b>\n"
        f"Уведомить когда {metric_label} {'выше' if direction == 'above' else 'ниже'}: <b>{formatted_value}</b>",
        parse_mode="HTML",
        reply_markup=alert_direction_keyboard(symbol, metric),
    )


@router.callback_query(F.data.startswith("alert_dir:"))
async def cb_alert_direction(callback: CallbackQuery, state: FSMContext):
    _, symbol, direction = callback.data.split(":")
    data = await state.get_data()
    target_value = float(data.get("alert_target_value", 0))
    metric = data.get("alert_metric", "price")
    await state.set_state(None)

    uid = callback.from_user.id
    alerts = user_alerts.setdefault(str(uid), [])
    alerts.append({
        "symbol": symbol,
        "target_value": target_value,
        "direction": direction,
        "metric": metric,
    })
    save_alerts()

    direction_label = "выше" if direction == "above" else "ниже"
    formatted = fmt_large(target_value) if metric == "volume" else fmt_price(target_value)
    metric_label = "объёма" if metric == "volume" else "цены"

    await callback.message.edit_text(
        f"✅ <b>Алерт создан!</b>\n\n"
        f"Вы получите уведомление, когда <b>{symbol}</b> будет {direction_label} {metric_label} {formatted}.",
        parse_mode="HTML",
        reply_markup=alerts_menu_keyboard(),
    )
    await callback.answer("✅ Алерт создан!")


@router.callback_query(F.data.startswith("alert_confirm:"))
async def cb_alert_confirm(callback: CallbackQuery, state: FSMContext):
    parts = callback.data.split(":")
    symbol, value_str, direction, metric = parts[1], parts[2], parts[3], parts[4]
    uid = callback.from_user.id

    target_value = float(value_str)
    alerts = user_alerts.setdefault(str(uid), [])
    alerts.append({
        "symbol": symbol,
        "target_value": target_value,
        "direction": direction,
        "metric": metric,
    })
    save_alerts()

    direction_label = "выше" if direction == "above" else "ниже"
    formatted = fmt_large(target_value) if metric == "volume" else fmt_price(target_value)
    metric_label = "объёма" if metric == "volume" else "цены"

    await callback.message.edit_text(
        f"✅ <b>Алерт создан!</b>\n\n"
        f"Вы получите уведомление, когда <b>{symbol}</b> будет {direction_label} {metric_label} {formatted}.",
        parse_mode="HTML",
        reply_markup=alerts_menu_keyboard(),
    )
    await callback.answer("✅ Алерт создан!")


@router.callback_query(F.data == "alert_list")
async def cb_alert_list(callback: CallbackQuery):
    uid = callback.from_user.id
    alerts = user_alerts.get(str(uid), [])
    if not alerts:
        await callback.message.edit_text(
            "🔕 У вас нет активных алертов.",
            reply_markup=alerts_menu_keyboard(),
            parse_mode="HTML",
        )
        await callback.answer()
        return

    alert_ids = list(range(len(alerts)))
    lines = ["🔔 <b>Ваши алерты:</b>\n"]
    for i, alert in enumerate(alerts):
        direction_label = "выше" if alert["direction"] == "above" else "ниже"
        metric = alert.get("metric", "price")
        formatted = fmt_large(alert["target_value"]) if metric == "volume" else fmt_price(alert["target_value"])
        label = "объёма" if metric == "volume" else "цены"
        lines.append(
            f"{i + 1}. <b>{alert['symbol']}</b> {direction_label} {label} {formatted}"
        )

    await callback.message.edit_text(
        "\n".join(lines),
        reply_markup=alert_list_keyboard(alert_ids),
        parse_mode="HTML",
    )
    await callback.answer()


@router.callback_query(F.data.startswith("alert_delete:"))
async def cb_alert_delete(callback: CallbackQuery):
    idx = int(callback.data.split(":")[1])
    uid = callback.from_user.id
    alerts = user_alerts.get(str(uid), [])

    if 0 <= idx < len(alerts):
        removed = alerts.pop(idx)
        save_alerts()
        await callback.answer(f"✅ Алерт {removed['symbol']} удалён!")
    else:
        await callback.answer("❌ Алерт не найден", show_alert=True)
        return

    # Refresh list
    if alerts:
        alert_ids = list(range(len(alerts)))
        lines = ["🔔 <b>Ваши алерты:</b>\n"]
        for i, alert in enumerate(alerts):
            direction_label = "выше" if alert["direction"] == "above" else "ниже"
            metric = alert.get("metric", "price")
            if metric == "volume":
                formatted = fmt_large(alert["target_value"])
                label = "объёма"
            elif metric == "vol_30m":
                formatted = f"{alert['target_value']:.1f}%"
                label = "изменения объёма за 30м"
            elif metric == "vol_1h":
                formatted = f"{alert['target_value']:.1f}%"
                label = "изменения объёма за 1ч"
            else:
                formatted = fmt_price(alert["target_value"])
                label = "цены"
            lines.append(
                f"{i + 1}. <b>{alert['symbol']}</b> {direction_label} {label} {formatted}"
            )
        await callback.message.edit_text(
            "\n".join(lines),
            reply_markup=alert_list_keyboard(list(range(len(alerts)))),
            parse_mode="HTML",
        )
    else:
        await callback.message.edit_text(
            "🔕 У вас нет активных алертов.",
            reply_markup=alerts_menu_keyboard(),
            parse_mode="HTML",
        )


@router.callback_query(F.data == "alert_clear_confirm")
async def cb_alert_clear_confirm(callback: CallbackQuery):
    uid = callback.from_user.id
    alerts = user_alerts.get(str(uid), [])
    if not alerts:
        await callback.answer("У вас нет алертов для удаления.", show_alert=True)
        return
    await callback.message.edit_text(
        "⚠️ Вы уверены, что хотите удалить <b>все</b> алерты?",
        reply_markup=confirm_clear_keyboard(),
        parse_mode="HTML",
    )
    await callback.answer()


@router.callback_query(F.data == "alert_clear")
async def cb_alert_clear(callback: CallbackQuery):
    uid = callback.from_user.id
    user_alerts[str(uid)] = []
    save_alerts()
    await callback.message.edit_text(
        "✅ Все алерты удалены.",
        reply_markup=alerts_menu_keyboard(),
        parse_mode="HTML",
    )
    await callback.answer("✅ Все алерты удалены!")


# ── /subscribe & /unsubscribe ────────────────────────────────────────────────

@router.message(Command("subscribe"))
async def cmd_subscribe(message: Message, state: FSMContext):
    await state.clear()
    uid = message.from_user.id
    is_sub = uid in subscribers
    await message.answer(
        format_subscribe_status(uid),
        reply_markup=subscribe_keyboard(is_sub),
        parse_mode="HTML",
    )


@router.message(Command("unsubscribe"))
async def cmd_unsubscribe(message: Message, state: FSMContext):
    await state.clear()
    uid = message.from_user.id
    if uid in subscribers:
        subscribers.discard(uid)
        save_subscribers()
        await message.answer(
            "🔕 Вы <b>отписались</b> от обновлений цен.",
            reply_markup=back_keyboard(),
            parse_mode="HTML",
        )
    else:
        await message.answer(
            "ℹ️ Вы и так не подписаны на обновления.",
            reply_markup=back_keyboard(),
            parse_mode="HTML",
        )


@router.callback_query(F.data == "menu_subscribe")
async def cb_menu_subscribe(callback: CallbackQuery, state: FSMContext):
    await state.clear()
    uid = callback.from_user.id
    is_sub = uid in subscribers
    await callback.message.edit_text(
        format_subscribe_status(uid),
        reply_markup=subscribe_keyboard(is_sub),
        parse_mode="HTML",
    )
    await callback.answer()


@router.callback_query(F.data == "subscribe")
async def cb_subscribe(callback: CallbackQuery):
    uid = callback.from_user.id
    subscribers.add(uid)
    save_subscribers()
    await callback.message.edit_reply_markup(reply_markup=subscribe_only_keyboard(True))
    await callback.answer("✅ Уведомления включены!")


@router.callback_query(F.data == "unsubscribe")
async def cb_unsubscribe(callback: CallbackQuery):
    uid = callback.from_user.id
    subscribers.discard(uid)
    save_subscribers()
    await callback.message.edit_reply_markup(reply_markup=subscribe_only_keyboard(False))
    await callback.answer("🔕 Уведомления выключены!")


# ── /forecast ─────────────────────────────────────────────────────────────────

@router.message(Command("forecast"))
async def cmd_forecast(message: Message, state: FSMContext):
    await state.clear()
    parts = message.text.split(maxsplit=1)
    if len(parts) < 2:
        await state.set_state(ForecastStates.waiting_for_symbol)
        await message.answer(
            "🔮 Введите торговую пару Binance (например: <code>BTCUSDT</code>, <code>ETHUSDT</code>):",
            parse_mode="HTML",
            reply_markup=back_keyboard(),
        )
        return
    await _show_forecast(message, parts[1].strip())


@router.callback_query(F.data == "menu_forecast")
async def cb_menu_forecast(callback: CallbackQuery, state: FSMContext):
    await state.set_state(ForecastStates.waiting_for_symbol)
    await callback.message.edit_text(
        "🔮 Введите торговую пару Binance (например: <code>BTCUSDT</code>, <code>ETHUSDT</code>):",
        parse_mode="HTML",
        reply_markup=back_keyboard(),
    )
    await callback.answer()


@router.message(ForecastStates.waiting_for_symbol)
async def forecast_symbol_input(message: Message, state: FSMContext):
    await state.clear()
    symbol = message.text.strip().upper()
    if not symbol.endswith(("USDT", "BTC", "ETH", "BNB")):
        symbol += "USDT"
    await _show_forecast(message, symbol)


async def _show_forecast(message: Message, symbol: str):
    symbol = symbol.upper()
    if not symbol.endswith(("USDT", "BTC", "ETH", "BNB")):
        symbol += "USDT"

    wait = await message.answer(f"⏳ Рассчитываю прогноз для <b>{symbol}</b>...", parse_mode="HTML")

    try:
        forecast = await asyncio.get_event_loop().run_in_executor(
            None, lambda: get_forecast(symbol, "15m")
        )
        arrow = {"UP": "📈", "DOWN": "📉", "FLAT": "➡️"}[forecast.direction]
        text = (
            f"🔮 <b>Прогноз цены</b>\n\n"
            f"📌 Пара: <code>{forecast.symbol}</code> | Интервал: <code>{forecast.interval}</code>\n"
            f"🧭 Направление: <b>{forecast.direction}</b> {arrow}\n"
            f"🎯 Уверенность: <b>{forecast.confidence:.1f}%</b>\n"
            f"💰 Цена: <code>{fmt_price(forecast.price)}</code>\n\n"
            f"📊 <b>Индикаторы:</b>\n<code>{forecast.details}</code>\n\n"
            f"🕐 <i>{forecast.timestamp_utc}</i>\n\n"
            f"⚠️ <i>Прогноз носит ознакомительный характер. Не является финансовым советом.</i>"
        )
    except Exception as e:
        logger.error(f"Forecast error for {symbol}: {e}")
        text = (
            f"❌ <b>Не удалось получить прогноз</b> для <code>{symbol}</code>.\n\n"
            f"Убедитесь, что символ существует на Binance Spot.\n"
            f"Примеры: <code>BTCUSDT</code>, <code>ETHUSDT</code>, <code>SOLUSDT</code>"
        )

    try:
        await wait.delete()
    except Exception:
        pass
    await message.answer(text, reply_markup=back_keyboard(), parse_mode="HTML")


# ── Common callbacks ──────────────────────────────────────────────────────────

@router.callback_query(F.data == "back_to_menu")
async def cb_back_to_menu(callback: CallbackQuery, state: FSMContext):
    await state.clear()
    await callback.message.edit_text(
        get_main_menu_text(),
        reply_markup=main_menu_keyboard(),
        parse_mode="HTML",
    )
    await callback.answer()


@router.callback_query(F.data == "noop")
async def cb_noop(callback: CallbackQuery):
    await callback.answer()


# ─── Background Tasks ─────────────────────────────────────────────────────────

async def task_check_alerts(bot: Bot):
    """Periodically check price alerts and notify users"""
    logger.info("Starting alert checker task...")
    while True:
        try:
            await asyncio.sleep(settings.ALERT_CHECK_INTERVAL)
            coins = await tracker.get_top_coins(100)
            if not coins:
                continue

            price_map = {c.symbol: c.price for c in coins}

            # Collect alerts that fired
            fired: Dict[str, List] = {}
            for uid_str, alerts in list(user_alerts.items()):
                remaining = []
                for alert in alerts:
                    symbol = alert["symbol"]
                    target = alert.get("target_value")
                    direction = alert["direction"]
                    metric = alert.get("metric", "price")

                    current_price = price_map.get(symbol)
                    if current_price is None:
                        remaining.append(alert)
                        continue

                    # Determine the current value based on alert type
                    if metric == "volume":
                        current_value = next((c.volume_24h for c in coins if c.symbol == symbol), None)
                    else:
                        current_value = current_price

                    if current_value is None:
                        remaining.append(alert)
                        continue

                    triggered = (
                        (direction == "above" and current_value >= target)
                        or (direction == "below" and current_value <= target)
                    )

                    if triggered:
                        fired.setdefault(uid_str, []).append({
                            "alert": alert,
                            "current_value": current_value,
                        })
                    else:
                        remaining.append(alert)

                user_alerts[uid_str] = remaining

            if fired:
                save_alerts()
                for uid_str, triggerd_list in fired.items():
                    for item in triggerd_list:
                        alert = item["alert"]
                        current = item.get("current_value")
                        icon = coin_icon(alert["symbol"])
                        direction_label = "выше" if alert["direction"] == "above" else "ниже"
                        metric = alert.get("metric", "price")
                        if metric == "volume":
                            formatted_target = fmt_large(alert["target_value"])
                            formatted_current = fmt_large(current)
                            metric_label = "объёма"
                        elif metric in ("vol_30m", "vol_1h"):
                            formatted_target = f"{alert['target_value']:.1f}%"
                            formatted_current = f"{current:+.1f}%" if current is not None else "N/A"
                            metric_label = "изменения объёма"
                        else:
                            formatted_target = fmt_price(alert["target_value"])
                            formatted_current = fmt_price(current)
                            metric_label = "цены"

                        try:
                            await bot.send_message(
                                int(uid_str),
                                f"🔔 <b>Алерт сработал!</b>\n\n"
                                f"<b>{icon} {alert['symbol']}</b> достиг цели!\n"
                                f"Цель ({metric_label}): {formatted_target} ({direction_label})\n"
                                f"Текущее: {formatted_current}\n\n"
                                f"🕐 {now_msk()}",
                                parse_mode="HTML",
                            )
                        except Exception as e:
                            logger.warning(f"Could not send alert to {uid_str}: {e}")
                            # Проверяем различные причины, по которым невозможно отправить сообщение
                            error_str = str(e).lower()
                            if ("bot was blocked" in error_str or
                                "user is deactivated" in error_str or
                                "chat not found" in error_str or
                                "chat_id is invalid" in error_str or
                                "user_is_bot" in error_str):
                                # Удаляем пользователя из списка алертов, если он заблокировал бота
                                if uid_str in user_alerts:
                                    del user_alerts[uid_str]
                                    save_alerts()
                            # Обработка Flood Control
                            elif "flood control exceeded" in error_str or "too many requests" in error_str:
                                import re
                                match = re.search(r'retry in (\d+)', str(e))
                                if match:
                                    retry_after = int(match.group(1))
                                    logger.warning(f"Flood control: waiting {retry_after} seconds")
                                    await asyncio.sleep(retry_after + 1)
                                    # Повторная попытка
                                    try:
                                        await bot.send_message(
                                            int(uid_str),
                                            f"🔔 <b>Алерт сработал!</b>\n\n"
                                            f"<b>{icon} {alert['symbol']}</b> достиг цели!\n"
                                            f"Цель ({metric_label}): {formatted_target} ({direction_label})\n"
                                            f"Текущее: {formatted_current}\n\n"
                                            f"🕐 {now_msk()}",
                                            parse_mode="HTML",
                                        )
                                    except Exception as retry_error:
                                        logger.error(f"Retry failed for alert to {uid_str}: {retry_error}")

        except asyncio.CancelledError:
            logger.info("Alert checker task cancelled.")
            break
        except Exception as e:
            logger.error(f"Alert checker error: {e}")


async def task_send_updates(bot: Bot):
    """Periodically send updates to subscribers and channel"""
    logger.info("Starting subscriber update task...")
    while True:
        try:
            await asyncio.sleep(settings.SUBSCRIBE_INTERVAL)
            if not subscribers and not settings.CHANNEL_ID:
                continue

            coins = await tracker.get_top_coins(10)
            if not coins:
                continue

            # for scheduled subscriber updates we don't need the timestamp
            text = format_top_coins_page(coins, 0, 10, include_timestamp=False)
            header = "📡 <b>Плановое обновление цен</b>\n\n"

            # Send to channel first (if configured)
            if (getattr(settings, "CHANNEL_ID", None) or os.getenv("TELEGRAM_CHAT_ID")):
                try:
                    await bot.send_message((getattr(settings, "CHANNEL_ID", None) or os.getenv("TELEGRAM_CHAT_ID")), header + text, parse_mode="HTML")
                    logger.info(f"Update sent to channel {settings.CHANNEL_ID}")
                except Exception as e:
                    logger.error(f"Failed to send to channel: {e}")
                await asyncio.sleep(0.5)

            # Send to individual subscribers
            dead_subs = set()
            for uid in list(subscribers):
                success = await send_with_flood_control(bot, uid, header + text, parse_mode="HTML")
                if not success:
                    # Check if it's a permanent error
                    dead_subs.add(uid)
                await asyncio.sleep(1.0)  # Задержка между сообщениями (увеличено для избежания flood control)

            if dead_subs:
                subscribers.difference_update(dead_subs)
                save_subscribers()

        except asyncio.CancelledError:
            logger.info("Subscriber update task cancelled.")
            break
        except Exception as e:
            logger.error(f"Subscriber update error: {e}")


async def task_send_liquidations(bot: Bot):
    """Periodically send liquidation updates to subscribers."""
    logger.info("Starting liquidation update task...")
    while True:
        try:
            await asyncio.sleep(settings.LIQUIDATION_INTERVAL)
            if not liquidation_subscribers:
                continue

            messages = []
            for sym in settings.LIQUIDATION_SYMBOLS:
                events = await fetch_liquidations(sym, limit=20)
                if not events:
                    continue

                # Keep only new events
                new_events = []
                max_ts = _last_liquidation_time.get(sym, 0)
                for ev in sorted(events, key=lambda x: x.get("time", 0)):
                    ts = ev.get("time") or ev.get("timestamp")
                    if not isinstance(ts, (int, float)):
                        continue
                    if ts <= _last_liquidation_time.get(sym, 0):
                        continue
                    new_events.append(ev)
                    if ts > max_ts:
                        max_ts = ts

                if new_events:
                    _last_liquidation_time[sym] = max_ts
                    messages.append(format_liquidations(sym, new_events))

            if not messages:
                continue

            msg = "\n\n".join(messages)
            dead_subs = set()
            for uid in list(liquidation_subscribers):
                success = await send_with_flood_control(bot, uid, msg, parse_mode="HTML")
                if not success:
                    dead_subs.add(uid)
                await asyncio.sleep(1.0)  # Задержка между сообщениями

            if dead_subs:
                liquidation_subscribers.difference_update(dead_subs)
                save_liquidation_subscribers()

        except asyncio.CancelledError:
            logger.info("Liquidation update task cancelled.")
            break
        except Exception as e:
            logger.error(f"Liquidation update error: {e}")


async def task_send_auto_signals(bot: Bot):
    """Periodically send auto-generated signals to subscribers.

    Instead of one combined message, each coin/timeframe with a non‑flat
    forecast is sent separately so users receive notifications per symbol.
    """
    logger.info("Starting auto signal task...")
    while True:
        try:
            await asyncio.sleep(settings.AUTO_SIGNAL_INTERVAL)
            if not signal_subscribers:
                continue

            # collect non-flat signals for every symbol/timeframe using RSI/MACD
            signals: List[Tuple[str, str, str, float, str]] = []
            for tf in settings.AUTO_SIGNAL_TIMEFRAMES:
                for sym in settings.AUTO_SIGNAL_SYMBOLS:
                    try:
                        direction, price, details = await compute_indicator_signal(sym, tf)
                    except Exception as e:
                        logger.debug(f"Signal fetch failed for {sym} {tf}: {e}")
                        continue
                    if direction != "FLAT":
                        signals.append((sym, tf, direction, price, details))

            if not signals:
                logger.debug("Auto signal task: no non-flat signals, skipping send")
                continue

            dead_subs = set()
            for sym, tf, direction, entry, details in signals:
                if direction == "LONG":
                    tp1 = entry * 1.01
                    tp2 = entry * 1.02
                    tp3 = entry * 1.03
                    sl = entry * 0.99
                else:
                    tp1 = entry * 0.99
                    tp2 = entry * 0.98
                    tp3 = entry * 0.97
                    sl = entry * 1.01

                # Direction label
                direction_label = "LONG" if direction == "LONG" else "SHORT"
                direction_emoji = "🟢" if direction == "LONG" else "🔴"

                msg = (
                    f"📡 <b>Автосигнал {sym} ({tf})</b>\n"
                    f"{direction_emoji} {direction_label} {sym}\n"
                    f"📌 Точка входа: {fmt_price(entry)}\n"
                    f"🎯 Тейк профит 1: {fmt_price(tp1)}\n"
                    f"🎯 Тейк профит 2: {fmt_price(tp2)}\n"
                    f"🎯 Тейк профит 3: {fmt_price(tp3)}\n"
                    f"🛑 Стоп лос: {fmt_price(sl)}"
                )

                for uid in list(signal_subscribers):
                    success = await send_with_flood_control(bot, uid, msg, parse_mode="HTML")
                    if not success:
                        dead_subs.add(uid)
                    await asyncio.sleep(0.5)  # Задержка между сообщениями

            if dead_subs:
                signal_subscribers.difference_update(dead_subs)
                save_signal_subscribers()

        except asyncio.CancelledError:
            logger.info("Auto signal task cancelled.")
            break
        except Exception as e:
            logger.error(f"Auto signal task error: {e}")



async def task_send_luxalgo_signals(bot: Bot):
    """Periodically send LuxAlgo signals to subscribers"""
    logger.info("Starting LuxAlgo signal task...")
    while True:
        try:
            await asyncio.sleep(21600)
            if not signal_subscribers:
                continue
            symbols = settings.AUTO_SIGNAL_SYMBOLS[:20]
            signals = []
            for sym in symbols:
                try:
                    candles_1h = await fetch_binance_klines(sym, "1h", 250)
                    if candles_1h:
                        signal = generate_luxalgo_signal(symbol=sym, candles=candles_1h, timeframe="1h", min_confidence=65.0)
                        if signal and signal.direction != "NEUTRAL":
                            signals.append(signal)
                except Exception as e:
                    logger.debug(f"LuxAlgo signal fetch failed for {sym}: {e}")
                    continue
            if not signals:
                logger.debug("LuxAlgo signal task: no signals, skipping send")
                continue
            dead_subs = set()
            for signal in signals:
                msg = format_luxalgo_signal(signal)
                for uid in list(signal_subscribers):
                    success = await send_with_flood_control(bot, uid, msg, parse_mode="HTML")
                    if not success:
                        dead_subs.add(uid)
                    await asyncio.sleep(0.5)
            if dead_subs:
                signal_subscribers.difference_update(dead_subs)
                save_signal_subscribers()
            logger.info(f"LuxAlgo signals sent: {len(signals)} signals to {len(signal_subscribers)} subscribers")
        except asyncio.CancelledError:
            logger.info("LuxAlgo signal task cancelled.")
            break
        except Exception as e:
            logger.error(f"LuxAlgo signal task error: {e}")


async def task_refresh_cache():
    """Periodically pre-fetch and refresh price cache"""
    logger.info("Starting cache refresh task...")
    while True:
        try:
            await asyncio.sleep(settings.UPDATE_INTERVAL)
            await tracker.get_top_coins(100)
            logger.debug("Cache refreshed.")
        except asyncio.CancelledError:
            logger.info("Cache refresh task cancelled.")
            break
        except Exception as e:
            logger.error(f"Cache refresh error: {e}")


# ─── Main ─────────────────────────────────────────────────────────────────────

async def main():
    try:
        settings.validate()
    except ValueError as e:
        logger.error(str(e))
        return

    logger.info("Starting Crypto Price Tracker Bot...")
    logger.info(f"TELEGRAM_PROXY setting: '{settings.TELEGRAM_PROXY}'")

    # Configure proxy if specified
    bot_kwargs = {"token": settings.BOT_TOKEN}
    if settings.TELEGRAM_PROXY and settings.TELEGRAM_PROXY.strip():
        from aiogram.client.session.aiohttp import AiohttpSession
        from aiohttp import TCPConnector
        from aiohttp_socks import ProxyConnector
        
        proxy_url = settings.TELEGRAM_PROXY.strip()
        logger.info(f"Using proxy: {proxy_url}")
        
        try:
            # Try to use SOCKS proxy connector
            connector = ProxyConnector.from_url(proxy_url)
            logger.info("SOCKS connector created successfully")
        except Exception as e:
            logger.warning(f"Failed to create SOCKS connector: {e}")
            # Fallback to regular TCP connector with proxy
            connector = TCPConnector(ssl=False)
        
        session = AiohttpSession(connector=connector)
        bot_kwargs["session"] = session
        logger.info("Bot session configured with proxy")
    else:
        logger.info("No proxy configured, using direct connection")

    bot = Bot(**bot_kwargs)
    storage = MemoryStorage()
    dp = Dispatcher(storage=storage)
    dp.include_router(router)

    # Ensure the bot menu button appears next to the paperclip (Telegram client UI)
    # Скрываем все команды меню и поле ввода
    await bot.set_my_commands([])
    # Полностью скрываем кнопку меню и поле ввода сообщений
    await bot.set_chat_menu_button(menu_button=MenuButtonCommands(command=''))

    await tracker.start()

    # Warmup cache
    logger.info("Warming up price cache...")
    await tracker.get_top_coins(100)
    await populate_logo_slug_map()
    logger.info("Cache ready.")

    # Start background tasks
    tasks = [
        asyncio.create_task(task_refresh_cache()),
        asyncio.create_task(task_check_alerts(bot)),
        asyncio.create_task(task_send_updates(bot)),
        asyncio.create_task(task_send_liquidations(bot)),
        asyncio.create_task(task_send_auto_signals(bot)),
        asyncio.create_task(task_send_luxalgo_signals(bot)),
        asyncio.create_task(task_send_scalping_intraday_to_channel(bot)),  # Scalping & Intraday to channel
        asyncio.create_task(task_send_swing_to_channel(bot)),  # Swing Trading to channel
    ]

    logger.info("Bot is running. Press Ctrl+C to stop.")
    try:
        await dp.start_polling(bot, allowed_updates=["message", "callback_query"])
    finally:
        logger.info("Shutting down...")
        for t in tasks:
            t.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)
        await tracker.stop()
        await bot.session.close()
        logger.info("Bot stopped.")


async def task_send_scalping_intraday_to_channel(bot: Bot):
    """Send scalping & intraday signals when price changes significantly"""
    logger.info("Starting scalping/intraday channel task...")
    global _last_prices, _last_signal_time

    while True:
        try:
            await asyncio.sleep(30)  # Check every 30 seconds

            if not (getattr(settings, "CHANNEL_ID", None) or os.getenv("TELEGRAM_CHAT_ID")):
                continue

            current_time = time.time()
            signals_sent = False

            # AI Market Analysis (every 60 seconds)
            if current_time - ai_controller.last_update >= 60:
                await ai_controller.update_market_condition(
                    symbols=settings.SCALPING_SYMBOLS[:10],
                    prices=_last_prices,
                    candles={}  # Will be populated in loop
                )
                
                # Check for trend change alert and send to channel
                trend_alert = ai_controller.get_trend_alerts()[-1] if ai_controller.get_trend_alerts() else None
                if trend_alert and settings.CHANNEL_ID:
                    try:
                        alert_msg = (
                            f"🚨 <b>AI СМЕНА ТРЕНДА</b>\n"
                            f"━━━━━━━━━━━━━━━━━━━━\n\n"
                            f"{trend_alert.message}\n\n"
                            f"📊 <b>Детали:</b>\n"
                            f"• Было: {trend_alert.old_state.value} ({trend_alert.old_trend})\n"
                            f"• Стало: {trend_alert.new_state.value} ({trend_alert.new_trend})\n"
                            f"• Уверенность: {trend_alert.confidence:.0f}%\n\n"
                            f"⏰ {datetime.now().strftime('%H:%M:%S')}"
                        )
                        try:
                            send_chart_signal(symbol, msg, candles_1h if "candles_1h" in locals() else candles_5m, signal.entry_price, signal.stop_loss, signal.take_profit, None, None)
                        except Exception:
                            await bot.send_message(os.getenv("TELEGRAM_CHAT_ID"), msg, parse_mode="HTML")  # Fallback text
                        logger.info(f"AI trend alert sent: {trend_alert.old_trend} → {trend_alert.new_trend}")
                    except Exception as e:
                        logger.error(f"Failed to send trend alert: {e}")
            
            # Get AI config
            ai_config = ai_controller.get_dynamic_config()
            
            logger.info(f"=== Checking signals at {datetime.now().strftime('%H:%M:%S')} ===")
            logger.info(f"AI Market: {ai_controller.current_condition.state.value if ai_controller.current_condition else 'UNKNOWN'}")

            # Generate scalping signals
            for symbol in settings.SCALPING_SYMBOLS[:25]:
                try:
                    candles_5m = await fetch_binance_klines(symbol, "5m", 100)
                    candles_30m = await fetch_binance_klines(symbol, "30m", 100)
                    if not candles_5m or not candles_30m:
                        logger.debug(f"Scalping {symbol}: No candles")
                        continue

                    current_price = float(candles_5m[-1][4])

                    # Get more accurate current price from ticker
                    ticker_price = await fetch_binance_ticker_price(symbol)
                    if ticker_price:
                        logger.debug(f"Scalping {symbol}: Ticker price = {ticker_price}, Candle close = {current_price}")
                        current_price = ticker_price
                    else:
                        logger.warning(f"Scalping {symbol}: Failed to get ticker price, using candle close = {current_price}")

                    # AI Trend Analysis
                    ai_analysis = await ai_analyzer.analyze_trend(symbol, candles_5m)
                    if ai_analysis:
                        logger.info(f"AI {symbol}: {ai_analysis.trend} ({ai_analysis.confidence:.0f}%) - {ai_analysis.recommendation}")

                    # Check price change
                    if symbol in _last_prices:
                        price_change_pct = abs(current_price - _last_prices[symbol]) / _last_prices[symbol] * 100
                        # Only generate signal if price changed > threshold and cooldown passed
                        if price_change_pct < settings.PRICE_CHANGE_THRESHOLD:
                            logger.debug(f"Scalping {symbol}: Price change {price_change_pct:.2f}% < {settings.PRICE_CHANGE_THRESHOLD}%")
                            continue
                        if symbol in _last_signal_time and current_time - _last_signal_time[symbol] < 300:  # 5 min cooldown
                            logger.debug(f"Scalping {symbol}: Cooldown active")
                            continue
                    else:
                        logger.info(f"Scalping {symbol}: First price recorded: {current_price}")

                    signal = generate_scalping_signal(symbol, candles_5m, candles_30m, current_price)
                    if signal:
                        logger.info(f"Scalping {symbol}: Direction={signal.direction}, Confidence={signal.confidence}")
                        if signal.direction in ("LONG", "SHORT"):
                            # AI Adjust TP/SL based on market conditions
                            ai_tp, ai_sl = ai_controller.adjust_tp_sl(
                                symbol=symbol,
                                entry_price=signal.entry_price,
                                base_tp=signal.take_profit,
                                base_sl=signal.stop_loss,
                                direction=signal.direction
                            )
                            
                            # Apply AI adjustments
                            signal.take_profit = ai_tp
                            signal.stop_loss = ai_sl
                            
                            # Send signal
                            emoji = "🟢" if signal.direction == "LONG" else "🔴"
                            confidence_badge = "🔥" if signal.confidence == "HIGH" else "✅"

                            # Calculate real TP/SL percentages
                            entry = signal.entry_price
                            # TP always positive (profit), SL always negative (loss)
                            tp1_pct = abs((signal.take_profit - entry) / entry * 100) if entry > 0 else 0.5
                            tp2_pct = abs((signal.take_profit_2 - entry) / entry * 100) if entry > 0 else 0.8
                            tp3_pct = abs((signal.take_profit_3 - entry) / entry * 100) if entry > 0 else 1.0
                            sl_pct = -abs((entry - signal.stop_loss) / entry * 100) if entry > 0 else -0.4

                            msg = (
                                f"⚡ <b>СКАЛЬПИНГ (5m+30m)</b>\n"
                                f"━━━━━━━━━━━━━━━━━━━━\n"
                                f"{emoji} <b>{symbol}</b> {signal.direction} {confidence_badge}\n"
                                f"📊 Уверенность: {signal.confidence}\n"
                                f"💪 Подтверждений: {signal.indicators.get('long_confirmations' if signal.direction == 'LONG' else 'short_confirmations', 0)}/7\n"
                                f"\n📌 Вход: <b>{signal.entry_price:.4f}</b>\n"
                                f"🎯 TP1: {signal.take_profit:.4f} (+{tp1_pct:.2f}%)\n"
                                f"🎯 TP2: {signal.take_profit_2:.4f} (+{tp2_pct:.2f}%)\n"
                                f"🎯 TP3: {signal.take_profit_3:.4f} (+{tp3_pct:.2f}%)\n"
                                f"🛑 SL: {signal.stop_loss:.4f} ({sl_pct:.2f}%)\n"
                                f"\n📝 {signal.details}"
                            )

                            try:
                                send_chart_signal(symbol, msg, candles_1h if "candles_1h" in locals() else candles_5m, signal.entry_price, signal.stop_loss, signal.take_profit, None, None)
                            except Exception:
                                await bot.send_message(os.getenv("TELEGRAM_CHAT_ID"), msg, parse_mode="HTML")  # Fallback text
                            logger.info(f"Scalping signal sent: {symbol} {signal.direction} @ {signal.entry_price:.4f} (ticker: {current_price:.4f})")

                            _last_prices[symbol] = current_price
                            _last_signal_time[symbol] = current_time
                            signals_sent = True
                            await asyncio.sleep(0.5)
                        else:
                            logger.debug(f"Scalping {symbol}: FLAT signal")
                    else:
                        logger.debug(f"Scalping {symbol}: No signal generated")

                except Exception as e:
                    error_msg = f"Scalping signal error for {symbol}: {e}"
                    logger.error(error_msg)
                    ai_analyzer.log_error("SIGNAL_ERROR", symbol, str(e), "MEDIUM")

            # Generate intraday signals
            for symbol in settings.INTRADAY_SYMBOLS[:25]:
                try:
                    candles_15m = await fetch_binance_klines(symbol, "15m", 100)
                    candles_1h = await fetch_binance_klines(symbol, "1h", 100)
                    if not candles_15m or not candles_1h:
                        logger.debug(f"Intraday {symbol}: No candles")
                        continue

                    current_price = float(candles_15m[-1][4])

                    # Get more accurate current price from ticker
                    ticker_price = await fetch_binance_ticker_price(symbol)
                    if ticker_price:
                        current_price = ticker_price

                    # Check price change
                    if symbol in _last_prices:
                        price_change_pct = abs(current_price - _last_prices[symbol]) / _last_prices[symbol] * 100
                        if price_change_pct < settings.PRICE_CHANGE_THRESHOLD:
                            logger.debug(f"Intraday {symbol}: Price change {price_change_pct:.2f}% < threshold")
                            continue
                        if symbol in _last_signal_time and current_time - _last_signal_time[symbol] < 600:  # 10 min cooldown
                            logger.debug(f"Intraday {symbol}: Cooldown active")
                            continue
                    else:
                        logger.info(f"Intraday {symbol}: First price recorded: {current_price}")

                    signal = generate_intraday_signal(symbol, candles_15m, candles_1h, current_price)
                    if signal:
                        logger.info(f"Intraday {symbol}: Direction={signal.direction}, Confidence={signal.confidence}")
                        if signal.direction in ("LONG", "SHORT"):
                            # Send signal
                            emoji = "🟢" if signal.direction == "LONG" else "🔴"
                            confidence_badge = "🔥" if signal.confidence == "HIGH" else "✅"
                            
                            # Calculate real TP/SL percentages
                            entry = signal.entry_price
                            # TP always positive (profit), SL always negative (loss)
                            tp1_pct = abs((signal.take_profit - entry) / entry * 100) if entry > 0 else 2.0
                            tp2_pct = abs((signal.take_profit_2 - entry) / entry * 100) if entry > 0 else 3.0
                            tp3_pct = abs((signal.take_profit_3 - entry) / entry * 100) if entry > 0 else 5.0
                            sl_pct = -abs((entry - signal.stop_loss) / entry * 100) if entry > 0 else -1.0

                            msg = (
                                f"📈 <b>ИНТРАДЕЙ (15m+1h)</b>\n"
                                f"━━━━━━━━━━━━━━━━━━━━\n"
                                f"{emoji} <b>{symbol}</b> {signal.direction} {confidence_badge}\n"
                                f"📊 Уверенность: {signal.confidence}\n"
                                f"💪 Подтверждений: {signal.indicators.get('long_confirmations' if signal.direction == 'LONG' else 'short_confirmations', 0)}/7\n"
                                f"\n📌 Вход: <b>{signal.entry_price:.4f}</b>\n"
                                f"🎯 TP1: {signal.take_profit:.4f} (+{tp1_pct:.1f}%)\n"
                                f"🎯 TP2: {signal.take_profit_2:.4f} (+{tp2_pct:.1f}%)\n"
                                f"🎯 TP3: {signal.take_profit_3:.4f} (+{tp3_pct:.1f}%)\n"
                                f"🛑 SL: {signal.stop_loss:.4f} ({sl_pct:.1f}%)\n"
                                f"\n📝 {signal.details}"
                            )

                            try:
                                send_chart_signal(symbol, msg, candles_1h if "candles_1h" in locals() else candles_5m, signal.entry_price, signal.stop_loss, signal.take_profit, None, None)
                            except Exception:
                                await bot.send_message(os.getenv("TELEGRAM_CHAT_ID"), msg, parse_mode="HTML")  # Fallback text
                            logger.info(f"Intraday signal sent: {symbol} {signal.direction}")

                            _last_prices[symbol] = current_price
                            _last_signal_time[symbol] = current_time
                            signals_sent = True
                            await asyncio.sleep(0.5)
                        else:
                            logger.debug(f"Intraday {symbol}: FLAT signal")
                    else:
                        logger.debug(f"Intraday {symbol}: No signal generated")

                except Exception as e:
                    logger.error(f"Intraday signal error for {symbol}: {e}")

            if signals_sent:
                logger.info(f"=== Signals sent at {datetime.now().strftime('%H:%M:%S')} ===")
            else:
                logger.info(f"=== No signals at {datetime.now().strftime('%H:%M:%S')} ===")

        except asyncio.CancelledError:
            logger.info("Scalping/intraday channel task cancelled.")
            break
        except Exception as e:
            logger.error(f"Scalping/intraday channel task error: {e}")


async def task_send_swing_to_channel(bot: Bot):
    """Send swing trading signals when price changes significantly"""
    logger.info("Starting swing channel task...")
    global _last_prices, _last_signal_time
    
    while True:
        try:
            await asyncio.sleep(60)  # Check every 60 seconds for swing

            if not (getattr(settings, "CHANNEL_ID", None) or os.getenv("TELEGRAM_CHAT_ID")):
                continue

            current_time = time.time()
            signals_sent = False

            # Generate swing signals
            for symbol in settings.SWING_SYMBOLS[:25]:
                try:
                    candles_4h = await fetch_binance_klines(symbol, "4h", 150)
                    candles_1d = await fetch_binance_klines(symbol, "1d", 100)
                    if not candles_4h or not candles_1d:
                        continue

                    current_price = float(candles_4h[-1][4])

                    # Get more accurate current price from ticker
                    ticker_price = await fetch_binance_ticker_price(symbol)
                    if ticker_price:
                        current_price = ticker_price

                    # Check price change (higher threshold for swing)
                    if symbol in _last_prices:
                        price_change_pct = abs(current_price - _last_prices[symbol]) / _last_prices[symbol] * 100
                        if price_change_pct < settings.PRICE_CHANGE_THRESHOLD * 2:  # 0.6% for swing
                            continue
                        # Longer cooldown for swing (30 min)
                        if symbol in _last_signal_time and current_time - _last_signal_time[symbol] < 1800:
                            continue

                    signal = generate_swing_signal(symbol, candles_4h, candles_1d, current_price)
                    if signal and signal.direction in ("LONG", "SHORT"):
                        # Send signal
                        emoji = "🟢" if signal.direction == "LONG" else "🔴"
                        confidence_badge = "🔥" if signal.confidence == "HIGH" else "✅"
                        
                        # Calculate real TP/SL percentages
                        entry = signal.entry_price
                        # TP always positive (profit), SL always negative (loss)
                        tp1_pct = abs((signal.take_profit - entry) / entry * 100) if entry > 0 else 5.0
                        tp2_pct = abs((signal.take_profit_2 - entry) / entry * 100) if entry > 0 else 8.0
                        tp3_pct = abs((signal.take_profit_3 - entry) / entry * 100) if entry > 0 else 12.0
                        sl_pct = -abs((entry - signal.stop_loss) / entry * 100) if entry > 0 else -3.0

                        msg = (
                            f"📊 <b>СРЕДНЕСРОК (4h+1D)</b>\n"
                            f"━━━━━━━━━━━━━━━━━━━━\n"
                            f"{emoji} <b>{symbol}</b> {signal.direction} {confidence_badge}\n"
                            f"📊 Уверенность: {signal.confidence}\n"
                            f"💪 Подтверждений: {signal.indicators.get('long_confirmations' if signal.direction == 'LONG' else 'short_confirmations', 0)}/8\n"
                            f"\n📌 Вход: <b>{signal.entry_price:.4f}</b>\n"
                            f"🎯 TP1: {signal.take_profit:.4f} (+{tp1_pct:.1f}%)\n"
                            f"🎯 TP2: {signal.take_profit_2:.4f} (+{tp2_pct:.1f}%)\n"
                            f"🎯 TP3: {signal.take_profit_3:.4f} (+{tp3_pct:.1f}%)\n"
                            f"🛑 SL: {signal.stop_loss:.4f} ({sl_pct:.1f}%)\n"
                            f"\n📝 {signal.details}\n"
                            f"\n⏳ Удержание: 1-7 дней"
                        )
                        
                        try:
                            send_chart_signal(symbol, msg, candles_1h if "candles_1h" in locals() else candles_5m, signal.entry_price, signal.stop_loss, signal.take_profit, None, None)
                        except Exception:
                            await bot.send_message(os.getenv("TELEGRAM_CHAT_ID"), msg, parse_mode="HTML")  # Fallback text
                        logger.info(f"Swing signal sent: {symbol} {signal.direction}")
                        
                        _last_prices[symbol] = current_price
                        _last_signal_time[symbol] = current_time
                        signals_sent = True
                        await asyncio.sleep(0.5)

                except Exception as e:
                    logger.debug(f"Swing signal error for {symbol}: {e}")

            if signals_sent:
                logger.info(f"Swing signals sent at {datetime.now().strftime('%H:%M:%S')}")

        except asyncio.CancelledError:
            logger.info("Swing channel task cancelled.")
            break
        except Exception as e:
            logger.error(f"Swing channel task error: {e}")


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except Exception as e:
        logger.exception("Unhandled exception in bot:")


# ─── Admin / debug commands ─────────────────────────────────────────────────

# ─── Scalping & Intraday Commands ───────────────────────────────────────────

@router.message(Command("scalping"))
async def cmd_scalping(message: Message, state: FSMContext):
    """Show scalping signals (5m + 30m)"""
    await state.clear()
    
    # Load subscribers for scalping
    _scalping_subs_raw: List[int] = _load_json(settings.SCALPING_SUBSCRIBERS_FILE, [])
    scalping_subscribers: Set[int] = set(_scalping_subs_raw)
    
    is_sub = message.from_user.id in scalping_subscribers
    
    keyboard = InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text="🔔 ВКЛЮЧИТЬ" if not is_sub else "🔕 ВЫКЛЮЧИТЬ",
                    callback_data="toggle_scalping_sub"
                )
            ]
        ]
    )
    
    # Generate signals
    signals = []
    for symbol in settings.SCALPING_SYMBOLS[:25]:  # Top 25 symbols
        try:
            candles_5m = await fetch_binance_klines(symbol, "5m", 100)
            candles_30m = await fetch_binance_klines(symbol, "30m", 100)

            if candles_5m and candles_30m:
                # Get current ticker price for accuracy
                ticker_price = await fetch_binance_ticker_price(symbol)
                signal = generate_scalping_signal(symbol, candles_5m, candles_30m, ticker_price)
                if signal:
                    signals.append(signal)
        except Exception as e:
            logger.warning(f"Error generating scalping signal for {symbol}: {e}")
    
    # Format message
    lines = [
        "⚡ <b>СКАЛЬПИНГ СИГНАЛЫ (5m + 30m)</b>",
        "━━━━━━━━━━━━━━━━━━━━",
        f"📊 Символов: {len(settings.SCALPING_SYMBOLS)}",
        f"⏱ Интервал: {settings.SCALPING_SIGNAL_INTERVAL} сек",
        "",
    ]
    
    long_signals = [s for s in signals if s.direction == "LONG"]
    short_signals = [s for s in signals if s.direction == "SHORT"]
    
    if long_signals:
        lines.append("🟢 <b>LONG:</b>")
        for sig in long_signals[:3]:
            lines.append(f"  • {sig.symbol} [{sig.confidence}]")
            lines.append(f"    Вход: {sig.entry_price:.4f}")
            lines.append(f"    TP: {sig.take_profit:.4f} | SL: {sig.stop_loss:.4f}")
        lines.append("")
    
    if short_signals:
        lines.append("🔴 <b>SHORT:</b>")
        for sig in short_signals[:3]:
            lines.append(f"  • {sig.symbol} [{sig.confidence}]")
            lines.append(f"    Вход: {sig.entry_price:.4f}")
            lines.append(f"    TP: {sig.take_profit:.4f} | SL: {sig.stop_loss:.4f}")
        lines.append("")
    
    if not long_signals and not short_signals:
        lines.append("⚪ <b>Нет сигналов на данный момент</b>")
        lines.append("")
        for sig in signals[:3]:
            lines.append(f"  • {sig.symbol}: {sig.details}")
    
    lines.append("\n━━━━━━━━━━━━━━━━━━━━")
    lines.append("💰 TP: 0.5% | 0.8% | 1% | SL: 0.4%")
    lines.append("⚠️ Не является финансовой рекомендацией")
    
    await message.answer(
        "\n".join(lines),
        parse_mode="HTML",
        reply_markup=keyboard,
    )


@router.message(Command("intraday"))
async def cmd_intraday(message: Message, state: FSMContext):
    """Show intraday signals (15m + 1h)"""
    await state.clear()
    
    # Load subscribers for intraday
    _intraday_subs_raw: List[int] = _load_json(settings.INTRADAY_SUBSCRIBERS_FILE, [])
    intraday_subscribers: Set[int] = set(_intraday_subs_raw)
    
    is_sub = message.from_user.id in intraday_subscribers
    
    keyboard = InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text="🔔 ВКЛЮЧИТЬ" if not is_sub else "🔕 ВЫКЛЮЧИТЬ",
                    callback_data="toggle_intraday_sub"
                )
            ]
        ]
    )
    
    # Generate signals
    signals = []
    for symbol in settings.INTRADAY_SYMBOLS[:25]:  # Top 25 symbols
        try:
            candles_15m = await fetch_binance_klines(symbol, "15m", 100)
            candles_1h = await fetch_binance_klines(symbol, "1h", 100)

            if candles_15m and candles_1h:
                # Get current ticker price for accuracy
                ticker_price = await fetch_binance_ticker_price(symbol)
                signal = generate_intraday_signal(symbol, candles_15m, candles_1h, ticker_price)
                if signal:
                    signals.append(signal)
        except Exception as e:
            logger.warning(f"Error generating intraday signal for {symbol}: {e}")
    
    # Format message
    lines = [
        "📈 <b>ИНТРАДЕЙ СИГНАЛЫ (15m + 1h)</b>",
        "━━━━━━━━━━━━━━━━━━━━",
        f"📊 Символов: {len(settings.INTRADAY_SYMBOLS)}",
        f"⏱ Интервал: {settings.INTRADAY_SIGNAL_INTERVAL} сек",
        "",
    ]
    
    long_signals = [s for s in signals if s.direction == "LONG"]
    short_signals = [s for s in signals if s.direction == "SHORT"]
    
    if long_signals:
        lines.append("🟢 <b>LONG:</b>")
        for sig in long_signals[:3]:
            lines.append(f"  • {sig.symbol} [{sig.confidence}]")
            lines.append(f"    Вход: {sig.entry_price:.4f}")
            lines.append(f"    TP: {sig.take_profit:.4f} | SL: {sig.stop_loss:.4f}")
        lines.append("")
    
    if short_signals:
        lines.append("🔴 <b>SHORT:</b>")
        for sig in short_signals[:3]:
            lines.append(f"  • {sig.symbol} [{sig.confidence}]")
            lines.append(f"    Вход: {sig.entry_price:.4f}")
            lines.append(f"    TP: {sig.take_profit:.4f} | SL: {sig.stop_loss:.4f}")
        lines.append("")
    
    if not long_signals and not short_signals:
        lines.append("⚪ <b>Нет сигналов на данный момент</b>")
        lines.append("")
        for sig in signals[:3]:
            lines.append(f"  • {sig.symbol}: {sig.details}")
    
    lines.append("\n━━━━━━━━━━━━━━━━━━━━")
    lines.append("💰 TP: 2% | 3% | 5% | SL: 1%")
    lines.append("⚠️ Не является финансовой рекомендацией")
    
    await message.answer(
        "\n".join(lines),
        parse_mode="HTML",
        reply_markup=keyboard,
    )


@router.message(Command("si_config"))
async def cmd_si_config(message: Message, state: FSMContext):
    """Show scalping & intraday configuration"""
    await state.clear()
    
    await message.answer(
        SCALPING_SUMMARY + "\n" + INTRADAY_SUMMARY,
        parse_mode="HTML",
    )


@router.callback_query(F.data == "toggle_scalping_sub")
async def cb_toggle_scalping_sub(callback: CallbackQuery):
    """Toggle scalping subscription"""
    user_id = callback.from_user.id
    
    _scalping_subs_raw: List[int] = _load_json(settings.SCALPING_SUBSCRIBERS_FILE, [])
    scalping_subscribers: Set[int] = set(_scalping_subs_raw)
    
    if user_id in scalping_subscribers:
        scalping_subscribers.remove(user_id)
        # Save
        try:
            temp_path = settings.SCALPING_SUBSCRIBERS_FILE + '.tmp'
            with open(temp_path, 'w', encoding='utf-8') as f:
                json.dump(list(scalping_subscribers), f, ensure_ascii=False, indent=2)
            import shutil
            shutil.move(temp_path, settings.SCALPING_SUBSCRIBERS_FILE)
        except Exception as e:
            logger.error(f"Error saving scalping subscribers: {e}")
        
        await callback.answer("❌ Вы отписались от скальпинг сигналов", show_alert=True)
    else:
        scalping_subscribers.add(user_id)
        # Save
        try:
            temp_path = settings.SCALPING_SUBSCRIBERS_FILE + '.tmp'
            with open(temp_path, 'w', encoding='utf-8') as f:
                json.dump(list(scalping_subscribers), f, ensure_ascii=False, indent=2)
            import shutil
            shutil.move(temp_path, settings.SCALPING_SUBSCRIBERS_FILE)
        except Exception as e:
            logger.error(f"Error saving scalping subscribers: {e}")
        
        await callback.answer("✅ Вы подписались на скальпинг сигналы!", show_alert=True)
    
    # Update keyboard
    is_sub = user_id in scalping_subscribers
    keyboard = InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text="🔔 ВКЛЮЧИТЬ" if not is_sub else "🔕 ВЫКЛЮЧИТЬ",
                    callback_data="toggle_scalping_sub"
                )
            ]
        ]
    )
    
    await callback.message.edit_reply_markup(reply_markup=keyboard)


@router.callback_query(F.data == "toggle_intraday_sub")
async def cb_toggle_intraday_sub(callback: CallbackQuery):
    """Toggle intraday subscription"""
    user_id = callback.from_user.id
    
    _intraday_subs_raw: List[int] = _load_json(settings.INTRADAY_SUBSCRIBERS_FILE, [])
    intraday_subscribers: Set[int] = set(_intraday_subs_raw)
    
    if user_id in intraday_subscribers:
        intraday_subscribers.remove(user_id)
        # Save
        try:
            temp_path = settings.INTRADAY_SUBSCRIBERS_FILE + '.tmp'
            with open(temp_path, 'w', encoding='utf-8') as f:
                json.dump(list(intraday_subscribers), f, ensure_ascii=False, indent=2)
            import shutil
            shutil.move(temp_path, settings.INTRADAY_SUBSCRIBERS_FILE)
        except Exception as e:
            logger.error(f"Error saving intraday subscribers: {e}")
        
        await callback.answer("❌ Вы отписались от интрадей сигналов", show_alert=True)
    else:
        intraday_subscribers.add(user_id)
        # Save
        try:
            temp_path = settings.INTRADAY_SUBSCRIBERS_FILE + '.tmp'
            with open(temp_path, 'w', encoding='utf-8') as f:
                json.dump(list(intraday_subscribers), f, ensure_ascii=False, indent=2)
            import shutil
            shutil.move(temp_path, settings.INTRADAY_SUBSCRIBERS_FILE)
        except Exception as e:
            logger.error(f"Error saving intraday subscribers: {e}")
        
        await callback.answer("✅ Вы подписались на интрадей сигналы!", show_alert=True)
    
    # Update keyboard
    is_sub = user_id in intraday_subscribers
    keyboard = InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text="🔔 ВКЛЮЧИТЬ" if not is_sub else "🔕 ВЫКЛЮЧИТЬ",
                    callback_data="toggle_intraday_sub"
                )
            ]
        ]
    )
    
    await callback.message.edit_reply_markup(reply_markup=keyboard)


@router.message(Command("swing"))
async def cmd_swing(message: Message, state: FSMContext):
    """Show swing trading signals (4h + 1D)"""
    await state.clear()

    # Load subscribers for swing
    _swing_subs_raw: List[int] = _load_json(settings.SWING_SUBSCRIBERS_FILE, [])
    swing_subscribers: Set[int] = set(_swing_subs_raw)

    is_sub = message.from_user.id in swing_subscribers

    keyboard = InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text="🔔 ВКЛЮЧИТЬ" if not is_sub else "🔕 ВЫКЛЮЧИТЬ",
                    callback_data="toggle_swing_sub"
                )
            ]
        ]
    )

    # Generate signals
    signals = []
    for symbol in settings.SWING_SYMBOLS[:25]:  # Top 25 symbols
        try:
            candles_4h = await fetch_binance_klines(symbol, "4h", 150)
            candles_1d = await fetch_binance_klines(symbol, "1d", 100)

            if candles_4h and candles_1d:
                # Get current ticker price for accuracy
                ticker_price = await fetch_binance_ticker_price(symbol)
                signal = generate_swing_signal(symbol, candles_4h, candles_1d, ticker_price)
                if signal:
                    signals.append(signal)
        except Exception as e:
            logger.warning(f"Error generating swing signal for {symbol}: {e}")

    # Format message
    lines = [
        "📊 <b>SWING TRADING (4h + 1D)</b>",
        "━━━━━━━━━━━━━━━━━━━━",
        f"📊 Символов: {len(settings.SWING_SYMBOLS)}",
        f"⏱ Интервал: {settings.SWING_SIGNAL_INTERVAL} сек",
        "",
    ]

    long_signals = [s for s in signals if s.direction == "LONG"]
    short_signals = [s for s in signals if s.direction == "SHORT"]

    if long_signals:
        lines.append("🟢 <b>LONG:</b>")
        for sig in long_signals[:3]:
            confidence_badge = "🔥" if sig.confidence == "HIGH" else "✅"
            lines.append(f"  {confidence_badge} {sig.symbol} [{sig.confidence}]")
            lines.append(f"    Вход: {sig.entry_price:.4f}")
            lines.append(f"    TP: {sig.take_profit:.4f} | SL: {sig.stop_loss:.4f}")
        lines.append("")

    if short_signals:
        lines.append("🔴 <b>SHORT:</b>")
        for sig in short_signals[:3]:
            confidence_badge = "🔥" if sig.confidence == "HIGH" else "✅"
            lines.append(f"  {confidence_badge} {sig.symbol} [{sig.confidence}]")
            lines.append(f"    Вход: {sig.entry_price:.4f}")
            lines.append(f"    TP: {sig.take_profit:.4f} | SL: {sig.stop_loss:.4f}")
        lines.append("")

    if not long_signals and not short_signals:
        lines.append("⚪ <b>Нет сигналов на данный момент</b>")
        lines.append("")
        for sig in signals[:3]:
            lines.append(f"  • {sig.symbol}: {sig.details}")

    lines.append("\n━━━━━━━━━━━━━━━━━━━━")
    lines.append("💰 TP: 5% | 8% | 12% | SL: 3%")
    lines.append("⏳ Удержание: 1-7 дней")
    lines.append("⚠️ Не является финансовой рекомендацией")

    await message.answer(
        "\n".join(lines),
        parse_mode="HTML",
        reply_markup=keyboard,
    )


@router.callback_query(F.data == "toggle_swing_sub")
async def cb_toggle_swing_sub(callback: CallbackQuery):
    """Toggle swing subscription"""
    user_id = callback.from_user.id

    _swing_subs_raw: List[int] = _load_json(settings.SWING_SUBSCRIBERS_FILE, [])
    swing_subscribers: Set[int] = set(_swing_subs_raw)

    if user_id in swing_subscribers:
        swing_subscribers.remove(user_id)
        # Save
        try:
            temp_path = settings.SWING_SUBSCRIBERS_FILE + '.tmp'
            with open(temp_path, 'w', encoding='utf-8') as f:
                json.dump(list(swing_subscribers), f, ensure_ascii=False, indent=2)
            import shutil
            shutil.move(temp_path, settings.SWING_SUBSCRIBERS_FILE)
        except Exception as e:
            logger.error(f"Error saving swing subscribers: {e}")

        await callback.answer("❌ Вы отписались от swing сигналов", show_alert=True)
    else:
        swing_subscribers.add(user_id)
        # Save
        try:
            temp_path = settings.SWING_SUBSCRIBERS_FILE + '.tmp'
            with open(temp_path, 'w', encoding='utf-8') as f:
                json.dump(list(swing_subscribers), f, ensure_ascii=False, indent=2)
            import shutil
            shutil.move(temp_path, settings.SWING_SUBSCRIBERS_FILE)
        except Exception as e:
            logger.error(f"Error saving swing subscribers: {e}")

        await callback.answer("✅ Вы подписались на swing сигналы!", show_alert=True)

    # Update keyboard
    is_sub = user_id in swing_subscribers
    keyboard = InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text="🔔 ВКЛЮЧИТЬ" if not is_sub else "🔕 ВЫКЛЮЧИТЬ",
                    callback_data="toggle_swing_sub"
                )
            ]
        ]
    )

    await callback.message.edit_reply_markup(reply_markup=keyboard)



@router.message(Command("luxalgo"))
async def cmd_luxalgo(message: Message, state: FSMContext):
    """Show LuxAlgo Signals"""
    await state.clear()
    symbols = settings.SCALPING_SYMBOLS[:25]
    progress_msg = await message.answer("Generating LuxAlgo Signals...")
    signals = []
    for symbol in symbols:
        try:
            candles_1h = await fetch_binance_klines(symbol, "1h", 250)
            if candles_1h:
                signal = generate_luxalgo_signal(symbol=symbol, candles=candles_1h, timeframe="1h", min_confidence=60.0)
                if signal:
                    signals.append(signal)
        except Exception as e:
            logger.warning(f"Error generating LuxAlgo signal for {symbol}: {e}")
    try:
        await progress_msg.delete()
    except Exception:
        pass
    if not signals:
        await message.answer("No LuxAlgo signals at the moment", parse_mode="HTML")
        return
    message_text = format_luxalgo_batch(signals)
    await message.answer(message_text, parse_mode="HTML")


@router.message(Command("luxalgo_detail"))
async def cmd_luxalgo_detail(message: Message, state: FSMContext):
    """Show detailed LuxAlgo signal for specific symbol"""
    await state.clear()
    parts = message.text.split(maxsplit=1)
    if len(parts) < 2:
        await message.answer("Usage: /luxalgo_detail <symbol>\nExample: /luxalgo_detail BTCUSDT")
        return
    symbol = parts[1].upper()
    try:
        candles_1h = await fetch_binance_klines(symbol, "1h", 250)
        if not candles_1h:
            await message.answer(f"No data for {symbol}")
            return
        signal = generate_luxalgo_signal(symbol=symbol, candles=candles_1h, timeframe="1h", min_confidence=0)
        if not signal:
            await message.answer(f"Could not generate signal for {symbol}")
            return
        message_text = format_luxalgo_signal(signal)
        await message.answer(message_text, parse_mode="HTML")
    except Exception as e:
        logger.error(f"Error in luxalgo_detail command for {symbol}: {e}")
        await message.answer(f"Error analyzing {symbol}")


@router.message(Command("subscribers"))
async def cmd_subscribers(message: Message, state: FSMContext):
    await state.clear()
    await message.answer(
        f"📊 Всего подписчиков: {len(subscribers)}",
        parse_mode="HTML",
    )


@router.message(Command("subs"))
async def cmd_subs_alias(message: Message, state: FSMContext):
    await cmd_subscribers(message, state)


@router.message(Command("list_subs"))
async def cmd_list_subscribers(message: Message, state: FSMContext):
    await state.clear()
    if not subscribers:
        await message.answer("📭 Пока нет подписчиков", parse_mode="HTML")
        return

    subs_list = "\n".join([f"{i+1}. {uid}" for i, uid in enumerate(sorted(subscribers)[:50])])
    await message.answer(
        f"📋 Подписчики (показано {min(len(subscribers), 50)} из {len(subscribers)}):\n\n{subs_list}",
        parse_mode="HTML",
    )

# ==========================================
# 🎯 BB + MTF STRATEGY (Pure Pandas - No External Libs)
# ==========================================
def calculate_bb_mtf_indicators(df_1h, df_4h):
    # Bollinger Bands (20, 2)
    df_1h['BB_MIDDLE'] = df_1h['close'].rolling(20).mean()
    df_1h['BB_STD'] = df_1h['close'].rolling(20).std()
    df_1h['BB_UPPER'] = df_1h['BB_MIDDLE'] + (df_1h['BB_STD'] * 2.0)
    df_1h['BB_LOWER'] = df_1h['BB_MIDDLE'] - (df_1h['BB_STD'] * 2.0)
    df_1h['BB_WIDTH'] = (df_1h['BB_UPPER'] - df_1h['BB_LOWER']) / df_1h['BB_MIDDLE']

    # SuperSmooth MA (Hull MA approximation)
    def calc_hma(series, length=14):
        half = int(length / 2)
        sqrt_len = int(length ** 0.5)
        wma_half = series.ewm(span=half, adjust=False).mean()
        wma_full = series.ewm(span=length, adjust=False).mean()
        return (2 * wma_half - wma_full).ewm(span=sqrt_len, adjust=False).mean()

    df_1h['SSMA'] = calc_hma(df_1h['close'], 14)
    df_4h['SSMA_4H'] = calc_hma(df_4h['close'], 14)

    # Volume filter
    df_1h['VOL_SMA'] = df_1h['volume'].rolling(20).mean()
    df_1h['VOL_SPIKE'] = df_1h['volume'] > (df_1h['VOL_SMA'] * 1.5)
    return df_1h, df_4h

def get_bb_signal(df_1h, df_4h):
    last_1h, prev_1h = df_1h.iloc[-1], df_1h.iloc[-2]
    last_4h = df_4h.iloc[-1]
    trend_4h = "BULLISH" if last_4h['close'] > last_4h['SSMA_4H'] else "BEARISH"

    direction, confidence, reasons = None, 0, []

    if trend_4h == "BULLISH":
        if last_1h['close'] >= last_1h['BB_LOWER'] and prev_1h['close'] < prev_1h['BB_LOWER']:
            direction, confidence = "LONG", confidence + 40
            reasons.append("Отскок от Lower BB")
        if last_1h['close'] > last_1h['SSMA']:
            confidence += 20; reasons.append("Цена выше SSMA")
    else:
        if last_1h['close'] <= last_1h['BB_UPPER'] and prev_1h['close'] > prev_1h['BB_UPPER']:
            direction, confidence = "SHORT", confidence + 40
            reasons.append("Отскок от Upper BB")
        if last_1h['close'] < last_1h['SSMA']:
            confidence += 20; reasons.append("Цена ниже SSMA")

    if last_1h.get('VOL_SPIKE', False): confidence += 20; reasons.append("Vol Spike")
    if last_1h.get('BB_WIDTH', 1) < 0.05: confidence += 10; reasons.append("BB Squeeze")

    if direction and confidence >= 60:
        sl = last_1h['BB_LOWER'] * 0.995 if direction == "LONG" else last_1h['BB_UPPER'] * 1.005
        tp1 = last_1h['BB_MIDDLE']
        tp2 = last_1h['BB_UPPER'] if direction == "LONG" else last_1h['BB_LOWER']
        return {"direction": direction, "confidence": min(confidence, 100),
                "entry": last_1h['close'], "sl": sl, "tp1": tp1, "tp2": tp2, "reasons": reasons}
    return None
