
import requests
import urllib.parse

SERVICE_KEY = "62a7852c14eb292619031fde9c43c6548f3bb8045f6cb269826daff9b680f75c"
# Decoded key might be needed if the portal one is encoded. 
# But the one in .env looks like a UUID/HEX string, which usually doesn't need unquoting.
# Nevertheless, we will try both.

BASE_URL_HTTPS = "https://apis.data.go.kr/B551015/API214_1/RaceDetailResult_1"

def test_config(name, url, key, key_name, date, meet, extra_params=None):
    print(f"[{name}]")
    params = {
        key_name: key,
        "rc_date": date,
        "meet": meet,
        "numOfRows": "10",
        "pageNo": "1"
    }
    if extra_params:
        params.update(extra_params)
    
    try:
        # We manually build the URL to ensure the key is not double-encoded if we use unquoted key.
        # But requests.get(url, params=...) is usually fine if the key is already decoded.
        resp = requests.get(url, params=params, timeout=15)
        print(f"URL snippet: {resp.url[:120]}...")
        print(f"Status: {resp.status_code}")
        if resp.status_code == 200:
            print(f"SUCCESS! First 200 chars: {resp.text[:200]}")
            if "<item>" in resp.text or "\"item\"" in resp.text:
                print(">> DATA FOUND <<")
            else:
                print(">> EMPTY RESPONSE <<")
        else:
            print(f"FAILED: {resp.text[:200]}")
    except Exception as e:
        print(f"EXCEPTION: {e}")
    print("-" * 50)

# Test Targets
DATES = ["20220107", "20240107"] # Old ghost date and a recent date

for date in DATES:
    print(f"####### TESTING DATE: {date} #######")
    
    # Config 1: HTTPS + serviceKey (small s) + raw key
    test_config("HTTPS + serviceKey", BASE_URL_HTTPS, SERVICE_KEY, "serviceKey", date, "3")
    
    # Config 2: HTTPS + ServiceKey (Big S) + raw key
    test_config("HTTPS + ServiceKey", BASE_URL_HTTPS, SERVICE_KEY, "ServiceKey", date, "3")
    
    # Config 3: HTTPS + serviceKey + _type=json
    test_config("HTTPS + serviceKey + JSON", BASE_URL_HTTPS, SERVICE_KEY, "serviceKey", date, "3", {"_type": "json"})

    # Config 4: Unquoted key (in case it was encoded)
    unquoted_key = urllib.parse.unquote(SERVICE_KEY)
    if unquoted_key != SERVICE_KEY:
        test_config("HTTPS + serviceKey + Unquoted", BASE_URL_HTTPS, unquoted_key, "serviceKey", date, "3")
