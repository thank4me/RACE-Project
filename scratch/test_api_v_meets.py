
import requests
import json

SERVICE_KEY = "62a7852c14eb292619031fde9c43c6548f3bb8045f6cb269826daff9b680f75c"
BASE_URL = "http://apis.data.go.kr/B551015"

def test_api(name, url, params):
    print(f"--- Testing {name} ---")
    print(f"URL: {url}")
    print(f"Params: {params}")
    try:
        # ServiceKey should not be double encoded. 
        # requests will encode it if we pass it in params.
        # But KRA API often requires the encoded key as-is.
        # We will use a string for the full URL to avoid encoding issues if needed.
        full_params = params.copy()
        full_params["serviceKey"] = SERVICE_KEY
        
        resp = requests.get(url, params=full_params, timeout=10)
        print(f"Status: {resp.status_code}")
        if resp.status_code == 200:
            text = resp.text
            print(f"Response (first 500 chars): {text[:500]}")
            if "<item>" in text or "\"item\"" in text:
                print("SUCCESS: Data items found!")
            else:
                print("EMPTY: No data items found.")
        else:
            print(f"ERROR: {resp.text}")
    except Exception as e:
        print(f"EXCEPTION: {e}")
    print("\n")

# Target: 2022-01-07 Busan (The ghost race)
DATE = "20220107"
RC_NO = "8"

# Test API4_3 (Current Main)
test_api("API4_3 (Meet=2 - Current Busan)", f"{BASE_URL}/raceResult_3/raceResult_3", {"rc_date": DATE, "meet": "2", "_type": "json"})
test_api("API4_3 (Meet=3 - Potential Busan)", f"{BASE_URL}/raceResult_3/raceResult_3", {"rc_date": DATE, "meet": "3", "_type": "json"})

# Test API26_2 (Current Fallback)
test_api("API26_2 (Meet=2 - Current Busan)", f"{BASE_URL}/raceschedule/entrySheet_2", {"rcDate": DATE, "meet": "2", "_type": "json"})
test_api("API26_2 (Meet=3 - Potential Busan)", f"{BASE_URL}/raceschedule/entrySheet_2", {"rcDate": DATE, "meet": "3", "_type": "json"})

# Test API 227 (Detailed Results)
# Based on doc: http://apis.data.go.kr/B551015/racedetailresult/getracedetailresult
# meet: 1:서울, 2:제주, 3:부경
test_api("API 227 (Meet=3 - Busan per doc)", f"{BASE_URL}/racedetailresult/getracedetailresult", {"rc_date": DATE, "meet": "3", "rc_no": RC_NO})
test_api("API 227 (Meet=2 - Just in case)", f"{BASE_URL}/racedetailresult/getracedetailresult", {"rc_date": DATE, "meet": "2", "rc_no": RC_NO})
