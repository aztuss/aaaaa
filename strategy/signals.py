
"""
strategy/signals.py
===================
Signal generation engine.

For each symbol it:
  1. Fetches 1H data → determines trend direction (EMA 50/200 cross)
  2. Fetches 15M data → checks entry conditions (price action + RSI)
  3. Applies optional asset-class-specific filters (VWAP, ADX)
  4. Returns a SignalResult dataclass with all details

Design goals:
  - Practical, not over-filtered
  - Enough signals for demo evaluation
  - Easy to tune via config/settings.py
"""

from __future__ import annotations 
import sys as _sys, os as _os
_sys.path.insert(0, _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__))))# BU HƏMİŞƏ 1-Cİ SƏTİR OLMALIDIR
import sys
import os
import math
from dataclasses import dataclass, field
from typing import Optional
import pandas as pd

# Layihə daxili importlar
from config import settings
from data.market_data import get_ohlcv
from logger.trade_logger import get_logger
from strategy.indicators import add_all_indicators
from strategy.session_filter import is_session_active

log = get_logger("signals")

@dataclass
class SignalResult:
    # ... (kodun qalan hissəsi bura gəlir)
    symbol:       str
    asset_class:  str
    direction:    Optional[str]  = None   # "BUY" | "SELL" | None
    entry_price:  float          = 0.0
    stop_loss:    float          = 0.0
    take_profit:  float          = 0.0
    atr:          float          = 0.0
    lot_size:     float          = 0.0
    pip_size:     float          = 0.0001
    reasons:      list[str]      = field(default_factory=list)
    blocked:      bool           = True
    block_reason: str            = ""

    def is_valid(self) -> bool:
        return (
            not self.blocked
            and self.direction in ("BUY", "SELL")
            and self.entry_price > 0
            and self.stop_loss  > 0
            and self.take_profit > 0
        )

    def reason_str(self) -> str:
        return " | ".join(self.reasons)


# ─────────────────────────────────────────────
#  Internal helpers
# ─────────────────────────────────────────────
def _check_ema_trend(df: pd.DataFrame, fast: int, slow: int) -> Optional[str]:
    """Returns 'BUY', 'SELL', or None if no clear trend."""
    col_fast = f"ema_{fast}"
    col_slow = f"ema_{slow}"
    if col_fast not in df.columns or col_slow not in df.columns:
        return None
    if df[col_fast].isna().all() or df[col_slow].isna().all():
        return None

    last_fast = df[col_fast].iloc[-1]
    last_slow = df[col_slow].iloc[-1]

    if pd.isna(last_fast) or pd.isna(last_slow):
        return None

    if last_fast > last_slow:
        return "BUY"
    if last_fast < last_slow:
        return "SELL"
    return None


def _check_rsi_condition(df: pd.DataFrame, period: int, direction: str) -> tuple[bool, str]:
    """
    RSI filter — relaxed to allow more trades:
      BUY:  RSI between RSI_BUY_MIN (40) and RSI_BUY_MAX (70)
      SELL: RSI between RSI_SELL_MIN (30) and RSI_SELL_MAX (60)
    """
    col = f"rsi_{period}"
    if col not in df.columns or df[col].isna().all():
        return True, "RSI not available — skipped"

    rsi_val = df[col].iloc[-1]
    if pd.isna(rsi_val):
        return True, "RSI NaN — skipped"

    if direction == "BUY":
        if rsi_val > settings.RSI_BUY_MAX:
            return False, f"RSI={rsi_val:.1f} overbought (>{settings.RSI_BUY_MAX})"
        if rsi_val < settings.RSI_BUY_MIN:
            return False, f"RSI={rsi_val:.1f} too weak (<{settings.RSI_BUY_MIN})"
        return True, f"RSI={rsi_val:.1f} OK for BUY"

    if direction == "SELL":
        if rsi_val < settings.RSI_SELL_MIN:
            return False, f"RSI={rsi_val:.1f} oversold (<{settings.RSI_SELL_MIN})"
        if rsi_val > settings.RSI_SELL_MAX:
            return False, f"RSI={rsi_val:.1f} too strong (>{settings.RSI_SELL_MAX})"
        return True, f"RSI={rsi_val:.1f} OK for SELL"

    return False, "Unknown direction"


