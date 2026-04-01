import sys as _sys, os as _os
_sys.path.insert(0, _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__))))
"""
strategy/session_filter.py
==========================
Determines whether a given asset class is currently in an active
trading session. Crypto trades 24/7; all others follow session logic.

Sessions (all times UTC):
  Asian:    00:00 – 09:00
  London:   07:00 – 16:00
  New York: 13:00 – 22:00

Stocks (US): only during NYSE hours 13:30–20:00 UTC Mon-Fri
Stocks (DE, UK): 07:00–15:30 UTC Mon-Fri

The bot stays active as long as ANY session overlaps with the asset class.
"""

from datetime import datetime, timezone, time as dtime
from typing import Literal


AssetClass = Literal["forex", "index", "crypto", "stock"]

# ─────────────────────────────────────────────
#  Session windows (UTC, inclusive start, exclusive end)
# ─────────────────────────────────────────────
SESSIONS = {
    "asian":    (dtime(0,  0), dtime(9,  0)),
    "london":   (dtime(7,  0), dtime(16, 0)),
    "new_york": (dtime(13, 0), dtime(22, 0)),
}

# NYSE (US stocks + US indices)
NYSE_OPEN  = dtime(13, 30)
NYSE_CLOSE = dtime(20,  0)

# European exchange (DE40, UK100)
EU_OPEN  = dtime(7,  0)
EU_CLOSE = dtime(15, 30)


def _now_utc() -> datetime:
    return datetime.now(timezone.utc)


def _in_window(t: dtime, start: dtime, end: dtime) -> bool:
    return start <= t < end


def is_session_active(asset_class: AssetClass, simplefx_symbol: str = "") -> tuple[bool, str]:
    """
    Returns (is_active: bool, reason: str).
    Call this before sending any order to make sure the market is open.
    """
    now   = _now_utc()
    t     = now.time()
    wday  = now.weekday()  # 0=Mon, 6=Sun

    # ── Crypto: always active ────────────────
    if asset_class == "crypto":
        return True, "Crypto 24/7"

    # ── Weekends: forex/index/stock all closed ──
    if wday >= 5:  # Saturday or Sunday
        return False, f"Weekend ({['Mon','Tue','Wed','Thu','Fri','Sat','Sun'][wday]})"

    # ── Forex: active during any major session ──
    if asset_class == "forex":
        for name, (start, end) in SESSIONS.items():
            if _in_window(t, start, end):
                return True, f"Forex active — {name} session"
        return False, "Forex: no active session right now"

    # ── Indices ─────────────────────────────────
    if asset_class == "index":
        sym = simplefx_symbol.upper()
        # US indices follow NYSE hours
        if sym in ("US100", "US500", "US30"):
            if _in_window(t, NYSE_OPEN, NYSE_CLOSE):
                return True, "US index — NYSE session"
            # Also allow 30-min pre-market buffer
            if _in_window(t, dtime(13, 0), NYSE_OPEN):
                return True, "US index — pre-market"
            return False, "US index — NYSE closed"
        # European indices
        if sym in ("DE40", "UK100"):
            if _in_window(t, EU_OPEN, EU_CLOSE):
                return True, f"{sym} — EU session"
            return False, f"{sym} — EU exchange closed"
        # Fallback: use london session
        if _in_window(t, *SESSIONS["london"]):
            return True, "Index — London session fallback"
        return False, "Index — no session active"

    # ── Stocks ───────────────────────────────────
    if asset_class == "stock":
        sym = simplefx_symbol.upper()
        # US stocks
        if sym.endswith(".US") or sym in ("AAPL.US", "MSFT.US", "NVDA.US", "TSLA.US", "AMZN.US"):
            if _in_window(t, NYSE_OPEN, NYSE_CLOSE):
                return True, "US stock — NYSE session"
            return False, "US stock — NYSE closed"
        # Fallback: EU session
        if _in_window(t, EU_OPEN, EU_CLOSE):
            return True, "Stock — EU session"
        return False, "Stock — no session active"

    # Default: allow (unknown asset class)
    return True, "Unknown asset class — allowed by default"