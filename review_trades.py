
"""
review_trades.py
================
Quick performance review of trades logged in logs/trades.csv.

Usage:
  python review_trades.py
  python review_trades.py --last 50   # last N trades
  python review_trades.py --symbol EURUSD

Prints:
  - Total signals / placed / errors
  - Win rate (signals that reached TP direction)
  - Asset class breakdown
  - Per-symbol summary
  - Recent trades table
"""

import argparse
import os
import sys

import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from config import settings


def load_trades(path: str) -> pd.DataFrame:
    try:
        df = pd.read_csv(path)
        if df.empty:
            print("⚠️  No trades in CSV yet.")
            sys.exit(0)
        df["timestamp"] = pd.to_datetime(df["timestamp"], utc=True)
        return df
    except FileNotFoundError:
        print(f"❌ {path} not found. Run the bot first.")
        sys.exit(1)


def print_summary(df: pd.DataFrame):
    total   = len(df)
    placed  = (df["status"] == "PLACED").sum()
    signals = (df["status"] == "SIGNAL").sum()
    errors  = (df["status"] == "ERROR").sum()

    print(f"\n{'═'*55}")
    print(f"  TRADE LOG SUMMARY — {settings.TRADES_CSV}")
    print(f"{'═'*55}")
    print(f"  Total rows:       {total}")
    print(f"  Signals (logged): {signals}")
    print(f"  Placed (DEMO):    {placed}")
    print(f"  Errors:           {errors}")

    # Direction split
    buys  = (df["direction"] == "BUY").sum()
    sells = (df["direction"] == "SELL").sum()
    print(f"\n  BUY signals:   {buys}")
    print(f"  SELL signals:  {sells}")

    # Asset class breakdown
    print(f"\n  By asset class:")
    if "asset_class" in df.columns:
        for ac, count in df["asset_class"].value_counts().items():
            print(f"    {ac:<10} {count}")

    # Mode breakdown
    print(f"\n  By mode:")
    for mode, count in df["mode"].value_counts().items():
        print(f"    {mode:<15} {count}")

    # Top symbols
    print(f"\n  Top 10 active symbols:")
    for sym, count in df["symbol"].value_counts().head(10).items():
        print(f"    {sym:<15} {count} trades")

    print(f"\n  Date range:")
    print(f"    First: {df['timestamp'].min().strftime('%Y-%m-%d %H:%M')}")
    print(f"    Last:  {df['timestamp'].max().strftime('%Y-%m-%d %H:%M')}")

    print(f"{'═'*55}\n")


def print_recent(df: pd.DataFrame, n: int = 20, symbol: str = None):
    if symbol:
        df = df[df["symbol"].str.upper() == symbol.upper()]
        if df.empty:
            print(f"No trades found for {symbol}")
            return

    recent = df.tail(n).copy()
    recent["timestamp"] = recent["timestamp"].dt.strftime("%m-%d %H:%M")

    cols = ["timestamp", "symbol", "direction", "entry_price",
            "stop_loss", "take_profit", "sl_pips", "tp_pips", "status"]
    cols = [c for c in cols if c in recent.columns]

    print(f"\n  Last {min(n, len(recent))} trades:\n")
    pd.set_option("display.max_columns", None)
    pd.set_option("display.width", 200)
    pd.set_option("display.float_format", "{:.5f}".format)
    print(recent[cols].to_string(index=False))
    print()


def main():
    parser = argparse.ArgumentParser(description="Review trading bot performance")
    parser.add_argument("--last",   type=int,   default=20,   help="Show last N trades")
    parser.add_argument("--symbol", type=str,   default=None, help="Filter by symbol")
    args = parser.parse_args()

    df = load_trades(settings.TRADES_CSV)
    print_summary(df)
    print_recent(df, n=args.last, symbol=args.symbol)


if __name__ == "__main__":
    main()