#!/usr/bin/env python3
"""LuxAlgo Signals Implementation"""
from __future__ import annotations
import logging
from dataclasses import dataclass
from typing import List, Optional, Tuple, Dict, Any
from datetime import datetime, timezone

logger = logging.getLogger(__name__)

@dataclass
class LuxAlgoSignal:
    symbol: str
    direction: str
    strength: str
    entry_price: float
    timestamp: float
    timeframe: str
    indicators: Dict[str, Any]
    details: str
    confidence: float

def compute_ema(values, period):
    if not values or len(values) < period:
        return None
    multiplier = 2 / (period + 1)
    ema = sum(values[:period]) / period
    for value in values[period:]:
        ema = (value - ema) * multiplier + ema
    return ema

def compute_rsi(values, period=14):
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
    return 100 - (100 / (1 + avg_gain / avg_loss))

def compute_macd(values, fast_period=12, slow_period=26, signal_period=9):
    if not values or len(values) < slow_period + signal_period:
        return None
    def ema_calc(data, period):
        if len(data) < period:
            return []
        mult = 2 / (period + 1)
        result = [sum(data[:period]) / period]
        for v in data[period:]:
            result.append((v - result[-1]) * mult + result[-1])
        return result
    ef = ema_calc(values, fast_period)
    es = ema_calc(values, slow_period)
    if not ef or not es:
        return None
    off = len(ef) - len(es)
    if off > 0:
        ef = ef[off:]
    elif off < 0:
        es = es[-off:]
    ml = [f - s for f, s in zip(ef, es)]
    if len(ml) < signal_period:
        return None
    sl = ema_calc(ml, signal_period)
    if not sl:
        return None
    return ml[-1], sl[-1], ml[-1] - sl[-1]

def compute_stoch(candles, k_period=14):
    if not candles or len(candles) < k_period + 1:
        return None
    highs = [float(c[2]) for c in candles[-k_period:] if len(c) >= 3]
    lows = [float(c[3]) for c in candles[-k_period:] if len(c) >= 4]
    closes = [float(c[4]) for c in candles[-k_period:] if len(c) >= 5]
    if not highs or not lows or not closes:
        return None
    hh = max(highs)
    ll = min(lows)
    if hh == ll:
        return 50
    return ((closes[-1] - ll) / (hh - ll)) * 100

def compute_bb(values, period=20, mult=2.0):
    if not values or len(values) < period:
        return None
    r = values[-period:]
    m = sum(r) / period
    v = sum((x - m) ** 2 for x in r) / period
    sd = v ** 0.5
    u = m + sd * mult
    l = m - sd * mult
    bw = (u - l) / m * 100 if m > 0 else 0
    pb = (values[-1] - l) / (u - l) if u != l else 0.5
    return {'u': u, 'm': m, 'l': l, 'bw': bw, 'pb': pb}

def compute_atr(candles, period=14):
    if not candles or len(candles) < period + 1:
        return None
    trs = []
    for i in range(1, len(candles)):
        h = float(candles[i][2])
        l = float(candles[i][3])
        pc = float(candles[i-1][4])
        trs.append(max(h - l, abs(h - pc), abs(l - pc)))
    if len(trs) < period:
        return None
    return sum(trs[-period:]) / period

def compute_momentum(values, period=10):
    if not values or len(values) < period + 1:
        return None
    p = values[-period - 1]
    if p == 0:
        return 0
    return ((values[-1] - p) / p) * 100

def compute_vol_trend(candles, period=20):
    if not candles or len(candles) < period * 2:
        return 1.0
    vols = [float(c[5]) for c in candles[-period*2:] if len(c) >= 6]
    if len(vols) < period * 2:
        return 1.0
    rv = sum(vols[-period:]) / period
    pv = sum(vols[:period]) / period
    if pv == 0:
        return 1.0
    return rv / pv

def compute_luxalgo_osc(candles):
    closes = [float(c[4]) for c in candles if len(c) >= 5]
    if len(closes) < 50:
        return None
    rsi = compute_rsi(closes)
    macd = compute_macd(closes)
    stoch = compute_stoch(candles)
    if rsi is None or macd is None or stoch is None:
        return None
    ml, sl, hist = macd
    rn = (rsi - 50) * 2
    ap = sum(closes[-20:]) / 20 if len(closes) >= 20 else closes[-1]
    mn = max(-100, min(100, (hist / ap) * 1000)) if ap > 0 else 0
    sn = (stoch - 50) * 2
    comp = rn * 0.4 + mn * 0.35 + sn * 0.25
    return {'comp': comp, 'rsi': rsi, 'hist': hist, 'stoch': stoch}

