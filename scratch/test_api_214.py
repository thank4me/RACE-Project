
import requests
import xml.etree.ElementTree as ET

SERVICE_KEY = "62a7852c14eb292619031fde9c43c6548f3bb8045f6cb269826daff9b680f75c"
BASE_URL = "http://apis.data.go.kr/B551015"

def test_api_214(date, meet):
    print(f"--- Testing API 214_1 (Date={date}, Meet={meet}) ---")
    url = f"{BASE_URL}/API214_1/RaceDetailResult_1"
    params = {
        "ServiceKey": SERVICE_KEY,
        "rc_date": date,
        "meet": meet,
        "numOfRows": "10",
        "pageNo": "1"
    }
    try:
        resp = requests.get(url, params=params, timeout=10)
        print(f"Status: {resp.status_code}")
        if resp.status_code == 200:
            text = resp.text
            print(f"Response (first 500 chars): {text[:500]}")
            if "<item>" in text:
                print("SUCCESS: Data items found!")
                root = ET.fromstring(text)
                items = root.findall(".//item")
                if items:
                    first = items[0]
                    # Check for track and weather
                    track = first.findtext("track")
                    weather = first.findtext("weather")
                    dist = first.findtext("rcDist")
                    print(f"Sample Item: Track='{track}', Weather='{weather}', Dist='{dist}'")
            else:
                print("EMPTY: No data items found.")
        else:
            print(f"ERROR: {resp.text}")
    except Exception as e:
        print(f"EXCEPTION: {e}")
    print("\n")

# Target: 2022-01-07 Busan (The ghost race)
# API 214_1 meet: 3:부경
test_api_214("20220107", "3")
