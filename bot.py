import MetaTrader5 as mt5
import pandas as pd
import json
import os
import time
import threading
import logging
import requests
import strategy

from collections import deque

class MemoryLogHandler(logging.Handler):
    def __init__(self, capacity=100):
        super().__init__()
        self.logs = deque(maxlen=capacity)

    def emit(self, record):
        try:
            msg = self.format(record)
            if "HTTP/1.1" in msg or "127.0.0.1" in msg or "GET /" in msg or "POST /" in msg:
                return
            self.logs.append(msg)
        except Exception:
            pass

memory_handler = MemoryLogHandler()
memory_handler.setFormatter(logging.Formatter('%(asctime)s - %(levelname)s - %(message)s'))
logging.getLogger().addHandler(memory_handler)

def get_recent_logs():
    return list(memory_handler.logs)

# Global variables
bot_running = False
bot_thread = None
last_processed_candles = {}

CONFIG_FILE = os.path.join(os.path.dirname(__file__), "config.json")
EXAMPLE_CONFIG_FILE = os.path.join(os.path.dirname(__file__), "config.example.json")
RESULTS_FILE = os.path.join(os.path.dirname(__file__), "latest_ai_analysis.json")

TIMEFRAME_MAP = {
    "M1": mt5.TIMEFRAME_M1,
    "M5": mt5.TIMEFRAME_M5,
    "M15": mt5.TIMEFRAME_M15,
    "M30": mt5.TIMEFRAME_M30,
    "H1": mt5.TIMEFRAME_H1
}

def load_config():
    if os.path.exists(CONFIG_FILE):
        try:
            with open(CONFIG_FILE, 'r') as f:
                return json.load(f)
        except Exception as e:
            logging.error(f"Error loading config: {e}")
            
    if os.path.exists(EXAMPLE_CONFIG_FILE):
        try:
            with open(EXAMPLE_CONFIG_FILE, 'r') as f:
                return json.load(f)
        except Exception as e:
            logging.error(f"Error loading example config: {e}")
            
    return {}

def save_config(config_data):
    try:
        with open(CONFIG_FILE, 'w') as f:
            json.dump(config_data, f, indent=2)
    except Exception as e:
        logging.error(f"Error saving config: {e}")

def load_latest_ai_results():
    if os.path.exists(RESULTS_FILE):
        try:
            with open(RESULTS_FILE, 'r') as f:
                return json.load(f)
        except Exception:
            pass
    return {}

def save_latest_ai_results(results):
    try:
        with open(RESULTS_FILE, 'w') as f:
            json.dump(results, f, indent=2)
    except Exception as e:
        logging.error(f"Error saving results: {e}")

def initialize_mt5():
    """
    Initializes connection to the MetaTrader 5 terminal.
    """
    logging.info("Initializing MetaTrader 5...")
    paths_to_try = [
        None,
        "C:/Program Files/MetaTrader 5/terminal64.exe"
    ]
    
    success = False
    for path in paths_to_try:
        try:
            if path:
                if mt5.initialize(path=path):
                    success = True
                    break
            else:
                if mt5.initialize():
                    success = True
                    break
        except Exception as e:
            logging.warning(f"Failed to initialize with path {path}: {e}")

    if not success:
        logging.error(f"MT5 initialization failed. Error code: {mt5.last_error()}")
        return False
    
    terminal_info = mt5.terminal_info()
    if terminal_info is not None:
        logging.info(f"Connected to MT5 terminal: {terminal_info.company} - {terminal_info.name}")
    return True

def get_filling_type(symbol_info):
    filling_mode = symbol_info.filling_mode
    if filling_mode & 1:  # FOK bitmask
        return mt5.ORDER_FILLING_FOK
    elif filling_mode & 2:  # IOC bitmask
        return mt5.ORDER_FILLING_IOC
    return mt5.ORDER_FILLING_RETURN

def get_historical_data(symbol, mt5_timeframe, count=100):
    rates = mt5.copy_rates_from_pos(symbol, mt5_timeframe, 0, count)
    if rates is None or len(rates) == 0:
        return None
    df = pd.DataFrame(rates)
    df['time'] = pd.to_datetime(df['time'], unit='s')
    return df

