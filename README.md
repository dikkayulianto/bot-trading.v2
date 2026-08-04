# 🚀 Autonomous Forex Trading Bot v2.0 (AI + ML Double-Confirmation)

![Python](https://img.shields.io/badge/Python-3.10%2B-blue.svg)
![Flask](https://img.shields.io/badge/Flask-Web%20Dashboard-green.svg)
![MetaTrader 5](https://img.shields.io/badge/MetaTrader%205-Automated%20Execution-orange.svg)
![AI Models](https://img.shields.io/badge/AI%20Engines-Gemini%201.5%20%7C%20Groq%20Llama%203.3-purple.svg)
![Machine Learning](https://img.shields.io/badge/ML-RandomForest%20%7C%20XGBoost-yellow.svg)

System Trading Forex Otomatis generasi terbaru yang menggabungkan **Analisis Fundamental/Teknikal Berbasis LLM Artificial Intelligence (Google Gemini & Groq Llama 3.3 70B)** dengan **Prediksi Arah Trend Machine Learning (RandomForest / XGBoost)** melalui sistem konfirmasi ganda (*Double-Confirmation Filter*) untuk eksekusi deal otomatis di MetaTrader 5 (MT5).

---

## 🌟 Fitur Utama (Key Features)

1. **Double-Confirmation Trading Filter**:
   - Bot **hanya akan mengeksekusi order BUY/SELL di MetaTrader 5** jika rekomendasi AI (`BUY`/`SELL`) **DAN** prediksi Machine Learning (`UP`/`DOWN`) saling mengonfirmasi dengan tingkat kepercayaan tinggi.
   - Melindungi modal akun dari sinyal palsu (*fakeout*) dan volatilitas pasar tak terduga.

2. **Multi-AI Engine Backup System (Gemini + Groq Fallback)**:
   - Menggunakan **Google Gemini 1.5 Flash** sebagai analis utama.
   - Jika Gemini mengalami batas kuota (HTTP 429 Rate Limit), sistem secara otomatis mengalihkan analisis ke **Groq API (Llama 3.3 70B Versatile)** tanpa menghentikan siklus trading.

3. **Multi-Pair Candlestick Grid Dashboard (2x2 Layout)**:
   - Panel chart bagian atas menampilkan 4 mata uang sekaligus secara real-time (`EURUSD`, `GBPUSD`, `USDJPY`, `AUDUSD`) menggunakan widget TradingView Candlestick.

4. **Collapsible Sidebar Layout**:
   - Sidebar kiri tempat pengaturan parameter dan statistik akun MT5 dapat di-minimize/collapse agar area chart dan ringkasan sinyal dapat mengembang 100% (*full-width*).

5. **Filtered Real-Time Terminal Logs**:
   - Konsol log aktivitas pada dashboard menyaring log request HTTP polling secara otomatis, sehingga hanya menampilkan pesan eksekusi strategi trading dan pergerakan candle yang bersih.

6. **Full MetaTrader 5 Parameter Controls**:
   - Kontrol lengkap via web dashboard: Lot Size, Stop Loss (Pips), Take Profit (Pips), EMA Fast/Slow, RSI Period, RSI Overbought/Oversold, Magic Number, serta Threshold Confidence Score AI & Probability ML.

---

## 🛠️ Arsitektur Sistem (System Architecture)

```
                       +-----------------------+
                       |    MetaTrader 5 (MT5) |
                       +-----------+-----------+
                                   |
                         (Market Data / OHLC)
                                   v
             +---------------------+---------------------+
             |                                           |
             v                                           v
+------------------------+                 +------------------------+
|  Gemini / Groq AI LLM  |                 | Machine Learning Model |
|  Market Analyst        |                 | (RandomForest/XGBoost) |
+-----------+------------+                 +-----------+------------+
            |                                          |
    (BUY / SELL Signal)                        (UP / DOWN Signal)
            |                                          |
            +---------------------+--------------------+
                                  |
                                  v
                    +-------------+-------------+
                    | Double-Confirmation Check |
                    +-------------+-------------+
                                  |
                           [Matched ?]
                          /           \
                     (YES)             (NO)
                     /                   \
                    v                     v
         +--------------------+     +-------------------+
         | Execute MT5 Deal   |     | HOLD (Skip Trade) |
         | (Order BUY / SELL) |     +-------------------+
         +--------------------+
```

---

## ⚙️ Persyaratan Sistem (Prerequisites)

1. **Operating System**: Windows 10 / 11 (Diperlukan untuk runtime MetaTrader 5).
2. **MetaTrader 5 Desktop Application**: Terinstall dan dalam posisi **Logged In** ke akun Demo atau Real broker Anda.
3. **Python 3.10 atau versi lebih baru**: Terinstall di sistem Anda.
4. **Kunci API**:
   - **Google Gemini API Key**: Dapatkan secara gratis di [Google AI Studio](https://aistudio.google.com/).
   - **Groq API Key**: Dapatkan secara gratis di [Groq Console](https://console.groq.com/).

---

## 🚀 Panduan Instalasi & Penggunaan (Getting Started)

### 1. Clone Repository & Masuk ke Direktori Project
```bash
git clone https://github.com/dikkayulianto/bot-trading.v2.git
cd bot-trading.v2
```

### 2. Install Dependencies Python
```bash
pip install -r requirements.txt
```

### 3. Konfigurasi `config.json`
Pastikan file `config.json` memiliki struktur seperti berikut (atau atur langsung melalui UI Web Dashboard):
```json
{
  "symbols": ["EURUSD", "GBPUSD", "USDJPY", "AUDUSD"],
  "timeframe": "M15",
  "lot_size": 0.01,
  "sl_pips": 15.0,
  "tp_pips": 30.0,
  "magic_number": 20260803,
  "ema_fast": 9,
  "ema_slow": 21,
  "rsi_period": 14,
  "loop_interval_seconds": 10,
  "rsi_overbought": 70.0,
  "rsi_oversold": 30.0,
  "strategy_mode": "COMBINED_AI_ML",
  "min_confidence": 70,
  "min_probability": 51,
  "gemini_api_key": "YOUR_GEMINI_API_KEY",
  "groq_api_key": "YOUR_GROQ_API_KEY"
}
```

### 4. Jalankan Web Dashboard & Bot Server
```bash
python app.py
```

### 5. Akses Dashboard melalui Browser
Buka browser favorit Anda dan akses URL:
👉 **`http://127.0.0.1:5003`**

---

## 📁 Struktur Direktori Project

```
Trading_Combined_AI_ML/
├── app.py                      # Flask Server & Endpoint REST API (Port 5003)
├── bot.py                      # Core Engine Trading, AI Gemini/Groq Fallback, & Loop Thread
├── strategy.py                 # Indikator Teknikal (EMA, RSI, Pivot Points) & MT5 Helper Functions
├── config.json                 # File Konfigurasi Parameter Trading & API Keys
├── requirements.txt            # Package Dependencies Python
├── trained_model.joblib        # File Model Pre-trained Machine Learning (RandomForest/XGBoost)
├── static/
│   ├── css/
│   │   └── style.css           # Premium Dark Mode Glassmorphism Styling
│   └── js/
│       └── app.js             # Logic Frontend Real-time UI Polling & Chart Loader
└── templates/
    └── index.html              # Template Dashboard Web HTML5
```

---

## ⚠️ Penafian Risiko (Disclaimer)

* Trading Forex dan Instrumen Keuangan memiliki tingkat risiko yang tinggi dan mungkin tidak cocok untuk semua investor. 
* Pastikan Anda menguji bot ini di **Akun Demo (Demo Account)** terlebih dahulu sebelum menggunakannya di Akun Real.
* Pengembang tidak bertanggung jawab atas kerugian finansial yang timbul akibat penggunaan perangkat lunak ini.

---

### 📝 Lisensi
Proyek ini dilisensikan di bawah [MIT License](LICENSE).
