import sys as _sys, os as _os
_sys.path.insert(0, _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__))))

"""
news/news_fetcher.py — düzəldilmiş versiya
- Tarix parse problemi həll edildi
- Impact açar sözləri genişləndirildi
- Kateqoriya aşkarlama gücləndirildi
"""

import time
import hashlib
import re
import xml.etree.ElementTree as ET
from dataclasses import dataclass, field
from datetime import datetime, timezone, timedelta
from typing import Optional
import threading
import requests

from logger.trade_logger import get_logger

log = get_logger("news_fetcher")


@dataclass
class NewsItem:
    id:        str
    title:     str
    summary:   str
    source:    str
    url:       str
    category:  str
    impact:    str
    affects:   list[str]
    published: datetime
    raw:       dict = field(default_factory=dict, repr=False)

    def age_minutes(self) -> float:
        return (datetime.now(timezone.utc) - self.published).total_seconds() / 60

    def is_fresh(self, max_minutes: int = 240) -> bool:
        return self.age_minutes() <= max_minutes


KEYWORD_MAP = {
    "bitcoin":           ["BTCUSD"],
    "btc":               ["BTCUSD"],
    "ethereum":          ["ETHUSD"],
    "eth ":              ["ETHUSD"],
    "solana":            ["SOLUSD"],
    "sol ":              ["SOLUSD"],
    "crypto":            ["BTCUSD","ETHUSD","SOLUSD"],
    "defi":              ["ETHUSD","SOLUSD"],
    "blockchain":        ["BTCUSD","ETHUSD","SOLUSD"],
    "altcoin":           ["ETHUSD","SOLUSD"],
    "staking":           ["ETHUSD","SOLUSD"],
    "halving":           ["BTCUSD"],
    "binance":           ["BTCUSD","ETHUSD","SOLUSD"],
    "coinbase":          ["BTCUSD","ETHUSD"],
    "digital asset":     ["BTCUSD","ETHUSD"],
    "fed ":              ["EURUSD","GBPUSD","USDJPY","USDCHF","AUDUSD","USDCAD","US500"],
    "federal reserve":   ["EURUSD","GBPUSD","USDJPY","US500"],
    "fomc":              ["EURUSD","GBPUSD","USDJPY","US500"],
    "powell":            ["EURUSD","GBPUSD","USDJPY","US500"],
    "dollar":            ["EURUSD","GBPUSD","USDJPY","USDCHF","AUDUSD","USDCAD"],
    "usd":               ["EURUSD","GBPUSD","USDJPY","USDCHF","AUDUSD","USDCAD"],
    "ecb":               ["EURUSD","EURGBP","EURJPY"],
    "euro":              ["EURUSD","EURGBP","EURJPY"],
    "eur/":              ["EURUSD","EURGBP","EURJPY"],
    "bank of england":   ["GBPUSD","EURGBP","GBPJPY"],
    "boe":               ["GBPUSD","EURGBP","GBPJPY"],
    "pound":             ["GBPUSD","EURGBP","GBPJPY"],
    "gbp":               ["GBPUSD","EURGBP","GBPJPY"],
    "gbp/usd":           ["GBPUSD"],
    "bank of japan":     ["USDJPY","EURJPY","GBPJPY"],
    "boj":               ["USDJPY","EURJPY","GBPJPY"],
    "yen":               ["USDJPY","EURJPY","GBPJPY"],
    "jpy":               ["USDJPY","EURJPY","GBPJPY"],
    "rba":               ["AUDUSD"],
    "australia":         ["AUDUSD"],
    "aud":               ["AUDUSD"],
    "canada":            ["USDCAD"],
    "cad":               ["USDCAD"],
    "snb":               ["USDCHF"],
    "swiss":             ["USDCHF"],
    "chf":               ["USDCHF"],
    "nzd":               ["NZDUSD"],
    "rbnz":              ["NZDUSD"],
    "cpi":               ["EURUSD","GBPUSD","USDJPY","BTCUSD","US500"],
    "inflation":         ["EURUSD","GBPUSD","USDJPY","BTCUSD","US500"],
    "interest rate":     ["EURUSD","GBPUSD","USDJPY","US500"],
    "rate decision":     ["EURUSD","GBPUSD","USDJPY","US500"],
    "nfp":               ["EURUSD","GBPUSD","USDJPY","US500"],
    "jobs report":       ["EURUSD","GBPUSD","US500"],
    "gdp":               ["EURUSD","GBPUSD","USDJPY","US500"],
    "recession":         ["EURUSD","GBPUSD","US500","BTCUSD"],
    "tariff":            ["EURUSD","USDCAD","AUDUSD","US500","US100"],
    "trade war":         ["EURUSD","USDCAD","AUDUSD","US500","US100"],
    "trump":             ["EURUSD","US500","US100","BTCUSD"],
    "nasdaq":            ["US100"],
    "s&p":               ["US500"],
    "s&p 500":           ["US500"],
    "dow":               ["US30"],
    "dax":               ["DE40"],
    "ftse":              ["UK100"],
    "wall street":       ["US500","US100","US30"],
    "stock market":      ["US500","US100","US30"],
    "tech stock":        ["US100"],
    "apple":             ["AAPL.US","US100"],
    "aapl":              ["AAPL.US","US100"],
    "iphone":            ["AAPL.US","US100"],
    "foldable":          ["AAPL.US","US100"],
    "microsoft":         ["MSFT.US","US100"],
    "msft":              ["MSFT.US","US100"],
    "azure":             ["MSFT.US","US100"],
    "nvidia":            ["NVDA.US","US100"],
    "nvda":              ["NVDA.US","US100"],
    "tesla":             ["TSLA.US","US100"],
    "tsla":              ["TSLA.US","US100"],
    "amazon":            ["AMZN.US","US500"],
    "amzn":              ["AMZN.US","US500"],
    "ai ":               ["NVDA.US","MSFT.US","US100"],
    "artificial intelligence": ["NVDA.US","MSFT.US","US100"],
    "gold":              ["USDCHF","AUDUSD","US500"],
    "oil":               ["USDCAD","US30","UK100"],
    "crude":             ["USDCAD","US30","UK100"],
    "opec":              ["USDCAD","UK100","US30"],
    "hormuz":            ["USDCAD","UK100","US30","ETHUSD"],
    "iran":              ["USDCAD","UK100","US30","EURUSD","BTCUSD"],
    "war":               ["EURUSD","USDCHF","US500","BTCUSD"],
    "geopolit":          ["EURUSD","USDCHF","US500","BTCUSD"],
    "energy":            ["USDCAD","UK100","US30"],
    "fertilizer":        ["USDCAD","AUDUSD"],
    "china":             ["AUDUSD","NZDUSD","US500"],
    "imf":               ["EURUSD","GBPUSD","US500"],
    "cash":              ["EURUSD","US500","BTCUSD"],
    "purchasing power":  ["EURUSD","BTCUSD","US500"],
    "depression":        ["US500","US100","BTCUSD","EURUSD"],
    "debt":              ["EURUSD","GBPUSD","US500"],
    "bankruptcy":        ["US500","US100"],
    "ray dalio":         ["US500","BTCUSD","EURUSD"],
    "portfolio":         ["US500","US100","BTCUSD"],
}

