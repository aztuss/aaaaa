import sys as _sys, os as _os
_sys.path.insert(0, _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__))))
"""
logger/trade_logger.py
======================
Provides:
  - get_logger()      → colored console + rotating file logger
  - log_trade()       → appends a row to logs/trades.csv
  - log_signal()      → convenience wrapper for signal-only mode
"""

import csv
import logging
import os
from datetime import datetime, timezone

import colorlog

from config import settings

# ─────────────────────────────────────────────
#  Ensure log directory exists
# ─────────────────────────────────────────────
os.makedirs(os.path.dirname(settings.LOG_FILE), exist_ok=True)
os.makedirs(os.path.dirname(settings.TRADES_CSV), exist_ok=True)

# ─────────────────────────────────────────────
#  Logger factory
# ─────────────────────────────────────────────
_loggers: dict = {}

def get_logger(name: str = "trading_bot") -> logging.Logger:
    """Return (or create) a named logger with color console + file handlers."""
    if name in _loggers:
        return _loggers[name]

    logger = logging.getLogger(name)
    logger.setLevel(getattr(logging, settings.LOG_LEVEL.upper(), logging.INFO))
    logger.propagate = False

    if not logger.handlers:
        # Console handler — colorized
        console_handler = colorlog.StreamHandler()
        console_handler.setFormatter(colorlog.ColoredFormatter(
            "%(log_color)s%(asctime)s [%(levelname)-8s] %(name)s — %(message)s",
            datefmt="%H:%M:%S",
            log_colors={
                "DEBUG":    "cyan",
                "INFO":     "green",
                "WARNING":  "yellow",
                "ERROR":    "red",
                "CRITICAL": "bold_red",
            }
        ))
        logger.addHandler(console_handler)

        # File handler — plain text
        file_handler = logging.FileHandler(settings.LOG_FILE, encoding="utf-8")
        file_handler.setFormatter(logging.Formatter(
            "%(asctime)s [%(levelname)-8s] %(name)s — %(message)s",
            datefmt="%Y-%m-%d %H:%M:%S"
        ))
        logger.addHandler(file_handler)

    _loggers[name] = logger
    return logger


# ─────────────────────────────────────────────
#  CSV trade logger
# ─────────────────────────────────────────────
CSV_HEADERS = [
    "timestamp", "symbol", "asset_class", "direction",
    "entry_price", "stop_loss", "take_profit",
    "sl_pips", "tp_pips", "atr",
    "lot_size", "trade_size_usd",
    "mode", "order_id",
    "reason", "status"
]


def _ensure_csv_headers():
    path = settings.TRADES_CSV
    if not os.path.exists(path) or os.path.getsize(path) == 0:
        with open(path, "w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=CSV_HEADERS)
            writer.writeheader()


def log_trade(
    symbol: str,
    asset_class: str,
    direction: str,          # "BUY" | "SELL"
    entry_price: float,
    stop_loss: float,
    take_profit: float,
    atr: float,
    lot_size: float,
    reason: str,
    order_id: str = "",
    status: str = "SIGNAL",  # "SIGNAL" | "PLACED" | "REJECTED" | "ERROR"
    pip_size: float = 0.0001,
) -> None:
    """Append one trade row to trades.csv."""
    _ensure_csv_headers()

    sl_pips = round(abs(entry_price - stop_loss)  / pip_size, 1)
    tp_pips = round(abs(take_profit - entry_price) / pip_size, 1)

    row = {
        "timestamp":     datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S"),
        "symbol":        symbol,
        "asset_class":   asset_class,
        "direction":     direction,
        "entry_price":   round(entry_price, 6),
        "stop_loss":     round(stop_loss, 6),
        "take_profit":   round(take_profit, 6),
        "sl_pips":       sl_pips,
        "tp_pips":       tp_pips,
        "atr":           round(atr, 6),
        "lot_size":      lot_size,
        "trade_size_usd": settings.TRADE_SIZE_USD,
        "mode":          settings.BOT_MODE,
        "order_id":      order_id,
        "reason":        reason,
        "status":        status,
    }

    with open(settings.TRADES_CSV, "a", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=CSV_HEADERS)
        writer.writerow(row)


def log_signal(
    symbol: str,
    asset_class: str,
    direction: str,
    entry_price: float,
    stop_loss: float,
    take_profit: float,
    atr: float,
    lot_size: float,
    reason: str,
    pip_size: float = 0.0001,
) -> None:
    """Convenience wrapper — logs as SIGNAL status."""
    log_trade(
        symbol=symbol,
        asset_class=asset_class,
        direction=direction,
        entry_price=entry_price,
        stop_loss=stop_loss,
        take_profit=take_profit,
        atr=atr,
        lot_size=lot_size,
        reason=reason,
        order_id="",
        status="SIGNAL",
        pip_size=pip_size,
    )