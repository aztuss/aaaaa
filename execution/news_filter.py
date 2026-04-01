import sys as _sys, os as _os
_sys.path.insert(0, _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__))))

"""
execution/news_filter.py
========================
Bot üçün xəbər filtri — NewsMonitor ilə inteqrasiya.
"""

from typing import Optional
from logger.trade_logger import get_logger
from config import settings

log = get_logger("news_filter")


class NewsFilter:
    def __init__(self):
        self.enabled  = settings.ENABLE_NEWS_FILTER
        self._monitor = None

        if self.enabled:
            try:
                from news.news_monitor import get_monitor
                self._monitor = get_monitor(auto_start=True)
                log.info("NewsFilter: NewsMonitor ilə qoşuldu — AKTİV")
            except Exception as e:
                log.warning(f"NewsFilter: Monitor başlamadı: {e} — DEAKTİV")
                self.enabled = False
        else:
            log.info("NewsFilter: DEAKTİV — bütün simvollar keçir")

    def is_safe_to_trade(self, symbol: str) -> tuple[bool, str]:
        if not self.enabled or self._monitor is None:
            return True, "Xəbər filtri deaktiv"
        blocked, reason = self._monitor.is_symbol_blocked(symbol)
        if blocked:
            return False, f"Xəbər bloku: {reason}"
        return True, f"{symbol}: xəbər filtri keçdi"

    def get_latest_for_symbol(self, symbol: str, limit: int = 5):
        if self._monitor is None:
            return []
        return self._monitor.get_for_symbol(symbol)[:limit]

    def get_dashboard_summary(self) -> dict:
        if self._monitor is None:
            return {"enabled": False}
        return {"enabled": True, **self._monitor.summary()}


_filter_instance: Optional[NewsFilter] = None


def get_news_filter() -> NewsFilter:
    global _filter_instance
    if _filter_instance is None:
        _filter_instance = NewsFilter()
    return _filter_instance