IMPACT_KEYWORDS = {
    "high": [
        "fed","fomc","federal reserve","ecb","boe","boj","cpi","inflation",
        "nfp","gdp","rate decision","interest rate","emergency","crisis",
        "crash","record","halving","etf approval","powell","lagarde",
        "recession","war","iran","hormuz","tariff","trade war","trump",
        "sanctions","geopolit","opec","oil price","gold price","rate hike",
        "rate cut","jobs report","unemployment","earnings","revenue miss",
        "revenue beat","bankruptcy","default","collapse","surge","plunge",
        "foldable iphone","ai training","nationwide",
    ],
    "medium": [
        "earnings","revenue","trade","unemployment","pmi","retail sales",
        "housing","manufacturing","imf","world bank","forecast","outlook",
        "merger","acquisition","ipo","dividend","buyback","guidance",
        "ray dalio","portfolio","purchasing power","down payment",
        "debt","food brand","beer","preview",
    ],
}


def _make_id(title: str, source: str) -> str:
    return hashlib.md5(f"{source}:{title}".encode()).hexdigest()[:12]


def _detect_affects(text: str) -> list[str]:
    text_lower = text.lower()
    found = set()
    for kw, syms in KEYWORD_MAP.items():
        if kw in text_lower:
            found.update(syms)
    return sorted(found) if found else ["GENERAL"]


