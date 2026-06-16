import os, mplfinance as mpf, pandas as pd, requests, traceback
from matplotlib import use
use('Agg')  # Неблокирующий бэкенд для сервера

LOG_FILE = '/root/CryptoBot/bot.log'

def _log(msg):
    """Пишет лог прямо в файл, минуя stdout/stderr"""
    try:
        with open(LOG_FILE, 'a', encoding='utf-8') as f:
            f.write(f"[CHART] {msg}\n")
    except: pass

def _load_creds():
    """Читает токен и chat_id НАПРЯМУЮ из файла .env"""
    env_path = '/root/CryptoBot/.env'
    token = chat_id = None
    try:
        with open(env_path, 'r', encoding='utf-8') as f:
            for raw in f:
                line = raw.strip()
                if not line or line.startswith('#') or '=' not in line:
                    continue
                k, v = line.split('=', 1)
                k, v = k.strip(), v.strip().strip('"\'')
                if k == 'BOT_TOKEN' and not token:
                    token = v
                elif k in ('TELEGRAM_CHAT_ID', 'CHANNEL_ID') and not chat_id:
                    chat_id = v
    except Exception as e:
        _log(f"ERROR reading .env: {e}")
    return token, chat_id

def send_chart_signal(symbol, msg_text, candles, entry, sl, tp1, token, chat_id):
    """
    Генерирует график и отправляет в Telegram.
    token/chat_id игнорируются — читаются из .env напрямую.
    """
    # === Читаем креды сами ===
    token, chat_id = _load_creds()
    
    # Лог для отладки
    t_preview = (token[:12] + '...') if token and len(token) > 12 else 'NONE'
    _log(f"CALL {symbol}: token={t_preview}, chat={chat_id}")
    
    if not token or not chat_id:
        _log(f"FAIL {symbol}: NO CREDS")
        return False  # Пусть бот отправит текст как фоллбэк
    
    chart_path = f"/tmp/chart_{symbol.replace('USDT','')}.png"
    
    try:
        # === Подготовка данных ===
        if not candles or len(candles) < 10:
            raise ValueError("Too few candles")
        
        raw = candles[-100:] if len(candles) > 100 else candles
        
        # Binance формат: [time, open, high, low, close, volume, ...]
        if isinstance(raw[0], (list, tuple)) and len(raw[0]) >= 6:
            df = pd.DataFrame([row[:6] for row in raw], 
                            columns=['timestamp','open','high','low','close','volume'])
        else:
            df = pd.DataFrame(raw)
            if 'timestamp' not in df.columns and 'time' in df.columns:
                df.rename(columns={'time':'timestamp'}, inplace=True)
        
        # Конвертация времени
        if 'timestamp' in df.columns:
            df['timestamp'] = pd.to_datetime(df['timestamp'], unit='ms')
            df.set_index('timestamp', inplace=True)
        
        # Числовые колонки
        for col in ['open','high','low','close','volume']:
            if col in df.columns:
                df[col] = pd.to_numeric(df[col], errors='coerce')
        
        df.dropna(inplace=True)
        if len(df) < 10:
            raise ValueError("Not enough valid candles after cleaning")
        
        # === Рисуем график ===
        mpf.plot(df, type='candle', volume=True, style='charles',
                 title=f"{symbol} | Entry: {entry}", figratio=(10,6),
                 mav=(9,21), savefig=chart_path, block=False)
        
        # === Отправляем в Telegram ===
        url = f"https://api.telegram.org/bot{token}/sendPhoto"
        with open(chart_path, 'rb') as f:
            r = requests.post(
                url,
                data={'chat_id': chat_id, 'caption': msg_text, 'parse_mode': 'HTML'},
                files={'photo': f},
                timeout=30
            )
        r.raise_for_status()
        
        # Чистим файл
        if os.path.exists(chart_path):
            os.remove(chart_path)
        
        _log(f"OK {symbol}: Photo sent to {chat_id}")
        return True
        
    except Exception as e:
        _log(f"ERROR {symbol}: {e}")
        _log(f"TRACE: {traceback.format_exc()[:200]}")
        # Fallback: пусть бот отправит текст
        return False
