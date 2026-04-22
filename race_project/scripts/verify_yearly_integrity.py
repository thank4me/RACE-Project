from __future__ import annotations

import sqlite3
from pathlib import Path


def db_path() -> Path:
    return Path("c:/Work/RACE/db/KRA_QUAD.db")


def scalar(cur: sqlite3.Cursor, q: str, params: tuple) -> int:
    return int(cur.execute(q, params).fetchone()[0])


def check_year(cur: sqlite3.Cursor, year: int) -> None:
    start = f"{year}0101"
    end = f"{year}1231"
    p = (start, end)

    races = scalar(cur, "SELECT COUNT(1) FROM races WHERE race_date BETWEEN ? AND ?", p)
    entries = scalar(cur, "SELECT COUNT(1) FROM race_entries WHERE race_date BETWEEN ? AND ?", p)
    results = scalar(cur, "SELECT COUNT(1) FROM race_results WHERE race_date BETWEEN ? AND ?", p)

    dup_races = scalar(
        cur,
        """
        SELECT COUNT(1) FROM (
          SELECT race_date, track_code, rc_no, COUNT(1) c
          FROM races
          WHERE race_date BETWEEN ? AND ?
          GROUP BY race_date, track_code, rc_no
          HAVING c > 1
        )
        """,
        p,
    )
    dup_entries = scalar(
        cur,
        """
        SELECT COUNT(1) FROM (
          SELECT race_date, track_code, rc_no, chul_no, COUNT(1) c
          FROM race_entries
          WHERE race_date BETWEEN ? AND ?
          GROUP BY race_date, track_code, rc_no, chul_no
          HAVING c > 1
        )
        """,
        p,
    )
    dup_results = scalar(
        cur,
        """
        SELECT COUNT(1) FROM (
          SELECT race_date, track_code, rc_no, chul_no, COUNT(1) c
          FROM race_results
          WHERE race_date BETWEEN ? AND ?
          GROUP BY race_date, track_code, rc_no, chul_no
          HAVING c > 1
        )
        """,
        p,
    )

    miss_headers_norm = scalar(
        cur,
        """
        SELECT COUNT(1)
        FROM race_entries e
        LEFT JOIN races r
          ON e.race_date=r.race_date
         AND (CASE e.track_code
                WHEN '1' THEN '서울'
                WHEN '2' THEN '부산경남'
                WHEN '3' THEN '제주'
                ELSE e.track_code
              END)=
             (CASE r.track_code
                WHEN '1' THEN '서울'
                WHEN '2' THEN '부산경남'
                WHEN '3' THEN '제주'
                ELSE r.track_code
              END)
         AND e.rc_no=r.rc_no
        WHERE e.race_date BETWEEN ? AND ?
          AND r.race_date IS NULL
        """,
        p,
    )

    miss_entries_norm = scalar(
        cur,
        """
        SELECT COUNT(1)
        FROM race_results rr
        LEFT JOIN race_entries e
          ON rr.race_date=e.race_date
         AND (CASE rr.track_code
                WHEN '1' THEN '서울'
                WHEN '2' THEN '부산경남'
                WHEN '3' THEN '제주'
                ELSE rr.track_code
              END)=
             (CASE e.track_code
                WHEN '1' THEN '서울'
                WHEN '2' THEN '부산경남'
                WHEN '3' THEN '제주'
                ELSE e.track_code
              END)
         AND rr.rc_no=e.rc_no
         AND rr.chul_no=e.chul_no
        WHERE rr.race_date BETWEEN ? AND ?
          AND e.race_date IS NULL
        """,
        p,
    )

    ord99_with_result_norm = scalar(
        cur,
        """
        SELECT COUNT(1)
        FROM race_results rr
        JOIN race_entries e
          ON rr.race_date=e.race_date
         AND (CASE rr.track_code
                WHEN '1' THEN '서울'
                WHEN '2' THEN '부산경남'
                WHEN '3' THEN '제주'
                ELSE rr.track_code
              END)=
             (CASE e.track_code
                WHEN '1' THEN '서울'
                WHEN '2' THEN '부산경남'
                WHEN '3' THEN '제주'
                ELSE e.track_code
              END)
         AND rr.rc_no=e.rc_no
         AND rr.chul_no=e.chul_no
        WHERE rr.race_date BETWEEN ? AND ?
          AND e.ord = 99
        """,
        p,
    )

    print(f"\n=== {year} ===")
    print(f"rows: races={races}, race_entries={entries}, race_results={results}")
    print(f"dup_keys: races={dup_races}, entries={dup_entries}, results={dup_results}")
    print(f"join_missing(normalized): entries->races={miss_headers_norm}, results->entries={miss_entries_norm}")
    print(f"ord_mismatch(normalized, e.ord=99 with result)={ord99_with_result_norm}")


def main() -> None:
    db = db_path()
    print("db:", db)
    if not db.exists():
        raise SystemExit("DB file missing")
    con = sqlite3.connect(str(db))
    cur = con.cursor()
    for y in (2022, 2023, 2024, 2025):
        check_year(cur, y)
    con.close()


if __name__ == "__main__":
    main()

