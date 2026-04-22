# KRA AI: ELO Rating System Design (DESIGN_ELO_FIX.md)

## 1. Current Architecture vs. Proposed FIX

### 1.1. Current (Broken) Query
The current query joins `race_entries` with `race_results` to get the finish rank (`ord`).
However, `race_results` is empty or lacks `hr_no`.

### 1.2. Proposed Query
We will fetch everything from `race_entries` directly.
```sql
SELECT
    hr_no,
    ord,
    elo_rating as current_elo
FROM race_entries
WHERE race_date = ? AND track_code = ? AND rc_no = ?
  AND ord IS NOT NULL
```
This is much more reliable as the data pipeline already populates `race_entries.ord`.

## 2. Update Strategy
We will update two locations to ensure maximum compatibility:
1.  `race_entries.elo_rating`: The dedicated REAL field.
2.  `race_entries.extra_json`: The JSON field where modern features reside.

## 3. Implementation Details

### 3.1. `scripts/elo_config.py`
*   Update `get_race_results` query to use `race_entries`.
*   Update `update_horse_elo` query to update both fields.
*   Increase `batch_size` to 100 or 200 for better performance.

### 3.2. `scripts/update_elo_ratings.py`
*   Add a simple "Check DB Schema" step at the beginning to verify column existence.
*   Improve logging to show how many entries are being updated per race.
*   Ensure chronological sorting (already in `get_all_races`).

## 4. Verification Plan
*   **Dry Run**: Run on a small date range (e.g., 1 week).
*   **Database Inspection**: Verify `elo_rating` is non-null after update.
*   **Sample Check**: Manually check a horse's rating progression.
