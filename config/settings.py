
"""
config/settings.py
==================
Central configuration loader. All other modules import from here.
Reads from .env and exposes typed settings + symbol tables.
"""

import os
from dotenv import load_dotenv

load_dotenv(dotenv_path=os.path.join(os.path.dirname(__file__), "..", ".env"))


# ─────────────────────────────────────────────
#  Bot mode
# ─────────────────────────────────────────────
BOT_MODE = os.getenv("BOT_MODE", "SIGNAL_ONLY").upper()
# "SIGNAL_ONLY"  → no orders placed, all signals logged
# "DEMO"         → orders placed on SimpleFX DEMO account

# ─────────────────────────────────────────────
#  SimpleFX credentials
# ─────────────────────────────────────────────
SIMPLEFX_CLIENT_ID     = os.getenv("SIMPLEFX_CLIENT_ID", "")
SIMPLEFX_CLIENT_SECRET = os.getenv("SIMPLEFX_CLIENT_SECRET", "")
SIMPLEFX_ACCOUNT_ID    = os.getenv("SIMPLEFX_ACCOUNT_ID", "")
SIMPLEFX_BASE_URL      = "https://app.simplefx.com/api/v3"

# ─────────────────────────────────────────────
#  Risk
# ─────────────────────────────────────────────
TRADE_SIZE_USD          = float(os.getenv("TRADE_SIZE_USD", "10"))
RISK_REWARD_RATIO       = float(os.getenv("RISK_REWARD_RATIO", "2.0"))
ATR_SL_MULTIPLIER       = float(os.getenv("ATR_SL_MULTIPLIER", "1.5"))
ATR_TP_MULTIPLIER       = float(os.getenv("ATR_TP_MULTIPLIER", "3.0"))
MAX_TRADES_PER_SYMBOL   = int(os.getenv("MAX_TRADES_PER_SYMBOL_PER_DAY", "2"))

# ─────────────────────────────────────────────
#  Operational
# ─────────────────────────────────────────────
SCAN_INTERVAL_SECONDS = int(os.getenv("SCAN_INTERVAL_SECONDS", "60"))
LOG_LEVEL             = os.getenv("LOG_LEVEL", "INFO")
LOG_FILE              = os.getenv("LOG_FILE", "logs/bot.log")
TRADES_CSV            = os.getenv("TRADES_CSV", "logs/trades.csv")
TIMEZONE              = os.getenv("TIMEZONE", "UTC")

# ─────────────────────────────────────────────
#  News filter
# ─────────────────────────────────────────────
ENABLE_NEWS_FILTER = os.getenv("ENABLE_NEWS_FILTER", "false").lower() == "true"
NEWS_API_KEY       = os.getenv("NEWS_API_KEY", "")

# ─────────────────────────────────────────────
#  Timeframes
# ─────────────────────────────────────────────
TF_TREND  = "1h"    # higher-timeframe trend
TF_ENTRY  = "15m"   # lower-timeframe entry

# ─────────────────────────────────────────────
#  Indicator parameters
# ─────────────────────────────────────────────
EMA_FAST   = 50
EMA_SLOW   = 200
RSI_PERIOD = 14
ATR_PERIOD = 14
ADX_PERIOD = 14
VWAP_ANCHOR = "D"

# RSI thresholds (relaxed for demo frequency)
RSI_BUY_MAX  = 70   # don't buy if RSI is above this (overbought)
RSI_SELL_MIN = 30   # don't sell if RSI is below this (oversold)
RSI_BUY_MIN  = 40   # don't buy if RSI is below this (too weak)
RSI_SELL_MAX = 60   # don't sell if RSI is above this (too strong)

# ADX filter (indices only) — only trade when trend is present
ADX_MIN_THRESHOLD = 20

