
import sys
from pathlib import Path
import requests
from dotenv import load_dotenv
import os
import json

sys.path.append(str(Path(__file__).resolve().parent.parent))
load_dotenv("c:/Work/RACE/.env")

key = os.getenv("KRA_SERVICE_KEY", "")
url = "https://apis.data.go.kr/B551015/API214_1/RaceDetailResult_1"

# 서울(meet=1) 2022-01-08 전체 조회 (rc_no 필터 없이)
params = {
    "serviceKey": key,
    "rc_date": "20220108",
    "meet": "1",
    "numOfRows": "100",
    "pageNo": "1",
    "_type": "json"
}

resp = requests.get(url, params=params, timeout=15)
print(f"Status: {resp.status_code}")
data = resp.json()
body = data.get("response", {}).get("body", {})
items_container = body.get("items", {})
items = items_container.get("item", [])
if isinstance(items, dict):
    items = [items]
print(f"Total items: {len(items)}")
if items:
    # 경주번호 분포 확인
    rc_nos = sorted(set(str(i.get("rcNo")) for i in items))
    print(f"Available rc_no list: {rc_nos}")
