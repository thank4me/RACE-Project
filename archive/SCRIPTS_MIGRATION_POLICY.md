# Scripts Migration Policy (Transitional)

## Purpose

This document defines how legacy `scripts/` commands are handled while the official runtime path is standardized to `race_project`.

## Policy

1. Official operations, documentation, and CI are anchored to `race_project`.
2. Existing `scripts/` entrypoints are retained temporarily for compatibility.
3. New operational features must be implemented in `race_project` first.
4. `scripts/` can only receive:
   - critical bug fixes,
   - compatibility wrappers,
   - deprecation notices.
5. No net-new business logic should be added only in `scripts/`.

## Migration Phases

### Phase 1: Compatibility
- Keep `scripts/` runnable.
- Add clear notes in docs that `race_project` is canonical.
- Route CI to `race_project` as the primary gate.

### Phase 2: Wrapper-first
- Convert high-usage `scripts/` commands into thin wrappers that call `race_project` workflows.
  - Completed wrappers for: backtest_runner_improved.py, batch_preprocess.py, predict_inference.py
- Validate output parity against previous behavior.

### Phase 3: Freeze and remove
- Mark low-value legacy scripts as deprecated.
- Remove scripts that have stable wrappers and no external dependency.
- Keep a compatibility window for consumers with release notes.

## Acceptance Criteria

- CI green on `race_project` (`ruff`, `pytest`, `kedro run`).
- No regression on key model quality gates.
- Runtime docs reference only one official command path.

## Ownership

- Runtime owner: `race_project` maintainers
- Legacy owner: transitional maintenance group

---

Updated: 2026-04-18
