from __future__ import annotations

import sqlite3
from pathlib import Path


def main() -> None:
    db = Path("c:/Work/RACE/db/KRA_QUAD.db")
    if not db.exists():
        raise SystemExit(f"DB missing: {db}")

    con = sqlite3.connect(str(db))
    cur = con.cursor()

    # 1) Delete numeric rows that would collide with existing Korean-code rows
    # races
    cur.execute(
        """
        DELETE FROM races
        WHERE track_code IN ('1','2','3')
          AND EXISTS (
            SELECT 1
            FROM races k
            WHERE k.race_date = races.race_date
              AND k.rc_no = races.rc_no
              AND k.track_code = CASE races.track_code
                  WHEN '1' THEN '서울'
                  WHEN '2' THEN '부산경남'
                  WHEN '3' THEN '제주'
                END
          )
        """
    )
    print(f"races: deleted_colliding_numeric_rows={cur.rowcount}")

    # race_entries
    cur.execute(
        """
        DELETE FROM race_entries
        WHERE track_code IN ('1','2','3')
          AND EXISTS (
            SELECT 1
            FROM race_entries k
            WHERE k.race_date = race_entries.race_date
              AND k.rc_no = race_entries.rc_no
              AND k.chul_no = race_entries.chul_no
              AND k.track_code = CASE race_entries.track_code
                  WHEN '1' THEN '서울'
                  WHEN '2' THEN '부산경남'
                  WHEN '3' THEN '제주'
                END
          )
        """
    )
    print(f"race_entries: deleted_colliding_numeric_rows={cur.rowcount}")

    # race_results
    cur.execute(
        """
        DELETE FROM race_results
        WHERE track_code IN ('1','2','3')
          AND EXISTS (
            SELECT 1
            FROM race_results k
            WHERE k.race_date = race_results.race_date
              AND k.rc_no = race_results.rc_no
              AND k.chul_no = race_results.chul_no
              AND k.track_code = CASE race_results.track_code
                  WHEN '1' THEN '서울'
                  WHEN '2' THEN '부산경남'
                  WHEN '3' THEN '제주'
                END
          )
        """
    )
    print(f"race_results: deleted_colliding_numeric_rows={cur.rowcount}")

    # 2) Normalize remaining numeric rows
    for table in ("races", "race_entries", "race_results"):
        cur.execute(
            f"""
            UPDATE {table}
            SET track_code = CASE track_code
                WHEN '1' THEN '서울'
                WHEN '2' THEN '부산경남'
                WHEN '3' THEN '제주'
                ELSE track_code
            END
            WHERE track_code IN ('1', '2', '3')
            """
        )
        print(f"{table}: updated_rows={cur.rowcount}")

    con.commit()
    con.close()
    print("track_code normalization applied")


if __name__ == "__main__":
    main()

