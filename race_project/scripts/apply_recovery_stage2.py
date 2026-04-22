from __future__ import annotations

import sqlite3
from pathlib import Path


DB_PATH = Path("c:/Work/RACE/db/KRA_QUAD.db")


def scalar(cur: sqlite3.Cursor, q: str, params: tuple = ()) -> int:
    return int(cur.execute(q, params).fetchone()[0])


def table_columns(cur: sqlite3.Cursor, table: str) -> set[str]:
    return {r[1] for r in cur.execute(f"PRAGMA table_info({table})").fetchall()}


def main() -> None:
    if not DB_PATH.exists():
        raise SystemExit(f"DB not found: {DB_PATH}")

    con = sqlite3.connect(str(DB_PATH))
    cur = con.cursor()
    rr_cols = table_columns(cur, "race_results")
    re_cols = table_columns(cur, "race_entries")

    # 1) Quarantine suspicious results linked to ord=99 entries (focus year 2025)
    std_col_expr = "rr.standardized_time" if "standardized_time" in rr_cols else "NULL"
    extra_expr = "rr.extra" if "extra" in rr_cols else "'{}'"
    finish_time_expr = "rr.finish_time" if "finish_time" in rr_cols else "NULL"
    diff_unit_expr = "rr.diff_unit" if "diff_unit" in rr_cols else "NULL"
    s1f_expr = "rr.s1f_ord" if "s1f_ord" in rr_cols else "NULL"
    g1f_expr = "rr.g1f_ord" if "g1f_ord" in rr_cols else "NULL"
    ord_expr = "rr.ord" if "ord" in rr_cols else "NULL"

    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS race_results_quarantine (
            race_date TEXT,
            track_code TEXT,
            rc_no INTEGER,
            chul_no INTEGER,
            ord INTEGER,
            finish_time REAL,
            diff_unit REAL,
            s1f_ord INTEGER,
            g1f_ord INTEGER,
            standardized_time REAL,
            extra TEXT,
            quarantined_at TEXT DEFAULT (strftime('%Y-%m-%d %H:%M:%f', 'now')),
            quarantine_reason TEXT
        )
        """
    )

    to_quarantine = scalar(
        cur,
        """
        SELECT COUNT(1)
        FROM race_results rr
        JOIN race_entries e
          ON rr.race_date=e.race_date
         AND rr.track_code=e.track_code
         AND rr.rc_no=e.rc_no
         AND rr.chul_no=e.chul_no
        WHERE rr.race_date BETWEEN '20250101' AND '20251231'
          AND e.ord = 99
        """,
    )

    cur.execute(
        f"""
        INSERT INTO race_results_quarantine
        (
            race_date, track_code, rc_no, chul_no,
            ord, finish_time, diff_unit, s1f_ord, g1f_ord, standardized_time, extra,
            quarantine_reason
        )
        SELECT
            rr.race_date, rr.track_code, rr.rc_no, rr.chul_no,
            {ord_expr}, {finish_time_expr}, {diff_unit_expr}, {s1f_expr}, {g1f_expr}, {std_col_expr}, {extra_expr},
            'entry_ord_99_conflict_2025'
        FROM race_results rr
        JOIN race_entries e
          ON rr.race_date=e.race_date
         AND rr.track_code=e.track_code
         AND rr.rc_no=e.rc_no
         AND rr.chul_no=e.chul_no
        WHERE rr.race_date BETWEEN '20250101' AND '20251231'
          AND e.ord = 99
        """
    )
    inserted_q = cur.rowcount

    cur.execute(
        """
        DELETE FROM race_results
        WHERE (race_date, track_code, rc_no, chul_no) IN (
            SELECT rr.race_date, rr.track_code, rr.rc_no, rr.chul_no
            FROM race_results rr
            JOIN race_entries e
              ON rr.race_date=e.race_date
             AND rr.track_code=e.track_code
             AND rr.rc_no=e.rc_no
             AND rr.chul_no=e.chul_no
            WHERE rr.race_date BETWEEN '20250101' AND '20251231'
              AND e.ord = 99
        )
        """
    )
    deleted_results = cur.rowcount

    # 2) Create header backfill candidate table from entries that miss races
    cur.execute("DROP TABLE IF EXISTS race_header_backfill_candidates")
    extra_candidate_expr = "MAX(COALESCE(e.extra, '{}'))" if "extra" in re_cols else "'{}'"
    cur.execute(
        """
        CREATE TABLE race_header_backfill_candidates AS
        SELECT
            e.race_date,
            e.track_code,
            e.rc_no,
            """
        + extra_candidate_expr
        + """
            AS candidate_extra,
            COUNT(1) AS runner_count
        FROM race_entries e
        LEFT JOIN races r
          ON e.race_date=r.race_date
         AND e.track_code=r.track_code
         AND e.rc_no=r.rc_no
        WHERE r.race_date IS NULL
        GROUP BY e.race_date, e.track_code, e.rc_no
        """
    )
    backfill_candidates = scalar(cur, "SELECT COUNT(1) FROM race_header_backfill_candidates")

    # Summary metrics after stage2
    ord_mismatch_after = scalar(
        cur,
        """
        SELECT COUNT(1)
        FROM race_results rr
        JOIN race_entries e
          ON rr.race_date=e.race_date
         AND rr.track_code=e.track_code
         AND rr.rc_no=e.rc_no
         AND rr.chul_no=e.chul_no
        WHERE rr.race_date BETWEEN '20250101' AND '20251231'
          AND e.ord = 99
        """,
    )
    missing_header_after = scalar(
        cur,
        """
        SELECT COUNT(1)
        FROM race_entries e
        LEFT JOIN races r
          ON e.race_date=r.race_date
         AND e.track_code=r.track_code
         AND e.rc_no=r.rc_no
        WHERE r.race_date IS NULL
        """,
    )

    con.commit()
    con.close()

    print("stage2_applied=True")
    print("to_quarantine_detected=", to_quarantine)
    print("quarantine_inserted=", inserted_q)
    print("race_results_deleted=", deleted_results)
    print("backfill_candidates=", backfill_candidates)
    print("ord99_with_results_after=", ord_mismatch_after)
    print("entries_missing_headers_after=", missing_header_after)


if __name__ == "__main__":
    main()

