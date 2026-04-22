from __future__ import annotations

import sqlite3
from pathlib import Path


DB_PATH = Path("c:/Work/RACE/db/KRA_QUAD.db")
OUTPUT_SQL = Path("c:/Work/RACE/race_project/scripts/recovery_plan.sql")


def q_scalar(cur: sqlite3.Cursor, query: str, params: tuple = ()) -> int:
    return int(cur.execute(query, params).fetchone()[0])


def year_range(year: int) -> tuple[str, str]:
    return (f"{year}0101", f"{year}1231")


def report_year(cur: sqlite3.Cursor, year: int) -> dict[str, int]:
    start, end = year_range(year)
    p = (start, end)
    metrics = {
        "races": q_scalar(cur, "SELECT COUNT(1) FROM races WHERE race_date BETWEEN ? AND ?", p),
        "entries": q_scalar(cur, "SELECT COUNT(1) FROM race_entries WHERE race_date BETWEEN ? AND ?", p),
        "results": q_scalar(cur, "SELECT COUNT(1) FROM race_results WHERE race_date BETWEEN ? AND ?", p),
        "entry_missing_header": q_scalar(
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
        ),
        "result_missing_entry": q_scalar(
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
        ),
        "ord99_with_result": q_scalar(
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
              AND e.ord=99
            """,
            p,
        ),
    }
    return metrics


def write_recovery_sql() -> None:
    sql = """-- Recovery Plan for KRA_QUAD.db
-- NOTE: Review each step before execution.
-- All statements are prepared as operational runbook, not auto-executed.

-- 0) Safety backup (run in shell before SQL execution)
-- copy c:\\Work\\RACE\\db\\KRA_QUAD.db c:\\Work\\RACE\\db\\KRA_QUAD_backup_before_recovery.db

-- 1) Track code normalization (numeric -> Korean names)
BEGIN TRANSACTION;
UPDATE races
SET track_code = CASE track_code
  WHEN '1' THEN '서울'
  WHEN '2' THEN '부산경남'
  WHEN '3' THEN '제주'
  ELSE track_code
END
WHERE track_code IN ('1','2','3');

UPDATE race_entries
SET track_code = CASE track_code
  WHEN '1' THEN '서울'
  WHEN '2' THEN '부산경남'
  WHEN '3' THEN '제주'
  ELSE track_code
END
WHERE track_code IN ('1','2','3');

UPDATE race_results
SET track_code = CASE track_code
  WHEN '1' THEN '서울'
  WHEN '2' THEN '부산경남'
  WHEN '3' THEN '제주'
  ELSE track_code
END
WHERE track_code IN ('1','2','3');
COMMIT;

-- 2) Inspect entries that still miss race headers (post-normalization)
SELECT e.race_date, e.track_code, e.rc_no, COUNT(1) AS missing_entries
FROM race_entries e
LEFT JOIN races r
  ON e.race_date=r.race_date
 AND e.track_code=r.track_code
 AND e.rc_no=r.rc_no
WHERE r.race_date IS NULL
GROUP BY e.race_date, e.track_code, e.rc_no
ORDER BY missing_entries DESC
LIMIT 200;

-- 3) Temporarily quarantine suspicious results linked to ord=99 entries
--    (Recommended instead of blind delete)
CREATE TABLE IF NOT EXISTS race_results_quarantine AS
SELECT rr.*
FROM race_results rr
JOIN race_entries e
  ON rr.race_date=e.race_date
 AND rr.track_code=e.track_code
 AND rr.rc_no=e.rc_no
 AND rr.chul_no=e.chul_no
WHERE e.ord=99
  AND rr.race_date BETWEEN '20250101' AND '20251231';

-- 4) Optional cleanup after human review
-- DELETE FROM race_results
-- WHERE (race_date, track_code, rc_no, chul_no) IN (
--   SELECT race_date, track_code, rc_no, chul_no FROM race_results_quarantine
-- );

-- 5) Build missing header candidates from entries (for manual/controlled backfill)
SELECT e.race_date, e.track_code, e.rc_no,
       MAX(COALESCE(e.extra, '{}')) AS candidate_extra,
       COUNT(1) AS runner_count
FROM race_entries e
LEFT JOIN races r
  ON e.race_date=r.race_date
 AND e.track_code=r.track_code
 AND e.rc_no=r.rc_no
WHERE r.race_date IS NULL
GROUP BY e.race_date, e.track_code, e.rc_no
ORDER BY e.race_date, e.track_code, e.rc_no
LIMIT 500;
"""
    OUTPUT_SQL.write_text(sql, encoding="utf-8")


def main() -> None:
    if not DB_PATH.exists():
        raise SystemExit(f"DB not found: {DB_PATH}")
    con = sqlite3.connect(str(DB_PATH))
    cur = con.cursor()

    print("=== Yearly Recovery Priorities ===")
    for y in (2022, 2023, 2024, 2025):
        m = report_year(cur, y)
        print(
            f"{y}: races={m['races']}, entries={m['entries']}, results={m['results']}, "
            f"entry_missing_header={m['entry_missing_header']}, "
            f"result_missing_entry={m['result_missing_entry']}, "
            f"ord99_with_result={m['ord99_with_result']}"
        )

    print("\n=== Global Track Code Distribution ===")
    for t in ("races", "race_entries", "race_results"):
        rows = cur.execute(
            f"SELECT track_code, COUNT(1) c FROM {t} GROUP BY track_code ORDER BY c DESC LIMIT 10"
        ).fetchall()
        print(f"{t}: {rows}")

    write_recovery_sql()
    print(f"\nRecovery SQL generated: {OUTPUT_SQL}")
    con.close()


if __name__ == "__main__":
    main()

