
from __future__ import annotations
"""
risk/risk_manager.py
====================
Enforces risk rules before any order is sent:
  - Max 2 trades per symbol per calendar day
  - Validates SL/TP make sense
  - Tracks intra-day trade count per symbol

State is in-memory (resets when bot restarts).
For persistence across restarts, the CSV log is used as source of truth
via load_today_trades_from_csv().
"""


import csv
from collections import defaultdict
from datetime import datetime, timezone

from config import settings
from logger.trade_logger import get_logger

log = get_logger("risk_manager")


class RiskManager:
    """
    Tracks how many trades were opened per symbol today and
    validates each signal before execution.
    """

    def __init__(self):
        # {symbol: count_today}
        self._trade_counts: dict[str, int] = defaultdict(int)
        self._today: str = self._today_str()

        # Load from CSV on startup so restarts don't reset counts
        self._load_from_csv()

    # ─────────────────────────────────────────
    #  Internal helpers
    # ─────────────────────────────────────────
    @staticmethod
    def _today_str() -> str:
        return datetime.now(timezone.utc).strftime("%Y-%m-%d")

    def _refresh_day(self):
        today = self._today_str()
        if today != self._today:
            log.info("New trading day — resetting trade counts")
            self._trade_counts.clear()
            self._today = today

    def _load_from_csv(self):
        """
        Read trades.csv and pre-populate today's trade counts.
        Only counts PLACED or SIGNAL rows from today.
        """
        try:
            today = self._today_str()
            with open(settings.TRADES_CSV, "r", newline="", encoding="utf-8") as f:
                reader = csv.DictReader(f)
                for row in reader:
                    ts = row.get("timestamp", "")
                    if ts.startswith(today):
                        sym = row.get("symbol", "")
                        status = row.get("status", "")
                        if sym and status in ("PLACED", "SIGNAL"):
                            self._trade_counts[sym] += 1
            log.info(f"Loaded today's trade counts from CSV: {dict(self._trade_counts)}")
        except FileNotFoundError:
            pass   # No CSV yet — that's fine
        except Exception as e:
            log.warning(f"Could not load trade counts from CSV: {e}")

    # ─────────────────────────────────────────
    #  Public interface
    # ─────────────────────────────────────────
    def can_trade(self, symbol: str) -> tuple[bool, str]:
        """
        Returns (allowed, reason).
        Call this before generating a signal or placing an order.
        """
        self._refresh_day()

        count = self._trade_counts.get(symbol, 0)
        if count >= settings.MAX_TRADES_PER_SYMBOL:
            return False, f"{symbol}: max {settings.MAX_TRADES_PER_SYMBOL} trades/day reached ({count})"

        return True, f"{symbol}: {count}/{settings.MAX_TRADES_PER_SYMBOL} trades today — OK"

    def record_trade(self, symbol: str):
        """Call this after a trade is placed (or logged as SIGNAL)."""
        self._refresh_day()
        self._trade_counts[symbol] += 1
        count = self._trade_counts[symbol]
        log.debug(f"Trade recorded for {symbol} — {count}/{settings.MAX_TRADES_PER_SYMBOL} today")

    def validate_signal(
        self,
        symbol: str,
        direction: str,
        entry: float,
        sl: float,
        tp: float,
    ) -> tuple[bool, str]:
        """
        Sanity-check SL/TP values.
        Returns (valid, reason).
        """
        if entry <= 0:
            return False, f"Entry price {entry} <= 0"

        if direction == "BUY":
            if sl >= entry:
                return False, f"BUY: SL {sl:.6f} >= entry {entry:.6f}"
            if tp <= entry:
                return False, f"BUY: TP {tp:.6f} <= entry {entry:.6f}"
        elif direction == "SELL":
            if sl <= entry:
                return False, f"SELL: SL {sl:.6f} <= entry {entry:.6f}"
            if tp >= entry:
                return False, f"SELL: TP {tp:.6f} >= entry {entry:.6f}"
        else:
            return False, f"Unknown direction: {direction}"

        rr = abs(tp - entry) / abs(sl - entry) if abs(sl - entry) > 0 else 0
        if rr < 1.0:
            return False, f"R:R {rr:.2f} too low (<1)"

        return True, f"Signal valid — R:R {rr:.2f}"

    def today_counts(self) -> dict[str, int]:
        self._refresh_day()
        return dict(self._trade_counts)