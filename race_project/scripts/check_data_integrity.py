from __future__ import annotations

import sqlite3
from pathlib import Path

import pandas as pd


def _print_file(p: Path) -> None:
    status = "OK" if p.exists() else "MISSING"
    size = p.stat().st_size if p.exists() else None
    print(f"{p.as_posix()}: {status}" + (f" size={size}" if size is not None else ""))


def main() -> None:
    project_root = Path(__file__).resolve().parents[1]
    print("project_root:", project_root)

    print("\n=== Kedro artifact files ===")
    artifacts = [
        project_root / "data/01_raw/race_results.csv",
        project_root / "data/02_intermediate/validated_data.parquet",
        project_root / "data/03_primary/preprocessed_data.parquet",
        project_root / "data/06_models/trained_model.pkl",
        project_root / "data/08_reporting/evaluation_results.pkl",
        project_root / "data/08_reporting/betting_simulation.json",
        project_root / "data/08_reporting/betting_metrics.png",
        project_root / "data/08_reporting/feature_importance.png",
    ]
    for p in artifacts:
        _print_file(p)

    print("\n=== raw_race_results (CSV) ===")
    csv_path = project_root / "data/01_raw/race_results.csv"
    df_raw = pd.read_csv(csv_path, encoding="utf-8", low_memory=False)
    print("rows:", len(df_raw), "cols:", len(df_raw.columns))
    if "rcDate" in df_raw.columns:
        rc = df_raw["rcDate"].astype(str)
        print("rcDate min/max:", rc.min(), rc.max(), "n_unique:", rc.nunique())

    print("\n=== validated_data (Parquet) ===")
    df_validated = pd.read_parquet(project_root / "data/02_intermediate/validated_data.parquet")
    print("rows:", len(df_validated), "cols:", len(df_validated.columns))
    if "rcDate" in df_validated.columns:
        rc = df_validated["rcDate"].astype(str)
        print("rcDate min/max:", rc.min(), rc.max())

    print("\n=== preprocessed_data (Parquet) ===")
    df_pre = pd.read_parquet(project_root / "data/03_primary/preprocessed_data.parquet")
    print("rows:", len(df_pre), "cols:", len(df_pre.columns))
    for c in ["rcDate", "meet", "rcNo", "chulNo", "result"]:
        print(f"has {c}:", c in df_pre.columns)
    if "rcDate" in df_pre.columns:
        rc = df_pre["rcDate"].astype(str)
        print("rcDate min/max:", rc.min(), rc.max())
    req = ["rcDate", "meet", "rcNo"]
    if all(c in df_pre.columns for c in req):
        races = df_pre.groupby(req).size()
        print("num_races:", len(races), "min_runners:", int(races.min()), "max_runners:", int(races.max()))

    # DB lives in repo root (one level above race_project/)
    db_path = project_root.parents[0] / "db/KRA_QUAD.db"
    print("\n=== SQLite DB ===")
    _print_file(db_path)
    if db_path.exists():
        con = sqlite3.connect(str(db_path))
        cur = con.cursor()
        tables = [r[0] for r in cur.execute("SELECT name FROM sqlite_master WHERE type='table' ORDER BY name")]
        print("tables:", tables)
        for t in tables:
            try:
                n = cur.execute(f"SELECT COUNT(1) FROM {t}").fetchone()[0]
                print(f"{t}: rows={n}")
            except Exception as e:
                print(f"{t}: count_failed={e}")
        con.close()


if __name__ == "__main__":
    main()

