
import requests
import json

SERVICE_KEY = "62a7852c14eb292619031fde9c43c6548f3bb8045f6cb269826daff9b680f75c"
URL = "https://apis.data.go.kr/B551015/API214_1/RaceDetailResult_1"

def check_fields(date, meet):
    params = {
        "serviceKey": SERVICE_KEY,
        "rc_date": date,
        "meet": meet,
        "numOfRows": "1",
        "pageNo": "1",
        "_type": "json"
    }
    try:
        resp = requests.get(URL, params=params, timeout=10)
        if resp.status_code == 200:
            data = resp.json()
            items = data.get("response", {}).get("body", {}).get("items", {}).get("item", [])
            if items:
                item = items[0] if isinstance(items, list) else items
                print(f"Data for {date}:")
                for key in sorted(item.keys()):
                    print(f"  {key}: {item[key]}")
            else:
                print(f"No items found for {date}")
        else:
            print(f"Error {resp.status_code}: {resp.text}")
    except Exception as e:
        print(f"Exception: {e}")

check_fields("20220107", "3")
