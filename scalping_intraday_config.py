#!/usr/bin/env python3
"""
Scalping & Intraday Strategy Configuration
Optimized indicator settings for different trading styles

SCALPING: 5m + 30m timeframes, conservative risk (TP 0.5-1%, SL 0.3-0.5%)
INTRADAY: 15m + 1h timeframes, conservative risk (TP 2-3%, SL 1-1.5%)
"""

from dataclasses import dataclass
from typing import List, Dict


@dataclass
class ScalpingConfig:
    """
    Scalping Strategy Configuration
    Fast reactions, tight stops, high frequency
    """
    # Timeframes
    ENTRY_TIMEFRAME: str = "5m"
    TREND_TIMEFRAME: str = "30m"

    # === EMA Settings (Fast for quick entries) ===
    EMA_FAST_PERIOD: int = 9      # Быстрая EMA для входа
    EMA_SLOW_PERIOD: int = 21     # Медленная EMA для тренда
    EMA_TREND_PERIOD: int = 50    # Трендовая EMA (30m)

    # === RSI Settings (Shorter period for scalping) ===
    RSI_PERIOD: int = 10          # Более чувствительный RSI
    RSI_OVERBOUGHT: float = 75    # Выше = меньше ложных сигналов
    RSI_OVERSOLD: float = 25      # Ниже = меньше ложных сигналов
    RSI_BULLISH_ZONE: tuple = (50, 80)  # Золотая зона для LONG
    RSI_BEARISH_ZONE: tuple = (20, 50)  # Золотая зона для SHORT

    # === MACD Settings (Faster for scalping) ===
    MACD_FAST: int = 8            # Быстрее стандартных 12
    MACD_SLOW: int = 17           # Быстрее стандартных 26
    MACD_SIGNAL: int = 5          # Быстрее стандартных 9

    # === Stochastic RSI Settings ===
    STOCH_RSI_PERIOD: int = 10    # Чувствительнее для скальпинга
    STOCH_K_PERIOD: int = 3
    STOCH_D_PERIOD: int = 3
    STOCH_OVERBOUGHT: float = 80
    STOCH_OVERSOLD: float = 20

    # === ADX Settings (Filter weak trends) ===
    ADX_PERIOD: int = 14
    ADX_MIN_STRONG: float = 25    # Минимум для сильного тренда
    ADX_MIN_ENTRY: float = 20     # Минимум для входа

    # === ATR Settings (Volatility filter) ===
    ATR_PERIOD: int = 14
    ATR_MIN_VOLATILITY: float = 0.2  # Мин. волатильность для скальпинга (%)
    ATR_MAX_VOLATILITY: float = 2.0  # Макс. волатильность (избегать шума)

    # === Volume Settings ===
    VOLUME_SMA_PERIOD: int = 14
    VOLUME_MIN_RATIO: float = 1.2    # Мин. превышение среднего объёма

    # === VWAP Settings ===
    VWAP_DEVIATION: float = 0.005    # 0.5% отклонение для входа

    # === Risk Management (Scalping) ===
    # BTC: SL 0.1-0.25%, TP 0.15-0.35% (1.2:1-1.4:1)
    # Alts: SL 0.3-0.6%, TP 0.45-0.9% (1.3:1-1.5:1)
    TAKE_PROFIT_1: float = 0.0025    # 0.25%
    TAKE_PROFIT_2: float = 0.0030    # 0.30%
    TAKE_PROFIT_3: float = 0.0035    # 0.35%
    STOP_LOSS: float = 0.002         # 0.2%
    TRAILING_STOP: bool = True
    TRAILING_START: float = 0.0015   # Включать после 0.15% прибыли

    # === Signal Filters ===
    MIN_CONFIDENCE: str = "MEDIUM"   # Мин. уверенность: MEDIUM/HIGH
    REQUIRE_VOLUME_CONFIRM: bool = False
    REQUIRE_ADX_CONFIRM: bool = False
    REQUIRE_TREND_ALIGN: bool = False  # 30m тренд должен совпадать

    # === Symbols for Scalping (High liquidity) ===
    SYMBOLS: List[str] = None

    def __post_init__(self):
        if self.SYMBOLS is None:
            self.SYMBOLS = [
                "BTCUSDT", "ETHUSDT", "BNBUSDT", "SOLUSDT",
                "XRPUSDT", "ADAUSDT", "DOGEUSDT", "AVAXUSDT",
                "TRADOORUSDT", "INJUSDT", "RIVERUSDT", "PIPPINUSDT",
                "ASTERUSDT", "PUMPUSDT", "FARTCOINUSDT", "ENAUSDT",
                "IPUSDT", "MNTUSDT", "VIRTUALUSDT", "POLUSDT",
                "DOTUSDT", "ARIAUSDT", "BANANAUSDT", "ARBUSDT",
                "ORDIUSDT", "SEIUSDT", "STOUSDT", "OPUSDT", "RENDERUSDT", "BANANA31USDT", "ALGOUSDT", "CRVUSDT", "FETUSDT", "WIFUSDT", "SIRENUSDT"
            ]


