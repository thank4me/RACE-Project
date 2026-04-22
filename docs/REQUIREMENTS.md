# KRA Horse Racing AI Project Requirements

## 1. Data Ingestion & Processing
- **Temporal Scope**: Must support historical data from 2022 to the present (2026+).
- **Update Frequency**: Daily or session-based ingestion from KRA API.
- **Integrity (Rust Validation)**: 
    - All raw data must pass the Rust-based validation node (`rust_worker`).
    - Core constraints: Outlier detection in body weight, logical consistency in race ordering, and schema verification.
- **Parquet Standards**: 
    - Validated data must be stored in Parquet format for high-speed ML access.
    - All categorical/ID columns (meet, track, weather) MUST be sanitized as non-null strings to prevent Arrow schema conflicts.

## 2. Feature Engineering (Intelligence Reqs)
- **Time-Series Integrity**: 
    - Historical features (ELO, Pace) must NEVER use future data (No look-ahead bias).
    - Queries for past records must always include a `target_date` filter.
- **Relative Strength (ELO)**:
    - Maintain dynamic ELO ratings for all horses.
    - Support ELO transitions across race dates using a state-tracking system.
- **Race Dynamics**:
    - Extract Pace Topology (S1F, G1F rankings).
    - Analyze Closer Potential (potential for late-race acceleration).

## 3. Storage & Accessibility
- **Database**: SQLite (`KRA_QUAD.db`) as the source of truth for historical states.
- **Consistency**: The database schema and code-layer variable names must remain synchronized through Aliasing.
