import sys as _sys, os as _os
_sys.path.insert(0, _os.path.dirname(_os.path.abspath(__file__)))

"""
find_simplefx_api.py
====================
SimpleFX-in düzgün API URL-ini tapır.
Bunu bir dəfə işlət, nəticəni mənə göstər.

  python find_simplefx_api.py
"""

import requests
import sys

print("\n🔍 SimpleFX API URL axtarılır...\n")

CLIENT_ID     = ""
CLIENT_SECRET = ""

# .env-dən oxu
try:
    from config import settings
    CLIENT_ID     = settings.SIMPLEFX_CLIENT_ID
    CLIENT_SECRET = settings.SIMPLEFX_CLIENT_SECRET
    print(f"✅ Credentials .env-dən oxundu")
    print(f"   CLIENT_ID: {CLIENT_ID[:6]}...")
except Exception as e:
    print(f"❌ .env oxunmadı: {e}")
    sys.exit(1)

HEADERS = {"Content-Type": "application/x-www-form-urlencoded"}
DATA    = {
    "grant_type":    "client_credentials",
    "client_id":     CLIENT_ID,
    "client_secret": CLIENT_SECRET,
}

# Bütün mümkün token URL-ləri
TOKEN_URLS = [
    "https://simplefx.com/connect/token",
    "https://app.simplefx.com/connect/token",
    "https://api.simplefx.com/connect/token",
    "https://simplefx.com/api/connect/token",
    "https://auth.simplefx.com/connect/token",
    "https://simplefx.com/oauth/token",
    "https://simplefx.com/identity/connect/token",
]

print("\n--- Token URL-ləri sınanır ---\n")
found_url = None
for url in TOKEN_URLS:
    try:
        r = requests.post(url, headers=HEADERS, data=DATA, timeout=8)
        status = r.status_code
        if status == 200:
            print(f"✅ TAPILDI! {url}  →  HTTP {status}")
            print(f"   Token: {r.json().get('access_token','')[:20]}...")
            found_url = url
            break
        elif status == 400:
            print(f"⚠️  {url}  →  HTTP {status} (URL düzgündür, credentials yanlış ola bilər)")
            print(f"   Cavab: {r.text[:100]}")
            found_url = url
        elif status == 401:
            print(f"⚠️  {url}  →  HTTP {status} (URL düzgündür, auth uğursuz)")
            found_url = url
        else:
            print(f"❌ {url}  →  HTTP {status}")
    except requests.exceptions.ConnectionError:
        print(f"❌ {url}  →  Bağlantı xətası")
    except Exception as e:
        print(f"❌ {url}  →  {e}")

print()
if found_url:
    print(f"💡 Düzgün URL: {found_url}")
    print(f"   Bu URL-i mənə göstər — broker/simplefx_client.py-da yeniləyəcəm")
else:
    print("❌ Heç bir URL işləmədi")
    print()
    print("Etmək lazım olan:")
    print("  1. simplefx.com saytına daxil ol")
    print("  2. Settings → API bölməsinə keç")
    print("  3. 'API Documentation' linkini tap")
    print("  4. Token endpoint URL-ini mənə göstər")