def compute_trend(candles):
    closes = [float(c[4]) for c in candles if len(c) >= 5]
    if len(closes) < 50:
        return {'trend': 'NEUTRAL', 'str': 0, 'align': False}
    e9 = compute_ema(closes, 9)
    e21 = compute_ema(closes, 21)
    e50 = compute_ema(closes, 50)
    if not all([e9, e21, e50]):
        return {'trend': 'NEUTRAL', 'str': 0, 'align': False}
    cp = closes[-1]
    bull = e9 > e21 > e50 and cp > e9
    bear = e9 < e21 < e50 and cp < e9
    if bull:
        t = 'BULLISH'
        s = min(100, ((e9 - e50) / e50 * 100) * 10)
    elif bear:
        t = 'BEARISH'
        s = min(100, ((e50 - e9) / e50 * 100) * 10)
    else:
        t = 'NEUTRAL'
        s = 30 if e50 and cp > e50 else 30 if e50 and cp < e50 else 0
    return {'trend': t, 'str': s, 'align': bull or bear}

def compute_vol_bands(candles):
    closes = [float(c[4]) for c in candles if len(c) >= 5]
    if len(closes) < 20:
        return None
    bb = compute_bb(closes)
    atr = compute_atr(candles)
    if bb is None:
        return None
    st = 'HIGH' if bb['bw'] > 10 else 'MEDIUM' if bb['bw'] > 5 else 'LOW'
    return {'bb': bb, 'atr': atr, 'state': st}

def generate_luxalgo_signal(symbol, candles, timeframe="1h", min_confidence=60.0):
    if not candles or len(candles) < 50:
        return None
    closes = [float(c[4]) for c in candles if len(c) >= 5]
    if not closes:
        return None
    cp = closes[-1]
    osc = compute_luxalgo_osc(candles)
    if osc is None:
        return None
    tr = compute_trend(candles)
    vb = compute_vol_bands(candles)
    if vb is None:
        return None
    mom = compute_momentum(closes)
    if mom is None:
        return None
    vt = compute_vol_trend(candles)
    ls = 0
    ss = 0
    tc = 0
    tc += 1
    if osc['comp'] > 0:
        ls += 1
    elif osc['comp'] < 0:
        ss += 1
    tc += 1
    if osc['rsi'] < 30:
        ls += 1
    elif osc['rsi'] > 70:
        ss += 1
    elif osc['rsi'] < 50:
        ls += 0.5
    elif osc['rsi'] > 50:
        ss += 0.5
    tc += 1
    if osc['hist'] > 0:
        ls += 1
    elif osc['hist'] < 0:
        ss += 1
    tc += 1
    if osc['stoch'] < 20:
        ls += 1
    elif osc['stoch'] > 80:
        ss += 1
    elif osc['stoch'] < 50:
        ls += 0.5
    elif osc['stoch'] > 50:
        ss += 0.5
    tc += 1
    if tr['trend'] in ['BULLISH']:
        ls += 1
    elif tr['trend'] in ['BEARISH']:
        ss += 1
    if tr['align']:
        tc += 1
        if tr['trend'] == 'BULLISH':
            ls += 1
        elif tr['trend'] == 'BEARISH':
            ss += 1
    tc += 1
    if vb['bb']['pb'] < 0.2:
        ls += 1
    elif vb['bb']['pb'] > 0.8:
        ss += 1
    elif vb['bb']['pb'] < 0.5:
        ls += 0.5
    elif vb['bb']['pb'] > 0.5:
        ss += 0.5
    tc += 1
    if mom > 0:
        ls += 1
    elif mom < 0:
        ss += 1
    if vt > 0.9:
        tc += 0.5
        if mom > 0:
            ls += 0.5
        elif mom < 0:
            ss += 0.5
    lc = (ls / tc) * 100
    sc = (ss / tc) * 100
    if lc >= min_confidence and lc > sc:
        d = "LONG"
        st = "STRONG" if lc >= 80 else "MEDIUM" if lc >= 65 else "WEAK"
        conf = lc
    elif sc >= min_confidence and sc > lc:
        d = "SHORT"
        st = "STRONG" if sc >= 80 else "MEDIUM" if sc >= 65 else "WEAK"
        conf = sc
    else:
        d = "NEUTRAL"
        st = "WEAK"
        conf = max(lc, sc)
    det = f"Osc: {osc['comp']:+.1f} | RSI: {osc['rsi']:.1f} | MACD: {osc['hist']:+.4f} | Stoch: {osc['stoch']:.1f} | Trend: {tr['trend']} ({tr['str']:.0f}%) | Vol: {vb['state']} | Mom: {mom:+.2f}%"
    ind = {'osc': osc['comp'], 'rsi': osc['rsi'], 'hist': osc['hist'], 'stoch': osc['stoch'], 'trend': tr['trend'], 'trend_str': tr['str'], 'align': tr['align'], 'bb_pb': vb['bb']['pb'], 'vol_state': vb['state'], 'mom': mom, 'vol_ratio': vt}
    return LuxAlgoSignal(symbol=symbol, direction=d, strength=st, entry_price=cp, timestamp=datetime.now(tz=timezone.utc).timestamp(), timeframe=timeframe, indicators=ind, details=det, confidence=conf)

