
import requests
import json

SERVICE_KEY = "62a7852c14eb292619031fde9c43c6548f3bb8045f6cb269826daff9b680f75c"
BASE_URL = "http://apis.data.go.kr/B551015"

def test_api(name, url, params):
    print(f"--- Testing {name} ---")
    full_params = params.copy()
    full_params["serviceKey"] = SERVICE_KEY
    try:
        resp = requests.get(url, params=full_params, timeout=10)
        if resp.status_code == 200:
            text = resp.text
            if "<item>" in text or "\"item\"" in text:
                print("SUCCESS: Data found!")
            else:
                print("EMPTY: No data found.")
        else:
            print(f"ERROR {resp.status_code}: {resp.text}")
    except Exception as e:
        print(f"EXCEPTION: {e}")
    print("\n")

# Jeju Test: 20230106
DATE_JEJU = "20230106"
print(f"==== Testing JEJU ({DATE_JEJU}) ====")
test_api("API 4_3 (Jeju, meet=2)", f"{BASE_URL}/raceResult_3/raceResult_3", {"rc_date": DATE_JEJU, "meet": "2", "_type": "json"})
test_api("API 4_3 (Jeju, meet=3)", f"{BASE_URL}/raceResult_3/raceResult_3", {"rc_date": DATE_JEJU, "meet": "3", "_type": "json"})
test_api("API 26_2 (Jeju, meet=2)", f"{BASE_URL}/raceschedule/entrySheet_2", {"rcDate": DATE_JEJU, "meet": "2", "_type": "json"})
test_api("API 26_2 (Jeju, meet=3)", f"{BASE_URL}/raceschedule/entrySheet_2", {"rcDate": DATE_JEJU, "meet": "3", "_type": "json"})

# Busan Test: 20220107
DATE_BUSAN = "20220107"
print(f"==== Testing BUSAN ({DATE_BUSAN}) ====")
test_api("API 26_2 (Busan, meet=2)", f"{BASE_URL}/raceschedule/entrySheet_2", {"rcDate": DATE_BUSAN, "meet": "2", "_type": "json"})
test_api("API 26_2 (Busan, meet=3)", f"{BASE_URL}/raceschedule/entrySheet_2", {"rcDate": DATE_BUSAN, "meet": "3", "_type": "json"})
