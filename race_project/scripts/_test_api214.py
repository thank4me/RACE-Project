
"""Test API214_1 directly for 20260411 서울."""
import sys
sys.path.insert(0, '.')
from core.api_client import KRA_API_Client

client = KRA_API_Client()
result = client.get_historical_race_details(meet='1', date='20260411')
if result:
    print(f'응답 건수: {len(result)}')
    first = result[0]
    print(f'필드: {list(first.keys())}')
    for item in result[:5]:
        rc = item.get('rcNo')
        w = item.get('weather')
        t = item.get('track')
        print(f'  rcNo={rc} weather={w} track={t}')
else:
    print('NO DATA for 20260411 서울(meet=1)')

# 부산경남 테스트
result2 = client.get_historical_race_details(meet='2', date='20260401')
if result2:
    print(f'\n부산경남 20260401 응답: {len(result2)}건')
    for item in result2[:3]:
        print(f"  rcNo={item.get('rcNo')} weather={item.get('weather')}")
else:
    print('\nNO DATA for 20260401 부산경남(meet=2)')
