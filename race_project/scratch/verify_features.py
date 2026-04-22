import sqlite3
import pandas as pd
from pathlib import Path

db_path = r'C:\Work\RACE\db\KRA_QUAD.db'
conn = sqlite3.connect(db_path)

# Look for non-default values in the middle of the dataset
query = """
SELECT 
    e.race_date, e.track_code, e.rc_no, e.chul_no, 
    a.elo_rating, a.early_speed_score, a.physical_score,
    s.synergy_effect_score, s.track_affinity,
    r.composite_rank
FROM race_entries e
JOIN entry_ability_features a ON e.race_date = a.race_date AND e.track_code = a.track_code AND e.rc_no = a.rc_no AND e.chul_no = a.chul_no
JOIN entry_synergy_context s ON e.race_date = s.race_date AND e.track_code = s.track_code AND e.rc_no = s.rc_no AND e.chul_no = s.chul_no
JOIN entry_ranking_stats r ON e.race_date = r.race_date AND e.track_code = r.track_code AND e.rc_no = r.rc_no AND e.chul_no = r.chul_no
WHERE a.early_speed_score != 0.5 
  AND e.race_date BETWEEN '20240101' AND '20250601'
LIMIT 10
"""

df = pd.read_sql(query, conn)
print("\n### Database Feature Sample (2024-2025 Mid Season) ###")
print(df)

# Check Parquet for the same period
parquet_path = r'C:\Work\RACE\race_project\data\03_primary\preprocessed_data.parquet'
if Path(parquet_path).exists():
    df_p = pd.read_parquet(parquet_path)
    print("\n### Parquet Feature Sample (2024-2025 Mid Season) ###")
    mask = (df_p["rcDate"] >= "20240101") & (df_p["rcDate"] <= "20250601") & (df_p["early_speed_score"] != 0.5)
    cols = ["rcDate", "meet", "rcNo", "chulNo", "elo_rating", "early_speed_score", "closer_potential_score", "pace_topology_pattern"]
    available_cols = [c for c in cols if c in df_p.columns]
    print(df_p[mask][available_cols].head(10))

conn.close()
