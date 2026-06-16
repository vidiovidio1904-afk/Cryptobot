#!/usr/bin/env python3
"""
Swing Trading Strategy Configuration
Medium to long-term positions (4h + 1D timeframes)
Higher accuracy, wider stops, longer holding period
"""

from dataclasses import dataclass
from typing import List


@dataclass
class SwingConfig:
    """
    Swing Trading Strategy Configuration
    Medium-term swings, high accuracy, wider stops
    """
    # Timeframes
    ENTRY_TIMEFRAME: str = "4h"
    TREND_TIMEFRAME: str = "1d"

    # === EMA Settings (Longer periods for swing) ===
    EMA_FAST_PERIOD: int = 20       # Быстрая EMA для входа
    EMA_SLOW_PERIOD: int = 50       # Медленная EMA для тренда
    EMA_TREND_PERIOD: int = 100     # Трендовая EMA (1d)
    EMA_LONG_TERM: int = 200        # Долгосрочный тренд

    # === RSI Settings (Standard period, wider zones) ===
    RSI_PERIOD: int = 14            # Стандартный RSI
    RSI_OVERBOUGHT: float = 75      # Выше = меньше ложных сигналов
    RSI_OVERSOLD: float = 25        # Ниже = меньше ложных сигналов
    RSI_BULLISH_ZONE: tuple = (50, 65)  # Зона для LONG
    RSI_BEARISH_ZONE: tuple = (35, 50)  # Зона для SHORT

    # === MACD Settings (Standard for swing) ===
    MACD_FAST: int = 12
    MACD_SLOW: int = 26
    MACD_SIGNAL: int = 9

    # === Stochastic RSI Settings ===
    STOCH_RSI_PERIOD: int = 14
    STOCH_K_PERIOD: int = 3
    STOCH_D_PERIOD: int = 3
    STOCH_OVERBOUGHT: float = 80
    STOCH_OVERSOLD: float = 20

    # === ADX Settings (Strong trends only) ===
    ADX_PERIOD: int = 14
    ADX_MIN_STRONG: float = 30      # Только сильные тренды
    ADX_MIN_ENTRY: float = 25       # Минимум для входа

    # === ATR Settings (Volatility filter) ===
    ATR_PERIOD: int = 14
    ATR_MIN_VOLATILITY: float = 1.0  # Мин. волатильность для swing (%)
    ATR_MAX_VOLATILITY: float = 8.0  # Макс. волатильность

    # === Volume Settings ===
    VOLUME_SMA_PERIOD: int = 20
    VOLUME_MIN_RATIO: float = 1.5    # Выше = больше подтверждение

    # === VWAP Settings ===
    VWAP_DEVIATION: float = 0.02     # 2% отклонение

    # === Risk Management (Swing) ===
    # BTC: SL 2.5-4.0%, TP 7.5-16.0% (3:1)
    # Memes: SL 7-12%, TP 28-60% (4:1-5:1)
    TAKE_PROFIT_1: float = 0.075     # 7.5%
    TAKE_PROFIT_2: float = 0.12      # 12%
    TAKE_PROFIT_3: float = 0.16      # 16%
    STOP_LOSS: float = 0.03          # 3%
    TRAILING_STOP: bool = True
    TRAILING_START: float = 0.05     # Включать после 5% прибыли

    # === Signal Filters ===
    MIN_CONFIDENCE: str = "HIGH"     # Только HIGH уверенность
    REQUIRE_VOLUME_CONFIRM: bool = True
    REQUIRE_ADX_CONFIRM: bool = True
    REQUIRE_TREND_ALIGN: bool = True  # 1d тренд должен совпадать

    # === Symbols for Swing (High liquidity, stable) ===
    SYMBOLS: List[str] = None

    def __post_init__(self):
        if self.SYMBOLS is None:
            self.SYMBOLS = [
                "BTCUSDT", "ETHUSDT", "BNBUSDT", "SOLUSDT",
                "XRPUSDT", "ADAUSDT", "AVAXUSDT", "LINKUSDT",
                "DOTUSDT", "MATICUSDT", "UNIUSDT", "LTCUSDT",
                "TRADOORUSDT", "INJUSDT", "RIVERUSDT", "PIPPINUSDT",
                "ASTERUSDT", "PUMPUSDT", "FARTCOINUSDT", "ENAUSDT",
                "IPUSDT", "MNTUSDT", "VIRTUALUSDT", "POLUSDT",
                "ARBUSDT", "ORDIUSDT", "ARIAUSDT", "BANANAUSDT", "SEIUSDT", "STOUSDT", "OPUSDT", "RENDERUSDT", "BANANA31USDT", "ALGOUSDT", "CRVUSDT", "FETUSDT", "WIFUSDT", "SIRENUSDT"
            ]


# === Instance configuration ===
swing = SwingConfig()


def get_swing_tp_sl(entry_price: float, direction: str) -> dict:
    """Calculate TP/SL for swing trading - DEPRECATED, use AI controller"""
    # AI controller now handles all TP/SL calculations
    # Return zeros - AI will set correct values
    return {
        "tp1": 0, "tp2": 0, "tp3": 0, "sl": 0,
        "tp1_pct": 0, "tp2_pct": 0, "tp3_pct": 0, "sl_pct": 0
    }


# === Summary for display ===
SWING_SUMMARY = f"""
📊 SWING TRADING STRATEGY CONFIGURATION
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
⏱ Timeframes: {swing.ENTRY_TIMEFRAME} (entry) + {swing.TREND_TIMEFRAME} (trend)

📈 INDICATORS:
  • EMA: {swing.EMA_FAST_PERIOD} / {swing.EMA_SLOW_PERIOD} / {swing.EMA_TREND_PERIOD} / {swing.EMA_LONG_TERM}
  • RSI: {swing.RSI_PERIOD} (zones: {swing.RSI_BULLISH_ZONE} / {swing.RSI_BEARISH_ZONE})
  • MACD: {swing.MACD_FAST} / {swing.MACD_SLOW} / {swing.MACD_SIGNAL} (standard)
  • StochRSI: {swing.STOCH_RSI_PERIOD} ({swing.STOCH_K_PERIOD}/{swing.STOCH_D_PERIOD})
  • ADX: {swing.ADX_PERIOD} (min: {swing.ADX_MIN_ENTRY})
  • ATR: {swing.ATR_PERIOD} (volatility filter: {swing.ATR_MIN_VOLATILITY}-{swing.ATR_MAX_VOLATILITY}%)
  • Volume: SMA {swing.VOLUME_SMA_PERIOD} (min ratio: {swing.VOLUME_MIN_RATIO}x)

💰 RISK (Medium-term):
  • TP1: +{swing.TAKE_PROFIT_1*100:.0f}% | TP2: +{swing.TAKE_PROFIT_2*100:.0f}% | TP3: +{swing.TAKE_PROFIT_3*100:.0f}%
  • SL: -{swing.STOP_LOSS*100:.1f}%
  • Trailing: ON after +{swing.TRAILING_START*100:.0f}%

🎯 SYMBOLS: {', '.join(swing.SYMBOLS)}

⏳ HOLDING PERIOD: 1-7 days (average)
"""


if __name__ == "__main__":
    print(SWING_SUMMARY)
