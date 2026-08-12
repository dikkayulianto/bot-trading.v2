# 🧠 Bot Trading Combined AI + ML (Port 5003) - Double Confirmation System

Sistem Trading Otomatis MetaTrader 5 (MT5) dengan arsitektur **Double Confirmation**: Mengombinasikan **Model Machine Learning Predictor (XGBoost/Scikit-Learn)** dengan **Gemini & Groq AI Market Analysis**.

---

## 🌟 Fitur Utama

- 🎯 **Double Confirmation Filter**: Transaksi hanya dieksekusi jika model Machine Learning dan Analis AI menyetujui arah tren yang sama.
- 🤖 **MQL5 EA Dual Strategy**: Dilengkapi Expert Advisor native `.mq5` & `.ex5` (EMA Crossover + RSI + Breakout).
- 📊 **Machine Learning Engine**: Dilatih menggunakan pola data historis teknikal untuk prediksi arah candle berikutnya.
- 🛡️ **Risk & Order Management**: Fitur auto-close posisi berlawanan & pencegahan ganda.
- 🖥️ **Web Dashboard Port 5003**: Interface modern dengan chart TradingView live & statistik akurasi ML.

---

## 🚀 Cara Menjalankan

1. **Persyaratan**:
   - Python 3.10+
   - Terminal MetaTrader 5 (MT5) Desktop
   
2. **Install Dependensi**:
   ```bash
   pip install flask requests MetaTrader5 pandas scikit-learn xgboost
   ```

3. **Jalankan Bot**:
   ```bash
   python app.py
   ```

4. Akses dashboard di browser: `http://127.0.0.1:5003`

---

## 📄 Lisensi & Disclaimer
Proyek ini didesain untuk keperluan otomatisasi trading algorithmic. Trading instrumen keuangan memiliki risiko tinggi. Pastikan untuk selalu melakukan pengujian di akun Demo sebelum beralih ke akun Live.
