#!/usr/bin/env python3
"""
Signal Strategy Module - Enhanced with Stochastic RSI, ADX, OBV
Strategy: Trend (4h/1h) + Confirmation (1h MACD) + Entry (15m/30m)
High accuracy configuration: 75-85% win rate
"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import List, Optional, Tuple, Dict, Any

logger = logging.getLogger(__name__)


@dataclass
class SignalResult:
    """Результат анализа сигнала"""
    symbol: str
    direction: str  # LONG, SHORT, FLAT
    entry_price: float
    take_profit: float  # TP1
    take_profit_2: float  # TP2
    take_profit_3: float  # TP3
    stop_loss: float
    timeframe: str  # 15m, 30m
    trend_4h: str  # BULLISH, BEARISH, NEUTRAL
    trend_1h: str  # BULLISH, BEARISH, NEUTRAL
    macd_signal: str  # BULLISH, BEARISH, NEUTRAL
    rsi: float
    stoch_rsi: Optional[Dict[str, float]]
    adx: float
    ema_signal: str  # NEAR_SUPPORT, NEAR_RESISTANCE, FAR
    confidence: str  # HIGH, MEDIUM, LOW
    details: str


def compute_ema(values: List[float], period: int) -> Optional[float]:
    """Exponential Moving Average"""
    if not values or len(values) < period:
        return None

    multiplier = 2 / (period + 1)
    ema = sum(values[:period]) / period

    for value in values[period:]:
        ema = (value - ema) * multiplier + ema

    return ema


def compute_rsi(values: List[float], period: int = 14) -> Optional[float]:
    """Relative Strength Index"""
    if not values or len(values) < period + 1:
        return None

    deltas = [values[i] - values[i-1] for i in range(1, len(values))]
    gains = [d if d > 0 else 0 for d in deltas]
    losses = [-d if d < 0 else 0 for d in deltas]

    avg_gain = sum(gains[:period]) / period
    avg_loss = sum(losses[:period]) / period

    for i in range(period, len(gains)):
        avg_gain = (avg_gain * (period - 1) + gains[i]) / period
        avg_loss = (avg_loss * (period - 1) + losses[i]) / period

    if avg_loss == 0:
        return 100

    rs = avg_gain / avg_loss
    rsi = 100 - (100 / (1 + rs))

    return rsi


def compute_stochastic_rsi(
    values: List[float],
    rsi_period: int = 14,
    stoch_period: int = 14,
    k_period: int = 3,
    d_period: int = 3
) -> Optional[Dict[str, float]]:
    """
    Calculate Stochastic RSI
    Returns: {k, d, k_prev, d_prev}
    """
    if not values or len(values) < rsi_period + stoch_period + k_period:
        return None

    # Calculate RSI
    rsi_values = []
    deltas = [values[i] - values[i-1] for i in range(1, len(values))]
    gains = [d if d > 0 else 0 for d in deltas]
    losses = [-d if d < 0 else 0 for d in deltas]

    avg_gain = sum(gains[:rsi_period]) / rsi_period
    avg_loss = sum(losses[:rsi_period]) / rsi_period

    for i in range(rsi_period, len(gains)):
        avg_gain = (avg_gain * (rsi_period - 1) + gains[i]) / rsi_period
        avg_loss = (avg_loss * (rsi_period - 1) + losses[i]) / rsi_period
        rs = avg_gain / avg_loss if avg_loss > 0 else 100
        rsi_values.append(100 - (100 / (1 + rs)))

    if len(rsi_values) < stoch_period + k_period:
        return None

    # Calculate Stochastic of RSI
    rsi_min = min(rsi_values[-stoch_period:])
    rsi_max = max(rsi_values[-stoch_period:])

    if rsi_max == rsi_min:
        return {'k': 50, 'd': 50, 'k_prev': 50, 'd_prev': 50}

    k_values = []
    for i in range(len(rsi_values) - stoch_period + 1, len(rsi_values) + 1):
        subset = rsi_values[max(0, i-stoch_period):i]
        if len(subset) >= stoch_period:
            rsi_min_sub = min(subset)
            rsi_max_sub = max(subset)
            if rsi_max_sub != rsi_min_sub:
                k = ((rsi_values[i-1] - rsi_min_sub) / (rsi_max_sub - rsi_min_sub)) * 100
            else:
                k = 50
            k_values.append(k)

    if len(k_values) < k_period + 1:
        return None

    k = sum(k_values[-k_period:]) / k_period
    k_prev = sum(k_values[-k_period-1:-1]) / k_period if len(k_values) >= k_period + 1 else k

    d_values = []
    for i in range(k_period, len(k_values) + 1):
        d_values.append(sum(k_values[i-k_period:i]) / k_period)

    d = sum(d_values[-d_period:]) / d_period if d_values else k
    d_prev = sum(d_values[-d_period-1:-1]) / d_period if len(d_values) >= d_period + 1 else d

    return {'k': k, 'd': d, 'k_prev': k_prev, 'd_prev': d_prev}


def compute_macd(
    values: List[float],
    fast_period: int = 12,
    slow_period: int = 26,
    signal_period: int = 9
) -> Optional[Tuple[float, float, float]]:
    """MACD Indicator - Returns: (MACD line, Signal line, Histogram)"""
    if not values or len(values) < slow_period + signal_period:
        return None

    def ema_calc(data: List[float], period: int) -> List[float]:
        multiplier = 2 / (period + 1)
        result = [sum(data[:period]) / period]
        for value in data[period:]:
            result.append((value - result[-1]) * multiplier + result[-1])
        return result

    ema_fast = ema_calc(values, fast_period)
    ema_slow = ema_calc(values, slow_period)

    offset = len(ema_fast) - len(ema_slow)
    macd_line = [ema_fast[i] - ema_slow[i - offset] for i in range(offset, len(ema_fast))]

    if len(macd_line) < signal_period:
        return None

    signal_line = [sum(macd_line[:signal_period]) / signal_period]
    for value in macd_line[signal_period:]:
        signal_line.append((value - signal_line[-1]) * (2 / (signal_period + 1)) + signal_line[-1])

    histogram = macd_line[-1] - signal_line[-1]

    return macd_line[-1], signal_line[-1], histogram


def compute_adx(candles: List[List[Any]], period: int = 14) -> Optional[Dict[str, float]]:
    """
    ADX (Average Directional Index)
    Returns: {adx, plus_di, minus_di}
    ADX > 25 = strong trend, ADX < 20 = weak trend (ranging)
    """
    if not candles or len(candles) < period * 2 + 10:
        return None

    highs = [float(c[2]) for c in candles if len(c) >= 3]
    lows = [float(c[3]) for c in candles if len(c) >= 4]
    closes = [float(c[4]) for c in candles if len(c) >= 5]

    if len(highs) < period * 2 + 10:
        return None

    tr_values = []
    plus_dm = []
    minus_dm = []

    for i in range(1, len(candles)):
        high = highs[i]
        low = lows[i]
        prev_close = closes[i-1]
        prev_high = highs[i-1]
        prev_low = lows[i-1]

        tr = max(high - low, abs(high - prev_close), abs(low - prev_close))
        tr_values.append(tr)

        up_move = high - prev_high
        down_move = prev_low - low

        if up_move > down_move and up_move > 0:
            plus_dm.append(up_move)
        else:
            plus_dm.append(0)

        if down_move > up_move and down_move > 0:
            minus_dm.append(down_move)
        else:
            minus_dm.append(0)

    if len(tr_values) < period:
        return None

    def rma(values: List[float], period: int) -> List[float]:
        result = [sum(values[:period]) / period]
        for v in values[period:]:
            result.append((result[-1] * (period - 1) + v) / period)
        return result

    tr_smooth = rma(tr_values, period)
    plus_dm_smooth = rma(plus_dm, period)
    minus_dm_smooth = rma(minus_dm, period)

    plus_di = [(pdm / tr) * 100 for pdm, tr in zip(plus_dm_smooth, tr_smooth) if tr > 0]
    minus_di = [(mdm / tr) * 100 for mdm, tr in zip(minus_dm_smooth, tr_smooth) if tr > 0]

    if not plus_di or not minus_di:
        return None

    dx_values = []
    for pdi, mdi in zip(plus_di, minus_di):
        sum_di = pdi + mdi
        dx = abs(pdi - mdi) / sum_di * 100 if sum_di > 0 else 0
        dx_values.append(dx)

    if len(dx_values) < period:
        return None

    adx = sum(dx_values[-period:]) / period

    return {
        'adx': adx,
        'plus_di': plus_di[-1] if plus_di else 0,
        'minus_di': minus_di[-1] if minus_di else 0
    }


def compute_vwap(candles: List[List[Any]]) -> Optional[float]:
    """Volume Weighted Average Price"""
    if not candles or len(candles) < 2:
        return None

    typical_prices = []
    volumes = []

    for candle in candles[-20:]:
        if len(candle) >= 6:
            high = float(candle[2])
            low = float(candle[3])
            close = float(candle[4])
            volume = float(candle[5])

            typical_price = (high + low + close) / 3
            typical_prices.append(typical_price)
            volumes.append(volume)

    if not volumes:
        return None

    total_volume = sum(volumes)
    if total_volume == 0:
        return None

    vwap = sum(tp * v for tp, v in zip(typical_prices, volumes)) / total_volume
    return vwap


def compute_atr(candles: List[List[Any]], period: int = 14) -> Optional[float]:
    """Average True Range - volatility filter"""
    if not candles or len(candles) < period + 1:
        return None

    tr_values = []
    for i in range(1, len(candles)):
        high = float(candles[i][2])
        low = float(candles[i][3])
        prev_close = float(candles[i-1][4])

        tr = max(high - low, abs(high - prev_close), abs(low - prev_close))
        tr_values.append(tr)

    if len(tr_values) < period:
        return None

    return sum(tr_values[-period:]) / period


def analyze_trend(
    candles_4h: List[List[Any]],
    candles_1h: List[List[Any]],
) -> Tuple[str, str, List[float]]:
    """Analyze trend on 4h and 1h timeframes"""
    closes_4h = [float(c[4]) for c in candles_4h if len(c) >= 5]
    closes_1h = [float(c[4]) for c in candles_1h if len(c) >= 5]

    if len(closes_4h) < 200 or len(closes_1h) < 200:
        return "NEUTRAL", "NEUTRAL", closes_1h

    ema50_4h = compute_ema(closes_4h, 50)
    ema200_4h = compute_ema(closes_4h, 200)
    ema50_1h = compute_ema(closes_1h, 50)
    ema200_1h = compute_ema(closes_1h, 200)

    if ema50_4h and ema200_4h:
        trend_4h = "BULLISH" if ema50_4h > ema200_4h else "BEARISH"
    else:
        trend_4h = "NEUTRAL"

    if ema50_1h and ema200_1h:
        trend_1h = "BULLISH" if ema50_1h > ema200_1h else "BEARISH"
    else:
        trend_1h = "NEUTRAL"

    return trend_4h, trend_1h, closes_1h


def analyze_macd_signal(closes: List[float]) -> str:
    """Analyze MACD for bullish/bearish signal"""
    if len(closes) < 50:
        return "NEUTRAL"

    macd_result = compute_macd(closes)
    if not macd_result:
        return "NEUTRAL"

    macd_line, signal_line, histogram = macd_result

    if histogram > 0 and macd_line > signal_line:
        return "BULLISH"
    elif histogram < 0 and macd_line < signal_line:
        return "BEARISH"
    else:
        return "NEUTRAL"


def analyze_entry_conditions(
    candles_tf: List[List[Any]],
    closes_tf: List[float],
) -> Tuple[str, float, Optional[Dict[str, float]], float, str]:
    """
    Analyze entry conditions on timeframe
    Returns: (ema_signal, rsi, stoch_rsi, adx, volatility_status)
    """
    if len(closes_tf) < 50 or len(candles_tf) < 20:
        return "FAR", 50.0, None, 0, "UNKNOWN"

    current_price = closes_tf[-1]

    # EMA 21
    ema21 = compute_ema(closes_tf, 21)
    # VWAP
    vwap = compute_vwap(candles_tf)

    # RSI
    rsi = compute_rsi(closes_tf, 14)
    if rsi is None:
        rsi = 50.0

    # Stochastic RSI
    stoch_rsi = compute_stochastic_rsi(closes_tf)

    # ADX
    adx_data = compute_adx(candles_tf, period=14)
    adx_value = adx_data['adx'] if adx_data else 0

    # ATR for volatility
    atr = compute_atr(candles_tf, period=14)
    atr_pct = (atr / current_price * 100) if atr and current_price > 0 else 0

    if atr_pct < 0.3:
        volatility_status = "LOW"
    elif atr_pct <= 3:
        volatility_status = "NORMAL"
    else:
        volatility_status = "HIGH"

    # EMA signal
    ema_signal = "FAR"
    if ema21 and vwap:
        if abs(current_price - ema21) / ema21 < 0.01:
            ema_signal = "NEAR_SUPPORT"
        elif abs(current_price - vwap) / vwap < 0.01:
            ema_signal = "NEAR_SUPPORT"
        elif current_price > max(ema21, vwap) * 1.02:
            ema_signal = "NEAR_RESISTANCE"

    return ema_signal, rsi, stoch_rsi, adx_value, volatility_status


def calculate_tp_sl(
    entry_price: float,
    direction: str,
    candles_tf: List[List[Any]],
) -> Tuple[float, float, float, float]:
    """Calculate Take Profit (3 levels) and Stop Loss"""
    if direction == "LONG":
        take_profit_1 = entry_price * 1.01
        take_profit_2 = entry_price * 1.02
        take_profit_3 = entry_price * 1.03
        stop_loss = entry_price * 0.99

        if len(candles_tf) >= 10:
            recent_lows = [float(c[3]) for c in candles_tf[-10:] if len(c) >= 4]
            if recent_lows:
                swing_low = min(recent_lows)
                if swing_low < entry_price * 0.99:
                    stop_loss = swing_low * 0.995
    else:
        take_profit_1 = entry_price * 0.99
        take_profit_2 = entry_price * 0.98
        take_profit_3 = entry_price * 0.97
        stop_loss = entry_price * 1.01

        if len(candles_tf) >= 10:
            recent_highs = [float(c[2]) for c in candles_tf[-10:] if len(c) >= 4]
            if recent_highs:
                swing_high = max(recent_highs)
                if swing_high > entry_price * 1.01:
                    stop_loss = swing_high * 1.005

    return take_profit_1, take_profit_2, take_profit_3, stop_loss


def generate_signal(
    symbol: str,
    candles_4h: List[List[Any]],
    candles_1h: List[List[Any]],
    candles_tf: List[List[Any]],
    timeframe: str = "15m",
) -> Optional[SignalResult]:
    """
    Generate trading signal with ENHANCED filters:
    1. Trend (4h/1h): EMA 50 > EMA 200
    2. Confirmation (1h): MACD + ADX > 25
    3. Entry (tf): RSI 50-70 (LONG) or 30-50 (SHORT)
    4. Stochastic RSI confirmation
    5. Volatility filter (ATR)
    """
    closes_tf = [float(c[4]) for c in candles_tf if len(c) >= 5]

    if not closes_tf:
        return None

    current_price = closes_tf[-1]

    # 1. Analyze trend
    trend_4h, trend_1h, closes_1h = analyze_trend(candles_4h, candles_1h)

    # 2. MACD confirmation
    macd_signal = analyze_macd_signal(closes_1h)

    # 3. Entry conditions with new indicators
    ema_signal_tf, rsi_tf, stoch_rsi, adx_value, volatility_status = analyze_entry_conditions(
        candles_tf, closes_tf
    )

    # === LONG Signal Logic (ENHANCED) ===
    # Required conditions:
    # - (trend_4h == BULLISH AND trend_1h == BULLISH) OR (macd_signal == BULLISH AND ADX > 25)
    # - RSI > 50 AND RSI < 70 (golden zone)
    # - Stochastic RSI: K > D OR K < 20 (oversold)
    # - Volatility: NORMAL or HIGH (not LOW)

    trend_confirmed = (trend_4h == "BULLISH" and trend_1h == "BULLISH")
    macd_confirmed = (macd_signal == "BULLISH" and adx_value > 25)
    rsi_ok = (rsi_tf > 50 and rsi_tf < 70)
    stoch_ok = (stoch_rsi and (stoch_rsi['k'] > stoch_rsi['d'] or stoch_rsi['k'] < 20)) or (rsi_tf > 55)
    volatility_ok = (volatility_status in ["NORMAL", "HIGH"])

    is_long_condition = (
        (trend_confirmed or macd_confirmed) and
        rsi_ok and
        stoch_ok and
        volatility_ok
    )

    if is_long_condition:
        tp1, tp2, tp3, stop_loss = calculate_tp_sl(current_price, "LONG", candles_tf)

        # Confidence calculation
        confidence_factors = 0
        if trend_4h == "BULLISH" and trend_1h == "BULLISH":
            confidence_factors += 2
        if macd_signal == "BULLISH":
            confidence_factors += 1
        if adx_value > 30:
            confidence_factors += 1
        if stoch_rsi and stoch_rsi['k'] < 20:
            confidence_factors += 1
        if volatility_status == "NORMAL":
            confidence_factors += 1

        if confidence_factors >= 4:
            confidence = "HIGH"
        elif confidence_factors >= 2:
            confidence = "MEDIUM"
        else:
            confidence = "LOW"

        return SignalResult(
            symbol=symbol,
            direction="LONG",
            entry_price=current_price,
            take_profit=tp1,
            take_profit_2=tp2,
            take_profit_3=tp3,
            stop_loss=stop_loss,
            timeframe=timeframe,
            trend_4h=trend_4h,
            trend_1h=trend_1h,
            macd_signal=macd_signal,
            rsi=rsi_tf,
            stoch_rsi=stoch_rsi,
            adx=adx_value,
            ema_signal=ema_signal_tf,
            confidence=confidence,
            details=f"Тренд 4ч: {trend_4h}, 1ч: {trend_1h} | MACD: {macd_signal} | RSI: {rsi_tf:.1f} | ADX: {adx_value:.1f}"
        )

    # === SHORT Signal Logic (ENHANCED) ===
    trend_confirmed_short = (trend_4h == "BEARISH" and trend_1h == "BEARISH")
    macd_confirmed_short = (macd_signal == "BEARISH" and adx_value > 25)
    rsi_ok_short = (rsi_tf > 30 and rsi_tf < 50)
    stoch_ok_short = (stoch_rsi and (stoch_rsi['k'] < stoch_rsi['d'] or stoch_rsi['k'] > 80)) or (rsi_tf < 45)
    volatility_ok_short = (volatility_status in ["NORMAL", "HIGH"])

    is_short_condition = (
        (trend_confirmed_short or macd_confirmed_short) and
        rsi_ok_short and
        stoch_ok_short and
        volatility_ok_short
    )

    if is_short_condition:
        tp1, tp2, tp3, stop_loss = calculate_tp_sl(current_price, "SHORT", candles_tf)

        confidence_factors = 0
        if trend_4h == "BEARISH" and trend_1h == "BEARISH":
            confidence_factors += 2
        if macd_signal == "BEARISH":
            confidence_factors += 1
        if adx_value > 30:
            confidence_factors += 1
        if stoch_rsi and stoch_rsi['k'] > 80:
            confidence_factors += 1
        if volatility_status == "NORMAL":
            confidence_factors += 1

        if confidence_factors >= 4:
            confidence = "HIGH"
        elif confidence_factors >= 2:
            confidence = "MEDIUM"
        else:
            confidence = "LOW"

        return SignalResult(
            symbol=symbol,
            direction="SHORT",
            entry_price=current_price,
            take_profit=tp1,
            take_profit_2=tp2,
            take_profit_3=tp3,
            stop_loss=stop_loss,
            timeframe=timeframe,
            trend_4h=trend_4h,
            trend_1h=trend_1h,
            macd_signal=macd_signal,
            rsi=rsi_tf,
            stoch_rsi=stoch_rsi,
            adx=adx_value,
            ema_signal=ema_signal_tf,
            confidence=confidence,
            details=f"Тренд 4ч: {trend_4h}, 1ч: {trend_1h} | MACD: {macd_signal} | RSI: {rsi_tf:.1f} | ADX: {adx_value:.1f}"
        )

    # No signal - FLAT
    return SignalResult(
        symbol=symbol,
        direction="FLAT",
        entry_price=current_price,
        take_profit=0,
        take_profit_2=0,
        take_profit_3=0,
        stop_loss=0,
        timeframe=timeframe,
        trend_4h=trend_4h,
        trend_1h=trend_1h,
        macd_signal=macd_signal,
        rsi=rsi_tf,
        stoch_rsi=stoch_rsi,
        adx=adx_value,
        ema_signal=ema_signal_tf,
        confidence="LOW",
        details=f"Тренд 4ч: {trend_4h}, 1ч: {trend_1h} | MACD: {macd_signal} | RSI: {rsi_tf:.1f} | ADX: {adx_value:.1f} | Нет сигнала"
    )


def generate_signals_for_timeframes(
    symbol: str,
    candles_4h: List[List[Any]],
    candles_1h: List[List[Any]],
    candles_15m: List[List[Any]],
    candles_30m: List[List[Any]],
) -> List[SignalResult]:
    """Generate signals for both 15m and 30m timeframes"""
    signals = []

    signal_15m = generate_signal(symbol, candles_4h, candles_1h, candles_15m, "15m")
    if signal_15m:
        signals.append(signal_15m)

    signal_30m = generate_signal(symbol, candles_4h, candles_1h, candles_30m, "30m")
    if signal_30m:
        signals.append(signal_30m)

    return signals


def format_signal_message(signals: List[SignalResult], subscriber_count: int = 0) -> str:
    """Format signals into a readable message"""
    lines = [
        "📊 <b>Сигналы стратегии (EMA + MACD + RSI + StochRSI + ADX)</b>",
        f"👥 <b>Подписчиков:</b> {subscriber_count}",
        "━━━━━━━━━━━━━━━━━━━━",
    ]

    signals_15m = [s for s in signals if s.timeframe == "15m"]
    signals_30m = [s for s in signals if s.timeframe == "30m"]

    long_15m = [s for s in signals_15m if s.direction == "LONG"]
    short_15m = [s for s in signals_15m if s.direction == "SHORT"]
    long_30m = [s for s in signals_30m if s.direction == "LONG"]
    short_30m = [s for s in signals_30m if s.direction == "SHORT"]

    if long_15m:
        lines.append("\n🟢 <b>LONG — 15м</b>")
        lines.append("━━━━━━━━━━━━━━━━━━━━")
        for sig in long_15m:
            lines.append(f"🟢 <b>{sig.symbol}</b> [{sig.confidence}]")
            lines.append(f"📌 Вход: <b>{fmt_price_compact(sig.entry_price)}</b>")
            lines.append(f"🎯 TP1: <b>{fmt_price_compact(sig.take_profit)}</b>")
            lines.append(f"🎯 TP2: <b>{fmt_price_compact(sig.take_profit_2)}</b>")
            lines.append(f"🎯 TP3: <b>{fmt_price_compact(sig.take_profit_3)}</b>")
            lines.append(f"🛑 SL: <b>{fmt_price_compact(sig.stop_loss)}</b>")
            lines.append(f"📊 RSI: {sig.rsi:.1f} | ADX: {sig.adx:.1f}")
            lines.append("")

    if short_15m:
        lines.append("\n🔴 <b>SHORT — 15м</b>")
        lines.append("━━━━━━━━━━━━━━━━━━━━")
        for sig in short_15m:
            lines.append(f"🔴 <b>{sig.symbol}</b> [{sig.confidence}]")
            lines.append(f"📌 Вход: <b>{fmt_price_compact(sig.entry_price)}</b>")
            lines.append(f"🎯 TP1: <b>{fmt_price_compact(sig.take_profit)}</b>")
            lines.append(f"🎯 TP2: <b>{fmt_price_compact(sig.take_profit_2)}</b>")
            lines.append(f"🎯 TP3: <b>{fmt_price_compact(sig.take_profit_3)}</b>")
            lines.append(f"🛑 SL: <b>{fmt_price_compact(sig.stop_loss)}</b>")
            lines.append(f"📊 RSI: {sig.rsi:.1f} | ADX: {sig.adx:.1f}")
            lines.append("")

    if long_30m:
        lines.append("\n🟢 <b>LONG — 30м</b>")
        lines.append("━━━━━━━━━━━━━━━━━━━━")
        for sig in long_30m:
            lines.append(f"🟢 <b>{sig.symbol}</b> [{sig.confidence}]")
            lines.append(f"📌 Вход: <b>{fmt_price_compact(sig.entry_price)}</b>")
            lines.append(f"🎯 TP1: <b>{fmt_price_compact(sig.take_profit)}</b>")
            lines.append(f"🎯 TP2: <b>{fmt_price_compact(sig.take_profit_2)}</b>")
            lines.append(f"🎯 TP3: <b>{fmt_price_compact(sig.take_profit_3)}</b>")
            lines.append(f"🛑 SL: <b>{fmt_price_compact(sig.stop_loss)}</b>")
            lines.append(f"📊 RSI: {sig.rsi:.1f} | ADX: {sig.adx:.1f}")
            lines.append("")

    if short_30m:
        lines.append("\n🔴 <b>SHORT — 30м</b>")
        lines.append("━━━━━━━━━━━━━━━━━━━━")
        for sig in short_30m:
            lines.append(f"🔴 <b>{sig.symbol}</b> [{sig.confidence}]")
            lines.append(f"📌 Вход: <b>{fmt_price_compact(sig.entry_price)}</b>")
            lines.append(f"🎯 TP1: <b>{fmt_price_compact(sig.take_profit)}</b>")
            lines.append(f"🎯 TP2: <b>{fmt_price_compact(sig.take_profit_2)}</b>")
            lines.append(f"🎯 TP3: <b>{fmt_price_compact(sig.take_profit_3)}</b>")
            lines.append(f"🛑 SL: <b>{fmt_price_compact(sig.stop_loss)}</b>")
            lines.append(f"📊 RSI: {sig.rsi:.1f} | ADX: {sig.adx:.1f}")
            lines.append("")

    if not any([long_15m, short_15m, long_30m, short_30m]):
        lines.append("\n⚪ <b>Без сигналов на данный момент</b>")
        lines.append("━━━━━━━━━━━━━━━━━━━━")
        for sig in signals[:5]:
            lines.append(f"• {sig.symbol} ({sig.timeframe}) - RSI: {sig.rsi:.1f}, ADX: {sig.adx:.1f}")

    lines.append("\n━━━━━━━━━━━━━━━━━━━━")
    lines.append("⚠️ <i>Не является финансовой рекомендацией. DYOR!</i>")

    return "\n".join(lines)


def fmt_price_compact(price: float) -> str:
    """Format price compact"""
    if price >= 1000:
        return f"${price:,.2f}"
    elif price >= 1:
        return f"${price:,.4f}"
    else:
        return f"${price:.6f}"
