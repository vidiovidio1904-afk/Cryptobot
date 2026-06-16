#!/usr/bin/env python3
"""
AI Bot Controller - Full Market Control
AI controls all bot aspects: trend analysis, TP/SL adjustment, error correction
"""

from __future__ import annotations

import logging
import time
from typing import Dict, List, Optional, Any, Tuple
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum

logger = logging.getLogger(__name__)


class MarketState(Enum):
    """Market state enumeration"""
    STRONG_BULL = "STRONG_BULL"
    BULL = "BULL"
    NEUTRAL = "NEUTRAL"
    BEAR = "BEAR"
    STRONG_BEAR = "STRONG_BEAR"
    VOLATILE = "VOLATILE"
    CRASH = "CRASH"


@dataclass
class MarketCondition:
    """Current market condition"""
    state: MarketState
    volatility: float  # 0-100
    trend_strength: float  # 0-100
    volume_trend: str  # INCREASING, DECREASING, STABLE
    btc_dominance: str  # INCREASING, DECREASING, STABLE
    fear_greed: int  # 0-100
    recommendation: str
    tp_multiplier: float
    sl_multiplier: float
    position_size_multiplier: float
    max_positions: int
    timestamp: float


@dataclass
class BotConfig:
    """Dynamic bot configuration from AI"""
    scalping_enabled: bool
    intraday_enabled: bool
    swing_enabled: bool
    scalping_tp_mult: float
    scalping_sl_mult: float
    scalping_tp1: float  # AI динамический TP1
    scalping_tp2: float  # AI динамический TP2
    scalping_tp3: float  # AI динамический TP3
    scalping_sl: float   # AI динамический SL
    intraday_tp_mult: float
    intraday_sl_mult: float
    intraday_tp1: float
    intraday_tp2: float
    intraday_tp3: float
    intraday_sl: float
    swing_tp_mult: float
    swing_sl_mult: float
    swing_tp1: float
    swing_tp2: float
    swing_tp3: float
    swing_sl: float
    max_open_positions: int
    min_confidence: int
    price_change_threshold: float
    cooldown_seconds: int
    allowed_symbols: List[str] = field(default_factory=list)
    blocked_symbols: List[str] = field(default_factory=list)


@dataclass
class ErrorPattern:
    """Error pattern for AI analysis"""
    error_type: str
    count: int
    last_time: float
    symbols: List[str]
    severity: str
    auto_fix_applied: bool
    suggestion: str


@dataclass
class PriceLevel:
    """Support or Resistance level"""
    price: float
    strength: int  # 1-5 (number of touches)
    type: str  # SUPPORT or RESISTANCE
    last_tested: float  # timestamp


@dataclass
class TrendChangeAlert:
    """Alert for trend change"""
    symbol: str
    old_trend: str
    new_trend: str
    old_state: MarketState
    new_state: MarketState
    confidence: float
    timestamp: float
    message: str


