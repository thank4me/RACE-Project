
import requests

SERVICE_KEY = "62a7852c14eb292619031fde9c43c6548f3bb8045f6cb269826daff9b680f75c"
BASE_URL = "http://apis.data.go.kr/B551015"

def test_api_214_variants(date, meet):
    print(f"--- Testing API 214_1 Variants ---")
    
    variants = [
        {"url": f"{BASE_URL}/API214_1/RaceDetailResult_1", "key_name": "serviceKey"},
        {"url": f"{BASE_URL}/API214_1/RaceDetailResult_1", "key_name": "ServiceKey"},
        {"url": f"{BASE_URL}/API214_1", "key_name": "serviceKey"},
        {"url": f"{BASE_URL}/API214_1", "key_name": "ServiceKey"},
    ]
    
    for v in variants:
        params = {
            v["key_name"]: SERVICE_KEY,
            "rc_date": date,
            "meet": meet,
            "numOfRows": "10",
            "pageNo": "1"
        }
        try:
            resp = requests.get(v["url"], params=params, timeout=10)
            print(f"URL: {v['url']} | Key: {v['key_name']} | Status: {resp.status_code}")
            if resp.status_code == 200:
                print(f"SUCCESS! Length: {len(resp.text)}")
                print(f"Sample: {resp.text[:200]}")
            else:
                print(f"ERROR: {resp.text[:100]}")
        except Exception as e:
            print(f"EXCEPTION: {e}")
        print("-" * 30)

test_api_214_variants("20220107", "3")
