"""
repair_weather_via_api214.py
────────────────────────────
weather='' (weather_repaired 처리됐지만 빈문자열) 레코드를
API214_1(get_historical_race_details)로 복구합니다.

- API214_1은 날짜+경마장 전체를 한 번에 반환하므로 효율적
- 같은 날 다른 rc_no에서 weather를 꺼내 적용
- API26_2(출마표)는 weather가 없어 빈값 반환 → 이를 보완

Usage:
  python race_project/scripts/repair_weather_via_api214.py [--execute] [--start-date YYYYMMDD] [--end-date YYYYMMDD]
"""
from __future__ import annotations

import argparse
import json
import sqlite3
import sys
from datetime import datetime
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from core.api_client import KRA_API_Client  # noqa: E402

DB_PATH = Path("c:/Work/RACE/db/KRA_QUAD.db")
TRACK_TO_MEET = {"서울": "1", "부산경남": "2", "제주": "3"}


def main() -> None:
    parser = argparse.ArgumentParser(description="Repair weather via API214_1")
    parser.add_argument("--execute", action="store_true", help="Apply DB updates (default: dry-run)")
    parser.add_argument("--start-date", default=None, help="Lower date bound YYYYMMDD")
    parser.add_argument("--end-date", default=None, help="Upper date bound YYYYMMDD")
    args = parser.parse_args()

    if not DB_PATH.exists():
        raise SystemExit(f"DB missing: {DB_PATH}")

    con = sqlite3.connect(str(DB_PATH))
    cur = con.cursor()

    # 대상: weather_repaired 처리됐지만 여전히 빈문자열인 레코드
    conditions = ["weather = ''", "extra_json LIKE '%weather_repaired%'"]
    params: list[Any] = []
    if args.start_date:
        conditions.append("race_date >= ?")
        params.append(args.start_date)
    if args.end_date:
        conditions.append("race_date <= ?")
        params.append(args.end_date)

    where = "WHERE " + " AND ".join(conditions)
    rows = cur.execute(f"""
        SELECT DISTINCT race_date, track_code
        FROM races {where}
        ORDER BY race_date ASC, track_code
    """, params).fetchall()

    total_dates = len(rows)
    print(f"=== repair_weather_via_api214 ({'EXECUTE' if args.execute else 'DRY-RUN'}) ===")
    print(f"대상 날짜+경마장 조합: {total_dates}건\n")

    if total_dates == 0:
        con.close()
        return

    client = KRA_API_Client()
    success_dates = 0
    no_weather_dates = 0
    no_api_dates = 0

    for race_date, track_code in rows:
        meet = TRACK_TO_MEET.get(str(track_code))
        if not meet:
            continue

        # API214_1로 해당 날짜/경마장 전체 경주 조회
        api_rows = client.get_historical_race_details(meet=meet, date=str(race_date))
        if not api_rows:
            print(f"  [NO API DATA] {race_date} {track_code}")
            no_api_dates += 1
            continue

        # weather가 있는 레코드 찾기 (어떤 rc_no든 상관없음 — 같은 날 같은 경마장)
        weather_val = ""
        track_val = ""
        for item in api_rows:
            w = str(item.get("weather") or "").strip()
            t = str(item.get("track") or "").strip()
            if w:
                weather_val = w
                track_val = t
                break

        if not weather_val:
            print(f"  [NO WEATHER] {race_date} {track_code} (API214 응답에 weather 없음)")
            no_weather_dates += 1
            continue

        print(f"  [OK] {race_date} {track_code} → weather='{weather_val}' track='{track_val}'")
        success_dates += 1

        if args.execute:
            cur.execute("""
                UPDATE races
                SET weather = ?,
                    track_state = CASE WHEN (track_state IS NULL OR track_state='') THEN ? ELSE track_state END,
                    extra_json = json_set(
                        COALESCE(extra_json, '{}'),
                        '$.weather_source', 'api214_1',
                        '$.weather_repaired_at', ?
                    )
                WHERE race_date = ? AND track_code = ?
                  AND (weather IS NULL OR weather = '')
            """, (weather_val, track_val,
                  datetime.now().isoformat(timespec="seconds"),
                  race_date, track_code))

    if args.execute:
        con.commit()
    con.close()

    print(f"\n=== 결과 ===")
    print(f"성공 (weather 복구): {success_dates}건")
    print(f"API 데이터 없음    : {no_api_dates}건")
    print(f"API weather 빈값   : {no_weather_dates}건")


if __name__ == "__main__":
    main()
