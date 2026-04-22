# Recovery Strategy & Design (Header Restoration)

## 1. Strategy: Recency-First Batching
Given the 8236 remaining items and the API quota of ~400, a single-run restoration is impossible. We will use a "Recent-First" strategy to ensure that the data most relevant to current model training (2025, 2024) is restored earliest.

### Priority Groups
1. **Tier 1**: Year 2025 (Highest priority for current trends)
2. **Tier 2**: Year 2024
3. **Tier 3**: Year 2023 ~ 2022
4. **Tier 4**: Older historical data (if any)

## 2. Technical Design

### 2.1 Script Modification: `refresh_backfilled_headers_from_api.py`
The existing script will be enhanced with the following arguments:
- `--order {ASC|DESC}`: Default changed to `DESC` to support recency-first.
- `--year YYYY`: Filter to process only a specific year.
- `--month MM`: Filter to process only a specific month (optional).

### 2.2 Execution Protocol
- **Batch Size**: 400 (corresponds to the typical API quota limit).
- **Graceful Failure**: If the API client detects a 429, log the last successful date and exit.
- **Verification**: Use `check_header_refresh_status.py` to track progress after each batch.

### 2.3 Success Markers
- `extra_json` value changes from `{"source": "header_backfill_candidates", ...}` to `{"source": "header_refreshed_from_api", ...}`.
- `distance` is backfilled from API (verified as `> 0`).

## 3. UI/UX (CLI)
The operator will run:
```powershell
# Example: Process 400 most recent races
python race_project/scripts/refresh_backfilled_headers_from_api.py --execute --limit 400 --order DESC
```
