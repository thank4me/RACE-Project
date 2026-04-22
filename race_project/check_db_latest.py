import sqlite3
import pandas as pd

conn = sqlite3.connect('C:/Work/RACE/db/KRA_QUAD.db')

query = """
SELECT 
    substr(race_date, 1, 4) as year, 
    COUNT(DISTINCT race_date || track_code || CAST(rc_no AS TEXT)) as races, 
    COUNT(*) as entries 
FROM race_entries 
WHERE race_date >= '20240101' 
GROUP BY year
ORDER BY year
"""
df_yearly = pd.read_sql(query, conn)
print("=== 연도별 마필 데이터 적재 현황 ===")
print(df_yearly)

query_latest = """
SELECT race_date, track_code, rc_no, COUNT(*) as horses
FROM race_entries
ORDER BY race_date DESC
LIMIT 5
"""
df_latest = pd.read_sql(query_latest, conn)
print("\n=== 가장 최근 적재된 경주 Top 5 ===")
print(df_latest)

conn.close()