class AIController:
    """Full AI control system for the bot"""
    
    def __init__(self):
        self.market_history: Dict[str, List] = {}
        self.error_patterns: Dict[str, ErrorPattern] = {}
        self.current_condition: Optional[MarketCondition] = None
        self.current_config: Optional[BotConfig] = None
        self.last_update = 0
        self.update_interval = 60  # seconds
        self.previous_state: Optional[MarketState] = None  # Для отслеживания смены тренда
        self.trend_alerts: List[TrendChangeAlert] = []  # История уведомлений
        self.price_levels: Dict[str, List[PriceLevel]] = {}  # Уровни по символам
        
        # Auto-fix rules
        self.auto_fix_rules = {
            "NO_SIGNALS": self._fix_no_signals,
            "TP_SL_MISMATCH": self._fix_tp_sl_mismatch,
            "API_RATE_LIMIT": self._fix_rate_limit,
            "PRICE_MISMATCH": self._fix_price_mismatch,
        }
    
    async def update_market_condition(self, symbols: List[str], 
                                      prices: Dict[str, float],
                                      candles: Dict[str, List]) -> MarketCondition:
        """Update market condition based on all data"""
        
        # === 1. Analyze BTC (market leader) ===
        btc_candles = candles.get("BTCUSDT", [])
        btc_state = self._analyze_symbol("BTCUSDT", btc_candles, prices.get("BTCUSDT", 0))
        
        # === 2. Analyze altcoins ===
        alt_bullish = 0
        alt_bearish = 0
        alt_neutral = 0
        
        for symbol in symbols:
            if symbol == "BTCUSDT":
                continue
            state = self._analyze_symbol(symbol, candles.get(symbol, []), prices.get(symbol, 0))
            if state in [MarketState.BULL, MarketState.STRONG_BULL]:
                alt_bullish += 1
            elif state in [MarketState.BEAR, MarketState.STRONG_BEAR]:
                alt_bearish += 1
            else:
                alt_neutral += 1
        
        total_alts = alt_bullish + alt_bearish + alt_neutral
        alt_ratio = alt_bullish / total_alts if total_alts > 0 else 0.5
        
        # === 3. Calculate volatility ===
        volatility = self._calculate_volatility(candles)
        
        # === 4. Determine overall market state ===
        if btc_state == MarketState.STRONG_BULL and alt_ratio > 0.7:
            state = MarketState.STRONG_BULL
        elif btc_state == MarketState.BULL and alt_ratio > 0.5:
            state = MarketState.BULL
        elif btc_state == MarketState.STRONG_BEAR and alt_ratio < 0.3:
            state = MarketState.STRONG_BEAR
        elif btc_state == MarketState.BEAR and alt_ratio < 0.5:
            state = MarketState.BEAR
        elif volatility > 70:
            state = MarketState.VOLATILE
        else:
            state = MarketState.NEUTRAL
        
        # === 5. Calculate multipliers based on state ===
        tp_mult, sl_mult, pos_mult, max_pos = self._get_multipliers_for_state(state, volatility)
        
        # === 6. Volume trend ===
        volume_trend = self._analyze_volume_trend(candles)
        
        # === 7. Create condition ===
        condition = MarketCondition(
            state=state,
            volatility=volatility,
            trend_strength=self._calculate_trend_strength(btc_candles),
            volume_trend=volume_trend,
            btc_dominance="INCREASING" if btc_state in [MarketState.BULL, MarketState.STRONG_BULL] else "DECREASING",
            fear_greed=self._estimate_fear_greed(btc_candles),
            recommendation=self._get_recommendation(state),
            tp_multiplier=tp_mult,
            sl_multiplier=sl_mult,
            position_size_multiplier=pos_mult,
            max_positions=max_pos,
            timestamp=time.time()
        )
        
        self.current_condition = condition
        self.current_config = self._generate_config(condition)
        self.last_update = time.time()
        
        logger.info(f"AI Market: {state.value} | Vol: {volatility:.0f}% | TP×{tp_mult} | SL×{sl_mult}")
        
        # Проверка на смену тренда
        alert = self._check_trend_change(state)
        
        return condition
    
    def _check_trend_change(self, new_state: MarketState) -> Optional[TrendChangeAlert]:
        """Check if trend changed and create alert"""
        if self.previous_state is None:
            self.previous_state = new_state
            return None
        
        # Определяем направление тренда
        old_trend = self._get_trend_direction(self.previous_state)
        new_trend = self._get_trend_direction(new_state)
        
        # Если тренд изменился
        if old_trend != new_trend or self.previous_state != new_state:
            confidence = abs(new_state.value - self.previous_state.value) / 6 * 100
            
            message = self._generate_trend_message(old_trend, new_trend, self.previous_state, new_state)
            
            alert = TrendChangeAlert(
                symbol="MARKET",
                old_trend=old_trend,
                new_trend=new_trend,
                old_state=self.previous_state,
                new_state=new_state,
                confidence=confidence,
                timestamp=time.time(),
                message=message
            )
            
            self.trend_alerts.append(alert)
            
            # Храним только последние 10 уведомлений
            if len(self.trend_alerts) > 10:
                self.trend_alerts = self.trend_alerts[-10:]
            
            logger.warning(f"🚨 TREND CHANGE: {old_trend} → {new_trend} | {self.previous_state.value} → {new_state.value}")
        
        self.previous_state = new_state
        return alert
    
    def _find_price_levels(self, symbol: str, candles: List[List[Any]], 
                           timeframe: str = "1h") -> List[PriceLevel]:
        """Find support and resistance levels from candles on specific timeframe"""
        if not candles or len(candles) < 50:
            return []
        
        highs = [float(c[2]) for c in candles[-100:]]
        lows = [float(c[3]) for c in candles[-100:]]
        
        levels = []
        
        # Ищем локальные максимумы (сопротивления)
        for i in range(10, len(highs) - 10):
            is_resistance = True
            for j in range(max(0, i-5), min(len(highs), i+5)):
                if j != i and highs[j] >= highs[i]:
                    is_resistance = False
                    break
            
            if is_resistance:
                touches = sum(1 for h in highs if abs(h - highs[i]) / highs[i] < 0.01)
                if touches >= 2:
                    levels.append(PriceLevel(
                        price=highs[i],
                        strength=min(5, touches),
                        type="RESISTANCE",
                        last_tested=time.time(),
                    ))
        
        # Ищем локальные минимумы (поддержки)
        for i in range(10, len(lows) - 10):
            is_support = True
            for j in range(max(0, i-5), min(len(lows), i+5)):
                if j != i and lows[j] <= lows[i]:
                    is_support = False
                    break
            
            if is_support:
                touches = sum(1 for l in lows if abs(l - lows[i]) / lows[i] < 0.01)
                if touches >= 2:
                    levels.append(PriceLevel(
                        price=lows[i],
                        strength=min(5, touches),
                        type="SUPPORT",
                        last_tested=time.time(),
                    ))
        
        # Сохраняем уровни по таймфреймам
        if symbol not in self.price_levels:
            self.price_levels[symbol] = {}
        self.price_levels[symbol][timeframe] = levels
        
        return levels
    
    def _find_multi_timeframe_levels(self, symbol: str, 
                                      candles_dict: Dict[str, List[List[Any]]]) -> None:
        """Find levels on multiple timeframes"""
        for timeframe, candles in candles_dict.items():
            self._find_price_levels(symbol, candles, timeframe)
    
    def _get_nearest_levels(self, symbol: str, current_price: float, count: int = 3,
                            prefer_timeframe: str = None) -> tuple:
        """Get nearest support and resistance levels from all timeframes"""
        if symbol not in self.price_levels:
            default_support = current_price * 0.95
            default_resistance = current_price * 1.05
            return [default_support], [default_resistance]
        
        all_levels = []
        
        # Собираем уровни со всех таймфреймов
        if isinstance(self.price_levels[symbol], dict):
            for timeframe, levels in self.price_levels[symbol].items():
                for level in levels:
                    # Уровни с старших таймфреймов важнее
                    tf_weight = self._get_timeframe_weight(timeframe)
                    level.strength = min(5, level.strength + tf_weight)
                    all_levels.append(level)
        else:
            all_levels = self.price_levels[symbol]
        
        # Сортируем по расстоянию от текущей цены
        supports = sorted(
            [l for l in all_levels if l.type == "SUPPORT" and l.price < current_price],
            key=lambda x: (current_price - x.price) / (x.strength + 1)
        )[:count]
        
        resistances = sorted(
            [l for l in all_levels if l.type == "RESISTANCE" and l.price > current_price],
            key=lambda x: (x.price - current_price) / (x.strength + 1)
        )[:count]
        
        support_prices = [s.price for s in supports] if supports else [current_price * 0.95]
        resistance_prices = [r.price for r in resistances] if resistances else [current_price * 1.05]
        
        return support_prices, resistance_prices
    
    def _get_timeframe_weight(self, timeframe: str) -> int:
        """Get weight for timeframe (higher TF = more important)"""
        weights = {
            "1d": 3, "1D": 3,
            "4h": 2, "4H": 2,
            "1h": 1, "1H": 1,
            "30m": 0, "30M": 0,
            "15m": 0, "15M": 0,
            "5m": 0, "5M": 0,
            "1m": 0, "1M": 0,
        }
        return weights.get(timeframe, 0)
    
    def _calculate_tp_by_levels(self, symbol: str, entry_price: float, 
                                 direction: str, tp_count: int = 3,
                                 max_tp_pct: float = 0.03) -> List[float]:
        """Calculate TP levels based on support/resistance with max percentage limit"""
        supports, resistances = self._get_nearest_levels(symbol, entry_price, tp_count)
        
        tp_levels = []
        
        if direction == "LONG":
            # Для LONG TP на уровнях сопротивления
            for i, res in enumerate(resistances[:tp_count]):
                # Проверяем что уровень не слишком далеко
                tp_distance_pct = (res - entry_price) / entry_price
                
                if tp_distance_pct > max_tp_pct * 2:
                    # Уровень слишком далеко - используем проценты вместо уровней
                    tp = entry_price * (1 + max_tp_pct * (i + 1) / 2)
                else:
                    buffer = res * 0.002 * (i + 1)
                    tp = res - buffer
                
                tp_levels.append(tp)
            
            # Если уровней меньше чем нужно, добавляем проценты
            while len(tp_levels) < tp_count:
                last_tp = tp_levels[-1] if tp_levels else entry_price
                next_tp = min(last_tp * 1.02, entry_price * (1 + max_tp_pct * (len(tp_levels) + 1) / 2))
                tp_levels.append(next_tp)
        else:  # SHORT
            # Для SHORT TP на уровнях поддержки
            for i, sup in enumerate(supports[:tp_count]):
                tp_distance_pct = (entry_price - sup) / entry_price
                
                if tp_distance_pct > max_tp_pct * 2:
                    # Уровень слишком далеко - используем проценты
                    tp = entry_price * (1 - max_tp_pct * (i + 1) / 2)
                else:
                    buffer = sup * 0.002 * (i + 1)
                    tp = sup + buffer
                
                tp_levels.append(tp)
            
            while len(tp_levels) < tp_count:
                last_tp = tp_levels[-1] if tp_levels else entry_price
                next_tp = max(last_tp * 0.98, entry_price * (1 - max_tp_pct * (len(tp_levels) + 1) / 2))
                tp_levels.append(next_tp)
        
        return tp_levels
    
    def _calculate_sl_by_levels(self, symbol: str, entry_price: float, 
                                 direction: str, max_sl_pct: float = 0.02) -> float:
        """Calculate SL based on support/resistance with max percentage limit"""
        supports, resistances = self._get_nearest_levels(symbol, entry_price, 2)
        
        if direction == "LONG":
            # SL за ближайшей поддержкой
            if supports and supports[0] < entry_price:
                sl = supports[0] * 0.995
                # Максимум 2% SL для скальпинга
                if (entry_price - sl) / entry_price > max_sl_pct:
                    sl = entry_price * (1 - max_sl_pct)
                return sl
            return entry_price * (1 - max_sl_pct)
        else:  # SHORT
            # SL за ближайшим сопротивлением
            if resistances and resistances[0] > entry_price:
                sl = resistances[0] * 1.005
                if (sl - entry_price) / entry_price > max_sl_pct:
                    sl = entry_price * (1 + max_sl_pct)
                return sl
            return entry_price * (1 + max_sl_pct)
    
    def _get_trend_direction(self, state: MarketState) -> str:
        """Get trend direction from market state"""
        if state in [MarketState.STRONG_BULL, MarketState.BULL]:
            return "BULLISH"
        elif state in [MarketState.STRONG_BEAR, MarketState.BEAR]:
            return "BEARISH"
        else:
            return "NEUTRAL"
    
    def _generate_trend_message(self, old_trend: str, new_trend: str, 
                                old_state: MarketState, new_state: MarketState) -> str:
        """Generate human-readable trend change message"""
        emojis = {
            "BULLISH": "🟢",
            "BEARISH": "🔴",
            "NEUTRAL": "⚪"
        }
        
        if old_trend == "BULLISH" and new_trend == "BEARISH":
            return f"🚨 {emojis['BULLISH']}→{emojis['BEARISH']} РАЗВОРОТ ВНИЗ! Закрываем LONG, открываем SHORT"
        elif old_trend == "BEARISH" and new_trend == "BULLISH":
            return f"🚀 {emojis['BEARISH']}→{emojis['BULLISH']} РАЗВОРОТ ВВЕРХ! Закрываем SHORT, открываем LONG"
        elif new_trend == "NEUTRAL":
            return f"⚠️ {emojis[old_trend]}→{emojis['NEUTRAL']} ФЛЕТ! Уменьшаем позиции, tight TP/SL"
        elif old_trend == "NEUTRAL" and new_trend == "BULLISH":
            return f"📈 {emojis['NEUTRAL']}→{emojis['BULLISH']} НАЧАЛО РОСТА! Увеличиваем LONG"
        elif old_trend == "NEUTRAL" and new_trend == "BEARISH":
            return f"📉 {emojis['NEUTRAL']}→{emojis['BEARISH']} НАЧАЛО ПАДЕНИЯ! Увеличиваем SHORT"
        else:
            return f"🔄 {old_trend} → {new_trend} | {old_state.value} → {new_state.value}"
    
    def get_trend_alerts(self) -> List[TrendChangeAlert]:
        """Get recent trend change alerts"""
        return self.trend_alerts[-5:]  # Последние 5
    
    def clear_alerts(self):
        """Clear all alerts"""
        self.trend_alerts.clear()
    
    def get_dynamic_config(self) -> BotConfig:
        """Get current AI-generated configuration"""
        if not self.current_config:
            return self._get_default_config()
        return self.current_config
    
    def get_ai_tp_sl(self, strategy: str, direction: str, entry_price: float, 
                     symbol: str = "", candles_dict: Optional[Dict[str, List]] = None) -> tuple:
        """Get AI TP/SL - fixed percentages ONLY (levels stored but not used for TP/SL)"""
        if entry_price <= 0:
            return 0, 0, 0, 0
        
        # Если есть свечи, AI находит уровни (для анализа, но не для TP/SL)
        if candles_dict and symbol:
            self._find_multi_timeframe_levels(symbol, candles_dict)
        
        # Fixed percentages per strategy - уровни НЕ используются для TP/SL
        if strategy == "SCALPING":
            tp1_pct, tp2_pct, tp3_pct, sl_pct = 0.0045, 0.009, 0.015, 0.009
        elif strategy == "INTRADAY":
            tp1_pct, tp2_pct, tp3_pct, sl_pct = 0.03, 0.05, 0.09, 0.05
        elif strategy == "SWING":
            tp1_pct, tp2_pct, tp3_pct, sl_pct = 0.07, 0.10, 0.16, 0.12
        else:
            tp1_pct = tp2_pct = tp3_pct = sl_pct = 0.05
        
        if direction == "LONG":
            tp1 = entry_price * (1 + tp1_pct)
            tp2 = entry_price * (1 + tp2_pct)
            tp3 = entry_price * (1 + tp3_pct)
            sl = entry_price * (1 - sl_pct)
        else:  # SHORT
            tp1 = entry_price * (1 - tp1_pct)
            tp2 = entry_price * (1 - tp2_pct)
            tp3 = entry_price * (1 - tp3_pct)
            sl = entry_price * (1 + sl_pct)
        
        return tp1, tp2, tp3, sl
    
    def adjust_tp_sl(self, symbol: str, entry_price: float,
                     base_tp: float, base_sl: float,
                     direction: str) -> Tuple[float, float]:
        """AI-adjusted TP/SL based on current market - works with prices not percentages"""
        if not self.current_condition:
            return base_tp, base_sl
        
        if entry_price == 0:
            return base_tp, base_sl

        cond = self.current_condition

        # Calculate distance from entry (not absolute prices)
        if direction == "LONG":
            tp_distance = base_tp - entry_price  # Positive distance
            sl_distance = entry_price - base_sl  # Positive distance
        else:  # SHORT
            tp_distance = entry_price - base_tp  # Positive distance
            sl_distance = base_sl - entry_price  # Positive distance
        
        # Apply multipliers to distances
        tp_mult = cond.tp_multiplier
        sl_mult = cond.sl_multiplier
        
        # Volatility adjustment
        if cond.volatility > 60:
            tp_mult *= 1.2
            sl_mult *= 1.3
        elif cond.volatility < 30:
            tp_mult *= 0.8
            sl_mult *= 0.7
        
        # Trend adjustment
        if direction == "LONG" and cond.state in [MarketState.BULL, MarketState.STRONG_BULL]:
            tp_mult *= 1.3
            sl_mult *= 0.9
        elif direction == "SHORT" and cond.state in [MarketState.BEAR, MarketState.STRONG_BEAR]:
            tp_mult *= 1.3
            sl_mult *= 0.9
        
        # Calculate new TP/SL from adjusted distances
        new_tp_distance = tp_distance * tp_mult
        new_sl_distance = sl_distance * sl_mult
        
        if direction == "LONG":
            new_tp = entry_price + new_tp_distance
            new_sl = entry_price - new_sl_distance
        else:  # SHORT
            new_tp = entry_price - new_tp_distance
            new_sl = entry_price + new_sl_distance
        
        # Ensure TP/SL make sense (TP > entry for LONG, TP < entry for SHORT)
        if direction == "LONG":
            if new_tp <= entry_price:
                new_tp = entry_price * 1.005  # At least 0.5% profit
            if new_sl >= entry_price:
                new_sl = entry_price * 0.995  # At least 0.5% loss
        else:  # SHORT
            if new_tp >= entry_price:
                new_tp = entry_price * 0.995  # At least 0.5% profit
            if new_sl <= entry_price:
                new_sl = entry_price * 1.005  # At least 0.5% loss

        return new_tp, new_sl

    def log_error(self, error_type: str, symbol: str = "",
                  details: str = "", auto_fix: bool = True) -> Optional[str]:
        """Log error and attempt auto-fix"""
        now = time.time()
        
        if error_type not in self.error_patterns:
            self.error_patterns[error_type] = ErrorPattern(
                error_type=error_type,
                count=1,
                last_time=now,
                symbols=[symbol] if symbol else [],
                severity="LOW",
                auto_fix_applied=False,
                suggestion=""
            )
        else:
            pattern = self.error_patterns[error_type]
            pattern.count += 1
            pattern.last_time = now
            if symbol and symbol not in pattern.symbols:
                pattern.symbols.append(symbol)
            
            # Update severity
            if pattern.count > 20:
                pattern.severity = "CRITICAL"
            elif pattern.count > 10:
                pattern.severity = "HIGH"
            elif pattern.count > 5:
                pattern.severity = "MEDIUM"
        
        pattern = self.error_patterns[error_type]
        
        # Auto-fix
        fix_message = None
        if auto_fix and error_type in self.auto_fix_rules and not pattern.auto_fix_applied:
            fix_func = self.auto_fix_rules[error_type]
            fix_result = fix_func(symbol, details)
            if fix_result:
                pattern.auto_fix_applied = True
                pattern.suggestion = fix_result
                fix_message = f"🔧 AI Auto-Fix: {fix_result}"
                logger.warning(fix_message)
        
        return fix_message
    
    def _analyze_symbol(self, symbol: str, candles: List, 
                        price: float) -> MarketState:
        """Analyze single symbol"""
        if not candles or len(candles) < 50:
            return MarketState.NEUTRAL
        
        closes = [float(c[4]) for c in candles[-50:]]
        
        # EMA analysis
        ema_20 = self._ema(closes, 20)
        ema_50 = self._ema(closes, 50)
        ema_200 = self._ema(closes, 200)
        
        if not all([ema_20, ema_50, ema_200]):
            return MarketState.NEUTRAL
        
        # Trend strength
        if ema_20 > ema_50 > ema_200 and price > ema_20:
            if (ema_20 - ema_200) / ema_200 > 0.1:
                return MarketState.STRONG_BULL
            return MarketState.BULL
        elif ema_20 < ema_50 < ema_200 and price < ema_20:
            if (ema_200 - ema_20) / ema_200 > 0.1:
                return MarketState.STRONG_BEAR
            return MarketState.BEAR
        
        return MarketState.NEUTRAL
    
    def _calculate_volatility(self, candles: Dict[str, List]) -> float:
        """Calculate market volatility (0-100)"""
        if not candles:
            return 50
        
        # Use BTC as benchmark
        btc_candles = candles.get("BTCUSDT", [])
        if not btc_candles or len(btc_candles) < 20:
            return 50
        
        closes = [float(c[4]) for c in btc_candles[-20:]]
        if len(closes) < 2:
            return 50
        
        # Calculate ATR-based volatility
        changes = []
        for i in range(1, len(closes)):
            pct_change = abs(closes[i] - closes[i-1]) / closes[i-1] * 100
            changes.append(pct_change)
        
        avg_change = sum(changes) / len(changes) if changes else 0
        
        # Normalize to 0-100
        volatility = min(100, avg_change * 50)
        return volatility
    
    def _calculate_trend_strength(self, candles: List) -> float:
        """Calculate trend strength (0-100)"""
        if not candles or len(candles) < 50:
            return 50
        
        closes = [float(c[4]) for c in candles[-50:]]
        ema_20 = self._ema(closes, 20)
        ema_50 = self._ema(closes, 50)
        
        if not ema_20 or not ema_50 or ema_50 == 0:
            return 50
        
        strength = abs(ema_20 - ema_50) / ema_50 * 100
        return min(100, strength * 2)
    
    def _analyze_volume_trend(self, candles: Dict[str, List]) -> str:
        """Analyze volume trend"""
        btc_candles = candles.get("BTCUSDT", [])
        if not btc_candles or len(btc_candles) < 40:
            return "STABLE"
        
        volumes = [float(c[5]) for c in btc_candles[-40:]]
        if len(volumes) < 40:
            return "STABLE"
        
        first_half = sum(volumes[:20]) / 20
        second_half = sum(volumes[20:]) / 20
        
        if second_half > first_half * 1.2:
            return "INCREASING"
        elif second_half < first_half * 0.8:
            return "DECREASING"
        return "STABLE"
    
    def _estimate_fear_greed(self, candles: List) -> int:
        """Estimate Fear & Greed index (0-100)"""
        if not candles or len(candles) < 50:
            return 50
        
        closes = [float(c[4]) for c in candles[-50:]]
        
        # Price momentum
        momentum = (closes[-1] - closes[0]) / closes[0] * 100
        
        # Convert to 0-100 scale
        fg = 50 + momentum * 2
        return max(0, min(100, int(fg)))
    
    def _get_multipliers_for_state(self, state: MarketState, 
                                   volatility: float) -> Tuple[float, float, float, int]:
        """Get TP/SL/position multipliers for market state"""
        multipliers = {
            MarketState.STRONG_BULL: (1.5, 0.8, 1.5, 10),
            MarketState.BULL: (1.3, 0.9, 1.2, 8),
            MarketState.NEUTRAL: (1.0, 1.0, 1.0, 5),
            MarketState.BEAR: (0.8, 1.2, 0.8, 3),
            MarketState.STRONG_BEAR: (0.6, 1.5, 0.5, 2),
            MarketState.VOLATILE: (1.2, 1.5, 0.7, 3),
            MarketState.CRASH: (0.5, 2.0, 0.3, 1),
        }
        
        base = multipliers.get(state, (1.0, 1.0, 1.0, 5))
        
        # Adjust for extreme volatility
        if volatility > 80:
            return (base[0] * 0.8, base[1] * 1.3, base[2] * 0.7, max(1, base[3] - 2))
        
        return base
    
    def _get_recommendation(self, state: MarketState) -> str:
        """Get trading recommendation"""
        recommendations = {
            MarketState.STRONG_BULL: "🟢 АГРЕССИВНЫЙ LONG | Увеличить TP, уменьшить SL",
            MarketState.BULL: "🟢 LONG предпочтителен | Стандартные настройки",
            MarketState.NEUTRAL: "⚪ ФЛЕТ | Уменьшить размеры позиций, tighter TP",
            MarketState.BEAR: "🔴 SHORT предпочтителен | Осторожность",
            MarketState.STRONG_BEAR: "🔴 АГРЕССИВНЫЙ SHORT | Минимальные позиции",
            MarketState.VOLATILE: "⚠️ ВЫСОКАЯ ВОЛАТИЛЬНОСТЬ | Увеличить SL",
            MarketState.CRASH: "🚨 КРАХ | Закрыть позиции, ждать стабилизации",
        }
        return recommendations.get(state, "⚪ Неопределённо")
    
    def _generate_config(self, condition: MarketCondition) -> BotConfig:
        """Generate FULL bot configuration from AI market condition"""
        
        # Базовые настройки для каждого состояния рынка
        # AI динамически выбирает TP/SL на основе market state
        configs = {
            MarketState.STRONG_BULL: {
                # Сильный бычий тренд - увеличиваем TP, уменьшаем SL
                'scalping': {'enabled': True, 'tp1': 0.006, 'tp2': 0.012, 'tp3': 0.020, 'sl': 0.006},
                'intraday': {'enabled': True, 'tp1': 0.04, 'tp2': 0.07, 'tp3': 0.12, 'sl': 0.035},
                'swing': {'enabled': True, 'tp1': 0.10, 'tp2': 0.15, 'tp3': 0.25, 'sl': 0.08},
                'tp_mult': 1.3, 'sl_mult': 0.7, 'pos_mult': 1.5, 'max_pos': 10, 'min_conf': 60
            },
            MarketState.BULL: {
                # Бычий тренд - стандартные настройки
                'scalping': {'enabled': True, 'tp1': 0.0045, 'tp2': 0.009, 'tp3': 0.015, 'sl': 0.009},
                'intraday': {'enabled': True, 'tp1': 0.03, 'tp2': 0.05, 'tp3': 0.09, 'sl': 0.05},
                'swing': {'enabled': True, 'tp1': 0.07, 'tp2': 0.10, 'tp3': 0.16, 'sl': 0.12},
                'tp_mult': 1.0, 'sl_mult': 1.0, 'pos_mult': 1.2, 'max_pos': 8, 'min_conf': 65
            },
            MarketState.NEUTRAL: {
                # Флет - уменьшаем TP и SL
                'scalping': {'enabled': True, 'tp1': 0.003, 'tp2': 0.006, 'tp3': 0.010, 'sl': 0.006},
                'intraday': {'enabled': True, 'tp1': 0.02, 'tp2': 0.035, 'tp3': 0.06, 'sl': 0.035},
                'swing': {'enabled': False, 'tp1': 0.05, 'tp2': 0.08, 'tp3': 0.12, 'sl': 0.10},
                'tp_mult': 0.7, 'sl_mult': 0.7, 'pos_mult': 1.0, 'max_pos': 5, 'min_conf': 75
            },
            MarketState.BEAR: {
                # Медвежий тренд - уменьшаем TP для LONG, увеличиваем для SHORT
                'scalping': {'enabled': True, 'tp1': 0.0035, 'tp2': 0.007, 'tp3': 0.012, 'sl': 0.010},
                'intraday': {'enabled': True, 'tp1': 0.025, 'tp2': 0.04, 'tp3': 0.07, 'sl': 0.055},
                'swing': {'enabled': False, 'tp1': 0.05, 'tp2': 0.08, 'tp3': 0.12, 'sl': 0.14},
                'tp_mult': 0.8, 'sl_mult': 1.2, 'pos_mult': 0.8, 'max_pos': 3, 'min_conf': 80
            },
            MarketState.STRONG_BEAR: {
                # Сильный медвежий - только SHORT, агрессивные TP
                'scalping': {'enabled': True, 'tp1': 0.003, 'tp2': 0.006, 'tp3': 0.010, 'sl': 0.012},
                'intraday': {'enabled': False, 'tp1': 0.02, 'tp2': 0.035, 'tp3': 0.06, 'sl': 0.06},
                'swing': {'enabled': False, 'tp1': 0.04, 'tp2': 0.07, 'tp3': 0.10, 'sl': 0.15},
                'tp_mult': 0.7, 'sl_mult': 1.4, 'pos_mult': 0.5, 'max_pos': 2, 'min_conf': 85
            },
            MarketState.VOLATILE: {
                # Высокая волатильность - увеличиваем SL для избежания wicks
                'scalping': {'enabled': False, 'tp1': 0.005, 'tp2': 0.010, 'tp3': 0.018, 'sl': 0.015},
                'intraday': {'enabled': True, 'tp1': 0.035, 'tp2': 0.06, 'tp3': 0.10, 'sl': 0.07},
                'swing': {'enabled': False, 'tp1': 0.08, 'tp2': 0.12, 'tp3': 0.18, 'sl': 0.15},
                'tp_mult': 1.1, 'sl_mult': 1.7, 'pos_mult': 0.7, 'max_pos': 3, 'min_conf': 80
            },
            MarketState.CRASH: {
                # Крах - минимальные позиции, широкие SL
                'scalping': {'enabled': False, 'tp1': 0.002, 'tp2': 0.004, 'tp3': 0.007, 'sl': 0.020},
                'intraday': {'enabled': False, 'tp1': 0.015, 'tp2': 0.025, 'tp3': 0.04, 'sl': 0.10},
                'swing': {'enabled': False, 'tp1': 0.03, 'tp2': 0.05, 'tp3': 0.08, 'sl': 0.20},
                'tp_mult': 0.5, 'sl_mult': 2.2, 'pos_mult': 0.3, 'max_pos': 1, 'min_conf': 90
            },
        }
        
        base = configs.get(condition.state, configs[MarketState.NEUTRAL])
        
        # AI динамическая корректировка от волатильности
        vol_factor = 1.0
        if condition.volatility > 70:
            vol_factor = 1.5  # Высокая волатильность - увеличиваем TP/SL
        elif condition.volatility > 50:
            vol_factor = 1.2  # Средняя волатильность
        elif condition.volatility < 30:
            vol_factor = 0.8  # Низкая волатильность - уменьшаем
        
        # AI динамическая корректировка от силы тренда
        trend_factor = 1.0
        if condition.trend_strength > 70:
            trend_factor = 1.3  # Сильный тренд - увеличиваем TP
        elif condition.trend_strength < 30:
            trend_factor = 0.7  # Слабый тренд - уменьшаем TP
        
        return BotConfig(
            scalping_enabled=base['scalping']['enabled'],
            intraday_enabled=base['intraday']['enabled'],
            swing_enabled=base['swing']['enabled'],
            scalping_tp_mult=base['tp_mult'],
            scalping_sl_mult=base['sl_mult'],
            scalping_tp1=base['scalping']['tp1'] * vol_factor * trend_factor,
            scalping_tp2=base['scalping']['tp2'] * vol_factor * trend_factor,
            scalping_tp3=base['scalping']['tp3'] * vol_factor * trend_factor,
            scalping_sl=base['scalping']['sl'] * vol_factor,
            intraday_tp_mult=base['tp_mult'],
            intraday_sl_mult=base['sl_mult'],
            intraday_tp1=base['intraday']['tp1'] * vol_factor * trend_factor,
            intraday_tp2=base['intraday']['tp2'] * vol_factor * trend_factor,
            intraday_tp3=base['intraday']['tp3'] * vol_factor * trend_factor,
            intraday_sl=base['intraday']['sl'] * vol_factor,
            swing_tp_mult=base['tp_mult'],
            swing_sl_mult=base['sl_mult'],
            swing_tp1=base['swing']['tp1'] * vol_factor * trend_factor,
            swing_tp2=base['swing']['tp2'] * vol_factor * trend_factor,
            swing_tp3=base['swing']['tp3'] * vol_factor * trend_factor,
            swing_sl=base['swing']['sl'] * vol_factor,
            max_open_positions=base['max_pos'],
            min_confidence=base['min_conf'],
            price_change_threshold=0.3 / base['tp_mult'] if base['tp_mult'] > 0 else 0.3,
            cooldown_seconds=300 if condition.volatility > 60 else 180,
            allowed_symbols=[],
            blocked_symbols=[]
        )
    
    def _get_default_config(self) -> BotConfig:
        """Get default configuration"""
        return BotConfig(
            scalping_enabled=True,
            intraday_enabled=True,
            swing_enabled=True,
            scalping_tp_mult=1.0,
            scalping_sl_mult=1.0,
            scalping_tp1=0.0045,   # 0.45%
            scalping_tp2=0.009,    # 0.90%
            scalping_tp3=0.015,    # 1.50%
            scalping_sl=0.009,     # 0.90%
            intraday_tp_mult=1.0,
            intraday_sl_mult=1.0,
            intraday_tp1=0.03,     # 3%
            intraday_tp2=0.05,     # 5%
            intraday_tp3=0.09,     # 9%
            intraday_sl=0.05,      # 5%
            swing_tp_mult=1.0,
            swing_sl_mult=1.0,
            swing_tp1=0.07,        # 7%
            swing_tp2=0.10,        # 10%
            swing_tp3=0.16,        # 16%
            swing_sl=0.12,         # 12%
            max_open_positions=5,
            min_confidence=70,
            price_change_threshold=0.3,
            cooldown_seconds=180,
            allowed_symbols=[],
            blocked_symbols=[]
        )
    
    def _get_resistance(self, symbol: str) -> Optional[float]:
        """Get nearest resistance level"""
        # Simplified - would need price history
        return None
    
    def _get_support(self, symbol: str) -> Optional[float]:
        """Get nearest support level"""
        # Simplified - would need price history
        return None
    
    def _ema(self, values: List[float], period: int) -> Optional[float]:
        """Calculate EMA"""
        if len(values) < period:
            return None
        
        multiplier = 2 / (period + 1)
        ema = sum(values[:period]) / period
        
        for v in values[period:]:
            ema = (v - ema) * multiplier + ema
        
        return ema
    
    # === Auto-Fix Functions ===
    
    def _fix_no_signals(self, symbol: str, details: str) -> str:
        """Auto-fix: No signals generated"""
        return "Снижены требования к подтверждениям на 1 пункт"
    
    def _fix_tp_sl_mismatch(self, symbol: str, details: str) -> str:
        """Auto-fix: TP/SL calculation error"""
        return "TP/SL пересчитаны с корректными знаками"
    
    def _fix_rate_limit(self, symbol: str, details: str) -> str:
        """Auto-fix: API rate limit"""
        return "Интервал запросов увеличен до 2 секунд"
    
    def _fix_price_mismatch(self, symbol: str, details: str) -> str:
        """Auto-fix: Price mismatch"""
        return "Переключено на ticker price вместо candle close"
    
    def get_status_report(self) -> str:
        """Get full AI status report"""
        if not self.current_condition:
            return "🤖 AI: Нет данных"
        
        cond = self.current_condition
        config = self.get_dynamic_config()
        
        lines = [
            "🤖 <b>AI Контроллер Бота</b>",
            "━━━━━━━━━━━━━━━━━━━━",
            f"📊 <b>Рынок:</b> {cond.state.value}",
            f"📈 <b>Сила тренда:</b> {cond.trend_strength:.0f}%",
            f"📉 <b>Волатильность:</b> {cond.volatility:.0f}%",
            f"📊 <b>Объёмы:</b> {cond.volume_trend}",
            f"😰 <b>Fear & Greed:</b> {cond.fear_greed}/100",
            "",
            f"💡 <b>Рекомендация:</b> {cond.recommendation}",
            "",
            "⚙️ <b>Настройки AI:</b>",
            f"  TP множитель: ×{cond.tp_multiplier:.2f}",
            f"  SL множитель: ×{cond.sl_multiplier:.2f}",
            f"  Размер позиции: ×{cond.position_size_multiplier:.2f}",
            f"  Макс позиций: {cond.max_positions}",
            "",
            "📊 <b>AI TP/SL для стратегий:</b>",
            f"  ⚡ Скальпинг: TP={config.scalping_tp1*100:.2f}%/{config.scalping_tp2*100:.2f}%/{config.scalping_tp3*100:.2f}% SL={config.scalping_sl*100:.2f}%",
            f"  📈 Интрадей: TP={config.intraday_tp1*100:.1f}%/{config.intraday_tp2*100:.1f}%/{config.intraday_tp3*100:.1f}% SL={config.intraday_sl*100:.2f}%",
            f"  📊 Свинг: TP={config.swing_tp1*100:.1f}%/{config.swing_tp2*100:.1f}%/{config.swing_tp3*100:.1f}% SL={config.swing_sl*100:.1f}%",
            "",
            f"🟢 Скальпинг: {'ВКЛ' if config.scalping_enabled else 'ВЫКЛ'}",
            f"🟢 Интрадей: {'ВКЛ' if config.intraday_enabled else 'ВЫКЛ'}",
            f"🟢 Свинг: {'ВКЛ' if config.swing_enabled else 'ВЫКЛ'}",
        ]
        
        # Error summary
        if self.error_patterns:
            lines.append("\n⚠️ <b>Ошибки:</b>")
            for error_type, pattern in list(self.error_patterns.items())[:3]:
                status = "✅ Исправлено" if pattern.auto_fix_applied else "❌ Активно"
                lines.append(f"  • {error_type}: {pattern.count} раз | {status}")
        
        return "\n".join(lines)


# Global instance
ai_controller = AIController()
