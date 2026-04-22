-- Recovery Plan for KRA_QUAD.db
-- NOTE: Review each step before execution.
-- All statements are prepared as operational runbook, not auto-executed.

-- 0) Safety backup (run in shell before SQL execution)
-- copy c:\Work\RACE\db\KRA_QUAD.db c:\Work\RACE\db\KRA_QUAD_backup_before_recovery.db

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
