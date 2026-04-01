import sys as _sys, os as _os
_sys.path.insert(0, _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__))))

"""
strategy/indicators.py
======================
Pure-function indicator calculations. Each function accepts a DataFrame
and returns the DataFrame with new columns appended.

Indicators implemented:
  - EMA (any period)
  - RSI 14
  - ATR 14
  - VWAP (session-anchored)
  - ADX 14
"""

import numpy as np
import pandas as pd


# ─────────────────────────────────────────────
#  EMA
# ─────────────────────────────────────────────
def add_ema(df: pd.DataFrame, period: int, col: str = "close") -> pd.DataFrame:
    """Add EMA column: ema_{period}"""
    df = df.copy()
    df[f"ema_{period}"] = df[col].ewm(span=period, adjust=False).mean()
    return df


# ─────────────────────────────────────────────
#  RSI
# ─────────────────────────────────────────────
def add_rsi(df: pd.DataFrame, period: int = 14, col: str = "close") -> pd.DataFrame:
    """Add RSI column: rsi_{period}"""
    df = df.copy()
    delta = df[col].diff()
    gain = delta.clip(lower=0)
    loss = -delta.clip(upper=0)

    avg_gain = gain.ewm(com=period - 1, adjust=False).mean()
    avg_loss = loss.ewm(com=period - 1, adjust=False).mean()

    rs = avg_gain / avg_loss.replace(0, np.nan)
    df[f"rsi_{period}"] = 100 - (100 / (1 + rs))
    return df


# ─────────────────────────────────────────────
#  ATR
# ─────────────────────────────────────────────
def add_atr(df: pd.DataFrame, period: int = 14) -> pd.DataFrame:
    """Add ATR column: atr_{period}"""
    df = df.copy()
    high  = df["high"]
    low   = df["low"]
    close = df["close"]

    prev_close = close.shift(1)
    tr = pd.concat([
        high - low,
        (high - prev_close).abs(),
        (low  - prev_close).abs(),
    ], axis=1).max(axis=1)

    df[f"atr_{period}"] = tr.ewm(com=period - 1, adjust=False).mean()
    return df


# ─────────────────────────────────────────────
#  VWAP (daily-anchored rolling)
# ─────────────────────────────────────────────
def add_vwap(df: pd.DataFrame) -> pd.DataFrame:
    """
    Add a rolling daily-anchored VWAP.
    Groups by calendar date and computes cumulative VWAP within each day.
    Column added: vwap
    """
    df = df.copy()

    if "volume" not in df.columns or df["volume"].sum() == 0:
        df["vwap"] = df["close"]   # fallback: use price as vwap
        return df

    typical_price = (df["high"] + df["low"] + df["close"]) / 3

    # Date groups from the index
    dates = df.index.normalize()

    cum_tp_vol = (typical_price * df["volume"]).groupby(dates).cumsum()
    cum_vol    = df["volume"].groupby(dates).cumsum()

    df["vwap"] = cum_tp_vol / cum_vol.replace(0, np.nan)
    return df


# ─────────────────────────────────────────────
#  ADX
# ─────────────────────────────────────────────
def add_adx(df: pd.DataFrame, period: int = 14) -> pd.DataFrame:
    """
    Add ADX (Average Directional Index) columns:
      adx_{period}, plus_di_{period}, minus_di_{period}
    """
    df = df.copy()
    high  = df["high"]
    low   = df["low"]
    close = df["close"]

    prev_high  = high.shift(1)
    prev_low   = low.shift(1)
    prev_close = close.shift(1)

    tr = pd.concat([
        high - low,
        (high - prev_close).abs(),
        (low  - prev_close).abs(),
    ], axis=1).max(axis=1)

    plus_dm  = high.diff().clip(lower=0)
    minus_dm = (-low.diff()).clip(lower=0)

    # Zero out where the other DM is larger
    condition = plus_dm >= minus_dm
    plus_dm  = plus_dm.where(condition, 0)
    minus_dm = minus_dm.where(~condition, 0)

    atr_adx     = tr.ewm(com=period - 1, adjust=False).mean()
    plus_di_raw  = plus_dm.ewm(com=period - 1, adjust=False).mean()
    minus_di_raw = minus_dm.ewm(com=period - 1, adjust=False).mean()

    plus_di  = 100 * plus_di_raw  / atr_adx.replace(0, np.nan)
    minus_di = 100 * minus_di_raw / atr_adx.replace(0, np.nan)

    dx = 100 * (plus_di - minus_di).abs() / (plus_di + minus_di).replace(0, np.nan)
    adx = dx.ewm(com=period - 1, adjust=False).mean()

    df[f"plus_di_{period}"]  = plus_di
    df[f"minus_di_{period}"] = minus_di
    df[f"adx_{period}"]      = adx
    return df


# ─────────────────────────────────────────────
#  All-in-one helper
# ─────────────────────────────────────────────
def add_all_indicators(
    df: pd.DataFrame,
    ema_fast: int  = 50,
    ema_slow: int  = 200,
    rsi_period: int = 14,
    atr_period: int = 14,
    adx_period: int = 14,
    add_vwap_flag: bool = False,
    add_adx_flag:  bool = False,
) -> pd.DataFrame:
    """Apply all requested indicators in one call."""
    df = add_ema(df, ema_fast)
    df = add_ema(df, ema_slow)
    df = add_rsi(df, rsi_period)
    df = add_atr(df, atr_period)
    if add_vwap_flag:
        df = add_vwap(df)
    if add_adx_flag:
        df = add_adx(df, adx_period)
    return df