@dataclass
class IntradayConfig:
    """
    Intraday Strategy Configuration
    Conservative settings for higher accuracy
    """
    # Timeframes
    ENTRY_TIMEFRAME: str = "15m"
    TREND_TIMEFRAME: str = "1h"

    # === EMA Settings (Standard for intraday) ===
    EMA_FAST_PERIOD: int = 12       # Стандартная быстрая EMA
    EMA_SLOW_PERIOD: int = 26       # Стандартная медленная EMA
    EMA_TREND_PERIOD: int = 50      # Трендовая EMA
    EMA_LONG_TERM: int = 200        # Долгосрочный тренд

    # === RSI Settings (Conservative) ===
    RSI_PERIOD: int = 14            # Стандартный RSI
    RSI_OVERBOUGHT: float = 70      # Классический уровень
    RSI_OVERSOLD: float = 30        # Классический уровень
    RSI_BULLISH_ZONE: tuple = (50, 65)  # Уже зона для LONG
    RSI_BEARISH_ZONE: tuple = (35, 50)  # Уже зона для SHORT

    # === MACD Settings (Standard) ===
    MACD_FAST: int = 12
    MACD_SLOW: int = 26
    MACD_SIGNAL: int = 9

    # === Stochastic RSI Settings ===
    STOCH_RSI_PERIOD: int = 14
    STOCH_K_PERIOD: int = 3
    STOCH_D_PERIOD: int = 3
    STOCH_OVERBOUGHT: float = 80
    STOCH_OVERSOLD: float = 20

    # === ADX Settings (Strict filter) ===
    ADX_PERIOD: int = 14
    ADX_MIN_STRONG: float = 30      # Только сильные тренды
    ADX_MIN_ENTRY: float = 25       # Минимум для входа

    # === ATR Settings ===
    ATR_PERIOD: int = 14
    ATR_MIN_VOLATILITY: float = 0.5  # Мин. волатильность (%)
    ATR_MAX_VOLATILITY: float = 3.0  # Макс. волатильность

    # === Volume Settings ===
    VOLUME_SMA_PERIOD: int = 20
    VOLUME_MIN_RATIO: float = 1.5    # Превышение среднего объёма

    # === VWAP Settings ===
    VWAP_DEVIATION: float = 0.01     # 1% отклонение

    # === Risk Management (Intraday) ===
    # BTC: SL 0.4-0.8%, TP 1.2-2.4% (3:1)
    # Alts: SL 1.0-2.0%, TP 3.0-6.0% (3:1)
    TAKE_PROFIT_1: float = 0.012     # 1.2%
    TAKE_PROFIT_2: float = 0.018     # 1.8%
    TAKE_PROFIT_3: float = 0.024     # 2.4%
    STOP_LOSS: float = 0.006         # 0.6%
    TRAILING_STOP: bool = True
    TRAILING_START: float = 0.01     # Включать после 1% прибыли

    # === Signal Filters ===
    MIN_CONFIDENCE: str = "HIGH"     # Только HIGH уверенность
    REQUIRE_VOLUME_CONFIRM: bool = True
    REQUIRE_ADX_CONFIRM: bool = True
    REQUIRE_TREND_ALIGN: bool = True  # 1h тренд должен совпадать

    # === Symbols for Intraday (Good volatility) ===
    SYMBOLS: List[str] = None

    def __post_init__(self):
        if self.SYMBOLS is None:
            self.SYMBOLS = [
                "BTCUSDT", "ETHUSDT", "SOLUSDT", "AVAXUSDT",
                "LINKUSDT", "MATICUSDT", "UNIUSDT", "ATOMUSDT",
                "LTCUSDT", "ADAUSDT", "DOTUSDT", "NEARUSDT",
                "TRADOORUSDT", "INJUSDT", "RIVERUSDT", "PIPPINUSDT",
                "ASTERUSDT", "PUMPUSDT", "FARTCOINUSDT", "ENAUSDT",
                "IPUSDT", "MNTUSDT", "VIRTUALUSDT", "POLUSDT",
                "ARBUSDT", "ORDIUSDT", "SEIUSDT", "STOUSDT", "OPUSDT", "RENDERUSDT", "BANANA31USDT", "ALGOUSDT", "CRVUSDT", "FETUSDT", "WIFUSDT", "SIRENUSDT", "ARIAUSDT", "BANANAUSDT"
            ]


# === Instance configurations ===
scalping = ScalpingConfig()
intraday = IntradayConfig()


