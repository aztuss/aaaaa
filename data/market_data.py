
"""
data/market_data.py
===================
Fetches OHLCV candle data from Yahoo Finance for indicator calculation.
Uses symbol mapping from config/settings.py.

Public API:
  get_ohlcv(yf_ticker, timeframe, n_bars) → pd.DataFrame | None
"""

import time
import warnings
from typing import Optional

import pandas as pd
import yfinance as yf

from logger.trade_logger import get_logger

warnings.filterwarnings("ignore")
log = get_logger("market_data")

# ── Timeframe map: internal name → yfinance interval ────────────
_TF_MAP = {
    "1m":  "1m",
    "5m":  "5m",
    "15m": "15m",
    "30m": "30m",
    "1h":  "1h",
    "4h":  "4h",
    "1d":  "1d",
}

# ── How many calendar days to fetch for each timeframe ──────────
_PERIOD_MAP = {
    "1m":  "2d",
    "5m":  "5d",
    "15m": "7d",
    "30m": "14d",
    "1h":  "30d",
    "4h":  "60d",
    "1d":  "365d",
}

_RETRY_ATTEMPTS = 3
_RETRY_DELAY    = 2   # seconds


def get_ohlcv(
    yf_ticker: str,
    timeframe: str = "1h",
    n_bars: int = 250,
) -> Optional[pd.DataFrame]:
    """
    Fetch OHLCV data from Yahoo Finance.

    Returns a clean DataFrame with columns:
        open, high, low, close, volume
    Indexed by UTC datetime. Returns None on failure.
    """
    interval = _TF_MAP.get(timeframe)
    if interval is None:
        log.error(f"Unknown timeframe '{timeframe}' — valid: {list(_TF_MAP)}")
        return None

    period = _PERIOD_MAP.get(timeframe, "30d")

    for attempt in range(1, _RETRY_ATTEMPTS + 1):
        try:
            ticker = yf.Ticker(yf_ticker)
            df = ticker.history(period=period, interval=interval, auto_adjust=True)

            if df is None or df.empty:
                log.warning(f"[{yf_ticker}] No data returned (attempt {attempt})")
                time.sleep(_RETRY_DELAY)
                continue

            # Normalise columns
            df.columns = [c.lower() for c in df.columns]
            required = {"open", "high", "low", "close", "volume"}
            if not required.issubset(set(df.columns)):
                log.warning(f"[{yf_ticker}] Missing columns: {required - set(df.columns)}")
                return None

            df = df[["open", "high", "low", "close", "volume"]].copy()

            # Ensure UTC timezone
            if df.index.tzinfo is None:
                df.index = df.index.tz_localize("UTC")
            else:
                df.index = df.index.tz_convert("UTC")

            # Drop rows with NaN OHLC
            df.dropna(subset=["open", "high", "low", "close"], inplace=True)

            # Return last n_bars
            df = df.tail(n_bars)

            if len(df) < 50:
                log.warning(f"[{yf_ticker}] Only {len(df)} bars — not enough for indicators")
                return None

            return df

        except Exception as e:
            log.error(f"[{yf_ticker}] Fetch error (attempt {attempt}): {e}")
            time.sleep(_RETRY_DELAY)

    log.error(f"[{yf_ticker}] All {_RETRY_ATTEMPTS} fetch attempts failed")
    return None


def get_current_price(yf_ticker: str) -> Optional[float]:
    """
    Returns the latest close price for a symbol.
    Used as the reference entry price.
    """
    df = get_ohlcv(yf_ticker, timeframe="15m", n_bars=5)
    if df is not None and not df.empty:
        return float(df["close"].iloc[-1])
    return None