def get_gemini_market_analysis(symbol, timeframe_str, api_key, config_data):
    """
    Asks Gemini to analyze technical indicator summary and news data.
    """
    tick = mt5.symbol_info_tick(symbol)
    if tick is None:
        return {"status": "error", "message": f"Gagal mengambil harga tick {symbol}."}

    mt5_tf = TIMEFRAME_MAP.get(timeframe_str, mt5.TIMEFRAME_M15)
    df = get_historical_data(symbol, mt5_tf, count=60)
    if df is None or len(df) < 20:
        return {"status": "error", "message": f"Data historis {symbol} tidak cukup."}

    df = strategy.calculate_indicators(
        df, 
        config_data.get("ema_fast", 9), 
        config_data.get("ema_slow", 21), 
        config_data.get("rsi_period", 14)
    )

    curr_row = df.iloc[-1]
    
    # Summarize last 10 candles
    candles_summary = []
    for _, row in df.tail(10).iterrows():
        candles_summary.append(
            f"Time: {row['time'].strftime('%Y-%m-%d %H:%M')}, O: {row['open']:.5f}, H: {row['high']:.5f}, L: {row['low']:.5f}, C: {row['close']:.5f}, Vol: {row['tick_volume']}"
        )
    candles_summary_str = "\n".join(candles_summary)

    prompt = f"""
    Anda adalah analis trading Forex profesional yang sangat cerdas.
    Tolong analisis pasangan mata uang {symbol} pada timeframe {timeframe_str} berdasarkan data harga dan indikator teknis berikut:
    
    - Harga saat ini: Bid={tick.bid:.5f}, Ask={tick.ask:.5f}
    - Candle Terakhir (OHLC): Open={curr_row['open']:.5f}, High={curr_row['high']:.5f}, Low={curr_row['low']:.5f}, Close={curr_row['close']:.5f}
    - EMA Fast ({config_data.get("ema_fast", 9)}): {curr_row['ema_fast']:.5f}
    - EMA Slow ({config_data.get("ema_slow", 21)}): {curr_row['ema_slow']:.5f}
    - RSI ({config_data.get("rsi_period", 14)}): {curr_row['rsi']:.2f}
    - Tren EMA: {'Bullish (Fast > Slow)' if curr_row['ema_fast'] > curr_row['ema_slow'] else 'Bearish (Fast < Slow)'}
    
    Analisis data historis 10 lilin terakhir (OHLCV):
    {candles_summary_str}
    
    Tolong berikan analisis pasar mendalam, tentukan area Support (S) dan Resistance (R), evaluasi kekuatan tren, lalu berikan rekomendasi keputusan (BUY, SELL, atau HOLD) beserta skor kepercayaan dalam persen (0-100%).
    
    Anda HARUS membalas HANYA dalam format JSON dengan struktur persis seperti di bawah ini tanpa markdown tambahan (seperti ```json):
    PENTING: Jangan gunakan tanda kutip dua (") di dalam teks "analysis" Anda. Gunakan tanda kutip tunggal (') jika diperlukan agar format JSON tidak rusak.
    {{
      "recommendation": "BUY" atau "SELL" atau "HOLD",
      "confidence": nilai integer antara 0 hingga 100,
      "support": nilai float batas support,
      "resistance": nilai float batas resistance,
      "analysis": "Laporan analisis pasar lengkap Anda dalam Bahasa Indonesia. Gunakan tag HTML seperti <h3>, <p>, <ul>, dan <li> untuk membuat teks rapi."
    }}
    """

    url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-flash-latest:generateContent?key={api_key}"
    headers = {"Content-Type": "application/json"}
    payload = {
        "contents": [{
            "parts": [{
                "text": prompt
            }]
        }],
        "generationConfig": {
            "responseMimeType": "application/json"
        }
    }
    
    response = requests.post(url, headers=headers, json=payload, timeout=20)
    if response.status_code != 200:
        return {"status": "error", "message": f"Gemini API HTTP {response.status_code}"}
        
    response_data = response.json()
    ai_text = response_data['candidates'][0]['content']['parts'][0]['text']
    ai_json = json.loads(ai_text)
    
    return {
        "status": "success",
        "recommendation": ai_json.get("recommendation", "HOLD").upper(),
        "confidence": int(ai_json.get("confidence", 50)),
        "support": float(ai_json.get("support", tick.bid)),
        "resistance": float(ai_json.get("resistance", tick.ask)),
        "analysis": ai_json.get("analysis", "Analisis berhasil diselesaikan.")
    }

