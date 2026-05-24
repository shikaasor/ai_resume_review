# Requirements — Custom Scorecard Builder

## Overview

Enable HR users to define custom evaluation metrics through a UI, save them as named scorecards,
and have those metrics automatically drive LLM evaluation and Excel output columns.

---

## Functional Requirements

### FR-1: Multi-Page App Structure

**Priority:** P0 (blocker for all other requirements)

Convert `review.py` from a single-file Streamlit app to a multi-page app:
- Main page: existing resume review functionality (unchanged)
- New page: Scorecard Manager

Acceptance criteria:
- Both pages are accessible from the Streamlit sidebar navigation
- Existing review functionality works identically after conversion

---

### FR-2: Scorecard Manager Page

**Priority:** P0

A dedicated Streamlit page for managing custom scorecards with:

**Create a scorecard:**
- Give the scorecard a name
- Add metrics one by one (or in bulk)
- Save the scorecard

**Edit a scorecard:**
- Load an existing saved scorecard
- Add, remove, or modify metrics
- Save changes

**Delete a scorecard:**
- Remove a saved scorecard from the list

Acceptance criteria:
- Can create a named scorecard with at least one metric
- Can edit and re-save an existing scorecard
- Can delete a scorecard (with confirmation prompt)
- Saved scorecards appear in the main review page dropdown

---

### FR-3: Metric Configuration

**Priority:** P0

Each metric in a custom scorecard has four configurable properties:

| Property | Type | Description |
|---|---|---|
| **Name / Label** | String | Display name used as the column header in Excel and on-screen cards |
| **LLM Description** | String (multi-line) | Instructions to the LLM explaining how to score this dimension |
| **Weight** | Float (0.1–3.0, default 1.0) | Multiplier for this metric in the overall % calculation |
| **Score Range** | Enum: `1–5`, `1–10` | Max score the LLM should use; affects colour coding in Excel |

Acceptance criteria:
- All four properties can be set per metric
- Name is required; Description defaults to the name if not set
- Weight defaults to 1.0
- Score range defaults to 1–5

---

### FR-4: JSON Persistence

**Priority:** P0

Custom scorecards are stored as JSON files in a `scorecards/` directory:

```json
{
  "name": "Senior Engineer",
  "metrics": [
    {
      "key": "system_design",
      "label": "System Design",
      "description": "Evaluate depth of distributed systems experience...",
      "weight": 1.5,
      "max_score": 5
    }
  ]
}
```

Acceptance criteria:
- Scorecards persist across app restarts
- JSON files are human-readable and can be shared between users
- Invalid/corrupt JSON files are skipped with a warning (no crash)

---

### FR-5: Dynamic System Prompt Generation

**Priority:** P1

At evaluation time, generate a system prompt from the custom scorecard metrics:
- Instruct the LLM to return a JSON object with the configured metric keys
- Embed each metric's description as the scoring rubric
- Instruct the LLM on the score range (1–5 or 1–10) per metric

Acceptance criteria:
- LLM receives correct instructions for each custom metric
- Generated prompt produces parseable JSON responses
- Changing a metric's description changes how the LLM scores that dimension

---

### FR-6: Dynamic Response Parsing

**Priority:** P1

Parse LLM responses using the custom scorecard's metric keys:
- `required_keys` built from the metric key list at runtime
- Score clamped to the configured max_score range
- Fall back gracefully if a key is missing (default score of 1)

Acceptance criteria:
- LLM response parsed correctly for all defined metrics
- Missing or malformed keys don't crash the app
- Overall % calculated using weights (weighted average)

---

### FR-7: Dynamic Excel Output

**Priority:** P1

Generate Excel with columns driven by the custom scorecard:
- Same formatting as existing scorecards (colour coding, header styling)
- Score colour bands scaled to the metric's max_score
- Column order: Name, Overall %, Assessment, Email, Phone, [metric columns], File

Acceptance criteria:
- Downloaded Excel contains exactly the columns defined in the custom scorecard
- Score colour coding works for both 1–5 and 1–10 ranges
- Existing scorecard Excel output is unchanged

---

## Non-Functional Requirements

| Requirement | Target |
|---|---|
| No regressions | All existing scorecard types produce identical output before and after |
| Graceful errors | Invalid scorecard JSON → warning, not crash |
| Minimal UI friction | Scorecard creation flow ≤ 5 clicks for a 3-metric scorecard |

---

## Out of Scope

- Database storage for scorecards
- Per-user scorecard isolation (multi-user auth)
- Modifying existing hardcoded scorecards (AI Advisor, General, STL, CV vs JD)
- Scoring dimensions beyond numeric scores (e.g. text-only fields as custom metrics)
