#!/usr/bin/env python3
import pandas as pd, requests, os, time, logging, sys
sys.path.insert(0, "/root/CryptoBot")
from datetime import datetime
from dotenv import load_dotenv
try:
    from chart_utils import send_chart_signal
    CHARTS_ENABLED = True
except:
    CHARTS_ENABLED = False
load_dotenv('/root/CryptoBot/.env')
TOKEN = os.getenv('BOT_TOKEN')
CHAT = os.getenv('TELEGRAM_CHAT_ID')
LOG_FILE = '/root/CryptoBot/bb_scalper.log'
SYMBOLS = ["BTCUSDT","ETHUSDT","BNBUSDT","SOLUSDT","XRPUSDT","ADAUSDT","DOGEUSDT","AVAXUSDT","LINKUSDT","MATICUSDT"]
logging.basicConfig(filename=LOG_FILE, level=logging.INFO, format='%(asctime)s [%(levelname)s] %(message)s')
logger = logging.getLogger(__name__)
def get_candles(symbol, interval="5m", limit=50):
    url = f"https://fapi.binance.com/fapi/v1/klines"
    try:
        r = requests.get(url, params={"symbol": symbol, "interval": interval, "limit": limit}, timeout=10)
        return r.json() if r.status_code == 200 else None
    except: return None

def send_tg(text):
    if not TOKEN or not CHAT:
        print("❌ CRITICAL: Token or ChatID is missing!")
        return False
    try:
        url = f"https://api.telegram.org/bot{TOKEN}/sendMessage"
        r = requests.post(url, json={"chat_id": CHAT, "text": text, "parse_mode": "HTML"}, timeout=10)
        if r.status_code == 200:
            return True
        else:
            print(f"❌ Telegram API Error: {r.status_code} -> {r.text}")
            return False
    except Exception as e:
        print(f"❌ Connection Error: {e}")
        return False
def check_bb(symbol):
    candles = get_candles(symbol)
    if not candles: return
    df = pd.DataFrame(candles, columns=['t','o','h','l','c','v','ct','qav','nt','tbav','tqav','ignore'])
    df['c'] = pd.to_numeric(df['c'])
    df['MA'] = df['c'].rolling(20).mean()
    df['STD'] = df['c'].rolling(20).std()
    df['U'], df['L'] = df['MA'] + df['STD']*2, df['MA'] - df['STD']*2
    last, prev = df.iloc[-1], df.iloc[-2]
    sig = None
    if last['c'] <= last['L'] and prev['c'] > prev['L']:
        sig = {"d":"LONG", "e":last['c'], "s":last['L']*0.995, "t":last['MA'], "r":"Отскок от Lower BB"}
    elif last['c'] >= last['U'] and prev['c'] < prev['U']:
        sig = {"d":"SHORT", "e":last['c'], "s":last['U']*1.005, "t":last['MA'], "r":"Отскок от Upper BB"}
    
    if sig:
        # Формируем расширенное сообщение
        msg = (
            f"🟢 <b>BB SCALP: {symbol} {sig['d']}</b>\n"
            f"━━━━━━━━━━━━━━━━━━━━\n"
            f"📌 Вход: <b>{sig['e']:.4f}</b>\n"
            f"🛑 SL: {sig['s']:.4f}\n"
            f"🎯 TP: {sig['t']:.4f}\n"
            f"🔍 {sig['r']}\n"
            f"⏱️ {time.strftime('%H:%M:%S')} | 5m TF"
        )
        logger.info(f"Signal: {symbol} {sig['d']} @ {sig['e']:.4f}")
        
        # Отправляем с графиком если возможно
        if CHARTS_ENABLED:
            try:
                # Преобразуем свечи в формат для chart_utils (берем только нужные колонки)
                clean_candles = [[c[0], c[1], c[2], c[3], c[4], c[5]] for c in candles[-100:]]
                send_chart_signal(symbol, msg, clean_candles, sig['e'], sig['s'], sig['t'], None, None)
                logger.info(f"Chart sent for {symbol}")
            except Exception as e:
                logger.error(f"Chart error: {e}")
                send_tg(msg)  # Fallback на текст
        else:
            send_tg(msg)
if __name__ == "__main__":
    logger.info("🚀 BB Scalper started")
    send_tg("🟢 <b>BB Scalper Active</b>\nScanning: " + ", ".join(SYMBOLS[:5]) + "...")
    while True:
        for s in SYMBOLS:
            check_bb(s)
            time.sleep(3)
        time.sleep(57)