def get_groq_market_analysis(symbol, timeframe_str, groq_api_key, config_data):
    """
    Asks Groq (Llama 3.1 70B) to analyze technical indicators and candle data.
    """
    tick = mt5.symbol_info_tick(symbol)
    if tick is None:
        return {"status": "error", "message": f"Gagal mengambil harga tick {symbol}."}

    mt5_tf = TIMEFRAME_MAP.get(timeframe_str, mt5.TIMEFRAME_M15)
    df = get_historical_data(symbol, mt5_tf, count=60)
    if df is None or len(df) < 20:
        return {"status": "error", "message": f"Data historis {symbol} tidak cukup."}

    df = strategy.calculate_indicators(
        df, 
        config_data.get("ema_fast", 9), 
        config_data.get("ema_slow", 21), 
        config_data.get("rsi_period", 14)
    )

    curr_row = df.iloc[-1]
    
    # Summarize last 10 candles
    candles_summary = []
    for _, row in df.tail(10).iterrows():
        candles_summary.append(
            f"Time: {row['time'].strftime('%Y-%m-%d %H:%M')}, O: {row['open']:.5f}, H: {row['high']:.5f}, L: {row['low']:.5f}, C: {row['close']:.5f}, Vol: {row['tick_volume']}"
        )
    candles_summary_str = "\n".join(candles_summary)

    prompt = f"""
    Anda adalah analis trading Forex profesional yang sangat cerdas.
    Tolong analisis pasangan mata uang {symbol} pada timeframe {timeframe_str} berdasarkan data harga dan indikator teknis berikut:
    
    - Harga saat ini: Bid={tick.bid:.5f}, Ask={tick.ask:.5f}
    - Candle Terakhir (OHLC): Open={curr_row['open']:.5f}, High={curr_row['high']:.5f}, Low={curr_row['low']:.5f}, Close={curr_row['close']:.5f}
    - EMA Fast ({config_data.get("ema_fast", 9)}): {curr_row['ema_fast']:.5f}
    - EMA Slow ({config_data.get("ema_slow", 21)}): {curr_row['ema_slow']:.5f}
    - RSI ({config_data.get("rsi_period", 14)}): {curr_row['rsi']:.2f}
    - Tren EMA: {'Bullish (Fast > Slow)' if curr_row['ema_fast'] > curr_row['ema_slow'] else 'Bearish (Fast < Slow)'}
    
    Analisis data historis 10 lilin terakhir (OHLCV):
    {candles_summary_str}
    
    Tolong berikan analisis pasar mendalam, tentukan area Support (S) dan Resistance (R), evaluasi kekuatan tren, lalu berikan rekomendasi keputusan (BUY, SELL, atau HOLD) beserta skor kepercayaan dalam persen (0-100%).
    
    Anda HARUS membalas HANYA dalam format JSON dengan struktur persis seperti di bawah ini:
    PENTING: Jangan gunakan tanda kutip dua (") di dalam teks "analysis" Anda. Gunakan tanda kutip tunggal (') jika diperlukan agar format JSON tidak rusak.
    {{
      "recommendation": "BUY" atau "SELL" atau "HOLD",
      "confidence": nilai integer antara 0 hingga 100,
      "support": nilai float batas support,
      "resistance": nilai float batas resistance,
      "analysis": "Laporan analisis pasar lengkap Anda dalam Bahasa Indonesia. Gunakan tag HTML seperti <h3>, <p>, <ul>, dan <li> untuk membuat teks rapi."
    }}
    """

    url = "https://api.groq.com/openai/v1/chat/completions"
    headers = {
        "Authorization": f"Bearer {groq_api_key}",
        "Content-Type": "application/json"
    }
    payload = {
        "model": "llama-3.3-70b-versatile",
        "messages": [
            {
                "role": "user",
                "content": prompt
            }
        ],
        "response_format": {
            "type": "json_object"
        },
        "temperature": 0.2
    }
    
    try:
        response = requests.post(url, headers=headers, json=payload, timeout=20)
        if response.status_code != 200:
            # Try fallback model on Groq
            payload["model"] = "llama-3.1-8b-instant"
            response = requests.post(url, headers=headers, json=payload, timeout=20)
            if response.status_code != 200:
                return {"status": "error", "message": f"Groq API HTTP {response.status_code}"}
                
        response_data = response.json()
        ai_text = response_data['choices'][0]['message']['content']
        ai_json = json.loads(ai_text)
        
        return {
            "status": "success",
            "recommendation": ai_json.get("recommendation", "HOLD").upper(),
            "confidence": int(ai_json.get("confidence", 50)),
            "support": float(ai_json.get("support", tick.bid)),
            "resistance": float(ai_json.get("resistance", tick.ask)),
            "analysis": ai_json.get("analysis", "Analisis Groq berhasil diselesaikan.")
        }
    except Exception as e:
        return {"status": "error", "message": f"Groq Exception: {e}"}

