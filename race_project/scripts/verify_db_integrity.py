from __future__ import annotations

import argparse
import sqlite3
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class CheckResult:
    name: str
    ok: bool
    detail: str


def _default_db_path() -> Path:
    # repo root is one level above race_project/
    project_root = Path(__file__).resolve().parents[1]
    return (project_root.parents[0] / "db" / "KRA_QUAD.db").resolve()


def _table_columns(cur: sqlite3.Cursor, table: str) -> set[str]:
    return {r[1] for r in cur.execute(f"PRAGMA table_info({table})").fetchall()}


def _scalar(cur: sqlite3.Cursor, q: str, params: tuple = ()) -> int:
    return int(cur.execute(q, params).fetchone()[0])


def _run(cur: sqlite3.Cursor, q: str, params: tuple = ()) -> list[tuple]:
    return list(cur.execute(q, params).fetchall())


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--db", default=str(_default_db_path()), help="Path to SQLite DB file")
    parser.add_argument("--scoped-start", default="20260401")
    parser.add_argument("--scoped-end", default="20260410")
    args = parser.parse_args()

    db = Path(args.db).expanduser().resolve()
    print("db:", db)
    if not db.exists():
        raise SystemExit("DB missing")

    con = sqlite3.connect(str(db))
    cur = con.cursor()

    tables = [r[0] for r in cur.execute("SELECT name FROM sqlite_master WHERE type='table' ORDER BY name")]
    required = {"races", "race_entries", "race_results"}
    missing = required - set(tables)
    if missing:
        raise SystemExit(f"Missing required tables: {sorted(missing)}")

    # Column expectations
    cols_races = _table_columns(cur, "races")
    cols_entries = _table_columns(cur, "race_entries")
    cols_results = _table_columns(cur, "race_results")
    for t, cols, need in [
        ("races", cols_races, {"race_date", "track_code", "rc_no"}),
        ("race_entries", cols_entries, {"race_date", "track_code", "rc_no", "chul_no"}),
        ("race_results", cols_results, {"race_date", "track_code", "rc_no", "chul_no"}),
    ]:
        miss = need - cols
        if miss:
            raise SystemExit(f"Table {t} missing columns: {sorted(miss)}")

    checks: list[CheckResult] = []

    # 1) Key uniqueness (should be unique per grain)
    dup_races = _scalar(
        cur,
        """
        SELECT COUNT(1) FROM (
          SELECT race_date, track_code, rc_no, COUNT(1) c
          FROM races
          GROUP BY race_date, track_code, rc_no
          HAVING c > 1
        )
        """,
    )
    checks.append(CheckResult("races key duplicates", dup_races == 0, f"duplicate_keys={dup_races}"))

    dup_entries = _scalar(
        cur,
        """
        SELECT COUNT(1) FROM (
          SELECT race_date, track_code, rc_no, chul_no, COUNT(1) c
          FROM race_entries
          GROUP BY race_date, track_code, rc_no, chul_no
          HAVING c > 1
        )
        """,
    )
    checks.append(CheckResult("race_entries key duplicates", dup_entries == 0, f"duplicate_keys={dup_entries}"))

    dup_results = _scalar(
        cur,
        """
        SELECT COUNT(1) FROM (
          SELECT race_date, track_code, rc_no, chul_no, COUNT(1) c
          FROM race_results
          GROUP BY race_date, track_code, rc_no, chul_no
          HAVING c > 1
        )
        """,
    )
    checks.append(CheckResult("race_results key duplicates", dup_results == 0, f"duplicate_keys={dup_results}"))

    # 2) Join integrity: entries must have a race header
    missing_race_for_entry = _scalar(
        cur,
        """
        SELECT COUNT(1)
        FROM race_entries e
        LEFT JOIN races r
          ON e.race_date=r.race_date AND e.track_code=r.track_code AND e.rc_no=r.rc_no
        WHERE r.race_date IS NULL
        """,
    )
    checks.append(
        CheckResult(
            "race_entries -> races coverage",
            missing_race_for_entry == 0,
            f"missing_headers={missing_race_for_entry}",
        )
    )

    # Some historical data uses numeric track_code ("1","2","3") while others use names ("서울","부산경남","제주").
    # Check coverage again after normalizing numeric codes to names (best-effort).
    missing_race_for_entry_norm = _scalar(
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
              END)=r.track_code
         AND e.rc_no=r.rc_no
        WHERE r.race_date IS NULL
        """,
    )
    checks.append(
        CheckResult(
            "race_entries -> races coverage (normalized track_code)",
            missing_race_for_entry_norm == 0,
            f"missing_headers={missing_race_for_entry_norm}",
        )
    )

    # 3) Join integrity: results should have corresponding entry row
    missing_entry_for_result = _scalar(
        cur,
        """
        SELECT COUNT(1)
        FROM race_results rr
        LEFT JOIN race_entries e
          ON rr.race_date=e.race_date AND rr.track_code=e.track_code AND rr.rc_no=e.rc_no AND rr.chul_no=e.chul_no
        WHERE e.race_date IS NULL
        """,
    )
    checks.append(
        CheckResult(
            "race_results -> race_entries coverage",
            missing_entry_for_result == 0,
            f"missing_entries={missing_entry_for_result}",
        )
    )

    missing_entry_for_result_norm = _scalar(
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
              END)=(CASE e.track_code
                WHEN '1' THEN '서울'
                WHEN '2' THEN '부산경남'
                WHEN '3' THEN '제주'
                ELSE e.track_code
              END)
         AND rr.rc_no=e.rc_no
         AND rr.chul_no=e.chul_no
        WHERE e.race_date IS NULL
        """,
    )
    checks.append(
        CheckResult(
            "race_results -> race_entries coverage (normalized track_code)",
            missing_entry_for_result_norm == 0,
            f"missing_entries={missing_entry_for_result_norm}",
        )
    )

    # 4) Ord sanity: ord should be in [1..99], and if results exist for a race, entries.ord should not be 99 for those runners
    ord_col = "ord" if "ord" in cols_entries else None
    if ord_col:
        out_of_range_ord = _scalar(
            cur,
            """
            SELECT COUNT(1)
            FROM race_entries
            WHERE ord IS NOT NULL AND (ord < 0 OR ord > 99)
            """,
        )
        checks.append(CheckResult("race_entries ord range", out_of_range_ord == 0, f"out_of_range={out_of_range_ord}"))

        # if a runner exists in race_results, then its ord in entries should not be 99
        ord_mismatch = _scalar(
            cur,
            """
            SELECT COUNT(1)
            FROM race_results rr
            JOIN race_entries e
              ON rr.race_date=e.race_date AND rr.track_code=e.track_code AND rr.rc_no=e.rc_no AND rr.chul_no=e.chul_no
            WHERE e.ord = 99
            """,
        )
        checks.append(
            CheckResult(
                "ord mismatch for runners with results",
                ord_mismatch == 0,
                f"entries_with_results_but_ord_99={ord_mismatch}",
            )
        )

        ord_mismatch_norm = _scalar(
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
                  END)=(CASE e.track_code
                    WHEN '1' THEN '서울'
                    WHEN '2' THEN '부산경남'
                    WHEN '3' THEN '제주'
                    ELSE e.track_code
                  END)
             AND rr.rc_no=e.rc_no
             AND rr.chul_no=e.chul_no
            WHERE e.ord = 99
            """,
        )
        checks.append(
            CheckResult(
                "ord mismatch for runners with results (normalized track_code)",
                ord_mismatch_norm == 0,
                f"entries_with_results_but_ord_99={ord_mismatch_norm}",
            )
        )

    # 5) Recent API test dates presence (if any)
    for d in ("20260401", "20260402"):
        n_races = _scalar(cur, "SELECT COUNT(1) FROM races WHERE race_date=?", (d,))
        n_entries = _scalar(cur, "SELECT COUNT(1) FROM race_entries WHERE race_date=?", (d,))
        checks.append(CheckResult(f"date {d} present", n_entries > 0 and n_races > 0, f"races={n_races} entries={n_entries}"))

    # 6) Scoped integrity for recent window (focus on pipeline correctness)
    scoped_start, scoped_end = str(args.scoped_start), str(args.scoped_end)
    missing_headers_scoped = _scalar(
        cur,
        """
        SELECT COUNT(1)
        FROM race_entries e
        LEFT JOIN races r
          ON e.race_date=r.race_date AND e.track_code=r.track_code AND e.rc_no=r.rc_no
        WHERE e.race_date BETWEEN ? AND ?
          AND r.race_date IS NULL
        """,
        (scoped_start, scoped_end),
    )
    checks.append(
        CheckResult(
            f"scoped entries->races coverage {scoped_start}..{scoped_end}",
            missing_headers_scoped == 0,
            f"missing_headers={missing_headers_scoped}",
        )
    )

    missing_results_entries_scoped = _scalar(
        cur,
        """
        SELECT COUNT(1)
        FROM race_results rr
        LEFT JOIN race_entries e
          ON rr.race_date=e.race_date AND rr.track_code=e.track_code AND rr.rc_no=e.rc_no AND rr.chul_no=e.chul_no
        WHERE rr.race_date BETWEEN ? AND ?
          AND e.race_date IS NULL
        """,
        (scoped_start, scoped_end),
    )
    checks.append(
        CheckResult(
            f"scoped results->entries coverage {scoped_start}..{scoped_end}",
            missing_results_entries_scoped == 0,
            f"missing_entries={missing_results_entries_scoped}",
        )
    )

    if ord_col:
        ord_mismatch_scoped = _scalar(
            cur,
            """
            SELECT COUNT(1)
            FROM race_results rr
            JOIN race_entries e
              ON rr.race_date=e.race_date AND rr.track_code=e.track_code AND rr.rc_no=e.rc_no AND rr.chul_no=e.chul_no
            WHERE rr.race_date BETWEEN ? AND ?
              AND e.ord = 99
            """,
            (scoped_start, scoped_end),
        )
        checks.append(
            CheckResult(
                f"scoped ord mismatch {scoped_start}..{scoped_end}",
                ord_mismatch_scoped == 0,
                f"entries_with_results_but_ord_99={ord_mismatch_scoped}",
            )
        )

    # Print results
    print("\n=== DB integrity checks ===")
    failed = 0
    for c in checks:
        status = "OK" if c.ok else "FAIL"
        print(f"- {status}: {c.name} :: {c.detail}")
        if not c.ok:
            failed += 1

    # If failures exist, print small samples for debugging.
    if failed:
        print("\n=== samples (first 10) for failures ===")
        if dup_entries:
            rows = _run(
                cur,
                """
                SELECT race_date, track_code, rc_no, chul_no, COUNT(1) c
                FROM race_entries
                GROUP BY race_date, track_code, rc_no, chul_no
                HAVING c > 1
                ORDER BY c DESC
                LIMIT 10
                """,
            )
            print("duplicate race_entries keys:", rows)

        if missing_race_for_entry:
            rows = _run(
                cur,
                """
                SELECT e.race_date, e.track_code, e.rc_no, COUNT(1) c
                FROM race_entries e
                LEFT JOIN races r
                  ON e.race_date=r.race_date AND e.track_code=r.track_code AND e.rc_no=r.rc_no
                WHERE r.race_date IS NULL
                GROUP BY e.race_date, e.track_code, e.rc_no
                ORDER BY c DESC
                LIMIT 10
                """,
            )
            print("entries missing race headers:", rows)

        if missing_race_for_entry_norm:
            rows = _run(
                cur,
                """
                SELECT e.race_date,
                       (CASE e.track_code WHEN '1' THEN '서울' WHEN '2' THEN '부산경남' WHEN '3' THEN '제주' ELSE e.track_code END) AS track_code_norm,
                       e.rc_no,
                       COUNT(1) c
                FROM race_entries e
                LEFT JOIN races r
                  ON e.race_date=r.race_date
                 AND (CASE e.track_code WHEN '1' THEN '서울' WHEN '2' THEN '부산경남' WHEN '3' THEN '제주' ELSE e.track_code END)=r.track_code
                 AND e.rc_no=r.rc_no
                WHERE r.race_date IS NULL
                GROUP BY e.race_date, track_code_norm, e.rc_no
                ORDER BY c DESC
                LIMIT 10
                """,
            )
            print("entries missing race headers (normalized track_code):", rows)

        if missing_entry_for_result:
            rows = _run(
                cur,
                """
                SELECT rr.race_date, rr.track_code, rr.rc_no, rr.chul_no
                FROM race_results rr
                LEFT JOIN race_entries e
                  ON rr.race_date=e.race_date AND rr.track_code=e.track_code AND rr.rc_no=e.rc_no AND rr.chul_no=e.chul_no
                WHERE e.race_date IS NULL
                LIMIT 10
                """,
            )
            print("results missing entries:", rows)

        if missing_entry_for_result_norm:
            rows = _run(
                cur,
                """
                SELECT rr.race_date,
                       (CASE rr.track_code WHEN '1' THEN '서울' WHEN '2' THEN '부산경남' WHEN '3' THEN '제주' ELSE rr.track_code END) AS track_code_norm,
                       rr.rc_no,
                       rr.chul_no
                FROM race_results rr
                LEFT JOIN race_entries e
                  ON rr.race_date=e.race_date
                 AND (CASE rr.track_code WHEN '1' THEN '서울' WHEN '2' THEN '부산경남' WHEN '3' THEN '제주' ELSE rr.track_code END)=
                     (CASE e.track_code WHEN '1' THEN '서울' WHEN '2' THEN '부산경남' WHEN '3' THEN '제주' ELSE e.track_code END)
                 AND rr.rc_no=e.rc_no
                 AND rr.chul_no=e.chul_no
                WHERE e.race_date IS NULL
                LIMIT 10
                """,
            )
            print("results missing entries (normalized track_code):", rows)

    con.close()
    print(f"\nsummary: {len(checks) - failed} passed, {failed} failed")


if __name__ == "__main__":
    main()

