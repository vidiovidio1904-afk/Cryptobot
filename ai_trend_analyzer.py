#!/usr/bin/env python3
"""
AI Trend Analyzer & Error Monitor
Uses free AI APIs for market analysis and bot error tracking
"""

from __future__ import annotations

import logging
import time
from typing import Dict, List, Optional, Any
from dataclasses import dataclass
from datetime import datetime, timezone

logger = logging.getLogger(__name__)


@dataclass
class AITrendAnalysis:
    """AI trend analysis result"""
    symbol: str
    trend: str  # BULLISH, BEARISH, NEUTRAL
    confidence: float  # 0-100
    support: float
    resistance: float
    recommendation: str  # BUY, SELL, HOLD
    reasoning: str
    timestamp: float


@dataclass
class BotErrorReport:
    """Bot error analysis"""
    error_type: str
    frequency: int
    last_occurrence: float
    severity: str  # LOW, MEDIUM, HIGH, CRITICAL
    suggestion: str
    affected_symbols: List[str]


class AITrendAnalyzer:
    """AI-powered trend analyzer"""
    
    def __init__(self):
        self.analysis_cache: Dict[str, tuple] = {}  # symbol -> (analysis, timestamp)
        self.cache_duration = 300  # 5 minutes
        self.error_history: List[Dict] = []
        self.max_error_history = 100
        
    async def analyze_trend(self, symbol: str, candles: List[List[Any]], 
                           indicators: Optional[Dict] = None) -> Optional[AITrendAnalysis]:
        """
        Analyze market trend using technical analysis + AI logic
        
        Args:
            symbol: Trading pair
            candles: OHLCV candles
            indicators: Pre-calculated indicators (optional)
        """
        # Check cache
        cache_key = f"{symbol}"
        if cache_key in self.analysis_cache:
            analysis, timestamp = self.analysis_cache[cache_key]
            if time.time() - timestamp < self.cache_duration:
                return analysis
        
        if not candles or len(candles) < 50:
            return None
        
        # Extract data
        closes = [float(c[4]) for c in candles if len(c) >= 5]
        highs = [float(c[2]) for c in candles if len(c) >= 3]
        lows = [float(c[3]) for c in candles if len(c) >= 4]
        volumes = [float(c[5]) for c in candles if len(c) >= 6]
        
        if len(closes) < 50:
            return None
        
        current_price = closes[-1]
        
        # === Technical Analysis ===
        
        # EMA Trend
        ema_20 = self._calculate_ema(closes, 20)
        ema_50 = self._calculate_ema(closes, 50)
        ema_200 = self._calculate_ema(closes, 200)
        
        ema_bullish = ema_20 and ema_50 and ema_200 and ema_20 > ema_50 > ema_200
        ema_bearish = ema_20 and ema_50 and ema_200 and ema_20 < ema_50 < ema_200
        
        # RSI
        rsi = self._calculate_rsi(closes, 14)
        rsi_bullish = rsi and 40 < rsi < 70
        rsi_bearish = rsi and 30 < rsi < 60
        
        # MACD
        macd_hist = self._calculate_macd_hist(closes)
        macd_bullish = macd_hist and macd_hist > 0
        macd_bearish = macd_hist and macd_hist < 0
        
        # Support/Resistance
        support = min(lows[-20:])
        resistance = max(highs[-20:])
        
        # Volume trend
        avg_volume = sum(volumes[-20:]) / 20
        current_volume = volumes[-1]
        volume_increasing = current_volume > avg_volume * 1.2
        
        # === AI Decision Logic ===
        bullish_signals = sum([
            1 if ema_bullish else 0,
            1 if rsi_bullish else 0,
            1 if macd_bullish else 0,
            1 if volume_increasing else 0,
            1 if current_price > ema_20 else 0,
        ])
        
        bearish_signals = sum([
            1 if ema_bearish else 0,
            1 if rsi_bearish else 0,
            1 if macd_bearish else 0,
            1 if not volume_increasing else 0,
            1 if current_price < ema_20 else 0,
        ])
        
        # Determine trend
        if bullish_signals >= 4:
            trend = "BULLISH"
            confidence = min(95, 60 + bullish_signals * 7)
            recommendation = "BUY"
            reasoning = f"Bullish signals: {bullish_signals}/5 | RSI: {rsi:.1f} | Volume: {'↑' if volume_increasing else '↓'}"
        elif bearish_signals >= 4:
            trend = "BEARISH"
            confidence = min(95, 60 + bearish_signals * 7)
            recommendation = "SELL"
            reasoning = f"Bearish signals: {bearish_signals}/5 | RSI: {rsi:.1f} | Volume: {'↑' if volume_increasing else '↓'}"
        else:
            trend = "NEUTRAL"
            confidence = 50 + abs(bullish_signals - bearish_signals) * 5
            recommendation = "HOLD"
            reasoning = f"Mixed signals | Bullish: {bullish_signals} | Bearish: {bearish_signals}"
        
        analysis = AITrendAnalysis(
            symbol=symbol,
            trend=trend,
            confidence=confidence,
            support=support,
            resistance=resistance,
            recommendation=recommendation,
            reasoning=reasoning,
            timestamp=time.time()
        )
        
        # Cache result
        self.analysis_cache[cache_key] = (analysis, time.time())
        
        return analysis
    
    def log_error(self, error_type: str, symbol: str = "", 
                  details: str = "", severity: str = "MEDIUM"):
        """Log bot error for AI analysis"""
        error_entry = {
            "type": error_type,
            "symbol": symbol,
            "details": details,
            "severity": severity,
            "timestamp": time.time()
        }
        
        self.error_history.append(error_entry)
        
        # Limit history
        if len(self.error_history) > self.max_error_history:
            self.error_history = self.error_history[-self.max_error_history:]
        
        logger.warning(f"AI Error logged: {error_type} | {symbol} | {details}")
    
    def analyze_errors(self) -> List[BotErrorReport]:
        """Analyze error patterns and provide suggestions"""
        if not self.error_history:
            return []
        
        # Group errors by type
        error_groups: Dict[str, List] = {}
        for error in self.error_history:
            error_type = error["type"]
            if error_type not in error_groups:
                error_groups[error_type] = []
            error_groups[error_type].append(error)
        
        reports = []
        
        for error_type, errors in error_groups.items():
            # Calculate frequency (errors per hour)
            time_span = max(1, errors[-1]["timestamp"] - errors[0]["timestamp"])
            frequency = len(errors) / (time_span / 3600) if time_span > 0 else len(errors)
            
            # Determine severity
            if frequency > 10:
                severity = "CRITICAL"
            elif frequency > 5:
                severity = "HIGH"
            elif frequency > 2:
                severity = "MEDIUM"
            else:
                severity = "LOW"
            
            # Get affected symbols
            affected_symbols = list(set(e["symbol"] for e in errors if e.get("symbol")))
            
            # AI suggestion
            suggestion = self._get_error_suggestion(error_type, frequency, affected_symbols)
            
            report = BotErrorReport(
                error_type=error_type,
                frequency=int(frequency),
                last_occurrence=errors[-1]["timestamp"],
                severity=severity,
                suggestion=suggestion,
                affected_symbols=affected_symbols
            )
            
            reports.append(report)
        
        # Sort by severity
        severity_order = {"CRITICAL": 0, "HIGH": 1, "MEDIUM": 2, "LOW": 3}
        reports.sort(key=lambda r: severity_order.get(r.severity, 4))
        
        return reports
    
    def _get_error_suggestion(self, error_type: str, frequency: float, 
                              symbols: List[str]) -> str:
        """Generate AI suggestion based on error pattern"""
        suggestions = {
            "API_TIMEOUT": "Увеличьте таймаут API или уменьшите частоту запросов",
            "NO_SIGNAL": "Проверьте индикаторы - возможно слишком строгие фильтры",
            "TP_SL_ERROR": "Ошибка расчёта TP/SL - проверьте формулы",
            "PRICE_MISMATCH": "Используйте ticker price вместо candle close",
            "CONNECTION_ERROR": "Проверьте соединение с Binance API",
            "RATE_LIMIT": "Превышен лимит запросов - добавьте задержки",
        }
        
        base_suggestion = suggestions.get(error_type, "Требуется ручной анализ ошибки")
        
        if frequency > 10:
            return f"🔴 КРИТИЧНО: {base_suggestion}. Частота: {frequency}/час"
        elif frequency > 5:
            return f"🟠 ВЫСОКИЙ: {base_suggestion}. Частота: {frequency}/час"
        else:
            return f"🟡 {base_suggestion}"
    
    def _calculate_ema(self, values: List[float], period: int) -> Optional[float]:
        """Calculate EMA"""
        if len(values) < period:
            return None
        
        multiplier = 2 / (period + 1)
        ema = sum(values[:period]) / period
        
        for value in values[period:]:
            ema = (value - ema) * multiplier + ema
        
        return ema
    
    def _calculate_rsi(self, values: List[float], period: int = 14) -> Optional[float]:
        """Calculate RSI"""
        if len(values) < period + 1:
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
    
    def _calculate_macd_hist(self, values: List[float]) -> Optional[float]:
        """Calculate MACD histogram"""
        if len(values) < 39:
            return None
        
        def ema(data: List[float], period: int) -> List[float]:
            multiplier = 2 / (period + 1)
            result = [sum(data[:period]) / period]
            for v in data[period:]:
                result.append((v - result[-1]) * multiplier + result[-1])
            return result
        
        ema12 = ema(values, 12)
        ema26 = ema(values, 26)
        
        if len(ema12) < 26 or len(ema26) < 9:
            return None
        
        offset = len(ema12) - len(ema26)
        macd_line = [ema12[i] - ema26[i - offset] for i in range(offset, len(ema12))]
        
        if len(macd_line) < 9:
            return None
        
        signal_line = sum(macd_line[:9]) / 9
        for v in macd_line[9:]:
            signal_line = (v - signal_line) * (2 / 10) + signal_line
        
        return macd_line[-1] - signal_line
    
    def get_trend_summary(self) -> str:
        """Get summary of all analyzed trends"""
        if not self.analysis_cache:
            return "Нет данных анализа"
        
        lines = ["🤖 <b>AI Анализ Тренда</b>", "━━━━━━━━━━━━━━━━━━━━"]
        
        bullish = []
        bearish = []
        neutral = []
        
        for symbol, (analysis, _) in self.analysis_cache.items():
            if analysis.trend == "BULLISH":
                bullish.append(symbol)
            elif analysis.trend == "BEARISH":
                bearish.append(symbol)
            else:
                neutral.append(symbol)
        
        if bullish:
            lines.append(f"\n🟢 <b>Бычьи ({len(bullish)}):</b> {', '.join(bullish[:5])}")
        if bearish:
            lines.append(f"\n🔴 <b>Медвежьи ({len(bearish)}):</b> {', '.join(bearish[:5])}")
        if neutral:
            lines.append(f"\n⚪ <b>Нейтральные ({len(neutral)}):</b> {', '.join(neutral[:5])}")
        
        return "\n".join(lines)


# Global instance
ai_analyzer = AITrendAnalyzer()