def _check_price_action(df: pd.DataFrame, direction: str) -> tuple[bool, str]:
    """
    Simple 15M price action check:
      BUY:  last close above last 3-bar EMA fast (price above short MA)
      SELL: last close below last 3-bar EMA fast
    Uses close vs EMA_FAST on the 15M chart.
    """
    col_ema = f"ema_{settings.EMA_FAST}"
    if col_ema not in df.columns:
        return True, "Price action: EMA not available — skipped"

    close   = df["close"].iloc[-1]
    ema_val = df[col_ema].iloc[-1]

    if pd.isna(ema_val):
        return True, "Price action: EMA NaN — skipped"

    if direction == "BUY":
        if close > ema_val:
            return True,  f"Price {close:.5f} above 15M EMA50 {ema_val:.5f}"
        return False, f"Price {close:.5f} below 15M EMA50 {ema_val:.5f}"

    if direction == "SELL":
        if close < ema_val:
            return True,  f"Price {close:.5f} below 15M EMA50 {ema_val:.5f}"
        return False, f"Price {close:.5f} above 15M EMA50 {ema_val:.5f}"

    return False, "Unknown direction"


def _check_vwap(df: pd.DataFrame, direction: str) -> tuple[bool, str]:
    """VWAP filter for stocks and crypto."""
    if "vwap" not in df.columns:
        return True, "VWAP not available — skipped"

    close    = df["close"].iloc[-1]
    vwap_val = df["vwap"].iloc[-1]

    if pd.isna(vwap_val) or vwap_val == 0:
        return True, "VWAP NaN — skipped"

    if direction == "BUY":
        if close >= vwap_val:
            return True,  f"Price {close:.4f} >= VWAP {vwap_val:.4f}"
        return False, f"Price {close:.4f} below VWAP {vwap_val:.4f}"

    if direction == "SELL":
        if close <= vwap_val:
            return True,  f"Price {close:.4f} <= VWAP {vwap_val:.4f}"
        return False, f"Price {close:.4f} above VWAP {vwap_val:.4f}"

    return False, "Unknown direction"


def _check_adx(df: pd.DataFrame, period: int) -> tuple[bool, str]:
    """ADX filter for indices — only trade when trend is strong enough."""
    col = f"adx_{period}"
    if col not in df.columns or df[col].isna().all():
        return True, "ADX not available — skipped"

    adx_val = df[col].iloc[-1]
    if pd.isna(adx_val):
        return True, "ADX NaN — skipped"

    if adx_val >= settings.ADX_MIN_THRESHOLD:
        return True,  f"ADX={adx_val:.1f} trending (>={settings.ADX_MIN_THRESHOLD})"
    return False, f"ADX={adx_val:.1f} ranging (<{settings.ADX_MIN_THRESHOLD})"


def _compute_sl_tp(
    direction: str,
    entry: float,
    atr: float,
    sl_mult: float,
    tp_mult: float,
) -> tuple[float, float]:
    """ATR-based SL and TP calculation."""
    sl_distance = atr * sl_mult
    tp_distance = atr * tp_mult

    if direction == "BUY":
        sl = entry - sl_distance
        tp = entry + tp_distance
    else:
        sl = entry + sl_distance
        tp = entry - tp_distance

    return sl, tp


def _estimate_lot_size(entry: float, sl: float, trade_usd: float) -> float:
    """
    Approximate lot size so that 1 SL hit ≈ trade_usd USD loss.
    Simplified: lot_size = trade_usd / (|entry - sl| * 100000)
    Works for standard forex lots. For other assets, treated as approximate.
    """
    risk_per_lot = abs(entry - sl) * 100_000  # value of 1 standard lot move
    if risk_per_lot <= 0:
        return 0.01
    lot = trade_usd / risk_per_lot
    lot = max(0.001, round(lot, 3))
    return lot


