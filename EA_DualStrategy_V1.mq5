//+------------------------------------------------------------------+
//|                                         EA_DualStrategy_V1.mq5   |
//|                   Copyright 2026, Advanced Trading Systems Inc. |
//|                                             https://www.mql5.com |
//+------------------------------------------------------------------+
#property copyright "Copyright 2026, Advanced Trading Systems Inc."
#property link      "https://www.mql5.com"
#property version   "1.00"
#property description "Expert Advisor MQL5 dengan Pilihan Strategi EMA+RSI Crossover & Breakout S/R"

#include <Trade\Trade.mqh>

//--- Enum Mode Strategi
enum ENUM_STRATEGY_MODE
  {
   STRATEGY_EMA_RSI = 0,    // Opsi 1: EMA Crossover (9/21) + RSI Filter
   STRATEGY_BREAKOUT = 1,   // Opsi 2: Breakout Support & Resistance
   STRATEGY_HYBRID = 2      // Hybrid: Konfirmasi Ganda (EMA+RSI AND Breakout)
  };

//--- INPUT PARAMETER
input group "=== PENGATURAN STRATEGI ==="
input ENUM_STRATEGY_MODE InpStrategyMode    = STRATEGY_EMA_RSI; // Mode Strategi Bot

input group "=== PENGATURAN TRADING & RISIKO ==="
input double          InpLotSize             = 0.01;       // Lot Size
input double          InpStopLossPips        = 15.0;       // Stop Loss (Pips)
input double          InpTakeProfitPips      = 30.0;       // Take Profit (Pips)
input ulong           InpMagicNumber         = 20260805;   // Magic Number EA

input group "=== PARAMETER OPSI 1 (EMA & RSI) ==="
input int             InpEMAFast             = 9;          // EMA Fast Period
input int             InpEMASlow             = 21;         // EMA Slow Period
input int             InpRSIPeriod           = 14;         // RSI Period
input double          InpRSIBuyLevel         = 50.0;       // RSI Minimum Buy Threshold
input double          InpRSISellLevel        = 50.0;       // RSI Maximum Sell Threshold

input group "=== PARAMETER OPSI 2 (BREAKOUT S/R) ==="
input int             InpBreakoutLookback    = 10;         // Lookback Candles untuk Support/Resistance
input double          InpBreakoutBufferPips  = 2.0;        // Buffer Breakout (Pips)

//--- GLOBAL VARIABLES
CTrade         trade;
int            handle_ema_fast;
int            handle_ema_slow;
int            handle_rsi;
datetime       last_candle_time;

//+------------------------------------------------------------------+
//| Expert initialization function                                   |
//+------------------------------------------------------------------+
int OnInit()
  {
   // Set magic number untuk CTrade
   trade.SetExpertMagicNumber(InpMagicNumber);
   trade.SetMarginMode();
   trade.SetTypeFillingBySymbol(_Symbol);

   // Inisialisasi Indikator
   handle_ema_fast = iMA(_Symbol, _Period, InpEMAFast, 0, MODE_EMA, PRICE_CLOSE);
   handle_ema_slow = iMA(_Symbol, _Period, InpEMASlow, 0, MODE_EMA, PRICE_CLOSE);
   handle_rsi      = iRSI(_Symbol, _Period, InpRSIPeriod, PRICE_CLOSE);

   if(handle_ema_fast == INVALID_HANDLE || handle_ema_slow == INVALID_HANDLE || handle_rsi == INVALID_HANDLE)
     {
      Print("Gagal membuat handle indikator!");
      return(INIT_FAILED);
     }

   last_candle_time = 0;
   Print("EA Dual Strategy V1 Berhasil Diinisialisasi pada ", _Symbol, " [Mode: ", EnumToString(InpStrategyMode), "]");
   return(INIT_SUCCEEDED);
  }

