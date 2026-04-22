# Project Context & Operations

**Business Goal:** Build a horse racing data analysis and winning probability prediction model (LightGBM) based on Korea Racing Authority (KRA) data, and configure a betting optimization simulation environment.
**Tech Stack:** Python 3.12, Rust, Kedro, LightGBM, Polars/Pandas.

* **Execution Environment:** Use a `uv`-based `.venv`. Never create a new virtual environment.
* **Pipeline Execution:** `uv run kedro run` (or `.venv/Scripts/kedro run`).
* **Full Testing:** `uv run pytest`.
* **Data Visualization:** When using `matplotlib`, the `koreanize-matplotlib` package **must** be used. Do not use `seaborn` style settings.

---

## Golden Rules

* **Immutable:** Python dependency management must use `uv`, maintaining synchronization between `pyproject.toml` and `requirements.txt`.
* **Immutable:** The model maintains a hybrid architecture combining Python and Rust, prioritizing optimized operations through Rust modules.
* **Do:** Strictly adhere to Kedro catalog and pipeline rules when modifying data pipelines.
* **Do:** All commands and script executions are based on the **PowerShell** environment.
* **Don't:** Do not hardcode API keys or sensitive authentication information within the code.
* **Don't:** Do not arbitrarily delete working code or perform extensive refactoring. Follow the principle of **surgical (localized) modifications**.

---

## Standards & References

* **Coding Convention:** Adhere to Clean Code principles and SOLID. Keep all functions under 40 lines where possible and follow the Single Responsibility Principle.
* **Git Strategy:** Create logically separated commits for each modification with clear commit messages.
* **Maintenance Policy:** If a discrepancy occurs between existing rules and actual code, suggest an update to `AGENTS.md` before arbitrarily modifying the code.
* **Project Structure:** Unify development under the `race_project` path, maintaining legacy scripts only for transitional compatibility.
* **Evaluation Framework:** Use the "AI Harness" framework to automate performance validation, utilizing NDCG@4 scores for racing prediction assessment.

---

## Context Map

* **[Kedro Pipeline Configuration & Registry](./race_project/src/race_project/AGENTS.md)** — For tasks involving overall pipeline configuration, pipeline registry, catalog, and settings management.
* **[Data Collection & Preprocessing](./race_project/src/race_project/data/AGENTS.md)** — For tasks involving KRA API collection, missing value handling, database loading, and advanced feature extraction pipelines.
* **[Model Training & Evaluation](./race_project/src/race_project/modeling/AGENTS.md)** — For tasks involving LightGBM training loops, hyperparameter tuning (Optuna), prediction evaluation, and betting metric simulations.
* **[Core Optimization Logic & Rust Modules](./core/AGENTS.md)** — For tasks modifying Elo rating calculation logic, core feature extractors, and Rust-based optimization modules.
* **[AI Rules Configuration](./.rules/)** — Localized project-specific rules to ensure data integrity and agent context awareness.