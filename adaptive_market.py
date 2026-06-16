#!/usr/bin/env python3
"""
Adaptive Market Regime Detector
Determines market state: TRENDING_UP, TRENDING_DOWN, FLAT
Adjusts strategy parameters based on market conditions
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import List, Optional, Tuple, Any, Dict


@dataclass
class MarketRegime:
    """Market regime detection result"""
    regime: str  # TRENDING_UP, TRENDING_DOWN, FLAT
    strength: float  # 0-100 trend strength
    adx: float
    ema_alignment: bool  # Are EMAs aligned properly
    price_vs_ema: float  # Price position relative to EMA
    volatility: str  # HIGH, MEDIUM, LOW
    recommendation: str  # TREADING, MEAN_REVERSION, WAIT


def compute_ema(values: List[float], period: int) -> Optional[float]:
    """Exponential Moving Average"""
    if not values or len(values) < period:
        return None

    multiplier = 2 / (period + 1)
    ema = sum(values[:period]) / period

    for value in values[period:]:
        ema = (value - ema) * multiplier + ema

    return ema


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


def detect_market_regime(
    candles_entry: List[List[Any]],
    candles_trend: Optional[List[List[Any]]] = None,
) -> MarketRegime:
    """
    Detect current market regime using multiple indicators

    Args:
        candles_entry: Candles from entry timeframe (5m, 15m, 4h)
        candles_trend: Candles from higher timeframe (optional)

    Returns:
        MarketRegime with detected state and recommendations
    """
    closes = [float(c[4]) for c in candles_entry if len(c) >= 5]

    if not closes or len(closes) < 50:
        return MarketRegime(
            regime="FLAT",
            strength=0,
            adx=0,
            ema_alignment=False,
            price_vs_ema=0,
            volatility="LOW",
            recommendation="WAIT"
        )

    current_price = closes[-1]

    # === 1. Calculate EMAs ===
    ema_9 = compute_ema(closes, 9)
    ema_21 = compute_ema(closes, 21)
    ema_50 = compute_ema(closes, 50)
    ema_200 = compute_ema(closes, 200)

    # === 2. Calculate ADX ===
    adx_data = compute_adx(candles_entry, 14)
    adx = adx_data['adx'] if adx_data else 0
    plus_di = adx_data['plus_di'] if adx_data else 0
    minus_di = adx_data['minus_di'] if adx_data else 0

    # === 3. Calculate ATR for volatility ===
    atr = compute_atr(candles_entry, 14)
    atr_pct = (atr / current_price * 100) if atr and current_price > 0 else 0

    # === 4. Determine Volatility ===
    if atr_pct > 1.5:
        volatility = "LOW"
    elif atr_pct > 0.5:
        volatility = "LOW"
    else:
        volatility = "LOW"

    # === 5. EMA Alignment Check ===
    ema_aligned_bullish = (
        ema_9 and ema_21 and ema_50 and
        ema_9 > ema_21 > ema_50 and
        ema_9 > current_price * 0.995  # Price near EMAs
    )

    ema_aligned_bearish = (
        ema_9 and ema_21 and ema_50 and
        ema_9 < ema_21 < ema_50 and
        ema_9 < current_price * 1.005
    )

    ema_alignment = ema_aligned_bullish or ema_aligned_bearish

    # === 6. Price vs EMA ===
    price_vs_ema = ((current_price - ema_50) / ema_50 * 100) if ema_50 else 0

    # === 7. Higher timeframe confirmation ===
    ht_confirmation = 0
    if candles_trend:
        trend_closes = [float(c[4]) for c in candles_trend if len(c) >= 5]
        if trend_closes:
            trend_ema_21 = compute_ema(trend_closes, 21)
            trend_ema_50 = compute_ema(trend_closes, 50)
            if trend_ema_21 and trend_ema_50:
                if trend_ema_21 > trend_ema_50:
                    ht_confirmation = 1  # Bullish
                elif trend_ema_21 < trend_ema_50:
                    ht_confirmation = -1  # Bearish

    # === 8. Determine Regime ===
    # Strong trend conditions
    if adx >= 30:
        if plus_di > minus_di + 10:
            regime = "TRENDING_UP"
            strength = min(100, adx + (plus_di - minus_di))
            recommendation = "TRENDING" if ema_aligned_bullish else "MEAN_REVERSION"
        elif minus_di > plus_di + 10:
            regime = "TRENDING_DOWN"
            strength = min(100, adx + (minus_di - plus_di))
            recommendation = "TRENDING" if ema_aligned_bearish else "MEAN_REVERSION"
        else:
            regime = "FLAT"
            strength = adx
            recommendation = "WAIT"

    # Moderate trend conditions
    elif adx >= 20:
        if plus_di > minus_di + 5:
            regime = "TRENDING_UP"
            strength = adx + (plus_di - minus_di)
            recommendation = "TRENDING" if ht_confirmation >= 0 else "MEAN_REVERSION"
        elif minus_di > plus_di + 5:
            regime = "TRENDING_DOWN"
            strength = adx + (minus_di - plus_di)
            recommendation = "TRENDING" if ht_confirmation <= 0 else "MEAN_REVERSION"
        else:
            regime = "FLAT"
            strength = adx
            recommendation = "MEAN_REVERSION"

    # Weak/Flat conditions
    else:
        # Use price position and EMA alignment
        if ema_aligned_bullish and price_vs_ema > 2:
            regime = "TRENDING_UP"
            strength = 15 + abs(price_vs_ema) * 5
            recommendation = "TRENDING"
        elif ema_aligned_bearish and price_vs_ema < -2:
            regime = "TRENDING_DOWN"
            strength = 15 + abs(price_vs_ema) * 5
            recommendation = "TRENDING"
        else:
            regime = "FLAT"
            strength = 10 + (1 if ema_alignment else 0) * 5
            recommendation = "MEAN_REVERSION"

    # === 9. Adjust for volatility ===
    if volatility == "LOW" and regime == "FLAT":
        # High volatility in flat = potential breakout
        recommendation = "WAIT"
    elif volatility == "LOW" and regime.startswith("TRENDING"):
        # Low volatility trend might reverse
        strength *= 0.8

    return MarketRegime(
        regime=regime,
        strength=strength,
        adx=adx,
        ema_alignment=ema_alignment,
        price_vs_ema=price_vs_ema,
        volatility=volatility,
        recommendation=recommendation
    )


def get_adaptive_params(
    regime: MarketRegime,
    base_params: Dict[str, Any]
) -> Dict[str, Any]:
    """
    Adjust strategy parameters based on market regime

    Args:
        regime: Detected market regime
        base_params: Original strategy parameters

    Returns:
        Adjusted parameters for current market
    """
    params = base_params.copy()

    if regime.regime == "TRENDING_UP":
        # Aggressive LONG, conservative SHORT
        params['require_trend_align'] = False  # Allow counter-trend entries
        params['min_confidence'] = "HIGH"
        params['take_profit_multiplier'] = 1.5  # Let winners run
        params['stop_loss_multiplier'] = 0.8  # Tighter stops
        params['volume_confirm'] = False  # Less strict in strong trends
        params['adx_min'] = max(15, base_params.get('adx_min', 20) - 5)

    elif regime.regime == "TRENDING_DOWN":
        # Aggressive SHORT, conservative LONG
        params['require_trend_align'] = False
        params['min_confidence'] = "HIGH"
        params['take_profit_multiplier'] = 1.5
        params['stop_loss_multiplier'] = 0.8
        params['volume_confirm'] = False
        params['adx_min'] = max(15, base_params.get('adx_min', 20) - 5)

    elif regime.regime == "FLAT":
        # Conservative, mean reversion focused
        params['require_trend_align'] = True  # Only trade with local trend
        params['min_confidence'] = "HIGH"
        params['take_profit_multiplier'] = 0.7  # Take profits quickly
        params['stop_loss_multiplier'] = 1.2  # Wider stops for chop
        params['volume_confirm'] = True  # Require volume confirmation
        params['adx_min'] = min(30, base_params.get('adx_min', 20) + 10)
        params['rsi_overbought'] = 65  # Lower threshold
        params['rsi_oversold'] = 35  # Higher threshold

    # Volatility adjustments
    if regime.volatility == "LOW":
        params['take_profit_multiplier'] = params.get('take_profit_multiplier', 1) * 1.2
        params['stop_loss_multiplier'] = params.get('stop_loss_multiplier', 1) * 1.3
    elif regime.volatility == "LOW":
        params['take_profit_multiplier'] = params.get('take_profit_multiplier', 1) * 0.8
        params['stop_loss_multiplier'] = params.get('stop_loss_multiplier', 1) * 0.7

    return params


# Global cache for market regimes (symbol -> regime -> timestamp)
_regime_cache: Dict[str, Tuple[MarketRegime, float]] = {}
_CACHE_DURATION = 60  # seconds


def get_cached_regime(
    symbol: str,
    candles_entry: List[List[Any]],
    candles_trend: Optional[List[List[Any]]] = None,
    current_time: Optional[float] = None
) -> MarketRegime:
    """
    Get cached market regime to avoid repeated calculations
    """
    import time

    if current_time is None:
        current_time = time.time()

    cache_key = f"{symbol}"

    if cache_key in _regime_cache:
        cached_regime, cache_time = _regime_cache[cache_key]
        if current_time - cache_time < _CACHE_DURATION:
            return cached_regime

    # Calculate new regime
    regime = detect_market_regime(candles_entry, candles_trend)

    # Cache it
    _regime_cache[cache_key] = (regime, current_time)

    return regime


def clear_regime_cache():
    """Clear the regime cache"""
    _regime_cache.clear()
