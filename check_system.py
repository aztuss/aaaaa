import sys as _sys, os as _os
_sys.path.insert(0, _os.path.dirname(_os.path.abspath(__file__)))

import sys
import os

"""
check_system.py
===============
Bütün sistemi addım-addım yoxlayır:
  1. Paketlər quraşdırılıb?
  2. .env faylı düzgündür?
  3. Xəbər sistemi işləyir?
  4. Bazar məlumatı alınır?
  5. Siqnal sistemi işləyir?
  6. SimpleFX bağlantısı (yalnız DEMO rejimdə)

İstifadə:
  python check_system.py
"""

import time
from datetime import datetime, timezone

PASS = "  ✅"
FAIL = "  ❌"
WARN = "  ⚠️ "
INFO = "  ℹ️ "

def header(text):
    print(f"\n{'═'*55}")
    print(f"  {text}")
    print(f"{'─'*55}")

def ok(msg):   print(f"{PASS} {msg}")
def fail(msg): print(f"{FAIL} {msg}")
def warn(msg): print(f"{WARN} {msg}")
def info(msg): print(f"{INFO} {msg}")


# ─────────────────────────────────────────────
#  1. Paketlər
# ─────────────────────────────────────────────
header("1. PAKETLƏR")
packages = {
    "dotenv":    "python-dotenv",
    "requests":  "requests",
    "pandas":    "pandas",
    "numpy":     "numpy",
    "yfinance":  "yfinance",
    "pytz":      "pytz",
    "colorlog":  "colorlog",
}
all_ok = True
for mod, pkg in packages.items():
    try:
        __import__(mod)
        ok(pkg)
    except ImportError:
        fail(f"{pkg} — quraşdırılmayıb!  →  pip install {pkg}")
        all_ok = False

if not all_ok:
    print(f"\n  Əvvəlcə paketləri quraşdır:")
    print(f"  pip install python-dotenv requests pandas numpy yfinance pytz colorlog\n")
    sys.exit(1)


# ─────────────────────────────────────────────
#  2. .env faylı
# ─────────────────────────────────────────────
header("2. .ENV FAYLI")
try:
    from config import settings
    ok(f"BOT_MODE       = {settings.BOT_MODE}")
    ok(f"TRADE_SIZE_USD = ${settings.TRADE_SIZE_USD}")
    ok(f"SCAN_INTERVAL  = {settings.SCAN_INTERVAL_SECONDS}s")
    ok(f"NEWS_FILTER    = {settings.ENABLE_NEWS_FILTER}")
    ok(f"MAX_TRADES/DAY = {settings.MAX_TRADES_PER_SYMBOL}")
    ok(f"Simvol sayı    = {len(settings.SYMBOLS)}")

    if settings.BOT_MODE == "DEMO":
        if "BURA" in settings.SIMPLEFX_CLIENT_ID:
            fail("SIMPLEFX_CLIENT_ID hələ doldurulmayıb!")
        else:
            ok("SIMPLEFX_CLIENT_ID doldurulub")
        if "BURA" in settings.SIMPLEFX_ACCOUNT_ID:
            fail("SIMPLEFX_ACCOUNT_ID hələ doldurulmayıb!")
        else:
            ok("SIMPLEFX_ACCOUNT_ID doldurulub")
    else:
        info("SIGNAL_ONLY rejimi — SimpleFX key-ləri lazım deyil")
except Exception as e:
    fail(f".env yüklənmədi: {e}")


# ─────────────────────────────────────────────
#  3. Xəbər sistemi
# ─────────────────────────────────────────────
header("3. XƏBƏR SİSTEMİ")
try:
    info("Xəbərlər yüklənir (10-20 saniyə çəkə bilər)...")
    from news.news_fetcher import NewsFetcher
    fetcher = NewsFetcher()
    items   = fetcher.fetch_all(max_age_minutes=240)

    ok(f"Yüklənən xəbər sayı: {len(items)}")

    by_cat = {}
    by_imp = {}
    for n in items:
        by_cat[n.category]  = by_cat.get(n.category, 0) + 1
        by_imp[n.impact]    = by_imp.get(n.impact, 0) + 1

    for cat, cnt in sorted(by_cat.items()):
        ok(f"  {cat:<12} → {cnt} xəbər")

    high = by_imp.get("high", 0)
    med  = by_imp.get("medium", 0)
    low  = by_imp.get("low", 0)
    ok(f"Yüksək təsirli: {high}  |  Orta: {med}  |  Aşağı: {low}")

    if len(items) == 0:
        warn("Xəbər gəlmədi — internet bağlantısını yoxla")
    elif high == 0:
        warn("Yüksək təsirli xəbər yoxdur — bu normaldir sakit bazarda")
    else:
        ok(f"Xəbər sistemi NORMAL işləyir")

    # Son 3 xəbəri göstər
    info("Son 3 xəbər:")
    for n in items[:3]:
        age = int(n.age_minutes())
        print(f"     [{n.impact.upper():<6}] {n.title[:55]}... ({age}dəq)")

