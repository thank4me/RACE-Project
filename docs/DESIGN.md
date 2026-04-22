# KRA Horse Racing AI Project Design

## 1. System Architecture (Layered Design)
The project follows a decoupling strategy to separate the Kedro pipeline logic from the underlying database operations.

### 🧩 Layers:
1. **Orchestration Layer (`race_project/nodes.py`)**:
    - Manages the Kedro pipeline flow.
    - Handles data grouping (by race) and invokes feature extractors.
2. **Facade Layer (`core/db_helper.py` -> `KRA_DB_Helper`)**:
    - Provides a unified, high-level interface for the pipeline.
    - Delegates specific tasks to lower-level helpers.
3. **Implementation Layer (`core/db/*.py`)**:
    - `StatsHelper`: Handles ELO, historical records, and caching.
    - `RaceDataHelper`: Handles raw race entry/result storage.
    - `MasterHelper`: Manages horse/jockey master data.

## 2. Data Mapping Strategy
To maintain compatibility between legacy KRA data names and modern DB naming conventions, the project uses **SQL Aliasing**.

- **Mapping Table**:
  | Database Column | Pipeline Variable | Description |
  |-----------------|-------------------|-------------|
  | `weight`        | `wg_hr`           | Horse Body Weight |
  | `payload`       | `wg_budam`        | Weight Carried (Jockey + Gear) |
  | `track_code`    | `meet` / `track_code`| Track ID (1: Seoul, 2: Jeju, 3: Busan) |

## 3. High Performance Validations (Rust)
The `rust_worker` module provides low-level performance for data validation.
- **Why Rust?**: Extremely fast iteration over thousands of rows for complex outlier detection that would be slow in pure Python.
- **Integration**: Linked as a Python C-extension via `maturin`.

## 4. State Management
- **ELO Transitions**: Uses `horse_state_cache` in the `preprocess_data_node` to ensure ratings are updated sequentially and passed forward to future races correctly.
- **Manifest System**: Tracks the processing status of individual races to prevent redundant processing.