def _detect_impact(text: str) -> str:
    text_lower = text.lower()
    for kw in IMPACT_KEYWORDS["high"]:
        if kw in text_lower:
            return "high"
    for kw in IMPACT_KEYWORDS["medium"]:
        if kw in text_lower:
            return "medium"
    return "low"


def _detect_category(text: str, affects: list[str]) -> str:
    t = text.lower()
    if any(k in t for k in ["bitcoin","ethereum","crypto","btc","eth ","sol ","defi","blockchain","nft","token","altcoin","staking","halving","binance","coinbase"]):
        return "crypto"
    if any(k in t for k in ["apple","microsoft","nvidia","tesla","amazon","earnings","aapl","msft","nvda","tsla","amzn","iphone","azure","foldable","snap-on","spacemod","dalio"]):
        return "stock"
    if any(k in t for k in ["nasdaq","s&p","dow jones","dax","ftse","wall street","stock market","index"]):
        return "index"
    if any(k in t for k in ["gold","oil","crude","opec","hormuz","fertilizer","natural gas","commodity","energy price"]):
        return "commodity"
    if any(k in t for k in ["fed ","fomc","ecb","boe","boj","cpi","inflation","interest rate","nfp","gdp","recession","tariff","trade war","trump","iran","war","geopolit","imf","debt","bankruptcy","depression","cash","purchasing power","medicare","beer","food brand","jpmorgan"]):
        return "macro"
    if any(k in t for k in ["forex","currency","dollar","euro","pound","yen","exchange rate","gbp/usd","eur/usd","usd/jpy","fx "]):
        return "forex"
    for a in affects:
        if a in ["BTCUSD","ETHUSD","SOLUSD"]: return "crypto"
        if a in ["AAPL.US","MSFT.US","NVDA.US","TSLA.US","AMZN.US"]: return "stock"
        if a in ["US100","US500","US30","DE40","UK100"]: return "index"
    return "macro"


def _parse_rss_date(s: str) -> Optional[datetime]:
    """
    Bütün ümumi RSS tarix formatlarını parse edir.
    Uğursuz olarsa None qaytarır.
    """
    if not s:
        return None
    s = s.strip()
    # GMT → +0000
    s = s.replace("GMT", "+0000").replace("  ", " ")

    formats = [
        "%a, %d %b %Y %H:%M:%S %z",
        "%a, %d %b %Y %H:%M:%S %Z",
        "%d %b %Y %H:%M:%S %z",
        "%Y-%m-%dT%H:%M:%S%z",
        "%Y-%m-%dT%H:%M:%SZ",
        "%Y-%m-%dT%H:%M:%S.%f%z",
        "%Y-%m-%d %H:%M:%S",
        "%Y-%m-%d",
    ]
    for fmt in formats:
        try:
            dt = datetime.strptime(s, fmt)
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=timezone.utc)
            else:
                dt = dt.astimezone(timezone.utc)
            return dt
        except ValueError:
            continue

    # Son çarə: email.utils ilə parse
    try:
        from email.utils import parsedate_to_datetime
        dt = parsedate_to_datetime(s)
        return dt.astimezone(timezone.utc)
    except Exception:
        pass

    return None


