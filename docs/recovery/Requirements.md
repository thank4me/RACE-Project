# Recovery Requirements (Header Restoration)

## 1. Overview
The goal is to restore actual race header metadata (distance, moisture, track state, weather) for 8236 races that currently use placeholder data. This must be done while respecting the KRA API quota (HTTP 429).

## 2. Requirements (EARS Format)

- **[Ubiquitous]** The system shall update the `races` table with data fetched from the KRA API.
- **[Event-driven]** When the API returns a 429 error, the system shall stop current batch execution and report the status.
- **[State-driven]** While there are rows marked with `header_backfill_candidates` in `extra_json`, the system shall prioritize the most recent dates.
- **[Optional]** Where the user provides a specific year or month, the system shall only process races within that scope.
- **[Unwanted]** The system shall not overwrite already refreshed headers (marked as `header_refreshed_from_api`) unless explicitly forced.

## 3. Constraints
- **API Limit**: Maximum ~400 requests per quota window (likely hourly or daily).
- **Environment**: Windows / PowerShell.
- **Storage**: SQLite (`db/KRA_QUAD.db`).
