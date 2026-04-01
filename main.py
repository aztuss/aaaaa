
"""
main.py
=======
Entry point for the SimpleFX DEMO Trading Bot.

Usage:
  python main.py              → start continuous scan loop
  python main.py --once       → run one scan and exit
  python main.py --test-api   → test SimpleFX API connection only
  python main.py --status     → show today's trade counts and config

Steps to get started:
  1. Copy .env.example to .env and fill in your credentials
  2. Install dependencies:  pip install -r requirements.txt
  3. Run in signal mode:    python main.py
  4. Check logs/trades.csv for generated signals
  5. Switch to DEMO mode:   set BOT_MODE=DEMO in .env
"""

import argparse
import os
import sys

# ── Ensure project root is in path ──────────────────────────────
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import config.settings as settings
from logger.trade_logger import get_logger
from execution.scanner import MarketScanner

log = get_logger("main")


# ─────────────────────────────────────────────
#  Startup banner
# ─────────────────────────────────────────────
def print_banner():
    print("""
╔══════════════════════════════════════════════════════════════╗
║         SimpleFX DEMO Trading Bot  —  v1.0                  ║
║         EMA 50/200  ·  RSI 14  ·  ATR 14                    ║
╚══════════════════════════════════════════════════════════════╝
""")


# ─────────────────────────────────────────────
#  Startup validation
# ─────────────────────────────────────────────
def startup_checks() -> bool:
    """Run pre-flight checks. Returns False if critical config is missing."""
    log.info(f"Bot Mode:       {settings.BOT_MODE}")
    log.info(f"Symbols:        {len(settings.SYMBOLS)}")
    log.info(f"Scan Interval:  {settings.SCAN_INTERVAL_SECONDS}s")
    log.info(f"Trade Size:     ${settings.TRADE_SIZE_USD}")
    log.info(f"Max Trades/Day: {settings.MAX_TRADES_PER_SYMBOL} per symbol")
    log.info(f"SL Multiplier:  {settings.ATR_SL_MULTIPLIER}x ATR")
    log.info(f"TP Multiplier:  {settings.ATR_TP_MULTIPLIER}x ATR")
    log.info(f"News Filter:    {'ON' if settings.ENABLE_NEWS_FILTER else 'OFF'}")
    log.info(f"Log File:       {settings.LOG_FILE}")
    log.info(f"Trades CSV:     {settings.TRADES_CSV}")

    # Check log directories exist
    os.makedirs(os.path.dirname(settings.LOG_FILE),   exist_ok=True)
    os.makedirs(os.path.dirname(settings.TRADES_CSV), exist_ok=True)

    # Warn if running in DEMO mode without credentials
    if settings.BOT_MODE == "DEMO":
        missing = []
        if not settings.SIMPLEFX_CLIENT_ID or settings.SIMPLEFX_CLIENT_ID == "your_client_id_here":
            missing.append("SIMPLEFX_CLIENT_ID")
        if not settings.SIMPLEFX_CLIENT_SECRET or settings.SIMPLEFX_CLIENT_SECRET == "your_client_secret_here":
            missing.append("SIMPLEFX_CLIENT_SECRET")
        if not settings.SIMPLEFX_ACCOUNT_ID or settings.SIMPLEFX_ACCOUNT_ID == "your_demo_account_id_here":
            missing.append("SIMPLEFX_ACCOUNT_ID")

        if missing:
            log.error(
                f"BOT_MODE=DEMO but these credentials are not set in .env: {missing}\n"
                "Edit your .env file before running in DEMO mode.\n"
                "Switch to BOT_MODE=SIGNAL_ONLY to test without credentials."
            )
            return False

        log.info("DEMO mode: SimpleFX credentials look set — verifying connection...")
        from broker.simplefx_client import get_client
        client = get_client()
        if not client.test_connection():
            log.error(
                "SimpleFX connection test FAILED.\n"
                "Check your client_id, client_secret, and account_id in .env.\n"
                "API docs: https://simplefx.com/docs/api"
            )
            return False
        log.info("SimpleFX connection: ✅ OK")

    return True


# ─────────────────────────────────────────────
#  Subcommands
# ─────────────────────────────────────────────
def cmd_test_api():
    """Test SimpleFX API connection and exit."""
    log.info("Running SimpleFX API connection test...")
    from broker.simplefx_client import get_client
    client = get_client()
    ok = client.test_connection()
    if ok:
        log.info("✅ Connection test passed")
        positions = client.get_open_positions()
        log.info(f"Open positions: {len(positions)}")
    else:
        log.error("❌ Connection test failed — check .env credentials")
    sys.exit(0 if ok else 1)


def cmd_status():
    """Print today's trade counts and exit."""
    from risk.risk_manager import RiskManager
    rm = RiskManager()
    counts = rm.today_counts()
    print(f"\nBot Mode:    {settings.BOT_MODE}")
    print(f"Today's trades:")
    if counts:
        for sym, cnt in sorted(counts.items()):
            print(f"  {sym:15s} {cnt}/{settings.MAX_TRADES_PER_SYMBOL}")
    else:
        print("  No trades yet today")
    print()
    sys.exit(0)


def cmd_once():
    """Run one scan pass and exit."""
    if not startup_checks():
        sys.exit(1)
    scanner = MarketScanner()
    summary = scanner.scan_once()
    log.info(f"One-shot scan complete: {summary}")
    sys.exit(0)


def cmd_run():
    """Start the continuous scan loop."""
    if not startup_checks():
        sys.exit(1)
    scanner = MarketScanner()
    scanner.run_loop()


# ─────────────────────────────────────────────
#  CLI argument parser
# ─────────────────────────────────────────────
def main():
    print_banner()

    parser = argparse.ArgumentParser(
        description="SimpleFX DEMO Trading Bot",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python main.py                 # Start continuous scanning (default)
  python main.py --once          # Run one scan and exit
  python main.py --test-api      # Test SimpleFX API connection
  python main.py --status        # Show today's trade counts
        """
    )
    parser.add_argument("--once",     action="store_true", help="Run one scan and exit")
    parser.add_argument("--test-api", action="store_true", help="Test SimpleFX API connection")
    parser.add_argument("--status",   action="store_true", help="Show today's trade counts")

    args = parser.parse_args()

    if args.test_api:
        cmd_test_api()
    elif args.status:
        cmd_status()
    elif args.once:
        cmd_once()
    else:
        cmd_run()


if __name__ == "__main__":
    main()