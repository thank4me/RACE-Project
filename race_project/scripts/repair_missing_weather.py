"""
repair_missing_weather.py
─────────────────────────
weather / track_state 가 비어있는 races 레코드를 API4_3으로 복구합니다.
기존 refresh_backfilled_headers_from_api.py의 마커 조건(extra_json LIKE)을 제거하고
모든 missing_weather 레코드를 대상으로 합니다.

Usage:
  python race_project/scripts/repair_missing_weather.py [--execute] [--start-date YYYYMMDD] [--end-date YYYYMMDD] [--limit N]
"""
from __future__ import annotations

import argparse
import json
import re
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


def parse_float(value: Any, default: float = 0.0) -> float:
    if value is None:
        return default
    s = str(value).strip()
    if not s:
        return default
    m = re.search(r"[-+]?\d*\.?\d+", s)
    if not m:
        return default
    try:
        return float(m.group())
    except Exception:
        return default


def first_non_empty(item: dict[str, Any], keys: list[str], default: Any) -> Any:
    for k in keys:
        v = item.get(k)
        if v is not None and str(v).strip() != "":
            return v
    return default


def main() -> None:
    parser = argparse.ArgumentParser(description="Repair missing weather/track_state in races table")
    parser.add_argument("--execute", action="store_true", help="Apply DB updates (default: dry-run)")
    parser.add_argument("--limit", type=int, default=300, help="Max records to process")
    parser.add_argument("--start-date", default=None, help="Lower date bound YYYYMMDD (inclusive)")
    parser.add_argument("--end-date", default=None, help="Upper date bound YYYYMMDD (inclusive)")
    parser.add_argument("--order", choices=["ASC", "DESC"], default="ASC")
    parser.add_argument("--max-fail", type=int, default=10, help="Stop after N consecutive API failures")
    args = parser.parse_args()

    if not DB_PATH.exists():
        raise SystemExit(f"DB missing: {DB_PATH}")

    con = sqlite3.connect(str(DB_PATH))
    cur = con.cursor()

    # ── 대상 선정: weather가 비어있는 모든 레코드 (마커 조건 없음) ──
    conditions = ["(weather IS NULL OR weather = '')"]
    params: list[Any] = []

    if args.start_date:
        conditions.append("race_date >= ?")
        params.append(args.start_date)
    if args.end_date:
        conditions.append("race_date <= ?")
        params.append(args.end_date)

    where = "WHERE " + " AND ".join(conditions)
    q = f"""
    SELECT race_date, track_code, rc_no, distance, moisture, track_state, weather, extra_json
    FROM races
    {where}
    ORDER BY race_date {args.order}, track_code, rc_no
    LIMIT ?
    """
    params.append(int(args.limit))
    rows = cur.execute(q, tuple(params)).fetchall()
    total = len(rows)

    print(f"=== repair_missing_weather ({'EXECUTE' if args.execute else 'DRY-RUN'}) ===")
    print(f"targets    = {total}")
    if total == 0:
        con.close()
        return

    client = KRA_API_Client()
    success = 0
    no_api_data = 0
    skipped_no_meet = 0
    consecutive_fails = 0

    for race_date, track_code, rc_no, _dist, _mois, _state, _weather, extra_json in rows:
        if consecutive_fails >= args.max_fail:
            print(f"Stopped: {consecutive_fails} consecutive API failures.")
            break

        meet = TRACK_TO_MEET.get(str(track_code))
        if not meet:
            skipped_no_meet += 1
            continue

        api_rows = client.get_race_results(meet=meet, date=str(race_date), rc_no=str(rc_no))
        if not api_rows:
            no_api_data += 1
            consecutive_fails += 1
            print(f"  [NO DATA] {race_date} {track_code} rc={rc_no}")
            continue

        consecutive_fails = 0
        first = api_rows[0]

        distance = int(parse_float(first_non_empty(first, ["rcDist", "distance"], 0), 0.0))
        moisture = float(parse_float(first_non_empty(first, ["track", "moisture"], 0.0), 0.0))
        weather = str(first_non_empty(first, ["weather"], "")).strip()
        track_state = str(first_non_empty(first, ["track", "track_state"], "")).strip()

        # extra_json 업데이트
        existing_extra: dict[str, Any] = {}
        if extra_json:
            try:
                existing_extra = json.loads(str(extra_json))
                if not isinstance(existing_extra, dict):
                    existing_extra = {}
            except Exception:
                existing_extra = {}

        existing_extra.update({
            "source": "weather_repaired",
            "repaired_at": datetime.now().isoformat(timespec="seconds"),
            "api_rows": len(api_rows),
        })
        new_extra_json = json.dumps(existing_extra, ensure_ascii=False)

        if args.execute:
            cur.execute(
                """
                UPDATE races
                SET distance   = ?,
                    moisture   = ?,
                    track_state = ?,
                    weather    = ?,
                    extra_json = ?
                WHERE race_date=? AND track_code=? AND rc_no=?
                """,
                (distance, moisture, track_state, weather, new_extra_json,
                 race_date, track_code, rc_no),
            )
        else:
            print(f"  [OK] {race_date} {track_code} rc={rc_no} → weather='{weather}' dist={distance}")

        success += 1

    if args.execute:
        con.commit()
    con.close()

    print()
    print(f"success         = {success}")
    print(f"no_api_data     = {no_api_data}")
    print(f"skipped_no_meet = {skipped_no_meet}")


if __name__ == "__main__":
    main()