def has_same_direction_position(symbol, order_type, magic_number):
    positions = mt5.positions_get(symbol=symbol, magic=magic_number)
    if not positions:
        return False, None
        
    same_type = mt5.POSITION_TYPE_BUY if order_type == mt5.ORDER_TYPE_BUY else mt5.POSITION_TYPE_SELL
    for pos in positions:
        if pos.type == same_type:
            return True, pos.ticket
    return False, None

def execute_order(symbol, order_type, lot_size, sl_pips, tp_pips, magic_number):
    """
    Executes Buy/Sell deal orders in MetaTrader 5 terminal.
    """
    tick = mt5.symbol_info_tick(symbol)
    symbol_info = mt5.symbol_info(symbol)
    
    if tick is None or symbol_info is None:
        logging.error(f"Failed to get price ticks for order execution on {symbol}.")
        return False
        
    # Close existing opposite position
    close_opposite_positions(symbol, order_type, magic_number)
    
    # Prevent duplicate positions in the same direction
    already_has_pos, existing_ticket = has_same_direction_position(symbol, order_type, magic_number)
    if already_has_pos:
        type_str = "BUY" if order_type == mt5.ORDER_TYPE_BUY else "SELL"
        logging.info(f"Posisi {type_str} untuk {symbol} sudah terbuka (Ticket: {existing_ticket}). Melewati eksekusi order ganda.")
        return False
        
    point = symbol_info.point
    digits = symbol_info.digits
    
    # Calculate SL and TP
    if order_type == mt5.ORDER_TYPE_BUY:
        price = tick.ask
        sl = price - (sl_pips * 10 * point) if sl_pips > 0 else 0.0
        tp = price + (tp_pips * 10 * point) if tp_pips > 0 else 0.0
    else:
        price = tick.bid
        sl = price + (sl_pips * 10 * point) if sl_pips > 0 else 0.0
        tp = price - (tp_pips * 10 * point) if tp_pips > 0 else 0.0
        
    request = {
        "action": mt5.TRADE_ACTION_DEAL,
        "symbol": symbol,
        "volume": lot_size,
        "type": order_type,
        "price": price,
        "sl": round(sl, digits),
        "tp": round(tp, digits),
        "deviation": 20,
        "magic": magic_number,
        "comment": "AI-ML Combined Order",
        "type_time": mt5.ORDER_TIME_GTC,
        "type_filling": get_filling_type(symbol_info),
    }
    
    result = mt5.order_send(request)
    if result.retcode != mt5.TRADE_RETCODE_DONE:
        logging.error(f"Order failed for {symbol}: retcode={result.retcode}, error={mt5.last_error()}")
        return False
        
    logging.info(f"Successfully placed order {request['comment']} on {symbol}. Retcode: {result.retcode}")
    return True