def format_luxalgo_signal(sig):
    de = {"LONG": "\U0001f7e2", "SHORT": "\U0001f534", "NEUTRAL": "\u26aa"}.get(sig.direction, "\u26aa")
    se = {"STRONG": "\U0001f525", "MEDIUM": "\u2705", "WEAK": "\u26a0\ufe0f"}.get(sig.strength, "\u26aa")
    i = sig.indicators
    rs = "\U0001f7e2 Oversold" if i.get('rsi', 0) < 30 else "\U0001f534 Overbought" if i.get('rsi', 0) > 70 else "\u26aa Neutral"
    ms = "\U0001f4c8 Bullish" if i.get('hist', 0) > 0 else "\U0001f4c9 Bearish"
    ss2 = "\U0001f7e2 Oversold" if i.get('stoch', 0) < 20 else "\U0001f534 Overbought" if i.get('stoch', 0) > 80 else "\u26aa Neutral"
    te = "\U0001f7e2" if "BULL" in i.get('trend', '') else "\U0001f534" if "BEAR" in i.get('trend', '') else "\u26aa"
    ve = {"HIGH": "\U0001f534", "MEDIUM": "\U0001f7e1", "LOW": "\U0001f7e2"}.get(i.get('vol_state', 'MEDIUM'), "\U0001f7e1")
    md = "\U0001f4c8" if i.get('mom', 0) > 0 else "\U0001f4c9" if i.get('mom', 0) < 0 else "\u27a1\ufe0f"
    od = "\U0001f4c8" if i.get('osc', 0) > 0 else "\U0001f4c9" if i.get('osc', 0) < 0 else "\u27a1\ufe0f"
    lines = [
        f"{de} <b>LuxAlgo: {sig.symbol}</b> {se}",
        "\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501",
        f"Dir: <b>{sig.direction}</b> | Str: {sig.strength} ({sig.confidence:.0f}%)",
        f"Price: ${sig.entry_price:,.4f} | TF: {sig.timeframe}",
        "",
        f"{od} Osc: {i.get('osc', 0):+.1f}",
        f"RSI: {i.get('rsi', 0):.1f} {rs}",
        f"MACD: {i.get('hist', 0):+.4f} {ms}",
        f"Stoch: {i.get('stoch', 0):.1f} {ss2}",
        f"{te} Trend: {i.get('trend', 'N/A')} ({i.get('trend_str', 0):.0f}%)",
        ('✅ EMA Align' if i.get('align') else '❌ EMA Align'),
        f"{ve} Vol: {i.get('vol_state', 'N/A')} | BB%: {i.get('bb_pb', 0.5):.2f}",
        f"{md} Mom: {i.get('mom', 0):+.2f}% | Vol Ratio: {i.get('vol_ratio', 1):.2f}x",
        "",
        f"\U0001f4a1 {sig.details}",
        "\u26a0\ufe0f Not financial advice",
    ]
    return "\n".join(lines)

def format_luxalgo_batch(signals):
    if not signals:
        return "\U0001f4ca <b>LuxAlgo Signals</b>\n\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\n\n\u26aa No signals"
    lg = [s for s in signals if s.direction == "LONG"]
    sh = [s for s in signals if s.direction == "SHORT"]
    lines = [
        f"\U0001f4ca <b>LuxAlgo Signals</b>",
        f"\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501",
        f"\U0001f7e2 LONG: {len(lg)} | \U0001f534 SHORT: {len(sh)} | \u26aa NEUTRAL: {len(signals) - len(lg) - len(sh)}",
        "",
    ]
    if lg:
        lines.append("\U0001f7e2 <b>LONG:</b>")
        for s in sorted(lg, key=lambda x: x.confidence, reverse=True)[:5]:
            e = "\U0001f525" if s.strength == "STRONG" else "\u2705" if s.strength == "MEDIUM" else "\u26a0\ufe0f"
            lines.append(f"  {e} {s.symbol} \u2014 {s.confidence:.0f}% | ${s.entry_price:,.4f}")
        lines.append("")
    if sh:
        lines.append("\U0001f534 <b>SHORT:</b>")
        for s in sorted(sh, key=lambda x: x.confidence, reverse=True)[:5]:
            e = "\U0001f525" if s.strength == "STRONG" else "\u2705" if s.strength == "MEDIUM" else "\u26a0\ufe0f"
            lines.append(f"  {e} {s.symbol} \u2014 {s.confidence:.0f}% | ${s.entry_price:,.4f}")
        lines.append("")
    lines.append("\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501")
    lines.append("\U0001f4a1 RSI + MACD + Stochastic + Trend Filter")
    lines.append("\u26a0\ufe0f Not financial advice")
    return "\n".join(lines)
