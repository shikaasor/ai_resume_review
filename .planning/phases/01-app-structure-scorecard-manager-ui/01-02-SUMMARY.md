---
phase: 01-app-structure-scorecard-manager-ui
plan: "02"
subsystem: scorecard-persistence
tags: [tdd, persistence, json, key-derivation]
dependency_graph:
  requires: []
  provides: [scorecard_store.py, tests/test_scorecard_store.py]
  affects: [01-03-PLAN.md, 01-04-PLAN.md]
tech_stack:
  added: []
  patterns: [json-file-persistence, snake_case-key-derivation, pytest-tmp_path-fixture]
key_files:
  created:
    - scorecard_store.py
    - tests/test_scorecard_store.py
  modified: []
decisions:
  - "dir= parameter chosen over STORE_DIR module override for test isolation — cleaner API"
  - "assign_keys returns shallow copies; no in-place mutation of input dicts"
  - "derive_key uses re.sub([^a-z0-9]+) for single-underscore collapse, matching D-01 spec"
metrics:
  duration_seconds: 172
  completed_date: "2026-05-24"
  tasks_completed: 2
  files_created: 2
---

# Phase 1 Plan 02: Scorecard Persistence + Key Derivation Summary

**One-liner:** JSON persistence layer with snake_case key derivation, _2/_3 deduplication, and graceful corrupt-file handling via pytest-verified TDD.

---

## What Was Built

`scorecard_store.py` — a standalone, UI-free Python module providing:

| Function | Behaviour |
|---|---|
| `derive_key(label)` | Lowercase, collapse non-alphanumeric runs to `_`, strip ends |
| `assign_keys(metrics)` | Derive keys per metric, deduplicate with `_2`/`_3` suffix |
| `save_scorecard(name, metrics, dir)` | Apply defaults, write pretty JSON to `<dir>/<slug>.json` |
| `load_scorecards(dir)` | Read all `*.json`, skip corrupt files silently |
| `delete_scorecard(name, dir)` | Remove `<dir>/<slug>.json`, no-op if absent |
| `STORE_DIR` | Module constant `"scorecards"` |

`tests/test_scorecard_store.py` — 21 pytest tests covering every behavior bullet from the plan, using `tmp_path` so the real `scorecards/` directory is never touched.

---

## TDD Gate Compliance

| Gate | Commit | Status |
|---|---|---|
| RED — failing test suite | f3cf1a0 | PASS |
| GREEN — all tests pass | 8ff19c5 | PASS |

---

## Task Summary

### Task 1: RED — Write Failing Tests

- Created `tests/test_scorecard_store.py` with 21 tests (one per behavior bullet, extras for edge cases)
- Confirmed suite fails with `ModuleNotFoundError: No module named 'scorecard_store'`
- Commit: `f3cf1a0` — `test(01-02): add failing tests for scorecard persistence + key API`

### Task 2: GREEN — Implement scorecard_store.py

- Implemented all five public functions plus `STORE_DIR` constant
- Type-annotated; uses `# ── Section ──` banner style per project conventions
- Zero streamlit imports — fully UI-free
- Saved JSON is pretty-printed with `indent=2, ensure_ascii=False`
- All 21 tests pass GREEN
- Commit: `8ff19c5` — `feat(01-02): implement scorecard_store.py — JSON persistence + key derivation`

---

## Verification

| Requirement | Verified |
|---|---|
| FR-4: scorecards persist as JSON, survive restart, corrupt files skipped | YES — test_load_skips_corrupt_json |
| FR-3: metric defaults (description→label, weight 1.0, max_score 5) on save | YES — test_save_applies_defaults |
| FR-2: at least one metric enforced (ValueError on empty) | YES — test_save_rejects_empty_metrics |
| D-01: keys auto-derived from label | YES — test_derive_key_* |
| D-02: keys re-derived from current label (assign_keys always re-derives) | YES — by design |
| D-03: dedup with _2/_3 suffix starting at 2 | YES — test_assign_keys_dedup_two/three |

---

## Deviations from Plan

None — plan executed exactly as written.

---

## Known Stubs

None — all functions fully implemented and tested.

---

## Threat Flags

None — module is local file I/O only; no network endpoints, auth paths, or trust-boundary changes introduced.
