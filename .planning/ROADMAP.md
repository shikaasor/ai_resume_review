# Roadmap — Custom Scorecard Builder

## Milestone: Custom Scorecard Builder v1

Enable HR users to define, save, and apply custom evaluation metrics through the app UI,
with results reflected in both the on-screen cards and Excel export.

---

## Phase 1: App Structure + Scorecard Manager UI

**Goal:** Multi-page Streamlit app with a working Scorecard Manager page for creating and
persisting custom scorecards.

**Delivers:** Users can define metrics and save scorecards — end-to-end UI flow works,
even if running evaluation with a custom scorecard is not yet hooked up.

**Plans:** 4 plans (2 waves)

Plans:
**Wave 1**

- [ ] 01-01-PLAN.md — Multi-page conversion: extract app_core, homepage entrypoint, Review page (FR-1)
- [ ] 01-02-PLAN.md — JSON persistence layer scorecard_store with key derivation/dedup, TDD (FR-2/3/4)

**Wave 2** *(blocked on Wave 1 completion)*

- [ ] 01-03-PLAN.md — Scorecard Manager page: list + create/edit metric builder + delete confirm (FR-2/3)
- [ ] 01-04-PLAN.md — Wire custom scorecards into the Review evaluation dropdown (FR-2/4)

### Tasks

1. Convert to multi-page Streamlit app
   - Create `pages/` directory
   - Move main review logic to `pages/1_Review.py`
   - Create `pages/2_Scorecard_Manager.py` (scaffold)
   - Update `review.py` to be a thin entrypoint (or homepage)

2. Build Scorecard Manager page
   - List view: show all saved custom scorecards with Edit / Delete buttons
   - Create flow: name input → metric builder (add/remove metric rows) → Save button
   - Each metric row: Label input, Description textarea, Weight slider, Score Range selector
   - Delete confirmation dialog

3. Implement JSON persistence layer
   - `scorecards/` directory creation on first run
   - `save_scorecard(name, metrics) → file`
   - `load_scorecards() → list`
   - `delete_scorecard(name)`
   - Handle corrupt/missing files gracefully

4. Wire custom scorecards into the evaluation dropdown
   - Load custom scorecards on the Review page alongside hardcoded `SCORECARDS`
   - Display with a visual indicator (e.g. "Custom: Senior Engineer")

**Verification:** Can create a custom scorecard with 3 metrics, reload the app, and see it
in the evaluation dropdown on the Review page.

---

## Phase 2: Dynamic LLM Integration

**Goal:** Running a custom scorecard actually evaluates candidates using the configured metrics —
LLM receives correct instructions and the response is parsed correctly.

**Delivers:** End-to-end analysis with a custom scorecard: upload CV → get scored on custom metrics.

### Tasks

1. Dynamic system prompt generator
   - `build_system_prompt(scorecard_config) → str`
   - Template: base instructions + per-metric section (label, description, expected JSON key, score range)
   - Output instructs LLM to return JSON with exactly the configured metric keys

2. Dynamic required_keys builder
   - Derive `required_keys` from metric definitions at runtime
   - Include standard keys (name, email, phone, overall_assessment) + metric keys

3. Dynamic score parsing
   - Clamp each metric score to `max_score` (not hardcoded 5)
   - Missing keys → default score 1 (no crash)
   - Weighted overall % calculation: `sum(score/max_score * weight) / sum(weight) * 100`

4. Wire into `generate_review()` and `parse_response()`
   - Custom scorecards generate their `system_prompt` at call time (not loaded from file)
   - `parse_response()` uses the scorecard's dynamic `required_keys` and score ranges

**Verification:** Upload a single CV with a custom 3-metric scorecard → see correct metric
scores on the on-screen card → scores reflect the metric descriptions.

---

## Phase 3: Dynamic Excel + Polish

**Goal:** Excel output columns match the custom scorecard exactly, with correct colour coding
for any score range. App is production-ready with error handling and edge cases covered.

**Delivers:** Shippable feature — custom scorecards work end-to-end including downloadable Excel.

### Tasks

1. Dynamic Excel column builder
   - `generate_excel()` accepts dynamic `score_fields` and `info_fields` from custom scorecard
   - Score colour thresholds scaled to `max_score` (not hardcoded 5)
   - Column order: Name, Overall %, Assessment, Email, Phone, [metric columns], File

2. Regression tests for existing scorecards
   - Verify AI Advisor, General, STL, CV vs JD Excel output is byte-identical before/after
   - Manual test: run each existing scorecard with a sample CV

3. Edge case handling
   - Empty scorecard (no metrics) → validation error before saving
   - Duplicate metric keys → auto-deduplicate or warn user
   - Very long metric descriptions → truncate in Excel column header if needed

4. UX polish
   - Scorecard Manager: drag-to-reorder metrics
   - Review page: custom scorecard badge/indicator in sidebar
   - Error message if custom scorecard JSON is corrupt on load

**Verification:** Full end-to-end with a custom scorecard — upload ZIP of 3 CVs → download Excel
→ columns match defined metrics → colour coding correct for the configured score range →
existing scorecards produce identical Excel output.

---

## Success Criteria (Milestone Complete)

- [ ] Users can create a custom scorecard with named metrics, descriptions, weights, and score ranges
- [ ] Custom scorecards persist as JSON and survive app restarts
- [ ] Running analysis with a custom scorecard produces correct per-metric scores
- [ ] Downloaded Excel contains exactly the configured metric columns with correct formatting
- [ ] All 4 existing scorecards continue to work identically