# ─────────────────────────────────────────────
#  Symbol definitions
#  Each entry: {
#    "simplefx": str,      SimpleFX symbol name (used for API orders)
#    "yf": str,            Yahoo Finance ticker (used for OHLCV data)
#    "asset_class": str,   "forex" | "index" | "crypto" | "stock"
#    "pip_size": float,    size of 1 pip/point (for logging, SL/TP display)
#    "min_lot": float,     minimum lot size on SimpleFX DEMO
#  }
# ─────────────────────────────────────────────
SYMBOLS = [
    # ── Forex ──────────────────────────────────────────────────
    {"simplefx": "EURUSD", "yf": "EURUSD=X",  "asset_class": "forex",  "pip_size": 0.0001, "min_lot": 0.01},
    {"simplefx": "GBPUSD", "yf": "GBPUSD=X",  "asset_class": "forex",  "pip_size": 0.0001, "min_lot": 0.01},
    {"simplefx": "USDJPY", "yf": "USDJPY=X",  "asset_class": "forex",  "pip_size": 0.01,   "min_lot": 0.01},
    {"simplefx": "USDCHF", "yf": "USDCHF=X",  "asset_class": "forex",  "pip_size": 0.0001, "min_lot": 0.01},
    {"simplefx": "AUDUSD", "yf": "AUDUSD=X",  "asset_class": "forex",  "pip_size": 0.0001, "min_lot": 0.01},
    {"simplefx": "USDCAD", "yf": "USDCAD=X",  "asset_class": "forex",  "pip_size": 0.0001, "min_lot": 0.01},
    {"simplefx": "EURJPY", "yf": "EURJPY=X",  "asset_class": "forex",  "pip_size": 0.01,   "min_lot": 0.01},
    {"simplefx": "GBPJPY", "yf": "GBPJPY=X",  "asset_class": "forex",  "pip_size": 0.01,   "min_lot": 0.01},
    {"simplefx": "NZDUSD", "yf": "NZDUSD=X",  "asset_class": "forex",  "pip_size": 0.0001, "min_lot": 0.01},
    {"simplefx": "EURGBP", "yf": "EURGBP=X",  "asset_class": "forex",  "pip_size": 0.0001, "min_lot": 0.01},
    # ── Indices ────────────────────────────────────────────────
    {"simplefx": "US100",  "yf": "NQ=F",       "asset_class": "index",  "pip_size": 1.0,    "min_lot": 0.01},
    {"simplefx": "US500",  "yf": "ES=F",       "asset_class": "index",  "pip_size": 0.25,   "min_lot": 0.01},
    {"simplefx": "US30",   "yf": "YM=F",       "asset_class": "index",  "pip_size": 1.0,    "min_lot": 0.01},
    {"simplefx": "DE40",   "yf": "^GDAXI",     "asset_class": "index",  "pip_size": 1.0,    "min_lot": 0.01},
    {"simplefx": "UK100",  "yf": "^FTSE",      "asset_class": "index",  "pip_size": 1.0,    "min_lot": 0.01},
    # ── Crypto ─────────────────────────────────────────────────
    {"simplefx": "BTCUSD", "yf": "BTC-USD",   "asset_class": "crypto", "pip_size": 1.0,    "min_lot": 0.001},
    {"simplefx": "ETHUSD", "yf": "ETH-USD",   "asset_class": "crypto", "pip_size": 0.1,    "min_lot": 0.01},
    {"simplefx": "SOLUSD", "yf": "SOL-USD",   "asset_class": "crypto", "pip_size": 0.01,   "min_lot": 0.1},
    # ── Stocks ─────────────────────────────────────────────────
    {"simplefx": "AAPL.US", "yf": "AAPL",     "asset_class": "stock",  "pip_size": 0.01,   "min_lot": 0.01},
    {"simplefx": "MSFT.US", "yf": "MSFT",     "asset_class": "stock",  "pip_size": 0.01,   "min_lot": 0.01},
    {"simplefx": "NVDA.US", "yf": "NVDA",     "asset_class": "stock",  "pip_size": 0.01,   "min_lot": 0.01},
    {"simplefx": "TSLA.US", "yf": "TSLA",     "asset_class": "stock",  "pip_size": 0.01,   "min_lot": 0.01},
    {"simplefx": "AMZN.US", "yf": "AMZN",     "asset_class": "stock",  "pip_size": 0.01,   "min_lot": 0.01},
]

# Lookup helpers
SYMBOL_BY_SIMPLEFX = {s["simplefx"]: s for s in SYMBOLS}
SYMBOL_BY_YF       = {s["yf"]: s for s in SYMBOLS}


def get_symbol(simplefx_name: str) -> dict | None:
    return SYMBOL_BY_SIMPLEFX.get(simplefx_name)