# ─────────────────────────────────────────────
#  Main signal generator
# ─────────────────────────────────────────────
def generate_signal(symbol_cfg: dict) -> SignalResult:
    """
    Full signal pipeline for one symbol.
    Returns a SignalResult (check .is_valid() before acting).
    """
    simplefx  = symbol_cfg["simplefx"]
    yf_ticker = symbol_cfg["yf"]
    asset_cls = symbol_cfg["asset_class"]
    pip_size  = symbol_cfg["pip_size"]

    result = SignalResult(
        symbol=simplefx,
        asset_class=asset_cls,
        pip_size=pip_size,
    )

    # ── 1. Session filter ─────────────────────
    active, session_msg = is_session_active(asset_cls, simplefx)
    if not active:
        result.blocked      = True
        result.block_reason = session_msg
        return result

    result.reasons.append(session_msg)

    # ── 2. Fetch 1H data for trend ────────────
    use_adx   = asset_cls == "index"
    use_vwap  = asset_cls in ("stock", "crypto")

    df_1h = get_ohlcv(yf_ticker, timeframe=settings.TF_TREND, n_bars=250)
    if df_1h is None:
        result.blocked      = True
        result.block_reason = f"No 1H data for {yf_ticker}"
        return result

    df_1h = add_all_indicators(
        df_1h,
        ema_fast=settings.EMA_FAST,
        ema_slow=settings.EMA_SLOW,
        rsi_period=settings.RSI_PERIOD,
        atr_period=settings.ATR_PERIOD,
        adx_period=settings.ADX_PERIOD,
        add_adx_flag=use_adx,
    )

    # ── 3. Determine 1H trend ─────────────────
    trend = _check_ema_trend(df_1h, settings.EMA_FAST, settings.EMA_SLOW)
    if trend is None:
        result.blocked      = True
        result.block_reason = "1H: EMA 50/200 not available or equal — no trend"
        return result

    result.reasons.append(f"1H trend: {trend} (EMA{settings.EMA_FAST}>{settings.EMA_SLOW}" if trend == "BUY"
                          else f"1H trend: {trend} (EMA{settings.EMA_FAST}<{settings.EMA_SLOW})")

    # ── 4. ADX filter (indices only) ──────────
    if use_adx:
        adx_ok, adx_msg = _check_adx(df_1h, settings.ADX_PERIOD)
        result.reasons.append(adx_msg)
        if not adx_ok:
            result.blocked      = True
            result.block_reason = f"ADX filter: {adx_msg}"
            return result

    # ── 5. Fetch 15M data for entry ───────────
    df_15m = get_ohlcv(yf_ticker, timeframe=settings.TF_ENTRY, n_bars=100)
    if df_15m is None:
        result.blocked      = True
        result.block_reason = f"No 15M data for {yf_ticker}"
        return result

    df_15m = add_all_indicators(
        df_15m,
        ema_fast=settings.EMA_FAST,
        ema_slow=settings.EMA_SLOW,
        rsi_period=settings.RSI_PERIOD,
        atr_period=settings.ATR_PERIOD,
        add_vwap_flag=use_vwap,
    )

    # ── 6. Price action check (15M) ───────────
    pa_ok, pa_msg = _check_price_action(df_15m, trend)
    result.reasons.append(pa_msg)
    if not pa_ok:
        result.blocked      = True
        result.block_reason = f"Price action: {pa_msg}"
        return result

    # ── 7. RSI check (15M) ────────────────────
    rsi_ok, rsi_msg = _check_rsi_condition(df_15m, settings.RSI_PERIOD, trend)
    result.reasons.append(rsi_msg)
    if not rsi_ok:
        result.blocked      = True
        result.block_reason = f"RSI: {rsi_msg}"
        return result

    # ── 8. VWAP check (stocks + crypto) ───────
    if use_vwap:
        vwap_ok, vwap_msg = _check_vwap(df_15m, trend)
        result.reasons.append(vwap_msg)
        if not vwap_ok:
            result.blocked      = True
            result.block_reason = f"VWAP: {vwap_msg}"
            return result

    # ── 9. ATR from 15M ───────────────────────
    atr_col = f"atr_{settings.ATR_PERIOD}"
    if atr_col not in df_15m.columns or df_15m[atr_col].isna().all():
        result.blocked      = True
        result.block_reason = "ATR not available on 15M"
        return result

    atr_val = float(df_15m[atr_col].iloc[-1])
    if atr_val <= 0 or math.isnan(atr_val):
        result.blocked      = True
        result.block_reason = "ATR is zero or NaN"
        return result

    entry_price = float(df_15m["close"].iloc[-1])

    # ── 10. SL/TP ─────────────────────────────
    sl, tp = _compute_sl_tp(
        direction=trend,
        entry=entry_price,
        atr=atr_val,
        sl_mult=settings.ATR_SL_MULTIPLIER,
        tp_mult=settings.ATR_TP_MULTIPLIER,
    )

    if sl <= 0 or tp <= 0:
        result.blocked      = True
        result.block_reason = "SL or TP calculated as non-positive"
        return result

    lot = _estimate_lot_size(entry_price, sl, settings.TRADE_SIZE_USD)

    # ── 11. Build valid result ─────────────────
    result.direction   = trend
    result.entry_price = entry_price
    result.stop_loss   = sl
    result.take_profit = tp
    result.atr         = atr_val
    result.lot_size    = lot
    result.blocked     = False

    return result