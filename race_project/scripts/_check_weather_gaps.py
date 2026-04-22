"""Assess DB cleanup scope - cancelled races, orphans, etc."""
import sqlite3

con = sqlite3.connect("db/KRA_QUAD.db")
cur = con.cursor()

print("=== DB 정리 대상 현황 ===\n")

# 1. ord=99 취소 경주 (ALL years)
print("[1] ord=99 취소 경주 (race_results)")
rows = cur.execute("""
  SELECT substr(race_date,1,4) as yr, count(*) as cnt
  FROM race_results WHERE ord=99
  GROUP BY yr ORDER BY yr
""").fetchall()
total_ord99 = sum(r[1] for r in rows)
for r in rows:
    print(f"  {r[0]}년: {r[1]}건")
print(f"  합계: {total_ord99}건")

print()
# 2. 취소 경주만 있는 races 레코드 (경기결과가 전부 ord=99인 race)
print("[2] 경주결과 전부 취소(ord=99)인 races")
cancelled_races = cur.execute("""
  SELECT count(*) FROM races r
  WHERE EXISTS (
    SELECT 1 FROM race_results rr
    WHERE rr.race_date=r.race_date AND rr.track_code=r.track_code AND rr.rc_no=r.rc_no
  )
  AND NOT EXISTS (
    SELECT 1 FROM race_results rr
    WHERE rr.race_date=r.race_date AND rr.track_code=r.track_code AND rr.rc_no=r.rc_no
      AND rr.ord != 99
  )
""").fetchone()[0]
print(f"  전부 취소된 races: {cancelled_races}건")

# 3. race_entries 중 취소 경주에 속한 것
cancelled_entries = cur.execute("""
  SELECT count(*) FROM race_entries e
  WHERE EXISTS (
    SELECT 1 FROM race_results rr
    WHERE rr.race_date=e.race_date AND rr.track_code=e.track_code AND rr.rc_no=e.rc_no
      AND rr.ord=99
  )
  AND NOT EXISTS (
    SELECT 1 FROM race_results rr
    WHERE rr.race_date=e.race_date AND rr.track_code=e.track_code AND rr.rc_no=e.rc_no
      AND rr.ord != 99
  )
""").fetchone()[0]
print(f"  전부 취소된 race_entries: {cancelled_entries}건")

print()
# 4. 경주 취소 날짜+경마장 샘플
print("[3] 취소 경주 날짜 샘플 (10건)")
samples = cur.execute("""
  SELECT DISTINCT r.race_date, r.track_code, r.rc_no
  FROM races r
  WHERE EXISTS (
    SELECT 1 FROM race_results rr
    WHERE rr.race_date=r.race_date AND rr.track_code=r.track_code AND rr.rc_no=r.rc_no
  )
  AND NOT EXISTS (
    SELECT 1 FROM race_results rr
    WHERE rr.race_date=r.race_date AND rr.track_code=r.track_code AND rr.rc_no=r.rc_no
      AND rr.ord != 99
  )
  ORDER BY r.race_date DESC
  LIMIT 10
""").fetchall()
for s in samples:
    print(f"  {s[0]} {s[1]} rc={s[2]}")

print()
# 5. 현재 전체 테이블 규모
for tbl in ['races', 'race_entries', 'race_results']:
    cnt = cur.execute(f"SELECT count(*) FROM {tbl}").fetchone()[0]
    print(f"현재 {tbl}: {cnt:,}건")

con.close()