//+------------------------------------------------------------------+
//| Expert deinitialization function                                 |
//+------------------------------------------------------------------+
void OnDeinit(const int reason)
  {
   IndicatorRelease(handle_ema_fast);
   IndicatorRelease(handle_ema_slow);
   IndicatorRelease(handle_rsi);
   Print("EA Dual Strategy V1 Dihentikan.");
  }

//+------------------------------------------------------------------+
//| Expert tick function                                             |
//+------------------------------------------------------------------+
void OnTick()
  {
   // Cek pergantian candle (Hanya eksekusi saat candle baru tutup)
   datetime current_candle_time = iTime(_Symbol, _Period, 0);
   if(current_candle_time == last_candle_time) return;
   last_candle_time = current_candle_time;

   // Sinyal Eksekusi
   bool buy_signal = false;
   bool sell_signal = false;

   // Evaluasi Berdasarkan Mode Strategi
   if(InpStrategyMode == STRATEGY_EMA_RSI)
     {
      EvaluateEMARSISignals(buy_signal, sell_signal);
     }
   else if(InpStrategyMode == STRATEGY_BREAKOUT)
     {
      EvaluateBreakoutSignals(buy_signal, sell_signal);
     }
   else if(InpStrategyMode == STRATEGY_HYBRID)
     {
      bool buy_ema = false, sell_ema = false;
      bool buy_bo  = false, sell_bo  = false;
      
      EvaluateEMARSISignals(buy_ema, sell_ema);
      EvaluateBreakoutSignals(buy_bo, sell_bo);
      
      buy_signal  = buy_ema && buy_bo;
      sell_signal = sell_ema && sell_bo;
     }

   // Eksekusi Order
   if(buy_signal)
     {
      Print("✅ Sinyal BUY Terdeteksi pada ", _Symbol);
      ExecuteBuyOrder();
     }
   else if(sell_signal)
     {
      Print("✅ Sinyal SELL Terdeteksi pada ", _Symbol);
      ExecuteSellOrder();
     }
  }

//+------------------------------------------------------------------+
//| OPSI 1: Evaluasi EMA (9/21) Crossover + RSI                      |
//+------------------------------------------------------------------+
void EvaluateEMARSISignals(bool &buy, bool &sell)
  {
   buy = false;
   sell = false;

   double ema_fast_vals[2], ema_slow_vals[2], rsi_vals[1];

   if(CopyBuffer(handle_ema_fast, 0, 1, 2, ema_fast_vals) < 2) return;
   if(CopyBuffer(handle_ema_slow, 0, 1, 2, ema_slow_vals) < 2) return;
   if(CopyBuffer(handle_rsi, 0, 1, 1, rsi_vals) < 1) return;

   // Fast EMA melintas di atas Slow EMA & RSI > 50 (BUY)
   if(ema_fast_vals[0] <= ema_slow_vals[0] && ema_fast_vals[1] > ema_slow_vals[1] && rsi_vals[0] >= InpRSIBuyLevel)
     {
      buy = true;
     }
   // Fast EMA melintas di bawah Slow EMA & RSI < 50 (SELL)
   else if(ema_fast_vals[0] >= ema_slow_vals[0] && ema_fast_vals[1] < ema_slow_vals[1] && rsi_vals[0] <= InpRSISellLevel)
     {
      sell = true;
     }
  }

//+------------------------------------------------------------------+
//| OPSI 2: Evaluasi Breakout Support & Resistance                   |
//+------------------------------------------------------------------+
void EvaluateBreakoutSignals(bool &buy, bool &sell)
  {
   buy = false;
   sell = false;

   double highest_high = iHigh(_Symbol, _Period, iHighest(_Symbol, _Period, MODE_HIGH, InpBreakoutLookback, 2));
   double lowest_low   = iLow(_Symbol, _Period, iLowest(_Symbol, _Period, MODE_LOW, InpBreakoutLookback, 2));

   double close_prev = iClose(_Symbol, _Period, 1);
   double point_val  = SymbolInfoDouble(_Symbol, SYMBOL_POINT);
   double buffer_val = InpBreakoutBufferPips * 10 * point_val;

   // Close candle sebelumnya menembus Highest High (BUY Breakout)
   if(close_prev > (highest_high + buffer_val))
     {
      buy = true;
     }
   // Close candle sebelumnya menembus Lowest Low (SELL Breakout)
   else if(close_prev < (lowest_low - buffer_val))
     {
      sell = true;
     }
  }

