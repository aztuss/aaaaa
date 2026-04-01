from __future__ import annotations
import sys as _sys, os as _os
_sys.path.insert(0, _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__))))
import time
from datetime import datetime, timezone

from config import settings
from execution.news_filter import get_news_filter
from execution.order_executor import OrderExecutor
from logger.trade_logger import get_logger
from risk.risk_manager import RiskManager
from strategy.signals import generate_signal

log = get_logger("scanner")


class MarketScanner:
    """Bütün simvolları siqnal üçün skan edir."""

    def __init__(self):
        self.risk        = RiskManager()
        self.executor    = OrderExecutor(self.risk)
        self.news        = get_news_filter()
        self._scan_count = 0

    def scan_once(self) -> dict:
        self._scan_count += 1
        ts = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")

        log.info(f"{'─' * 60}")
        log.info(f"Skan #{self._scan_count} başladı — {ts}")
        log.info(f"Rejim: {settings.BOT_MODE} | Simvol: {len(settings.SYMBOLS)}")
        log.info(f"Bu günkü ticarətlər: {self.risk.today_counts()}")
        log.info(f"{'─' * 60}")

        summary = {
            "signals_generated": 0,
            "signals_blocked":   0,
            "orders_executed":   0,
            "symbols_scanned":   0,
        }

        for sym_cfg in settings.SYMBOLS:
            simplefx  = sym_cfg["simplefx"]
            asset_cls = sym_cfg["asset_class"]
            summary["symbols_scanned"] += 1

            # ── Günlük limit yoxlaması ──
            can_trade, risk_msg = self.risk.can_trade(simplefx)
            if not can_trade:
                log.debug(f"[{simplefx}] Keçildi — {risk_msg}")
                summary["signals_blocked"] += 1
                continue

            # ── Siqnal yarat ──
            try:
                signal = generate_signal(sym_cfg)
            except Exception as e:
                log.error(f"[{simplefx}] Siqnal xətası: {e}")
                summary["signals_blocked"] += 1
                continue

            # ── Bloklanmış siqnal ──
            if signal.blocked or not signal.is_valid():
                log.debug(f"[{simplefx}] ⬜ Siqnal yoxdur — {signal.block_reason or 'şərtlər ödənilmədi'}")
                summary["signals_blocked"] += 1
                continue

            # ── Xəbər filtri — bütün asset sinifləri üçün ──
            safe, news_msg = self.news.is_safe_to_trade(simplefx)
            if not safe:
                log.info(f"[{simplefx}] 📰 Xəbər bloku: {news_msg}")
                summary["signals_blocked"] += 1
                continue

            summary["signals_generated"] += 1

            # ── İcra et ──
            success = self.executor.execute(signal)
            if success:
                summary["orders_executed"] += 1

            time.sleep(0.5)

        log.info(
            f"Skan #{self._scan_count} tamamlandı — "
            f"Skanlanan: {summary['symbols_scanned']} | "
            f"Siqnal: {summary['signals_generated']} | "
            f"İcra: {summary['orders_executed']} | "
            f"Blok: {summary['signals_blocked']}"
        )
        return summary

    def run_loop(self):
        interval = settings.SCAN_INTERVAL_SECONDS
        log.info(f"Davamlı skan döngüsü başladı — interval: {interval}s")
        log.info("Dayandırmaq üçün Ctrl+C basın")

        while True:
            try:
                self.scan_once()
                log.info(f"⏳ Növbəti skan {interval} saniyədə...")
                time.sleep(interval)
            except KeyboardInterrupt:
                log.info("Bot istifadəçi tərəfindən dayandırıldı (Ctrl+C)")
                break
            except Exception as e:
                log.error(f"Skan döngüsündə gözlənilməz xəta: {e}")
                log.info(f"{interval}s sonra yenidən cəhd edilir...")
                time.sleep(interval)