def get_scalping_tp_sl(entry_price: float, direction: str) -> dict:
    """Calculate TP/SL for scalping with fixed percentages - DEPRECATED, use AI controller"""
    # AI controller now handles all TP/SL calculations
    # Return zeros - AI will set correct values
    return {
        "tp1": 0, "tp2": 0, "tp3": 0, "sl": 0,
        "tp1_pct": 0, "tp2_pct": 0, "tp3_pct": 0, "sl_pct": 0
    }


def get_intraday_tp_sl(entry_price: float, direction: str) -> dict:
    """Calculate TP/SL for intraday with fixed percentages - DEPRECATED, use AI controller"""
    # AI controller now handles all TP/SL calculations
    # Return zeros - AI will set correct values
    return {
        "tp1": 0, "tp2": 0, "tp3": 0, "sl": 0,
        "tp1_pct": 0, "tp2_pct": 0, "tp3_pct": 0, "sl_pct": 0
    }


# === Summary for display ===
SCALPING_SUMMARY = f"""
📊 SCALPING STRATEGY CONFIGURATION
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
⏱ Timeframes: {scalping.ENTRY_TIMEFRAME} (entry) + {scalping.TREND_TIMEFRAME} (trend)

📈 INDICATORS:
  • EMA: {scalping.EMA_FAST_PERIOD} / {scalping.EMA_SLOW_PERIOD} / {scalping.EMA_TREND_PERIOD}
  • RSI: {scalping.RSI_PERIOD} (zones: {scalping.RSI_BULLISH_ZONE} / {scalping.RSI_BEARISH_ZONE})
  • MACD: {scalping.MACD_FAST} / {scalping.MACD_SLOW} / {scalping.MACD_SIGNAL}
  • StochRSI: {scalping.STOCH_RSI_PERIOD} ({scalping.STOCH_K_PERIOD}/{scalping.STOCH_D_PERIOD})
  • ADX: {scalping.ADX_PERIOD} (min: {scalping.ADX_MIN_ENTRY})
  • ATR: {scalping.ATR_PERIOD} (volatility filter: {scalping.ATR_MIN_VOLATILITY}-{scalping.ATR_MAX_VOLATILITY}%)
  • Volume: SMA {scalping.VOLUME_SMA_PERIOD} (min ratio: {scalping.VOLUME_MIN_RATIO}x)

💰 RISK (Conservative):
  • TP1: +{scalping.TAKE_PROFIT_1*100:.1f}% | TP2: +{scalping.TAKE_PROFIT_2*100:.1f}% | TP3: +{scalping.TAKE_PROFIT_3*100:.1f}%
  • SL: -{scalping.STOP_LOSS*100:.2f}%
  • Trailing: ON after +{scalping.TRAILING_START*100:.2f}%

🎯 SYMBOLS: {', '.join(scalping.SYMBOLS)}
"""

INTRADAY_SUMMARY = f"""
📊 INTRADAY STRATEGY CONFIGURATION
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
⏱ Timeframes: {intraday.ENTRY_TIMEFRAME} (entry) + {intraday.TREND_TIMEFRAME} (trend)

📈 INDICATORS:
  • EMA: {intraday.EMA_FAST_PERIOD} / {intraday.EMA_SLOW_PERIOD} / {intraday.EMA_TREND_PERIOD} / {intraday.EMA_LONG_TERM}
  • RSI: {intraday.RSI_PERIOD} (zones: {intraday.RSI_BULLISH_ZONE} / {intraday.RSI_BEARISH_ZONE})
  • MACD: {intraday.MACD_FAST} / {intraday.MACD_SLOW} / {intraday.MACD_SIGNAL} (standard)
  • StochRSI: {intraday.STOCH_RSI_PERIOD} ({intraday.STOCH_K_PERIOD}/{intraday.STOCH_D_PERIOD})
  • ADX: {intraday.ADX_PERIOD} (min: {intraday.ADX_MIN_ENTRY})
  • ATR: {intraday.ATR_PERIOD} (volatility filter: {intraday.ATR_MIN_VOLATILITY}-{intraday.ATR_MAX_VOLATILITY}%)
  • Volume: SMA {intraday.VOLUME_SMA_PERIOD} (min ratio: {intraday.VOLUME_MIN_RATIO}x)

💰 RISK (Conservative):
  • TP1: +{intraday.TAKE_PROFIT_1*100:.0f}% | TP2: +{intraday.TAKE_PROFIT_2*100:.0f}% | TP3: +{intraday.TAKE_PROFIT_3*100:.0f}%
  • SL: -{intraday.STOP_LOSS*100:.1f}%
  • Trailing: ON after +{intraday.TRAILING_START*100:.0f}%

🎯 SYMBOLS: {', '.join(intraday.SYMBOLS)}
"""


if __name__ == "__main__":
    print(SCALPING_SUMMARY)
    print(INTRADAY_SUMMARY)
