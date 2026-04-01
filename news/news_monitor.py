import sys as _sys, os as _os
_sys.path.insert(0, _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__))))

"""
news/news_monitor.py
====================
24/7 arxa planda işləyən xəbər monitoru.
Yeniləmə intervalı: 5 dəqiqə (əvvəl 10 idi)
"""

import threading
import time
from datetime import datetime, timezone
from typing import Optional

from news.news_fetcher import NewsFetcher, NewsItem
from logger.trade_logger import get_logger

log = get_logger("news_monitor")


class NewsMonitor:

    def __init__(
        self,
        refresh_interval_minutes: int = 5,
        high_impact_interval_minutes: int = 2,
        block_window_minutes: int = 30,
    ):
        self.refresh_interval = refresh_interval_minutes * 60
        self.hi_interval      = high_impact_interval_minutes * 60
        self.block_window     = block_window_minutes
        self._fetcher         = NewsFetcher()
        self._items: list[NewsItem] = []
        self._lock            = threading.Lock()
        self._thread: Optional[threading.Thread] = None
        self._running         = False
        self._last_refresh    = 0.0
        self._last_hi_refresh = 0.0
        self._fetch_count     = 0

    def start(self):
        if self._running:
            return
        self._running = True
        self._thread  = threading.Thread(
            target=self._loop, daemon=True, name="NewsMonitor"
        )
        self._thread.start()
        log.info(f"Xəbər monitoru başladı — hər {self.refresh_interval//60} dəq yenilənir")
        self._do_refresh()

    def stop(self):
        self._running = False
        if self._thread:
            self._thread.join(timeout=5)
        log.info("Xəbər monitoru dayandırıldı")

    def _loop(self):
        while self._running:
            now = time.time()
            try:
                if now - self._last_hi_refresh >= self.hi_interval:
                    self._do_refresh()
                    self._last_hi_refresh = now
                elif now - self._last_refresh >= self.refresh_interval:
                    self._do_refresh()
                    self._last_refresh = now
            except Exception as e:
                log.error(f"NewsMonitor loop xətası: {e}")
            time.sleep(30)

    def _do_refresh(self):
        try:
            new_items = self._fetcher.fetch_all(max_age_minutes=240)
            with self._lock:
                self._items = new_items
                self._fetch_count += 1
            ts = datetime.now(timezone.utc).strftime("%H:%M:%S")
            log.info(f"[{ts}] Xəbərlər yeniləndi — {len(new_items)} xəbər (#{self._fetch_count})")
            self._last_refresh    = time.time()
            self._last_hi_refresh = time.time()
        except Exception as e:
            log.error(f"Xəbər yeniləmə xətası: {e}")

    def get_latest(self, limit: int = 50) -> list[NewsItem]:
        with self._lock:
            return self._items[:limit]

    def get_high_impact(self, max_age_minutes: int = 60) -> list[NewsItem]:
        with self._lock:
            return [n for n in self._items
                    if n.impact == "high" and n.age_minutes() <= max_age_minutes]

    def get_for_symbol(self, symbol: str, max_age_minutes: int = 120) -> list[NewsItem]:
        with self._lock:
            return [n for n in self._items
                    if symbol in n.affects and n.age_minutes() <= max_age_minutes]

    def get_by_category(self, category: str, limit: int = 20) -> list[NewsItem]:
        with self._lock:
            return [n for n in self._items if n.category == category][:limit]

    def is_symbol_blocked(self, symbol: str) -> tuple[bool, str]:
        high_news = self.get_for_symbol(symbol, max_age_minutes=self.block_window)
        high_news = [n for n in high_news if n.impact == "high"]
        if not high_news:
            return False, f"{symbol}: yüksək təsirli xəbər yoxdur"
        latest = high_news[0]
        age    = int(latest.age_minutes())
        return True, f"{symbol}: '{latest.title[:60]}' ({age} dəq əvvəl)"

    def summary(self) -> dict:
        with self._lock:
            by_cat    = {}
            by_impact = {}
            for n in self._items:
                by_cat[n.category]  = by_cat.get(n.category, 0) + 1
                by_impact[n.impact] = by_impact.get(n.impact, 0) + 1
            return {
                "total":       len(self._items),
                "by_category": by_cat,
                "by_impact":   by_impact,
                "fetch_count": self._fetch_count,
                "running":     self._running,
                "last_refresh": datetime.fromtimestamp(
                    self._last_refresh, tz=timezone.utc
                ).strftime("%H:%M:%S") if self._last_refresh else "heç vaxt",
            }


_monitor: Optional[NewsMonitor] = None


def get_monitor(auto_start: bool = True) -> NewsMonitor:
    global _monitor
    if _monitor is None:
        _monitor = NewsMonitor()
        if auto_start:
            _monitor.start()
    return _monitor