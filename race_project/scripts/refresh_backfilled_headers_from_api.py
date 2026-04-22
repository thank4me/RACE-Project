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
    parser = argparse.ArgumentParser()
    parser.add_argument("--execute", action="store_true", help="Apply DB updates (default: dry-run)")
    parser.add_argument("--limit", type=int, default=200, help="Max headers to process")
    parser.add_argument("--start-date", default=None, help="Optional lower date bound YYYYMMDD")
    parser.add_argument("--end-date", default=None, help="Optional upper date bound YYYYMMDD")
    parser.add_argument("--order", choices=["ASC", "DESC"], default="DESC", help="Order by race_date (default: DESC)")
    parser.add_argument("--max-fail", type=int, default=5, help="Stop after N consecutive API failures")
    args = parser.parse_args()

    if not DB_PATH.exists():
        raise SystemExit(f"DB missing: {DB_PATH}")

    con = sqlite3.connect(str(DB_PATH))
    cur = con.cursor()

    where = "WHERE extra_json LIKE '%header_backfill_candidates%'"
    params: list[Any] = []
    if args.start_date:
        where += " AND race_date >= ?"
        params.append(args.start_date)
    if args.end_date:
        where += " AND race_date <= ?"
        params.append(args.end_date)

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
    print("targets=", total)
    if total == 0:
        con.close()
        return

    client = KRA_API_Client()

    success = 0
    no_api_data = 0
    consecutive_fails = 0

    for race_date, track_code, rc_no, _dist, _mois, _state, _weather, extra_json in rows:
        # 안전 장치: 연속 실패 시 루프 중단
        if consecutive_fails >= args.max_fail:
            print(f"Stopped: {consecutive_fails} consecutive API failures (no data).")
            break

        meet = TRACK_TO_MEET.get(str(track_code))
        if not meet:
            continue

        api_rows = client.get_race_results(meet=meet, date=str(race_date), rc_no=str(rc_no))
        if not api_rows:
            no_api_data += 1
            consecutive_fails += 1
            continue

        # 데이터 수집 성공 시 카운터 리셋
        consecutive_fails = 0

        first = api_rows[0]
        distance = int(parse_float(first_non_empty(first, ["rcDist", "distance"], 0), 0.0))
        moisture = float(parse_float(first_non_empty(first, ["track", "moisture"], 0.0), 0.0))
        weather = str(first_non_empty(first, ["weather"], "")).strip()
        track_state = str(first_non_empty(first, ["track", "track_state"], "")).strip()

        existing_extra: dict[str, Any] = {}
        if extra_json:
            try:
                existing_extra = json.loads(str(extra_json))
                if not isinstance(existing_extra, dict):
                    existing_extra = {}
            except Exception:
                existing_extra = {}

        existing_extra.update(
            {
                "source": "header_refreshed_from_api",
                "refreshed_at": datetime.now().isoformat(timespec="seconds"),
                "api_rows": len(api_rows),
            }
        )
        new_extra_json = json.dumps(existing_extra, ensure_ascii=False)

        if args.execute:
            cur.execute(
                """
                UPDATE races
                SET distance=?,
                    moisture=?,
                    track_state=?,
                    weather=?,
                    extra_json=?
                WHERE race_date=? AND track_code=? AND rc_no=?
                """,
                (
                    distance,
                    moisture,
                    track_state,
                    weather,
                    new_extra_json,
                    race_date,
                    track_code,
                    rc_no,
                ),
            )
        success += 1

    if args.execute:
        con.commit()
    con.close()

    print("mode=", "execute" if args.execute else "dry-run")
    print("refreshed_success=", success)
    print("no_api_data=", no_api_data)


if __name__ == "__main__":
    main()