except Exception as e:
    fail(f"Xəbər sistemi xətası: {e}")
    import traceback; traceback.print_exc()


# ─────────────────────────────────────────────
#  4. Bazar məlumatı
# ─────────────────────────────────────────────
header("4. BAZAR MƏLUMATİ (Yahoo Finance)")
test_symbols = [
    ("EURUSD=X", "EURUSD"),
    ("BTC-USD",  "BTCUSD"),
    ("AAPL",     "AAPL.US"),
    ("NQ=F",     "US100"),
]
try:
    from data.market_data import get_ohlcv
    for yf_sym, label in test_symbols:
        try:
            df = get_ohlcv(yf_sym, timeframe="1h", n_bars=250)
            if df is not None and not df.empty:
                price = df["close"].iloc[-1]
                ok(f"{label:<12} → {price:.4f}  ({len(df)} bar)")
            else:
                warn(f"{label:<12} → məlumat alınmadı")
        except Exception as e:
            warn(f"{label:<12} → xəta: {e}")
except Exception as e:
    fail(f"Bazar məlumatı modulu xətası: {e}")


# ─────────────────────────────────────────────
#  5. Siqnal sistemi
# ─────────────────────────────────────────────
header("5. SİQNAL SİSTEMİ")
try:
    from strategy.signals import generate_signal
    from strategy.session_filter import is_session_active
    from config.settings import SYMBOLS

    valid_count   = 0
    blocked_count = 0
    closed_count  = 0

    info(f"{len(SYMBOLS)} simvol yoxlanılır...")

    for sym in SYMBOLS[:8]:  # İlk 8-i test et sürətli olsun
        active, sess_msg = is_session_active(sym["asset_class"], sym["simplefx"])
        if not active:
            closed_count += 1
            continue
        try:
            sig = generate_signal(sym)
            if sig.is_valid():
                valid_count += 1
                ok(f"{sym['simplefx']:<12} → {sig.direction} siqnal ✅")
            else:
                blocked_count += 1
        except Exception as e:
            warn(f"{sym['simplefx']:<12} → xəta: {e}")

    ok(f"Nəticə: {valid_count} siqnal | {blocked_count} blok | {closed_count} bağlı sessiya")

    if valid_count == 0 and closed_count == len(SYMBOLS[:8]):
        warn("Bütün bazarlar bağlıdır — bu normaldir həftəsonu/gecə")
    elif valid_count == 0:
        warn("Siqnal gəlmədi — bu normaldir sakit bazarda")

except Exception as e:
    fail(f"Siqnal sistemi xətası: {e}")
    import traceback; traceback.print_exc()


# ─────────────────────────────────────────────
#  6. SimpleFX bağlantısı (yalnız DEMO)
# ─────────────────────────────────────────────
header("6. SIMPLEFX BAĞLANTISI")
try:
    from config import settings
    if settings.BOT_MODE == "DEMO":
        info("DEMO rejimi — SimpleFX test edilir...")
        from broker.simplefx_client import get_client
        client = get_client()
        if client.test_connection():
            ok("SimpleFX bağlantısı UĞURLU ✅")
            bal = client.get_balance()
            if bal:
                ok(f"DEMO balans: ${bal:,.2f}")
        else:
            fail("SimpleFX bağlantısı UĞURSUZ — .env faylındakı key-ləri yoxla")
    else:
        info("SIGNAL_ONLY rejimi — SimpleFX testi keçildi")
        ok("DEMO rejiminə keçmək üçün .env-də BOT_MODE=DEMO yaz")
except Exception as e:
    fail(f"SimpleFX modulu xətası: {e}")


# ─────────────────────────────────────────────
#  Nəticə
# ─────────────────────────────────────────────
header("NƏTİCƏ")
print(f"""
  Bütün yoxlamalar tamamlandı.

  Növbəti addımlar:
  ─────────────────────────────────────────
  Xəbər panelini başlat:
    python news/news_dashboard.py

  Botu başlat:
    python main.py

  Siqnalları test et:
    python test_signals.py

  Nəticələrə bax:
    python review_trades.py
  ─────────────────────────────────────────
""")