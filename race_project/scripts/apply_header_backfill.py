from __future__ import annotations

import argparse
import sqlite3
from pathlib import Path


DB_PATH = Path("c:/Work/RACE/db/KRA_QUAD.db")


def scalar(cur: sqlite3.Cursor, q: str, params: tuple = ()) -> int:
    return int(cur.execute(q, params).fetchone()[0])


def main() -> None:
    parser = argparse.ArgumentParser(description="Backfill missing rows in races from race_header_backfill_candidates")
    parser.add_argument("--execute", action="store_true", help="Apply INSERTs (default: dry-run)")
    parser.add_argument("--start-date", default=None, help="Optional start date YYYYMMDD")
    parser.add_argument("--end-date", default=None, help="Optional end date YYYYMMDD")
    args = parser.parse_args()

    if not DB_PATH.exists():
        raise SystemExit(f"DB not found: {DB_PATH}")

    con = sqlite3.connect(str(DB_PATH))
    cur = con.cursor()

    where = "WHERE 1=1"
    params: list[str] = []
    if args.start_date:
        where += " AND c.race_date >= ?"
        params.append(args.start_date)
    if args.end_date:
        where += " AND c.race_date <= ?"
        params.append(args.end_date)

    # Candidates that still do not have a header.
    candidate_sql = f"""
    SELECT c.race_date, c.track_code, c.rc_no, c.runner_count
    FROM race_header_backfill_candidates c
    LEFT JOIN races r
      ON c.race_date=r.race_date AND c.track_code=r.track_code AND c.rc_no=r.rc_no
    {where}
      AND r.race_date IS NULL
    """

    missing_now = scalar(cur, f"SELECT COUNT(1) FROM ({candidate_sql}) x", tuple(params))
    print("backfill_candidates_missing_now=", missing_now)

    if not args.execute:
        print("mode=dry-run (no changes applied)")
        con.close()
        return

    insert_sql = f"""
    INSERT INTO races (
      race_date, track_code, rc_no,
      distance, moisture, track_state, weather, temp, extra_json
    )
    SELECT
      c.race_date, c.track_code, c.rc_no,
      0 AS distance,
      0.0 AS moisture,
      '' AS track_state,
      '' AS weather,
      0.0 AS temp,
      '{{"source":"header_backfill_candidates","runner_count":' || c.runner_count || '}}' AS extra_json
    FROM race_header_backfill_candidates c
    LEFT JOIN races r
      ON c.race_date=r.race_date AND c.track_code=r.track_code AND c.rc_no=r.rc_no
    {where}
      AND r.race_date IS NULL
    """
    cur.execute(insert_sql, tuple(params))
    inserted = cur.rowcount
    con.commit()

    remaining = scalar(cur, f"SELECT COUNT(1) FROM ({candidate_sql}) x", tuple(params))
    print("mode=execute")
    print("inserted_headers=", inserted)
    print("remaining_missing_headers=", remaining)
    con.close()


if __name__ == "__main__":
    main()

