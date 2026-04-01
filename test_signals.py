
"""
test_signals.py
===============
Offline signal tester. Runs a single scan over all (or specific) symbols
using SIGNAL_ONLY mode — no API credentials needed, no orders placed.

Useful for:
  - Verifying the strategy produces signals
  - Checking which symbols are currently active/blocked
  - Debugging indicator logic before going live

Usage:
  python test_signals.py                   # Test all symbols
  python test_signals.py --symbol EURUSD   # Test one symbol
  python test_signals.py --asset forex     # Test one asset class
  python test_signals.py --verbose         # Show all block reasons
"""

import argparse
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

# Force SIGNAL_ONLY for this script regardless of .env
os.environ["BOT_MODE"] = "SIGNAL_ONLY"

import config.settings as settings
from logger.trade_logger import get_logger
from strategy.signals import generate_signal
from strategy.session_filter import is_session_active

log = get_logger("test_signals")


def test_symbol(sym_cfg: dict, verbose: bool = False) -> dict:
    simplefx  = sym_cfg["simplefx"]
    asset_cls = sym_cfg["asset_class"]

    # Session check first
    active, session_msg = is_session_active(asset_cls, simplefx)

    result = {
        "symbol":     simplefx,
        "class":      asset_cls,
        "session":    "OPEN" if active else "CLOSED",
        "direction":  None,
        "signal":     "NONE",
        "reason":     "",
    }

    if not active:
        result["reason"] = session_msg
        if verbose:
            print(f"  [{simplefx:12s}] ⬜ SESSION CLOSED — {session_msg}")
        return result

    try:
        signal = generate_signal(sym_cfg)

        if signal.is_valid():
            result["direction"] = signal.direction
            result["signal"]    = "✅ VALID"
            result["reason"]    = signal.reason_str()
            icon = "🟢" if signal.direction == "BUY" else "🔴"
            print(
                f"  [{simplefx:12s}] {icon} {signal.direction:4s} | "
                f"Entry={signal.entry_price:.5f} SL={signal.stop_loss:.5f} TP={signal.take_profit:.5f} | "
                f"ATR={signal.atr:.5f} Lots={signal.lot_size}"
            )
            if verbose:
                print(f"                Reasons: {signal.reason_str()}")
        else:
            result["signal"] = "BLOCKED"
            result["reason"] = signal.block_reason
            if verbose:
                print(f"  [{simplefx:12s}] ⬜ BLOCKED — {signal.block_reason}")

    except Exception as e:
        result["signal"] = "ERROR"
        result["reason"] = str(e)
        print(f"  [{simplefx:12s}] ❌ ERROR — {e}")

    return result


def main():
    parser = argparse.ArgumentParser(description="Offline signal tester")
    parser.add_argument("--symbol",  type=str, help="Test a specific symbol")
    parser.add_argument("--asset",   type=str, help="Filter by asset class (forex/index/crypto/stock)")
    parser.add_argument("--verbose", action="store_true", help="Show block reasons for all symbols")
    args = parser.parse_args()

    # Filter symbols
    symbols = settings.SYMBOLS
    if args.symbol:
        symbols = [s for s in symbols if s["simplefx"].upper() == args.symbol.upper()]
        if not symbols:
            print(f"Symbol '{args.symbol}' not found. Available: {[s['simplefx'] for s in settings.SYMBOLS]}")
            sys.exit(1)
    if args.asset:
        symbols = [s for s in symbols if s["asset_class"].lower() == args.asset.lower()]
        if not symbols:
            print(f"Asset class '{args.asset}' not found. Use: forex, index, crypto, stock")
            sys.exit(1)

    print(f"\n{'═'*65}")
    print(f"  Signal Test — {len(symbols)} symbols — Mode: SIGNAL_ONLY (safe)")
    print(f"{'═'*65}\n")

    results  = []
    start    = time.time()

    for sym_cfg in symbols:
        r = test_symbol(sym_cfg, verbose=args.verbose)
        results.append(r)
        time.sleep(0.3)   # gentle rate limit

    elapsed = time.time() - start

    # ── Summary ──────────────────────────────────────────────────
    valid   = [r for r in results if r["signal"] == "✅ VALID"]
    blocked = [r for r in results if r["signal"] == "BLOCKED"]
    closed  = [r for r in results if r["session"] == "CLOSED"]
    errors  = [r for r in results if r["signal"] == "ERROR"]

    print(f"\n{'─'*65}")
    print(f"  Results:")
    print(f"    ✅ Valid signals:  {len(valid)}")
    print(f"    ⬜ Blocked:        {len(blocked)}")
    print(f"    🔒 Session closed: {len(closed)}")
    print(f"    ❌ Errors:         {len(errors)}")
    print(f"    ⏱  Time taken:     {elapsed:.1f}s")

    if valid:
        print(f"\n  Valid signals:")
        for r in valid:
            icon = "🟢" if r["direction"] == "BUY" else "🔴"
            print(f"    {icon} {r['symbol']:12s} {r['direction']}")

    print(f"{'─'*65}\n")


if __name__ == "__main__":
    main()