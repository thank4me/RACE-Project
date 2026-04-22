
import requests

# 이전 키 (429 떴던 키)
old_key = "62a7852c14eb292619031fde9c43c6548f3bb8045f6cb269826daff9b680f75c"

url = "https://apis.data.go.kr/B551015/API214_1/RaceDetailResult_1"
params = {
    "serviceKey": old_key,
    "rc_date": "20260412",
    "meet": "1",
    "rc_no": "1",
    "_type": "json"
}

resp = requests.get(url, params=params, timeout=10)
print(f"Old Key Status Code: {resp.status_code}")
print(f"Old Key Response: {resp.text[:200]}")
