# Project State

## Current Phase

**Phase 1** — App Structure + Scorecard Manager UI

Status: `not started`

## Active Work

None — ready to plan Phase 1.

## Last Action

Project initialized on 2026-05-24. REQUIREMENTS.md and ROADMAP.md written.

## Next Step

Run `/gsd-plan-phase 1` to create the execution plan for Phase 1.

## Completed Phases

(None)

## Key Context

- Main file: `review.py` (1059 lines, single-file Streamlit app)
- Hardcoded scorecards: AI Advisor, General, STL Consultant, CV vs JD Analysis
- Score fields drive: LLM prompting, response parsing, Excel columns, on-screen cards
- Converting to multi-page app is Phase 1 blocker — must happen before scorecard manager page
- Custom scorecards stored in `scorecards/` directory as JSON
- No test suite exists — manual verification required
