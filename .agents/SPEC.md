# RACE Project Specification (SPEC)

## 🌍 Environment
- **Operating System**: Windows (Primary & Only)
- **Python Path Strategy**: The root directory `C:\Work\RACE` must always be accessible in `sys.path`.
- **Path Sanitization**: Absolute Windows paths (starting with `C:\`) must be handled with care (preserve drive colons and backslashes).
- **Execution**: Commands should be tailored for PowerShell/CMD (Windows environment).

## 🐙 Project Structure
- **Root**: `C:\Work\RACE`
- **Core Package**: `core/` (Universal utilities and API client)
- **Kedro Project**: `race_project/` (Pipeline and ML training)
- **Virtual Environment**: Use `..\venv\Scripts\activate` or direct paths like `..\venv\Scripts\python`.

## 🔧 Critical Rules & Constraints

1.  **Windows Compatibility**: Always use Windows-safe path handling (e.g., `os.path.join`, `Path`). NEVER replace drive colons (`:`) or directory separators (`\`) with underscores in path sanitizers.
2.  **Global Integration**: `race_project/src/race_project/__init__.py` must ensure the root directory is in `sys.path` to allow access to the `core/` module.
3.  **Interface Synchronization (MANDATORY)**:
    -   The project uses a **Facade Pattern** (`KRA_DB_Helper`).
    -   Any change to a method signature in `StatsHelper` or other implementation classes **MUST** be mirrored in `KRA_DB_Helper`.
    -   Parameter names must be consistent across the entire chain (e.g., use `track_code` everywhere).
4.  **Schema Reliability**:
    -   NEVER assume column names from CSV headers. Always verify with `PRAGMA table_info(table_name)`.
    -   Use SQL Aliases (e.g., `weight AS wg_hr`) to bridge the gap between DB schema and code variable names.
5.  **Data Type Sanity**:
    -   Kedro/Parquet data loading is sensitive to mixed types.
    -   All ID-like columns (`meet`, `track`, `weather`, `ord`) must be explicitly cast to `str` and handled for `NaN` values before Parquet serialization.
6.  **Look-ahead Bias Prevention**:
    -   All historical data queries for feature extraction MUST use `target_date` filtering (e.g., `WHERE race_date < ?`) to ensure models do not "see" the future during training.

---

## 🛠️ Pipeline Architecture Standard (v28)

### Pipeline Structure Rules
```
[Collection] → [Validation] → [Persistence] → [Preprocessing] → [Modeling] → [Reporting]
```

1.  **Strict Execution Order**: Nodes must have explicit data flow dependencies. No implicit ordering allowed.
2.  **Parameter Grouping**: Always use logical parameter groups instead of individual `params:` entries:
    - `params:data_collection`
    - `params:database`
    - `params:preprocessing`
    - `params:model`
    - `params:evaluation`
3.  **Stage Tagging**: All nodes must be tagged with their pipeline layer. Enable partial pipeline execution:
    ```bash
    kedro run --tags collection
    kedro run --tags modeling
    ```
4.  **Namespace Isolation**: All pipelines must have a unique namespace to prevent name collisions.
5.  **Dependency Isolation**: Nodes must not receive database path directly. Use upstream output artifacts exclusively.

### Anti-Patterns
❌ **BAD**: Multiple nodes receiving same intermediate dataset (creates race conditions)
✅ **GOOD**: Linear dependency chain with explicit outputs

❌ **BAD**: 5+ individual parameters passed to single node
✅ **GOOD**: Single grouped parameter dictionary