def close_opposite_positions(symbol, new_order_type, magic_number):
    positions = mt5.positions_get(symbol=symbol, magic=magic_number)
    if not positions:
        return
        
    opposite_type = mt5.POSITION_TYPE_SELL if new_order_type == mt5.ORDER_TYPE_BUY else mt5.POSITION_TYPE_BUY
    for pos in positions:
        if pos.type == opposite_type:
            logging.info(f"Closing opposite position {pos.ticket} on {symbol} before opening new one.")
            close_request = {
                "action": mt5.TRADE_ACTION_DEAL,
                "symbol": symbol,
                "volume": pos.volume,
                "type": mt5.ORDER_TYPE_SELL if pos.type == mt5.POSITION_TYPE_BUY else mt5.ORDER_TYPE_BUY,
                "position": pos.ticket,
                "price": mt5.symbol_info_tick(symbol).bid if pos.type == mt5.POSITION_TYPE_BUY else mt5.symbol_info_tick(symbol).ask,
                "deviation": 20,
                "magic": magic_number,
                "comment": "Close opposite trend",
                "type_time": mt5.ORDER_TIME_GTC,
                "type_filling": get_filling_type(mt5.symbol_info(symbol)),
            }
            res = mt5.order_send(close_request)
            if res.retcode != mt5.TRADE_RETCODE_DONE:
                logging.error(f"Failed to close position {pos.ticket}: retcode={res.retcode}")

def run_bot_cycle(symbol, timeframe_str, lot_size, sl_pips, tp_pips, magic_number, config_data):
    """
    Executes a single cycle for a currency pair.
    Fetches Gemini AI and ML predictions, and performs double-filter execution.
    """
    global last_processed_candles
    
    symbol_info = mt5.symbol_info(symbol)
    if symbol_info is None:
        mt5.symbol_select(symbol, True)
        symbol_info = mt5.symbol_info(symbol)
        
    if symbol_info is None:
        logging.error(f"Symbol {symbol} not found.")
        return
        
    if not symbol_info.visible:
        if not mt5.symbol_select(symbol, True):
            logging.error(f"Failed to select symbol {symbol}.")
            return

    mt5_tf = TIMEFRAME_MAP.get(timeframe_str, mt5.TIMEFRAME_M15)
    df = get_historical_data(symbol, mt5_tf, count=60)
    if df is None or len(df) == 0:
        logging.error(f"No historical rates available for {symbol}.")
        return

    # Check if a new candle has closed
    latest_candle_time = df.iloc[-1]['time'].strftime("%Y-%m-%d %H:%M:%S")
    
    is_new_candle = False
    if symbol not in last_processed_candles:
        last_processed_candles[symbol] = latest_candle_time
        logging.info(f"AI-ML Combined - Initializing tracking for {symbol} at candle {latest_candle_time}. Waiting for next close.")
    elif latest_candle_time > last_processed_candles[symbol]:
        last_processed_candles[symbol] = latest_candle_time
        is_new_candle = True
        logging.info(f"AI-ML Combined - New candle closed for {symbol} at {latest_candle_time}. Running Double-Confirmation...")
    else:
        logging.info(f"AI Strategy - {symbol} candle {latest_candle_time} is still forming. Waiting for next close...")

    if is_new_candle:
        api_key = config_data.get("gemini_api_key", "").strip()
        groq_api_key = config_data.get("groq_api_key", "").strip()
        
        if not api_key and not groq_api_key:
            logging.error(f"Both Gemini and Groq API Keys are missing. Skipping cycle for {symbol}.")
            return

        ai_res = {"status": "error", "message": "No API key configured."}
        
        if api_key:
            logging.info(f"Running Gemini AI Market Analysis for {symbol} on {timeframe_str}...")
            ai_res = get_gemini_market_analysis(symbol, timeframe_str, api_key, config_data)
            
        if ai_res["status"] != "success" and groq_api_key:
            logging.warning(f"Gemini API analysis failed ({ai_res.get('message', 'rate limit or network error')}). Falling back to Groq API...")
            ai_res = get_groq_market_analysis(symbol, timeframe_str, groq_api_key, config_data)
            
        if ai_res["status"] != "success":
            logging.error(f"AI Analysis engines failed for {symbol}: {ai_res.get('message')}")
            return
            
        ai_rec = ai_res["recommendation"]
        ai_conf = ai_res["confidence"]
        
        # 2. Fetch ML Predictor prediction (Opsi 2)
        logging.info(f"Running ML Predictor logic for {symbol}...")
        ml_res = strategy.get_ml_prediction(df, symbol, timeframe_str)
        ml_pred = ml_res["prediction"]
        ml_prob = ml_res["probability"]
        
        logging.info(f"Results for {symbol}: AI={ai_rec} (Conf={ai_conf}%), ML={ml_pred} (Prob={ml_prob*100:.2f}%)")
        
        # Save results persistently
        latest_results = load_latest_ai_results()
        latest_results[symbol] = {
            "ai_recommendation": ai_rec,
            "ai_confidence": ai_conf,
            "ml_prediction": ml_pred,
            "ml_probability": round(ml_prob * 100, 2),
            "support": ai_res["support"],
            "resistance": ai_res["resistance"],
            "analysis": ai_res["analysis"],
            "timestamp": time.strftime("%Y-%m-%d %H:%M:%S")
        }
        save_latest_ai_results(latest_results)
        
        # Double Confirmation Filter
        min_conf = config_data.get("min_confidence", 70)
        min_prob = config_data.get("min_probability", 51) / 100.0
        
        execute_buy = (ai_rec == "BUY" and ai_conf >= min_conf) and (ml_pred == "UP" and ml_prob >= min_prob)
        execute_sell = (ai_rec == "SELL" and ai_conf >= min_conf) and (ml_pred == "DOWN" and ml_prob >= min_prob)
        
        if execute_buy:
            logging.info(f"✅ Double-Confirmation BUY Triggered for {symbol}!")
            execute_order(symbol, mt5.ORDER_TYPE_BUY, lot_size, sl_pips, tp_pips, magic_number)
        elif execute_sell:
            logging.info(f"✅ Double-Confirmation SELL Triggered for {symbol}!")
            execute_order(symbol, mt5.ORDER_TYPE_SELL, lot_size, sl_pips, tp_pips, magic_number)
        else:
            logging.info(f"⏸️ Combined signals did not align or satisfy confidence criteria. No trade executed for {symbol}.")
    else:
        # Candle is still forming
        pass

