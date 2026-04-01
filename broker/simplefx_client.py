import os as _os
import sys as _sys
import sys as _sys, os as _os
_sys.path.insert(0, _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__))))
_sys.path.insert(0, _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__))))

import time
from typing import Optional
import requests
from config import settings
from logger.trade_logger import get_logger

log = get_logger("simplefx_client")

# SimpleFX-in rəsmi REST API ünvanı (rest. ilə başlayır)
_BASE_URL      = "https://rest.simplefx.com/api/v3"
_AUTH_URL      = f"{_BASE_URL}/auth/key"
_ORDERS_URL    = f"{_BASE_URL}/trading/orders/market"
_POSITIONS_URL = f"{_BASE_URL}/trading/positions"
_ACCOUNTS_URL  = f"{_BASE_URL}/accounts"
_CLOSE_URL     = f"{_BASE_URL}/trading/orders/close"

class SimpleFXClient:

    def __init__(self):
        self._token = None
        self._token_exp = 0.0
        self._session = requests.Session()
        
        # BRAUZER MASKASI 1: Bütün sessiya üçün təyin edirik
        self._session.headers.update({
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36"
        })

    def _ensure_token(self):
        if self._token and time.time() < self._token_exp - 30:
            return True

        if not settings.SIMPLEFX_CLIENT_ID or not settings.SIMPLEFX_CLIENT_SECRET:
            log.error("SimpleFX credentials .env faylinda yoxdur")
            return False

        try:
            resp = requests.post(
                _AUTH_URL,
                headers={
                    "Content-Type": "application/json",
                    # BRAUZER MASKASI 2: Giriş (Auth) sorğusu üçün
                    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36"
                },
                json={
                    "clientId": settings.SIMPLEFX_CLIENT_ID,
                    "clientSecret": settings.SIMPLEFX_CLIENT_SECRET,
                },
                timeout=10,
            )

            if resp.status_code == 200:
                body = resp.json()
                token = (
                    body.get("data", {}).get("token")
                    or body.get("token")
                    or body.get("accessToken")
                    or body.get("access_token")
                )
                if not token:
                    log.error(f"SimpleFX: token cavabda tapilmadi: {body}")
                    return False

                self._token = token
                self._token_exp = time.time() + 3600
                self._session.headers.update({
                    "Authorization": f"Bearer {token}",
                    "Content-Type": "application/json",
                })
                log.info("SimpleFX: token alindi")
                return True
            else:
                log.error(f"SimpleFX auth ugursuz: HTTP {resp.status_code} — {resp.text[:200]}")
                return False

        except Exception as e:
            log.error(f"SimpleFX auth xetasi: {e}")
            return False

    def get_accounts(self):
        if not self._ensure_token():
            return []
        try:
            resp = self._session.get(_ACCOUNTS_URL, timeout=10)
            resp.raise_for_status()
            body = resp.json()
            if isinstance(body, list):
                return body
            return body.get("data", body.get("accounts", []))
        except Exception as e:
            log.error(f"SimpleFX get_accounts: {e}")
            return []

    def get_account(self):
        accounts = self.get_accounts()
        if not accounts:
            return None
        for acc in accounts:
            acc_id = str(acc.get("id", acc.get("accountId", "")))
            if str(settings.SIMPLEFX_ACCOUNT_ID) in acc_id:
                return acc
        return accounts[0] if accounts else None

    def get_balance(self):
        acc = self.get_account()
        if acc:
            for key in ("balance", "Balance", "equity", "Equity", "freeMargin"):
                if key in acc:
                    return float(acc[key])
        return None

    def place_market_order(self, symbol, direction, lot_size, stop_loss, take_profit, comment="TradingBot"):
        if not self._ensure_token():
            return None
            
        # Parametrləri config faylından alırıq
        from config import settings
        
        # .env faylındakı hesab nömrəsini təmizləyib rəqəm kimi götürürük
        try:
            real_account_id = int(str(settings.SIMPLEFX_ACCOUNT_ID).strip())
        except:
            log.error("SimpleFX: .env faylinda SIMPLEFX_ACCOUNT_ID sehvdir!")
            return None
            
        side = "buy" if direction == "BUY" else "sell"
        payload = {
            "accountId": real_account_id,  # İndi bura dəqiq "3100512" gedəcək!
            "symbol": symbol,
            "side": side,
            "volume": lot_size,
            "stopLoss": stop_loss,
            "takeProfit": take_profit,
            "comment": comment,
        }

        sl_str = f"{stop_loss:.5f}" if stop_loss is not None else "None"
        tp_str = f"{take_profit:.5f}" if take_profit is not None else "None"

        log.info(f"SimpleFX: sifaris → {direction} {symbol} lot={lot_size} SL={sl_str} TP={tp_str} (Hesab: {real_account_id})")

        try:
            resp = self._session.post(_ORDERS_URL, json=payload, timeout=15)
            if resp.status_code in (200, 201):
                data = resp.json()
                order_id = data.get("data", {}).get("orderId") or data.get("orderId") or data.get("id") or "ok"
                log.info(f"SimpleFX: sifaris verildi ID={order_id}")
                return data
            else:
                log.error(f"SimpleFX: sifaris redd edildi HTTP {resp.status_code}: {resp.text[:200]}")
                return None
        except Exception as e:
            log.error(f"SimpleFX place_market_order xetasi: {e}")
            return None

    def get_open_positions(self):
        if not self._ensure_token():
            return []
        try:
            resp = self._session.get(_POSITIONS_URL, params={"accountId": settings.SIMPLEFX_ACCOUNT_ID}, timeout=10)
            resp.raise_for_status()
            data = resp.json()
            if isinstance(data, list):
                return data
            return data.get("data", data.get("positions", []))
        except Exception as e:
            log.error(f"SimpleFX get_open_positions: {e}")
            return []

    def close_position(self, position_id, volume=None):
        if not self._ensure_token():
            return False
        payload = {
            "accountId": settings.SIMPLEFX_ACCOUNT_ID,
            "positionId": position_id,
        }
        if volume is not None:
            payload["volume"] = volume
        try:
            resp = self._session.post(_CLOSE_URL, json=payload, timeout=10)
            if resp.status_code in (200, 201):
                log.info(f"SimpleFX: pozisiya {position_id} baglandi")
                return True
            log.error(f"SimpleFX close: HTTP {resp.status_code}: {resp.text[:100]}")
            return False
        except Exception as e:
            log.error(f"SimpleFX close_position: {e}")
            return False

    def test_connection(self):
        log.info("SimpleFX API baglantisi test edilir...")
        if not self._ensure_token():
            log.error("SimpleFX: UGURSUZ (auth)")
            return False
        accounts = self.get_accounts()
        if accounts:
            log.info(f"SimpleFX: UGURLU — {len(accounts)} hesab tapildi")
            for acc in accounts:
                acc_id = acc.get("id", acc.get("accountId", "?"))
                balance = acc.get("balance", acc.get("Balance", "?"))
                typ = acc.get("type", acc.get("accountType", ""))
                log.info(f"  Hesab: {acc_id} | Balans: {balance} | Tip: {typ}")
            return True
        log.warning("SimpleFX: token OK amma hesab tapilmadi — account ID-ni yoxla")
        return False

_client = None

def get_client():
    global _client
    if _client is None:
        _client = SimpleFXClient()
    return _client

# TEST BLOKU (Fayl birbaşa işlədiləndə çalışacaq)
if __name__ == "__main__":
    client = get_client()
    success = client.test_connection()
    if success:
        print("\n🎉 Təbriklər! SimpleFX bağlantısı uğurla quruldu.")
        balance = client.get_balance()
        print(f"💰 Cari Balansınız: {balance}")
    else:
        print("\n❌ Bağlantı qura bilmədik. Zəhmət olmasa .env faylındakı məlumatları yoxlayın.")