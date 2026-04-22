import sqlite3
import pandas as pd

conn = sqlite3.connect('C:/Work/RACE/db/KRA_QUAD.db')

# 2024년도 경주 수 및 출전마 수 확인
query = """
SELECT 
    substr(race_date, 1, 4) as year, 
    COUNT(DISTINCT race_date || track_code || CAST(rc_no AS TEXT)) as races, 
    COUNT(*) as entries 
FROM race_entries 
WHERE race_date LIKE '2024%' 
GROUP BY year
"""
df_2024 = pd.read_sql(query, conn)
print("=== 2024년 데이터 적재 현황 ===")
print(df_2024)

# 고급 Feature들이 NaN 없이 잘 생성되었는지(preprocess 성공 여부) 1건 샘플링
query_features = """
SELECT race_date, elo_rating, early_speed_score, payload_weight_interaction
FROM race_entries 
WHERE race_date LIKE '2024%' AND elo_rating > 0
LIMIT 5
"""
df_features = pd.read_sql(query_features, conn)
print("\n=== 피처 가공(Preprocess) 샘플 ===")
print(df_features)

conn.close()
