from flask import Flask, render_template, jsonify, request
import MetaTrader5 as mt5
import os
import json
import logging
import time
import bot
import strategy

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logging.getLogger('werkzeug').setLevel(logging.ERROR)

app = Flask(__name__)

def read_config():
    return bot.load_config()

def write_config(config_data):
    bot.save_config(config_data)

@app.route("/")
def index():
    config_data = read_config()
    return render_template("index.html", config=config_data)

@app.route("/api/status", methods=["GET"])
def api_status():
    # Make safe thread-local initialization
    try:
        mt5_connected = mt5.initialize()
    except Exception:
        mt5_connected = False
        
    status = {
        "bot_running": bot.bot_running,
        "mt5_connected": mt5_connected,
        "login": "-",
        "company": "MT5 Demo",
        "balance": 0.0,
        "equity": 0.0,
        "floating_profit": 0.0,
        "positions": []
    }
    
    if mt5_connected:
        try:
            account_info = mt5.account_info()
            if account_info is not None:
                status["login"] = str(account_info.login)
                status["company"] = account_info.company
                status["balance"] = account_info.balance
                status["equity"] = account_info.equity
                status["floating_profit"] = account_info.equity - account_info.balance
                
            config_data = read_config()
            magic = config_data.get("magic_number", 20260803)
            
            positions = mt5.positions_get(magic=magic)
            if positions:
                for p in positions:
                    status["positions"].append({
                        "ticket": p.ticket,
                        "symbol": p.symbol,
                        "type": "BUY" if p.type == mt5.POSITION_TYPE_BUY else "SELL",
                        "volume": p.volume,
                        "price_open": p.price_open,
                        "price_current": p.price_current,
                        "sl": p.sl,
                        "tp": p.tp,
                        "profit": p.profit
                    })
        except Exception as e:
            logging.error(f"Error reading account/positions: {e}")
            
    return jsonify(status)

@app.route("/api/start", methods=["POST"])
def api_start():
    try:
        bot.start_bot()
        return jsonify({"status": "success", "message": "Bot trading gabungan AI-ML diaktifkan."})
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 500

@app.route("/api/stop", methods=["POST"])
def api_stop():
    try:
        bot.stop_bot()
        return jsonify({"status": "success", "message": "Bot trading gabungan AI-ML dihentikan."})
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 500

@app.route("/api/config", methods=["POST"])
def api_save_config():
    try:
        new_config = request.json
        current_config = read_config()
        
        if "symbols" in new_config:
            if isinstance(new_config["symbols"], str):
                sym_list = [s.strip().upper() for s in new_config["symbols"].split(",") if s.strip()]
                if sym_list:
                    current_config["symbols"] = sym_list
            elif isinstance(new_config["symbols"], list):
                current_config["symbols"] = new_config["symbols"]
                
        if "timeframe" in new_config:
            current_config["timeframe"] = str(new_config["timeframe"]).strip().upper()
            
        if "strategy_mode" in new_config:
            current_config["strategy_mode"] = str(new_config["strategy_mode"]).strip()
            
        for key in ["lot_size", "sl_pips", "tp_pips", "rsi_overbought", "rsi_oversold"]:
            if key in new_config:
                current_config[key] = float(new_config[key])
                
        for key in ["magic_number", "ema_fast", "ema_slow", "rsi_period", "loop_interval_seconds", "min_confidence", "min_probability"]:
            if key in new_config:
                current_config[key] = int(new_config[key])
                
        if "gemini_api_key" in new_config:
            current_config["gemini_api_key"] = new_config["gemini_api_key"].strip()
        if "groq_api_key" in new_config:
            current_config["groq_api_key"] = new_config["groq_api_key"].strip()
            
        write_config(current_config)
        return jsonify({"status": "success", "message": "Konfigurasi parameter berhasil diperbarui."})
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 500

@app.route("/api/latest-ai-analysis", methods=["GET"])
def api_latest_ai_analysis():
    results = bot.load_latest_ai_results()
    return jsonify(results)

