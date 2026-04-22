from __future__ import annotations

import sqlite3
from pathlib import Path


DB_PATH = Path("c:/Work/RACE/db/KRA_QUAD.db")


def main() -> None:
    if not DB_PATH.exists():
        raise SystemExit(f"DB not found: {DB_PATH}")

    con = sqlite3.connect(str(DB_PATH))
    cur = con.cursor()

    remaining_backfill = cur.execute(
        "SELECT COUNT(1) FROM races WHERE extra_json LIKE '%header_backfill_candidates%'"
    ).fetchone()[0]
    refreshed = cur.execute(
        "SELECT COUNT(1) FROM races WHERE extra_json LIKE '%header_refreshed_from_api%'"
    ).fetchone()[0]
    refreshed_with_distance = cur.execute(
        "SELECT COUNT(1) FROM races WHERE extra_json LIKE '%header_refreshed_from_api%' AND COALESCE(distance, 0) > 0"
    ).fetchone()[0]

    print("remaining_backfill_source=", remaining_backfill)
    print("refreshed_from_api=", refreshed)
    print("refreshed_with_distance_gt0=", refreshed_with_distance)

    con.close()


if __name__ == "__main__":
    main()

