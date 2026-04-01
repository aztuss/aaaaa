import sys as _sys, os as _os
_sys.path.insert(0, _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__))))

"""
news/news_dashboard.py
======================
Terminalda işləyən canlı xəbər paneli.
Hər 60 saniyədə özünü yeniləyir.

İstifadə:
  python news/news_dashboard.py
  python news/news_dashboard.py --cat crypto
  python news/news_dashboard.py --symbol EURUSD
  python news/news_dashboard.py --impact high
  python news/news_dashboard.py --once
"""

import argparse
import time
import os
from datetime import datetime, timezone

from news.news_fetcher import NewsFetcher, NewsItem

REFRESH_SECONDS = 60

CAT_COLORS = {
    "crypto":    "\033[95m",   # Mav-bənövşəyi
    "forex":     "\033[96m",   # Cyan
    "index":     "\033[94m",   # Mavi
    "stock":     "\033[93m",   # Sarı
    "macro":     "\033[91m",   # Qırmızı
    "commodity": "\033[92m",   # Yaşıl
}

IMPACT_COLORS = {
    "high":   "\033[91m⬆ YÜK\033[0m",
    "medium": "\033[93m→ ORT\033[0m",
    "low":    "\033[92m⬇ AŞA\033[0m",
}

RESET  = "\033[0m"
BOLD   = "\033[1m"
DIM    = "\033[2m"
GREEN  = "\033[92m"
YELLOW = "\033[93m"
RED    = "\033[91m"
CYAN   = "\033[96m"


def clear():
    os.system("cls" if os.name == "nt" else "clear")


def cat_label(cat: str) -> str:
    color = CAT_COLORS.get(cat, "")
    labels = {
        "crypto":    "KRIPTO",
        "forex":     "FOREX ",
        "index":     "İNDEKS",
        "stock":     "AKSİYA",
        "macro":     "MAKRO ",
        "commodity": "ƏMTƏƏ ",
    }
    return f"{color}{labels.get(cat, cat.upper()[:6]):6s}{RESET}"


def print_header(total: int, high: int, cat_filter: str, sym_filter: str):
    now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
    print(f"\n{BOLD}{'═'*72}{RESET}")
    print(f"{BOLD}  📰  TİCARƏT XƏBƏR PANELİ   {DIM}{now}{RESET}")
    print(f"{BOLD}{'═'*72}{RESET}")
    print(f"  Toplam: {BOLD}{total}{RESET}  |  "
          f"Yüksək Təsir: {RED}{BOLD}{high}{RESET}  |  "
          f"Filtr: {CYAN}{cat_filter or 'hamısı'}{RESET}"
          + (f"  Simvol: {YELLOW}{sym_filter}{RESET}" if sym_filter else ""))
    print(f"{'─'*72}")


def print_item(n: NewsItem, i: int):
    age = int(n.age_minutes())
    age_str = f"{age}dəq" if age < 60 else f"{age//60}saat"

    affects_str = " ".join(n.affects[:5])
    if len(n.affects) > 5:
        affects_str += f" +{len(n.affects)-5}"

    print(f"\n  {DIM}{i:02d}{RESET}  {cat_label(n.category)}  {IMPACT_COLORS[n.impact]}  "
          f"{DIM}{age_str} əvvəl{RESET}")
    print(f"      {BOLD}{n.title}{RESET}")
    if n.summary and n.summary != n.title:
        summ = n.summary[:120] + ("..." if len(n.summary) > 120 else "")
        print(f"      {DIM}{summ}{RESET}")
    print(f"      {YELLOW}{affects_str}{RESET}  {DIM}— {n.source}{RESET}")


def print_footer():
    print(f"\n{'─'*72}")
    print(f"  {DIM}[q] Çıx   [hər {REFRESH_SECONDS}s avtomatik yenilənir]{RESET}\n")


def run_dashboard(
    cat_filter: str = "",
    sym_filter: str = "",
    impact_filter: str = "",
    once: bool = False,
):
    fetcher = NewsFetcher()

    while True:
        items = fetcher.fetch_all(max_age_minutes=240)

        # Filtrlər
        if cat_filter:
            items = [n for n in items if n.category == cat_filter]
        if sym_filter:
            items = [n for n in items if sym_filter.upper() in n.affects]
        if impact_filter:
            items = [n for n in items if n.impact == impact_filter]

        high_count = sum(1 for n in items if n.impact == "high")

        clear()
        print_header(len(items), high_count, cat_filter, sym_filter)

        if not items:
            print(f"\n  {DIM}Nəticə tapılmadı.{RESET}")
        else:
            for i, n in enumerate(items[:30], 1):
                print_item(n, i)

        print_footer()

        if once:
            break

        # Geri sayım
        for remaining in range(REFRESH_SECONDS, 0, -1):
            print(f"\r  {DIM}Növbəti yeniləmə: {remaining:02d}s...{RESET}", end="", flush=True)
            time.sleep(1)


def main():
    parser = argparse.ArgumentParser(description="Ticarət Xəbər Paneli")
    parser.add_argument("--cat",    type=str, default="",
                        choices=["crypto","forex","index","stock","macro","commodity",""],
                        help="Kateqoriya filtri")
    parser.add_argument("--symbol", type=str, default="", help="Simvol filtri (məs: BTCUSD)")
    parser.add_argument("--impact", type=str, default="",
                        choices=["high","medium","low",""],
                        help="Təsir səviyyəsi filtri")
    parser.add_argument("--once",   action="store_true", help="Bir dəfə göstər, çıx")
    args = parser.parse_args()

    try:
        run_dashboard(
            cat_filter    = args.cat,
            sym_filter    = args.symbol,
            impact_filter = args.impact,
            once          = args.once,
        )
    except KeyboardInterrupt:
        print(f"\n\n  {DIM}Çıxıldı.{RESET}\n")


if __name__ == "__main__":
    main()