@app.route("/api/logs", methods=["GET"])
def api_logs():
    logs = bot.get_recent_logs()
    return jsonify({"logs": logs})

@app.route("/api/ai-analysis-all", methods=["POST"])
def api_ai_analysis_all():
    config_data = read_config()
    api_key = config_data.get("gemini_api_key", "").strip()
    groq_api_key = config_data.get("groq_api_key", "").strip()
    if not api_key and not groq_api_key:
        return jsonify({"status": "error", "message": "Harap setel minimal satu API Key (Gemini atau Groq)."}), 400
        
    symbols = config_data.get("symbols", [])
    timeframe = config_data.get("timeframe", "M15")
    
    try:
        if not mt5.initialize():
            return jsonify({"status": "error", "message": "Gagal terhubung ke terminal MT5."}), 500
            
        latest_results = bot.load_latest_ai_results()
        
        from concurrent.futures import ThreadPoolExecutor
        
        def analyze_symbol(item):
            index, symbol = item
            if index > 0:
                time.sleep(index * 3.0) # Stagger requests
                
            mt5.initialize()
            try:
                ai_res = {"status": "error", "message": "No API key configured."}
                if api_key:
                    logging.info(f"Combined Bulk - Requesting Gemini AI for {symbol}...")
                    ai_res = bot.get_gemini_market_analysis(symbol, timeframe, api_key, config_data)
                    
                if ai_res["status"] != "success" and groq_api_key:
                    logging.info(f"Combined Bulk - Gemini failed or limit reached. Requesting Groq AI fallback for {symbol}...")
                    ai_res = bot.get_groq_market_analysis(symbol, timeframe, groq_api_key, config_data)
                
                mt5_tf = bot.TIMEFRAME_MAP.get(timeframe, mt5.TIMEFRAME_M15)
                df = bot.get_historical_data(symbol, mt5_tf, count=60)
                
                logging.info(f"Combined Bulk - Requesting ML prediction for {symbol}...")
                ml_res = strategy.get_ml_prediction(df, symbol, timeframe)
                
                return symbol, ai_res, ml_res
            finally:
                pass
                
        with ThreadPoolExecutor(max_workers=len(symbols)) as executor:
            results = list(executor.map(analyze_symbol, enumerate(symbols)))
            
        for symbol, ai_res, ml_res in results:
            latest_results[symbol] = {
                "ai_recommendation": ai_res["recommendation"] if ai_res["status"] == "success" else "ERROR",
                "ai_confidence": ai_res["confidence"] if ai_res["status"] == "success" else 0,
                "ml_prediction": ml_res["prediction"] if "prediction" in ml_res else "ERROR",
                "ml_probability": round(ml_res["probability"] * 100, 2) if "probability" in ml_res else 0,
                "support": ai_res["support"] if ai_res["status"] == "success" else 0.0,
                "resistance": ai_res["resistance"] if ai_res["status"] == "success" else 0.0,
                "analysis": ai_res["analysis"] if ai_res["status"] == "success" else f"Error: {ai_res.get('message', 'Unknown Error')}",
                "timestamp": time.strftime("%Y-%m-%d %H:%M:%S")
            }
                
        bot.save_latest_ai_results(latest_results)
        return jsonify({"status": "success", "message": "Analisis gabungan AI-ML selesai."})
    except Exception as e:
        logging.error(f"Error in combined bulk analysis: {e}")
        return jsonify({"status": "error", "message": str(e)}), 500

if __name__ == "__main__":
    os.makedirs(os.path.join(os.path.dirname(__file__), "templates"), exist_ok=True)
    os.makedirs(os.path.join(os.path.dirname(__file__), "static", "css"), exist_ok=True)
    os.makedirs(os.path.join(os.path.dirname(__file__), "static", "js"), exist_ok=True)
    app.run(host="127.0.0.1", port=5003, debug=True, use_reloader=False)
