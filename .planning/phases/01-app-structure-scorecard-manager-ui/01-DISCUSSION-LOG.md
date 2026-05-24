# Phase 1: App Structure + Scorecard Manager UI - Discussion Log

> **Audit trail only.** Do not use as input to planning, research, or execution agents.
> Decisions are captured in CONTEXT.md — this log preserves the alternatives considered.

**Date:** 2026-05-24
**Phase:** 1-App Structure + Scorecard Manager UI
**Areas discussed:** Metric key field

---

## Metric Key Field

**Question 1: How should the metric key be handled?**

| Option | Description | Selected |
|--------|-------------|----------|
| Auto-derived, hidden | Silently snake_case the label; user never sees it | ✓ |
| Auto-derived, shown read-only | Show generated key as faded hint below label | |
| User-editable | Separate Label and Key inputs per metric row | |

**User's choice:** Auto-derived, hidden (Recommended)
**Notes:** Simplest UX — one field per metric, no key management burden on the user.

---

**Question 2: When a user renames a metric label, should the key update or stay fixed?**

| Option | Description | Selected |
|--------|-------------|----------|
| Always re-derive from label | Key always reflects current label | ✓ |
| Lock key after first save | Key set on creation, never changes even if label changes | |

**User's choice:** Always re-derive from label (Recommended)
**Notes:** Acceptable since Phase 1 evaluation isn't live yet; Phase 2 can address migration if needed.

---

**Question 3: How to handle duplicate keys within the same scorecard?**

| Option | Description | Selected |
|--------|-------------|----------|
| Auto-suffix with a number | `communication`, `communication_2`, `communication_3` — no user action | ✓ |
| Block save with validation error | Force user to rename conflicting metric | |
| You decide | Claude picks simplest approach | |

**User's choice:** Auto-suffix with a number (Recommended)
**Notes:** Clean and predictable; no friction added to the editing flow.

---

## Claude's Discretion

- **review.py role after split:** User did not discuss — Claude decides (welcome page vs. thin redirect shell).
- **Shared code organization:** User did not discuss — Claude decides the best module structure.
- **Scorecard Manager page layout:** User did not discuss — Claude follows ROADMAP spec and decides visual arrangement.

## Deferred Ideas

None — discussion stayed within phase scope.
