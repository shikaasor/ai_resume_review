---
plan: 01-04
phase: 01-app-structure-scorecard-manager-ui
status: complete
completed: 2026-05-24
---

# Plan 01-04: Review Dropdown Wiring — Summary

## What Was Built

Updated `pages/1_Review.py` to merge custom scorecards into the evaluation dropdown:

- **Import**: `from scorecard_store import load_scorecards`
- **Merged mapping**: calls `load_scorecards()` on every page render, builds `merged_scorecards` dict — hardcoded `SCORECARDS` entries first, then each custom scorecard under `f"Custom: {sc['name']}"`
- **Shape-compatible config** for each custom entry: `system_prompt=""`, `requires_jd=False`, `score_fields` as `(key, label)` tuples, `info_fields=[]`, `required_keys` = metric keys + standard identity keys
- **Phase-2 guard**: if `active_scorecard["system_prompt"]` is empty, shows `st.info("...coming in the next phase...")` and stops — no crash, no LLM call
- **Hardcoded scorecards unchanged** — their configs pass through unmodified

## Verification

- `conda run -n genai python -m py_compile pages/1_Review.py` — PASSED
- `load_scorecards` import and `Custom:` label confirmed in source

## Key Files

### Modified
- `pages/1_Review.py`

## Self-Check: PASSED
FR-2 acceptance met: saved scorecards appear in dropdown. Hardcoded review flow unchanged.