def start_bot():
    """
    Main loop executing bot cycle in background.
    """
    global bot_running, bot_thread
    if bot_running:
        logging.info("Bot is already running.")
        return
        
    if not initialize_mt5():
        return
        
    bot_running = True
    logging.info("Bot execution started successfully.")
    
    def bot_loop():
        global bot_running
        try:
            while bot_running:
                config_data = load_config()
                if not config_data:
                    time.sleep(5)
                    continue
                    
                symbols = config_data.get("symbols", ["EURUSD"])
                timeframe_str = config_data.get("timeframe", "M15")
                lot_size = config_data.get("lot_size", 0.01)
                sl_pips = config_data.get("sl_pips", 15.0)
                tp_pips = config_data.get("tp_pips", 30.0)
                magic_number = config_data.get("magic_number", 20260803)
                interval = config_data.get("loop_interval_seconds", 10)
                
                for symbol in symbols:
                    if not bot_running:
                        break
                    logging.info(f"--- Processing {symbol} ---")
                    try:
                        run_bot_cycle(symbol, timeframe_str, lot_size, sl_pips, tp_pips, magic_number, config_data)
                    except Exception as e:
                        logging.error(f"Error in cycle for {symbol}: {e}")
                        
                for _ in range(int(interval)):
                    if not bot_running:
                        break
                    time.sleep(1)
        except Exception as e:
            logging.error(f"Error in main bot loop: {e}")
        finally:
            bot_running = False
            # We do not call mt5.shutdown() globally to prevent breaking other request threads
            logging.info("Bot background thread execution stopped.")
            
    bot_thread = threading.Thread(target=bot_loop, name="CombinedTradingBotThread", daemon=True)
    bot_thread.start()

def stop_bot():
    global bot_running
    if bot_running:
        bot_running = False
        logging.info("Stop request sent to bot thread.")