//+------------------------------------------------------------------+
//| Eksekusi Order BUY                                               |
//+------------------------------------------------------------------+
void ExecuteBuyOrder()
  {
   CloseOppositePositions(POSITION_TYPE_SELL);

   if(HasSameDirectionPosition(POSITION_TYPE_BUY))
     {
      Print("Posisi BUY untuk ", _Symbol, " sudah ada. Melewati order ganda.");
      return;
     }

   double ask = SymbolInfoDouble(_Symbol, SYMBOL_ASK);
   double point = SymbolInfoDouble(_Symbol, SYMBOL_POINT);
   int digits = (int)SymbolInfoInteger(_Symbol, SYMBOL_DIGITS);

   double sl = (InpStopLossPips > 0) ? NormalizeDouble(ask - (InpStopLossPips * 10 * point), digits) : 0.0;
   double tp = (InpTakeProfitPips > 0) ? NormalizeDouble(ask + (InpTakeProfitPips * 10 * point), digits) : 0.0;

   trade.Buy(InpLotSize, _Symbol, ask, sl, tp, "EA DualStrategy BUY");
  }

//+------------------------------------------------------------------+
//| Eksekusi Order SELL                                              |
//+------------------------------------------------------------------+
void ExecuteSellOrder()
  {
   CloseOppositePositions(POSITION_TYPE_BUY);

   if(HasSameDirectionPosition(POSITION_TYPE_SELL))
     {
      Print("Posisi SELL untuk ", _Symbol, " sudah ada. Melewati order ganda.");
      return;
     }

   double bid = SymbolInfoDouble(_Symbol, SYMBOL_BID);
   double point = SymbolInfoDouble(_Symbol, SYMBOL_POINT);
   int digits = (int)SymbolInfoInteger(_Symbol, SYMBOL_DIGITS);

   double sl = (InpStopLossPips > 0) ? NormalizeDouble(bid + (InpStopLossPips * 10 * point), digits) : 0.0;
   double tp = (InpTakeProfitPips > 0) ? NormalizeDouble(bid - (InpTakeProfitPips * 10 * point), digits) : 0.0;

   trade.Sell(InpLotSize, _Symbol, bid, sl, tp, "EA DualStrategy SELL");
  }

//+------------------------------------------------------------------+
//| Cek Posisi Searah                                                |
//+------------------------------------------------------------------+
bool HasSameDirectionPosition(ENUM_POSITION_TYPE pos_type)
  {
   for(int i = PositionsTotal() - 1; i >= 0; i--)
     {
      ulong ticket = PositionGetTicket(i);
      if(ticket > 0)
        {
         if(PositionGetString(POSITION_SYMBOL) == _Symbol &&
            PositionGetInteger(POSITION_MAGIC) == InpMagicNumber &&
            PositionGetInteger(POSITION_TYPE) == pos_type)
           {
            return true;
           }
        }
     }
   return false;
  }

//+------------------------------------------------------------------+
//| Tutup Posisi Berlawanan                                          |
//+------------------------------------------------------------------+
void CloseOppositePositions(ENUM_POSITION_TYPE opposite_type)
  {
   for(int i = PositionsTotal() - 1; i >= 0; i--)
     {
      ulong ticket = PositionGetTicket(i);
      if(ticket > 0)
        {
         if(PositionGetString(POSITION_SYMBOL) == _Symbol &&
            PositionGetInteger(POSITION_MAGIC) == InpMagicNumber &&
            PositionGetInteger(POSITION_TYPE) == opposite_type)
           {
            Print("Menutup posisi berlawanan Ticket: ", ticket);
            trade.PositionClose(ticket);
           }
        }
     }
  }
//+------------------------------------------------------------------+
