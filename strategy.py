import pandas as pd
import numpy as np
import os
import joblib
import logging

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')

def calculate_indicators(df, ema_fast=9, ema_slow=21, rsi_period=14):
    """
    Standard indicators used for technical analysis.
    """
    df = df.copy()
    df['ema_fast'] = df['close'].ewm(span=ema_fast, adjust=False).mean()
    df['ema_slow'] = df['close'].ewm(span=ema_slow, adjust=False).mean()
    
    # RSI
    delta = df['close'].diff()
    gain = (delta.where(delta > 0, 0)).copy()
    loss = (-delta.where(delta < 0, 0)).copy()
    avg_gain = gain.rolling(window=rsi_period).mean()
    avg_loss = loss.rolling(window=rsi_period).mean()
    rs = avg_gain / (avg_loss + 1e-10)
    df['rsi'] = 100 - (100 / (1 + rs))
    
    return df

def calculate_rsi(series, period=14):
    """
    Wilder's RSI used for ML feature extraction.
    """
    delta = series.diff()
    gain = (delta.where(delta > 0, 0)).copy()
    loss = (-delta.where(delta < 0, 0)).copy()
    avg_gain = gain.ewm(alpha=1/period, adjust=False).mean()
    avg_loss = loss.ewm(alpha=1/period, adjust=False).mean()
    rs = avg_gain / (avg_loss + 1e-10)
    return 100 - (100 / (1 + rs))

def prepare_ml_features(df):
    """
    Computes indicators & shift lags matching train_model.py.
    """
    df = df.copy()
    
    df['ema_9'] = df['close'].ewm(span=9, adjust=False).mean()
    df['ema_21'] = df['close'].ewm(span=21, adjust=False).mean()
    df['ema_diff'] = df['ema_9'] - df['ema_21']
    
    df['rsi_14'] = calculate_rsi(df['close'], period=14)
    
    ema_12 = df['close'].ewm(span=12, adjust=False).mean()
    ema_26 = df['close'].ewm(span=26, adjust=False).mean()
    df['macd'] = ema_12 - ema_26
    df['macd_signal'] = df['macd'].ewm(span=9, adjust=False).mean()
    df['macd_diff'] = df['macd'] - df['macd_signal']
    
    df['pct_change'] = df['close'].pct_change()
    
    for lag in [1, 2, 3]:
        df[f'close_change_lag_{lag}'] = df['pct_change'].shift(lag)
        df[f'rsi_lag_{lag}'] = df['rsi_14'].shift(lag)
        df[f'macd_diff_lag_{lag}'] = df['macd_diff'].shift(lag)
        df[f'volume_lag_{lag}'] = df['tick_volume'].shift(lag)
        
    df = df.dropna()
    return df

def get_ml_prediction(df, symbol, timeframe_str):
    """
    Loads trained ML model from sibling folder and predicts next candle close direction.
    """
    model_path = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "Trading_ML_Predictor", "trained_model.joblib"))
    if not os.path.exists(model_path):
        logging.warning(f"Model ML tidak ditemukan di: {model_path}. Menggunakan default NEUTRAL.")
        return {"prediction": "HOLD", "probability": 0.5}
        
    try:
        model_data = joblib.load(model_path)
        
        # Calculate features on candle data
        df_feat = prepare_ml_features(df)
        if len(df_feat) == 0:
            return {"prediction": "HOLD", "probability": 0.5}
            
        latest_features = df_feat.iloc[[-1]]
        X_live = latest_features[model_data["features"]]
        
        model = model_data["model"]
        prediction = model.predict(X_live)[0]
        
        prob = 0.5
        try:
            probabilities = model.predict_proba(X_live)[0]
            prob = probabilities[prediction]
        except Exception:
            pass
            
        pred_label = "UP" if prediction == 1 else "DOWN"
        return {
            "prediction": pred_label,
            "probability": float(prob)
        }
    except Exception as e:
        logging.error(f"Error executing ML prediction: {e}")
        return {"prediction": "HOLD", "probability": 0.5}
