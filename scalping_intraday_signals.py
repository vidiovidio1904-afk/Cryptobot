#!/usr/bin/env python3
"""
Scalping & Intraday Signal Generator
Uses optimized indicator settings from scalping_intraday_config
ADAPTIVE: Adjusts to market regime (trending/flat)
"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import List, Optional, Tuple, Dict, Any

from scalping_intraday_config import (
    ScalpingConfig, IntradayConfig,
    get_scalping_tp_sl, get_intraday_tp_sl,
    scalping, intraday
)
from adaptive_market import (
    detect_market_regime, get_adaptive_params, MarketRegime
)
from ai_controller import ai_controller

logger = logging.getLogger(__name__)


@dataclass
class TradingSignal:
    """Trading signal result"""
    strategy: str  # SCALPING, INTRADAY
    symbol: str
    direction: str  # LONG, SHORT, FLAT
    entry_price: float
    take_profit: float
    take_profit_2: float
    take_profit_3: float
    stop_loss: float
    timeframe: str
    confidence: str  # HIGH, MEDIUM, LOW
    indicators: Dict[str, Any]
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
    return 100 - (100 / (1 + rs))


def compute_macd(
    values: List[float],
    fast_period: int = 12,
    slow_period: int = 26,
    signal_period: int = 9
) -> Optional[Tuple[float, float, float]]:
    """MACD: (macd_line, signal_line, histogram)"""
    if not values or len(values) < slow_period + signal_period:
        return None
    
    def ema_calc(data: List[float], period: int) -> List[float]:
        if len(data) < period:
            return []
        multiplier = 2 / (period + 1)
        result = [sum(data[:period]) / period]
        for value in data[period:]:
            result.append((value - result[-1]) * multiplier + result[-1])
        return result
    
    ema_fast = ema_calc(values, fast_period)
    ema_slow = ema_calc(values, slow_period)
    
    if not ema_fast or not ema_slow:
        return None
    
    offset = len(ema_fast) - len(ema_slow)
    macd_line = [ema_fast[i] - ema_slow[i - offset] for i in range(offset, len(ema_fast))]
    
    if len(macd_line) < signal_period:
        return None
    
    signal_line = [sum(macd_line[:signal_period]) / signal_period]
    for value in macd_line[signal_period:]:
        signal_line.append((value - signal_line[-1]) * (2 / (signal_period + 1)) + signal_line[-1])
    
    histogram = macd_line[-1] - signal_line[-1]
    return macd_line[-1], signal_line[-1], histogram


def compute_stochastic_rsi(
    values: List[float],
    rsi_period: int = 14,
    stoch_period: int = 14,
    k_period: int = 3,
    d_period: int = 3
) -> Optional[Dict[str, float]]:
    """Stochastic RSI: {k, d, k_prev, d_prev}"""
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
    
    # Calculate Stochastic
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
            k = ((rsi_values[i-1] - rsi_min_sub) / (rsi_max_sub - rsi_min_sub)) * 100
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


def compute_adx(candles: List[List[Any]], period: int = 14) -> Optional[Dict[str, float]]:
    """ADX: {adx, plus_di, minus_di}"""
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
        
        plus_dm.append(up_move if up_move > down_move and up_move > 0 else 0)
        minus_dm.append(down_move if down_move > up_move and down_move > 0 else 0)
    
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


def compute_atr(candles: List[List[Any]], period: int = 14) -> Optional[float]:
    """Average True Range"""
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


def compute_volume_sma(candles: List[List[Any]], period: int = 20) -> Optional[float]:
    """Volume SMA"""
    if not candles or len(candles) < period:
        return None
    
    volumes = [float(c[5]) for c in candles[-period:] if len(c) >= 6]
    if len(volumes) < period:
        return None
    
    return sum(volumes) / period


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
    
    return sum(tp * v for tp, v in zip(typical_prices, volumes)) / total_volume


def analyze_trend_alignment(
    candles_entry: List[List[Any]],
    candles_trend: List[List[Any]],
    cfg
) -> Tuple[str, str]:
    """
    Analyze trend on both timeframes
    Returns: (entry_trend, trend_trend)
    """
    closes_entry = [float(c[4]) for c in candles_entry if len(c) >= 5]
    closes_trend = [float(c[4]) for c in candles_trend if len(c) >= 5]
    
    if len(closes_entry) < cfg.EMA_TREND_PERIOD or len(closes_trend) < cfg.EMA_TREND_PERIOD:
        return "NEUTRAL", "NEUTRAL"
    
    # Entry timeframe trend
    ema_fast_entry = compute_ema(closes_entry, cfg.EMA_FAST_PERIOD)
    ema_slow_entry = compute_ema(closes_entry, cfg.EMA_SLOW_PERIOD)
    
    if ema_fast_entry and ema_slow_entry:
        entry_trend = "BULLISH" if ema_fast_entry > ema_slow_entry else "BEARISH"
    else:
        entry_trend = "NEUTRAL"
    
    # Higher timeframe trend
    ema_trend = compute_ema(closes_trend, cfg.EMA_TREND_PERIOD)
    ema_long = compute_ema(closes_trend, cfg.EMA_LONG_TERM if hasattr(cfg, 'EMA_LONG_TERM') else 200)
    
    if ema_trend and ema_long:
        trend_trend = "BULLISH" if ema_trend > ema_long else "BEARISH"
    elif ema_trend:
        trend_trend = "BULLISH" if closes_trend[-1] > ema_trend else "BEARISH"
    else:
        trend_trend = "NEUTRAL"
    
    return entry_trend, trend_trend


def generate_scalping_signal(
    symbol: str,
    candles_5m: List[List[Any]],
    candles_30m: List[List[Any]],
    current_ticker_price: Optional[float] = None,
) -> Optional[TradingSignal]:
    """Generate scalping signal with ADAPTIVE market regime detection

    Args:
        symbol: Trading pair symbol
        candles_5m: 5-minute candles for entry signals
        candles_30m: 30-minute candles for trend confirmation
        current_ticker_price: Current price from ticker (more accurate than candle close)
    """
    cfg = scalping

    closes_5m = [float(c[4]) for c in candles_5m if len(c) >= 5]
    
    # Use ticker price if available (more accurate), otherwise use candle close
    if current_ticker_price is not None:
        current_price = current_ticker_price
    elif closes_5m:
        current_price = closes_5m[-1]
    else:
        return None

    if not closes_5m or len(closes_5m) < 50:
        return None

    # === 0. DETECT MARKET REGIME (ADAPTIVE) ===
    market_regime = detect_market_regime(candles_5m, candles_30m)
    
    # Get adaptive parameters based on regime
    base_params = {
        'require_trend_align': cfg.REQUIRE_TREND_ALIGN,
        'min_confidence': cfg.MIN_CONFIDENCE,
        'adx_min': cfg.ADX_MIN_ENTRY,
        'volume_confirm': cfg.REQUIRE_VOLUME_CONFIRM,
        'rsi_overbought': cfg.RSI_OVERBOUGHT,
        'rsi_oversold': cfg.RSI_OVERSOLD,
    }
    adaptive = get_adaptive_params(market_regime, base_params)

    # === 1. Trend Alignment ===
    entry_trend, trend_30m = analyze_trend_alignment(candles_5m, candles_30m, cfg)

    # Adaptive trend alignment check
    if adaptive['require_trend_align'] and entry_trend != trend_30m:
        # In flat market, allow counter-trend trades
        if market_regime.regime != "FLAT":
            return TradingSignal(
                strategy="SCALPING", symbol=symbol, direction="FLAT",
                entry_price=current_price, take_profit=0, take_profit_2=0,
                take_profit_3=0, stop_loss=0, timeframe=cfg.ENTRY_TIMEFRAME,
                confidence="LOW", indicators={"entry_trend": entry_trend, "trend_30m": trend_30m,
                                              "market_regime": market_regime.regime},
                details=f"Тренды не совпадают | Рынок: {market_regime.regime}"
            )

    # === 2. RSI (Adaptive thresholds) ===
    rsi = compute_rsi(closes_5m, cfg.RSI_PERIOD)
    if rsi is None:
        return None

    rsi_bullish = adaptive['rsi_oversold'] < rsi < adaptive['rsi_overbought']
    rsi_bearish = adaptive['rsi_oversold'] < rsi < adaptive['rsi_overbought']
    
    # Extra bullish if RSI in strong zone
    rsi_strong_bullish = cfg.RSI_BULLISH_ZONE[0] < rsi < cfg.RSI_BULLISH_ZONE[1]
    rsi_strong_bearish = cfg.RSI_BEARISH_ZONE[0] < rsi < cfg.RSI_BEARISH_ZONE[1]

    # === 3. MACD ===
    macd_result = compute_macd(closes_5m, cfg.MACD_FAST, cfg.MACD_SLOW, cfg.MACD_SIGNAL)
    if macd_result is None:
        return None

    macd_line, signal_line, histogram = macd_result
    macd_bullish = histogram > 0 and macd_line > signal_line
    macd_bearish = histogram < 0 and macd_line < signal_line

    # === 4. Stochastic RSI ===
    stoch_rsi = compute_stochastic_rsi(
        closes_5m, cfg.STOCH_RSI_PERIOD, cfg.STOCH_RSI_PERIOD,
        cfg.STOCH_K_PERIOD, cfg.STOCH_D_PERIOD
    )
    stoch_bullish = stoch_rsi and stoch_rsi['k'] > stoch_rsi['d'] and stoch_rsi['k'] < cfg.STOCH_OVERBOUGHT
    stoch_bearish = stoch_rsi and stoch_rsi['k'] < stoch_rsi['d'] and stoch_rsi['k'] > cfg.STOCH_OVERSOLD

    # === 5. ADX (Adaptive threshold) ===
    adx_data = compute_adx(candles_5m, cfg.ADX_PERIOD)
    adx_ok = adx_data and adx_data['adx'] >= adaptive['adx_min']
    
    # In trending market, lower ADX requirement
    if market_regime.regime.startswith("TRENDING") and adx_data:
        adx_ok = adx_data['adx'] >= max(15, adaptive['adx_min'] - 5)

    # === 6. Volume (Adaptive) ===
    volume_sma = compute_volume_sma(candles_5m, cfg.VOLUME_SMA_PERIOD)
    current_volume = float(candles_5m[-1][5]) if len(candles_5m[-1]) >= 6 else 0
    volume_ratio = current_volume / volume_sma if volume_sma else 1
    volume_ok = volume_ratio >= cfg.VOLUME_MIN_RATIO if adaptive['volume_confirm'] else True

    # === 7. ATR Volatility Filter ===
    atr = compute_atr(candles_5m, cfg.ATR_PERIOD)
    atr_pct = (atr / current_price * 100) if atr and current_price > 0 else 0
    volatility_ok = cfg.ATR_MIN_VOLATILITY <= atr_pct <= cfg.ATR_MAX_VOLATILITY

    # === Signal Logic (ADAPTIVE) ===
    # Adjust required confirmations based on regime
    if market_regime.regime == "TRENDING_UP":
        # Easier for LONG, harder for SHORT
        long_required = 4
        short_required = 6
        long_confirmations = sum([
            1 if rsi_bullish else 0,
            1 if macd_bullish else 0,
            1 if stoch_bullish else 0,
            1 if entry_trend == "BULLISH" else 0,
            1 if trend_30m == "BULLISH" else 0,
            1 if volume_ok else 0,
            1 if volatility_ok else 0,
            1 if rsi_strong_bullish else 0,  # Extra point
        ])
        short_confirmations = sum([
            1 if rsi_bearish else 0,
            1 if macd_bearish else 0,
            1 if stoch_bearish else 0,
            1 if entry_trend == "BEARISH" else 0,
            1 if trend_30m == "BEARISH" else 0,
            1 if volume_ok else 0,
            1 if volatility_ok else 0,
        ])
    elif market_regime.regime == "TRENDING_DOWN":
        # Easier for SHORT, harder for LONG
        long_required = 6
        short_required = 4
        long_confirmations = sum([
            1 if rsi_bullish else 0,
            1 if macd_bullish else 0,
            1 if stoch_bullish else 0,
            1 if entry_trend == "BULLISH" else 0,
            1 if trend_30m == "BULLISH" else 0,
            1 if volume_ok else 0,
            1 if volatility_ok else 0,
        ])
        short_confirmations = sum([
            1 if rsi_bearish else 0,
            1 if macd_bearish else 0,
            1 if stoch_bearish else 0,
            1 if entry_trend == "BEARISH" else 0,
            1 if trend_30m == "BEARISH" else 0,
            1 if volume_ok else 0,
            1 if volatility_ok else 0,
            1 if rsi_strong_bearish else 0,  # Extra point
        ])
    else:  # FLAT
        # Mean reversion: buy low, sell high
        long_required = 5
        short_required = 5
        long_confirmations = sum([
            1 if rsi < 40 else 0,  # Oversold in flat
            1 if macd_bullish else 0,
            1 if stoch_bullish else 0,
            1 if entry_trend == "BULLISH" else 0,
            1 if volume_ok else 0,
            1 if volatility_ok else 0,
        ])
        short_confirmations = sum([
            1 if rsi > 60 else 0,  # Overbought in flat
            1 if macd_bearish else 0,
            1 if stoch_bearish else 0,
            1 if entry_trend == "BEARISH" else 0,
            1 if volume_ok else 0,
            1 if volatility_ok else 0,
        ])

    # Determine direction
    if long_confirmations >= long_required and adx_ok:
        direction = "LONG"
        confidence = "HIGH" if long_confirmations >= long_required + 2 else "MEDIUM"
    elif short_confirmations >= short_required and adx_ok:
        direction = "SHORT"
        confidence = "HIGH" if short_confirmations >= short_required + 2 else "MEDIUM"
    else:
        direction = "FLAT"
        confidence = "LOW"

    # Get TP/SL from AI controller - FIXED PERCENTAGES (but AI knows levels)
    if direction in ("LONG", "SHORT"):
        candles_dict = {"5m": candles_5m, "30m": candles_30m}
        tp1, tp2, tp3, sl = ai_controller.get_ai_tp_sl(
            "SCALPING", direction, current_price,
            symbol=symbol, candles_dict=candles_dict
        )
    else:
        tp1, tp2, tp3, sl = 0, 0, 0, 0

    indicators = {
        "rsi": rsi,
        "macd": macd_line,
        "macd_signal": signal_line,
        "macd_hist": histogram,
        "stoch_rsi": stoch_rsi,
        "adx": adx_data['adx'] if adx_data else 0,
        "volume_ratio": volume_ratio,
        "atr_pct": atr_pct,
        "entry_trend": entry_trend,
        "trend_30m": trend_30m,
        "market_regime": market_regime.regime,
        "regime_strength": market_regime.strength,
        "long_confirmations": long_confirmations,
        "short_confirmations": short_confirmations
    }

    details = (
        f"🎯 Рынок: {market_regime.regime} ({market_regime.strength:.0f}) | "
        f"RSI: {rsi:.1f} | MACD: {histogram:+.4f} | Stoch: {stoch_rsi['k']:.1f} | "
        f"ADX: {adx_data['adx']:.1f} | Vol: {volume_ratio:.2f}x | "
        f"Тренд: {entry_trend}/{trend_30m} | Confirm: {long_confirmations if direction == 'LONG' else short_confirmations}/{long_required if direction == 'LONG' else short_required}"
    ) if stoch_rsi else (
        f"🎯 Рынок: {market_regime.regime} | RSI: {rsi:.1f} | MACD: {histogram:+.4f} | ADX: {adx_data['adx']:.1f}"
    ) if adx_data else f"🎯 Рынок: {market_regime.regime} | RSI: {rsi:.1f}"

    return TradingSignal(
        strategy="SCALPING",
        symbol=symbol,
        direction=direction,
        entry_price=current_price,
        take_profit=tp1,
        take_profit_2=tp2,
        take_profit_3=tp3,
        stop_loss=sl,
        timeframe=cfg.ENTRY_TIMEFRAME,
        confidence=confidence,
        indicators=indicators,
        details=details
    )


def generate_intraday_signal(
    symbol: str,
    candles_15m: List[List[Any]],
    candles_1h: List[List[Any]],
    current_ticker_price: Optional[float] = None,
) -> Optional[TradingSignal]:
    """Generate intraday signal with ADAPTIVE market regime detection
    
    Args:
        symbol: Trading pair symbol
        candles_15m: 15-minute candles for entry signals
        candles_1h: 1-hour candles for trend confirmation
        current_ticker_price: Current price from ticker (more accurate than candle close)
    """
    cfg = intraday

    closes_15m = [float(c[4]) for c in candles_15m if len(c) >= 5]
    
    # Use ticker price if available (more accurate), otherwise use candle close
    if current_ticker_price is not None:
        current_price = current_ticker_price
    elif closes_15m:
        current_price = closes_15m[-1]
    else:
        return None

    if not closes_15m or len(closes_15m) < 50:
        return None

    # === 0. DETECT MARKET REGIME (ADAPTIVE) ===
    market_regime = detect_market_regime(candles_15m, candles_1h)
    
    # Get adaptive parameters based on regime
    base_params = {
        'require_trend_align': cfg.REQUIRE_TREND_ALIGN,
        'min_confidence': cfg.MIN_CONFIDENCE,
        'adx_min': cfg.ADX_MIN_ENTRY,
        'volume_confirm': cfg.REQUIRE_VOLUME_CONFIRM,
        'rsi_overbought': cfg.RSI_OVERBOUGHT,
        'rsi_oversold': cfg.RSI_OVERSOLD,
    }
    adaptive = get_adaptive_params(market_regime, base_params)

    # === 1. Trend Alignment ===
    entry_trend, trend_1h = analyze_trend_alignment(candles_15m, candles_1h, cfg)

    # Adaptive trend alignment
    if adaptive['require_trend_align'] and entry_trend != trend_1h:
        if market_regime.regime != "FLAT":
            return TradingSignal(
                strategy="INTRADAY", symbol=symbol, direction="FLAT",
                entry_price=current_price, take_profit=0, take_profit_2=0,
                take_profit_3=0, stop_loss=0, timeframe=cfg.ENTRY_TIMEFRAME,
                confidence="LOW", indicators={"entry_trend": entry_trend, "trend_1h": trend_1h,
                                              "market_regime": market_regime.regime},
                details=f"Тренды не совпадают | Рынок: {market_regime.regime}"
            )

    # === 2. RSI (Adaptive thresholds) ===
    rsi = compute_rsi(closes_15m, cfg.RSI_PERIOD)
    if rsi is None:
        return None

    rsi_bullish = adaptive['rsi_oversold'] < rsi < adaptive['rsi_overbought']
    rsi_bearish = adaptive['rsi_oversold'] < rsi < adaptive['rsi_overbought']
    rsi_strong_bullish = cfg.RSI_BULLISH_ZONE[0] < rsi < cfg.RSI_BULLISH_ZONE[1]
    rsi_strong_bearish = cfg.RSI_BEARISH_ZONE[0] < rsi < cfg.RSI_BEARISH_ZONE[1]

    # === 3. MACD (Standard) ===
    macd_result = compute_macd(closes_15m, cfg.MACD_FAST, cfg.MACD_SLOW, cfg.MACD_SIGNAL)
    if macd_result is None:
        return None

    macd_line, signal_line, histogram = macd_result
    macd_bullish = histogram > 0 and macd_line > signal_line
    macd_bearish = histogram < 0 and macd_line < signal_line

    # === 4. Stochastic RSI ===
    stoch_rsi = compute_stochastic_rsi(
        closes_15m, cfg.STOCH_RSI_PERIOD, cfg.STOCH_RSI_PERIOD,
        cfg.STOCH_K_PERIOD, cfg.STOCH_D_PERIOD
    )
    stoch_bullish = stoch_rsi and stoch_rsi['k'] > stoch_rsi['d'] and stoch_rsi['k'] < cfg.STOCH_OVERBOUGHT
    stoch_bearish = stoch_rsi and stoch_rsi['k'] < stoch_rsi['d'] and stoch_rsi['k'] > cfg.STOCH_OVERSOLD

    # === 5. ADX (Adaptive) ===
    adx_data = compute_adx(candles_15m, cfg.ADX_PERIOD)
    adx_ok = adx_data and adx_data['adx'] >= adaptive['adx_min']
    
    if market_regime.regime.startswith("TRENDING") and adx_data:
        adx_ok = adx_data['adx'] >= max(20, adaptive['adx_min'] - 5)

    # === 6. Volume (Adaptive) ===
    volume_sma = compute_volume_sma(candles_15m, cfg.VOLUME_SMA_PERIOD)
    current_volume = float(candles_15m[-1][5]) if len(candles_15m[-1]) >= 6 else 0
    volume_ratio = current_volume / volume_sma if volume_sma else 1
    volume_ok = volume_ratio >= cfg.VOLUME_MIN_RATIO if adaptive['volume_confirm'] else True

    # === 7. ATR Volatility Filter ===
    atr = compute_atr(candles_15m, cfg.ATR_PERIOD)
    atr_pct = (atr / current_price * 100) if atr and current_price > 0 else 0
    volatility_ok = cfg.ATR_MIN_VOLATILITY <= atr_pct <= cfg.ATR_MAX_VOLATILITY

    # === Signal Logic (ADAPTIVE) ===
    if market_regime.regime == "TRENDING_UP":
        long_required = 5
        short_required = 7
        long_confirmations = sum([
            1 if rsi_bullish else 0,
            1 if macd_bullish else 0,
            1 if stoch_bullish else 0,
            1 if entry_trend == "BULLISH" else 0,
            1 if trend_1h == "BULLISH" else 0,
            1 if volume_ok else 0,
            1 if volatility_ok else 0,
            1 if rsi_strong_bullish else 0,
        ])
        short_confirmations = sum([
            1 if rsi_bearish else 0,
            1 if macd_bearish else 0,
            1 if stoch_bearish else 0,
            1 if entry_trend == "BEARISH" else 0,
            1 if trend_1h == "BEARISH" else 0,
            1 if volume_ok else 0,
            1 if volatility_ok else 0,
        ])
    elif market_regime.regime == "TRENDING_DOWN":
        long_required = 7
        short_required = 5
        long_confirmations = sum([
            1 if rsi_bullish else 0,
            1 if macd_bullish else 0,
            1 if stoch_bullish else 0,
            1 if entry_trend == "BULLISH" else 0,
            1 if trend_1h == "BULLISH" else 0,
            1 if volume_ok else 0,
            1 if volatility_ok else 0,
        ])
        short_confirmations = sum([
            1 if rsi_bearish else 0,
            1 if macd_bearish else 0,
            1 if stoch_bearish else 0,
            1 if entry_trend == "BEARISH" else 0,
            1 if trend_1h == "BEARISH" else 0,
            1 if volume_ok else 0,
            1 if volatility_ok else 0,
            1 if rsi_strong_bearish else 0,
        ])
    else:  # FLAT
        long_required = 6
        short_required = 6
        long_confirmations = sum([
            1 if rsi < 40 else 0,
            1 if macd_bullish else 0,
            1 if stoch_bullish else 0,
            1 if entry_trend == "BULLISH" else 0,
            1 if volume_ok else 0,
            1 if volatility_ok else 0,
        ])
        short_confirmations = sum([
            1 if rsi > 60 else 0,
            1 if macd_bearish else 0,
            1 if stoch_bearish else 0,
            1 if entry_trend == "BEARISH" else 0,
            1 if volume_ok else 0,
            1 if volatility_ok else 0,
        ])

    # Determine direction
    if long_confirmations >= long_required and adx_ok:
        direction = "LONG"
        confidence = "HIGH" if long_confirmations >= long_required + 2 else "MEDIUM"
    elif short_confirmations >= short_required and adx_ok:
        direction = "SHORT"
        confidence = "HIGH" if short_confirmations >= short_required + 2 else "MEDIUM"
    else:
        direction = "FLAT"
        confidence = "LOW"

    # Get TP/SL from AI controller - FIXED PERCENTAGES (but AI knows levels)
    if direction in ("LONG", "SHORT"):
        candles_dict = {"15m": candles_15m, "1h": candles_1h}
        tp1, tp2, tp3, sl = ai_controller.get_ai_tp_sl(
            "INTRADAY", direction, current_price,
            symbol=symbol, candles_dict=candles_dict
        )
    else:
        tp1, tp2, tp3, sl = 0, 0, 0, 0

    indicators = {
        "rsi": rsi,
        "macd": macd_line,
        "macd_signal": signal_line,
        "macd_hist": histogram,
        "stoch_rsi": stoch_rsi,
        "adx": adx_data['adx'] if adx_data else 0,
        "volume_ratio": volume_ratio,
        "atr_pct": atr_pct,
        "entry_trend": entry_trend,
        "trend_1h": trend_1h,
        "market_regime": market_regime.regime,
        "regime_strength": market_regime.strength,
        "long_confirmations": long_confirmations,
        "short_confirmations": short_confirmations
    }

    details = (
        f"🎯 Рынок: {market_regime.regime} ({market_regime.strength:.0f}) | "
        f"RSI: {rsi:.1f} | MACD: {histogram:+.4f} | Stoch: {stoch_rsi['k']:.1f} | "
        f"ADX: {adx_data['adx']:.1f} | Vol: {volume_ratio:.2f}x | "
        f"Тренд: {entry_trend}/{trend_1h} | Confirm: {long_confirmations if direction == 'LONG' else short_confirmations}/{long_required if direction == 'LONG' else short_required}"
    ) if stoch_rsi else (
        f"🎯 Рынок: {market_regime.regime} | RSI: {rsi:.1f} | MACD: {histogram:+.4f} | ADX: {adx_data['adx']:.1f}"
    ) if adx_data else f"🎯 Рынок: {market_regime.regime} | RSI: {rsi:.1f}"

    return TradingSignal(
        strategy="INTRADAY",
        symbol=symbol,
        direction=direction,
        entry_price=current_price,
        take_profit=tp1,
        take_profit_2=tp2,
        take_profit_3=tp3,
        stop_loss=sl,
        timeframe=cfg.ENTRY_TIMEFRAME,
        confidence=confidence,
        indicators=indicators,
        details=details
    )


def format_signal_message(signals: List[TradingSignal]) -> str:
    """Format signals for Telegram"""
    lines = [
        "📊 <b>Сигналы: Скальпинг + Интрадей</b>",
        "━━━━━━━━━━━━━━━━━━━━",
    ]
    
    scalping_signals = [s for s in signals if s.strategy == "SCALPING"]
    intraday_signals = [s for s in signals if s.strategy == "INTRADAY"]
    
    # Scalping
    lines.append("\n⚡ <b>СКАЛЬПИНГ (5m+30m)</b>")
    lines.append("━━━━━━━━━━━━━━━━━━━━")
    
    long_scalp = [s for s in scalping_signals if s.direction == "LONG"]
    short_scalp = [s for s in scalping_signals if s.direction == "SHORT"]
    flat_scalp = [s for s in scalping_signals if s.direction == "FLAT"]
    
    for sig in long_scalp:
        lines.append(f"🟢 <b>{sig.symbol}</b> [{sig.confidence}]")
        lines.append(f"  Вход: ${sig.entry_price:.4f}")
        lines.append(f"  TP1: ${sig.take_profit:.4f} (+0.5%)")
        lines.append(f"  TP2: ${sig.take_profit_2:.4f} (+0.8%)")
        lines.append(f"  TP3: ${sig.take_profit_3:.4f} (+1%)")
        lines.append(f"  SL: ${sig.stop_loss:.4f} (-0.4%)")
        lines.append(f"  {sig.details}")
        lines.append("")
    
    for sig in short_scalp:
        lines.append(f"🔴 <b>{sig.symbol}</b> [{sig.confidence}]")
        lines.append(f"  Вход: ${sig.entry_price:.4f}")
        lines.append(f"  TP1: ${sig.take_profit:.4f} (-0.5%)")
        lines.append(f"  TP2: ${sig.take_profit_2:.4f} (-0.8%)")
        lines.append(f"  TP3: ${sig.take_profit_3:.4f} (-1%)")
        lines.append(f"  SL: ${sig.stop_loss:.4f} (+0.4%)")
        lines.append(f"  {sig.details}")
        lines.append("")
    
    if not long_scalp and not short_scalp:
        lines.append("⚪ Нет сигналов")
        for s in flat_scalp[:3]:
            lines.append(f"  • {s.symbol}: {s.details}")
    
    # Intraday
    lines.append("\n📈 <b>ИНТРАДЕЙ (15m+1h)</b>")
    lines.append("━━━━━━━━━━━━━━━━━━━━")
    
    long_intra = [s for s in intraday_signals if s.direction == "LONG"]
    short_intra = [s for s in intraday_signals if s.direction == "SHORT"]
    flat_intra = [s for s in intraday_signals if s.direction == "FLAT"]
    
    for sig in long_intra:
        lines.append(f"🟢 <b>{sig.symbol}</b> [{sig.confidence}]")
        lines.append(f"  Вход: ${sig.entry_price:.4f}")
        lines.append(f"  TP1: ${sig.take_profit:.4f} (+2%)")
        lines.append(f"  TP2: ${sig.take_profit_2:.4f} (+3%)")
        lines.append(f"  TP3: ${sig.take_profit_3:.4f} (+5%)")
        lines.append(f"  SL: ${sig.stop_loss:.4f} (-1%)")
        lines.append(f"  {sig.details}")
        lines.append("")
    
    for sig in short_intra:
        lines.append(f"🔴 <b>{sig.symbol}</b> [{sig.confidence}]")
        lines.append(f"  Вход: ${sig.entry_price:.4f}")
        lines.append(f"  TP1: ${sig.take_profit:.4f} (-2%)")
        lines.append(f"  TP2: ${sig.take_profit_2:.4f} (-3%)")
        lines.append(f"  TP3: ${sig.take_profit_3:.4f} (-5%)")
        lines.append(f"  SL: ${sig.stop_loss:.4f} (+1%)")
        lines.append(f"  {sig.details}")
        lines.append("")
    
    if not long_intra and not short_intra:
        lines.append("⚪ Нет сигналов")
        for s in flat_intra[:3]:
            lines.append(f"  • {s.symbol}: {s.details}")
    
    lines.append("\n━━━━━━━━━━━━━━━━━━━━")
    lines.append("⚠️ <i>Не является финансовой рекомендацией</i>")
    
    return "\n".join(lines)