class NewsFetcher:
    HEADERS = {"User-Agent": "Mozilla/5.0 TradingBot/1.0"}
    TIMEOUT = 10

    def __init__(self):
        self._cache: dict[str, NewsItem] = {}
        self._lock = threading.Lock()

    def fetch_all(self, max_age_minutes: int = 240) -> list[NewsItem]:
        fetchers = [
            self._fetch_cryptopanic,
            self._fetch_yahoo_finance_rss,
            self._fetch_investing_rss,
            self._fetch_marketwatch_rss,
            self._fetch_reuters_rss,
            self._fetch_fxstreet_rss,
        ]
        new_count = 0
        for fn in fetchers:
            try:
                items = fn()
                with self._lock:
                    for item in items:
                        if item.id not in self._cache:
                            self._cache[item.id] = item
                            new_count += 1
            except Exception as e:
                log.warning(f"{fn.__name__} xətası: {e}")

        cutoff = datetime.now(timezone.utc) - timedelta(hours=6)
        with self._lock:
            self._cache = {k: v for k, v in self._cache.items() if v.published >= cutoff}

        if new_count:
            log.info(f"{new_count} yeni xəbər, cəmi: {len(self._cache)}")

        result = [v for v in self._cache.values() if v.is_fresh(max_age_minutes)]
        result.sort(key=lambda x: x.published, reverse=True)
        return result

    def fetch_by_category(self, category: str, max_age_minutes: int = 240) -> list[NewsItem]:
        return [n for n in self.fetch_all(max_age_minutes) if n.category == category]

    def fetch_by_symbol(self, symbol: str, max_age_minutes: int = 240) -> list[NewsItem]:
        return [n for n in self.fetch_all(max_age_minutes) if symbol in n.affects]

    def fetch_high_impact(self, max_age_minutes: int = 60) -> list[NewsItem]:
        return [n for n in self.fetch_all(max_age_minutes) if n.impact == "high"]

    def _fetch_cryptopanic(self) -> list[NewsItem]:
        url = "https://cryptopanic.com/api/v1/posts/?auth_token=public&public=true&kind=news"
        try:
            resp = requests.get(url, headers=self.HEADERS, timeout=self.TIMEOUT)
            if resp.status_code != 200:
                return []
            items = []
            for post in resp.json().get("results", [])[:20]:
                title   = post.get("title", "")
                summary = post.get("body") or title
                pub_str = post.get("published_at", "")
                pub     = _parse_rss_date(pub_str) or datetime.now(timezone.utc)
                affects = _detect_affects(title)
                sym_map = {"BTC":"BTCUSD","ETH":"ETHUSD","SOL":"SOLUSD"}
                for c in post.get("currencies", []):
                    mapped = sym_map.get(c.get("code",""))
                    if mapped and mapped not in affects:
                        affects.append(mapped)
                affects = sorted(set(affects)) or ["BTCUSD"]
                items.append(NewsItem(
                    id=_make_id(title,"cryptopanic"), title=title,
                    summary=summary[:200], source="CryptoPanic", url=post.get("url",""),
                    category="crypto", impact=_detect_impact(title),
                    affects=affects, published=pub, raw=post,
                ))
            return items
        except Exception as e:
            log.debug(f"CryptoPanic: {e}")
            return []

    def _fetch_yahoo_finance_rss(self) -> list[NewsItem]:
        feeds = [
            "https://finance.yahoo.com/news/rssindex",
            "https://finance.yahoo.com/rss/headline?s=AAPL",
            "https://finance.yahoo.com/rss/headline?s=MSFT",
            "https://finance.yahoo.com/rss/headline?s=NVDA",
            "https://finance.yahoo.com/rss/headline?s=TSLA",
            "https://finance.yahoo.com/rss/headline?s=AMZN",
            "https://finance.yahoo.com/rss/headline?s=BTC-USD",
        ]
        items = []
        for url in feeds:
            try:
                resp = requests.get(url, headers=self.HEADERS, timeout=self.TIMEOUT)
                if resp.status_code == 200:
                    items.extend(self._parse_rss(resp.text, "Yahoo Finance"))
                time.sleep(0.3)
            except Exception as e:
                log.debug(f"Yahoo RSS: {e}")
        return items

    def _fetch_investing_rss(self) -> list[NewsItem]:
        feeds = [
            "https://www.investing.com/rss/news.rss",
            "https://www.investing.com/rss/market_overview.rss",
        ]
        items = []
        for url in feeds:
            try:
                resp = requests.get(url, headers=self.HEADERS, timeout=self.TIMEOUT)
                if resp.status_code == 200:
                    items.extend(self._parse_rss(resp.text, "Investing.com"))
                time.sleep(0.3)
            except Exception as e:
                log.debug(f"Investing.com RSS: {e}")
        return items

    def _fetch_marketwatch_rss(self) -> list[NewsItem]:
        feeds = [
            "https://feeds.content.dowjones.io/public/rss/mw_topstories",
            "https://feeds.content.dowjones.io/public/rss/mw_marketpulse",
        ]
        items = []
        for url in feeds:
            try:
                resp = requests.get(url, headers=self.HEADERS, timeout=self.TIMEOUT)
                if resp.status_code == 200:
                    items.extend(self._parse_rss(resp.text, "MarketWatch"))
                time.sleep(0.3)
            except Exception as e:
                log.debug(f"MarketWatch RSS: {e}")
        return items

    def _fetch_reuters_rss(self) -> list[NewsItem]:
        feeds = [
            "https://feeds.reuters.com/reuters/businessNews",
            "https://feeds.reuters.com/reuters/technologyNews",
        ]
        items = []
        for url in feeds:
            try:
                resp = requests.get(url, headers=self.HEADERS, timeout=self.TIMEOUT)
                if resp.status_code == 200:
                    items.extend(self._parse_rss(resp.text, "Reuters"))
                time.sleep(0.3)
            except Exception as e:
                log.debug(f"Reuters RSS: {e}")
        return items

    def _fetch_fxstreet_rss(self) -> list[NewsItem]:
        try:
            resp = requests.get(
                "https://www.fxstreet.com/rss/news",
                headers=self.HEADERS, timeout=self.TIMEOUT
            )
            if resp.status_code == 200:
                return self._parse_rss(resp.text, "FXStreet")
        except Exception as e:
            log.debug(f"FXStreet RSS: {e}")
        return []

    def _parse_rss(self, xml_text: str, source: str) -> list[NewsItem]:
        items = []
        try:
            root = ET.fromstring(xml_text)
            ns   = {"dc": "http://purl.org/dc/elements/1.1/"}
            for item in root.iter("item"):
                title   = (item.findtext("title") or "").strip()
                summary = (item.findtext("description") or
                           item.findtext("summary") or "").strip()
                link    = (item.findtext("link") or "").strip()
                pub_str = (item.findtext("pubDate") or
                           item.findtext("dc:date", namespaces=ns) or "")

                if not title:
                    continue

                # HTML taglarını sil
                summary = re.sub(r"<[^>]+>", "", summary)[:300]

                # Tarix parse
                pub = _parse_rss_date(pub_str)
                if pub is None:
                    # Tarix yoxdursa — son 1 saatın içi say
                    pub = datetime.now(timezone.utc) - timedelta(minutes=30)

                full_text = f"{title} {summary}"
                affects   = _detect_affects(full_text)
                impact    = _detect_impact(full_text)
                category  = _detect_category(full_text, affects)

                items.append(NewsItem(
                    id        = _make_id(title, source),
                    title     = title,
                    summary   = summary,
                    source    = source,
                    url       = link,
                    category  = category,
                    impact    = impact,
                    affects   = affects,
                    published = pub,
                ))
        except ET.ParseError as e:
            log.debug(f"RSS parse xətası ({source}): {e}")
        return items