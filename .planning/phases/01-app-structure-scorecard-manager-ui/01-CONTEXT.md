# Phase 1: App Structure + Scorecard Manager UI - Context

**Gathered:** 2026-05-24
**Status:** Ready for planning

<domain>
## Phase Boundary

Deliver a multi-page Streamlit app with a working Scorecard Manager page.
Users can create, edit, and delete custom scorecards (name + metric list), persist them as
JSON files, and see custom scorecards appear in the Review page dropdown.

LLM evaluation with custom metrics is NOT in scope (Phase 2). Excel output changes are NOT in scope (Phase 3).

</domain>

<decisions>
## Implementation Decisions

### Metric Key Generation
- **D-01:** Metric `key` (JSON field name used by LLM) is **auto-derived** from the label using snake_case conversion. Example: "System Design" → `system_design`. The key field is **not shown** to users — hidden entirely from the UI.
- **D-02:** When a user renames a metric label, the key is **always re-derived** from the new label. Keys are not locked after first save. (Phase 2 can handle migration if needed — evaluation isn't live yet.)
- **D-03:** Duplicate keys within the same scorecard are resolved by **auto-suffixing with a number**. Example: if two metrics both map to `communication`, they become `communication` and `communication_2`. No user action required.

### Claude's Discretion
The following areas were not discussed — Claude has full flexibility:
- **review.py restructuring:** ROADMAP says "thin entrypoint (or homepage)". Claude decides whether to make it a welcome/landing page with brief app info or a pure redirect shell. Either is acceptable.
- **Shared code organization:** Where SCORECARDS, call_llm, and helpers live after the split (e.g. a `utils.py` module). Claude picks the cleanest approach that avoids circular imports.
- **Scorecard Manager page layout:** The ROADMAP spec (list view + create/edit form, Edit/Delete buttons, delete confirmation, metric row builder) is the source of truth. Claude decides the visual arrangement (tabs vs. sections vs. side-by-side).

</decisions>

<canonical_refs>
## Canonical References

**Downstream agents MUST read these before planning or implementing.**

### Requirements & Roadmap
- `.planning/ROADMAP.md` §Phase 1 — Task breakdown, verification criteria, and scope boundary
- `.planning/REQUIREMENTS.md` — FR-1 (multi-page), FR-2 (Scorecard Manager), FR-3 (metric config), FR-4 (JSON persistence); acceptance criteria per requirement
- `.planning/PROJECT.md` — Core value, constraints (Python + Streamlit only, JSON in scorecards/), compatibility requirement

### Existing App Structure
- `review.py` — Single-file monolith being split; L76–188 (SCORECARDS registry), L191–256 (call_llm), L837–1058 (main/UI). Must remain functional after split.
- `.streamlit/config.toml` — Dark theme config; new pages must match (`backgroundColor="#0E1117"`, `primaryColor="#00E5FF"`)

### JSON Schema
- `.planning/REQUIREMENTS.md` §FR-4 — Canonical JSON format for saved scorecards (name, metrics array with key/label/description/weight/max_score fields)

</canonical_refs>

<code_context>
## Existing Code Insights

### Reusable Assets
- `SCORECARDS` dict (review.py L117–188): registry pattern driving all rendering — new code should build custom scorecard dicts that match this shape for Phase 2 compatibility
- `inject_custom_css()` (review.py L513–603): dark theme CSS already established; Scorecard Manager page should call this or rely on `.streamlit/config.toml`
- `st.error()` / `st.warning()` / `st.info()` pattern: existing error-surface convention — use these for JSON load failures, validation errors

### Established Patterns
- **Data-driven registry:** SCORECARDS dict → generic renderers. Custom scorecards should be structured so Phase 2 can merge them into this registry at runtime without changing renderers.
- **Lazy imports:** Provider SDKs imported inside call_llm branches. Follow the same pattern if adding new imports to the shared utility module.
- **Section banners:** `# ── Section Name ──` comment style used throughout review.py — maintain in any new files.
- **Type annotations:** Used consistently on all public functions (`Optional[str]`, `List[Dict]`); maintain in new code.

### Integration Points
- **Review page dropdown (Phase 1 task 4):** Custom scorecards must be loaded and merged with `SCORECARDS` in `pages/1_Review.py`; display format is `"Custom: {name}"` (from ROADMAP).
- **scorecards/ directory:** Created on first run by the persistence layer; JSON filenames should be derived from scorecard name (snake_case or slugified).
- **pages/ directory:** Streamlit discovers pages alphabetically by filename; naming convention `1_Review.py`, `2_Scorecard_Manager.py` controls sidebar order and display name.

</code_context>

<specifics>
## Specific Ideas

- Custom scorecards appear in the dropdown with prefix `"Custom: {name}"` (from ROADMAP.md — this is the intended display format, not just an example).
- Metric key deduplication: `communication` → `communication_2` → `communication_3` (suffix pattern, starting at `_2`).
- Score range options: `1–5` and `1–10` only (from REQUIREMENTS.md FR-3); no free-range input.
- Weight range: `0.1–3.0`, default `1.0` (from REQUIREMENTS.md FR-3).
- Delete requires a confirmation prompt (from ROADMAP.md task 2 — "Delete confirmation dialog").

</specifics>

<deferred>
## Deferred Ideas

None — discussion stayed within phase scope.

</deferred>

---

*Phase: 1-App Structure + Scorecard Manager UI*
*Context gathered: 2026-05-24*
