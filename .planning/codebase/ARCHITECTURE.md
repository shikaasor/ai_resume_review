<!-- refreshed: 2026-05-24 -->
# Architecture

**Analysis Date:** 2026-05-24

## System Overview

```text
┌─────────────────────────────────────────────────────────────┐
│                   Streamlit Web UI (review.py)              │
│  Sidebar: provider/model/scorecard/API-key selection        │
│  Main: JD textarea + file uploader + Analyze button         │
└──────────┬────────────────────────────┬─────────────────────┘
           │                            │
           ▼                            ▼
┌──────────────────┐        ┌───────────────────────┐
│  File Extraction │        │   Scorecard Registry  │
│  extract_text_   │        │   SCORECARDS dict      │
│  from_file()     │        │   (4 templates)        │
│  `review.py`     │        │   `review.py` L117–188 │
└──────────┬───────┘        └───────────┬───────────┘
           │                            │
           ▼                            ▼
┌─────────────────────────────────────────────────────────────┐
│              generate_review() — review.py L407             │
│  Formats user prompt → call_llm() → parse_response()        │
└──────────────────────────┬──────────────────────────────────┘
                           │
           ┌───────────────┼─────────────────────┐
           ▼               ▼                     ▼
    ┌─────────┐    ┌──────────────┐    ┌──────────────────┐
    │ Gemini  │    │ Claude/OpenAI│    │  Ollama / Groq   │
    │ genai   │    │ anthropic /  │    │  requests /      │
    │ SDK     │    │ openai SDK   │    │  groq SDK        │
    └─────────┘    └──────────────┘    └──────────────────┘
                           │
                           ▼
           ┌───────────────────────────────┐
           │  parse_response() + scoring   │
           │  render_candidate_card() /    │
           │  render_results_table()       │
           │  generate_excel()             │
           └───────────────────────────────┘
```

## Pattern

**Monolithic single-file Streamlit application.** All logic — UI rendering, file
extraction, LLM dispatch, JSON parsing, scoring math, and Excel export — lives in
`review.py`. There are no separate modules, packages, or services. The prompt
templates are the only externalized content, stored in `prompts/`.

## Data Flow

1. User selects provider, model, scorecard template, and API keys in the sidebar.
2. User pastes a Job Description (optional depending on scorecard) and uploads
   resume files (PDF / DOCX / DOC / image / ZIP).
3. On "ANALYZE CANDIDATES" click, each file is routed through
   `extract_text_from_file()` (`review.py` L348) which dispatches to:
   - `extract_pdf_text()` (L260) — PyPDF2, falls back to Chandra OCR
   - `extract_docx_text()` (L293) — python-docx
   - `ocr_with_chandra()` (L313) — Datalab Marker REST API (polling loop)
4. Extracted text is passed to `generate_review()` (L407), which:
   a. Renders the user prompt via `USER_PROMPT.format(text=..., jd=...)` or a bare
      `"RESUME:\n{text}"` when no JD is supplied.
   b. Calls `call_llm()` (L192) with the active scorecard's `system_prompt`.
   c. Passes the raw LLM response to `parse_response()` (L387) which strips
      markdown fences, extracts the JSON object, validates required keys, and
      clamps score integers to 1–5.
5. Validated results are rendered with `render_candidate_card()` (single file,
   L607) or `render_results_table()` (ZIP batch, L799).
6. An Excel workbook is generated via `generate_excel()` (L685) using openpyxl
   with colour-coded score cells and made available as a download button.

## Core Components

| Component | Location | Responsibility |
|-----------|----------|----------------|
| `PROVIDERS` dict | `review.py` L16 | Maps provider names to model lists and env-key names |
| `SCORECARDS` dict | `review.py` L117 | Registry of 4 evaluation templates with system prompts, score fields, and required JSON keys |
| `call_llm()` | `review.py` L192 | Routes prompts to Gemini / Claude / OpenAI / Ollama / Groq; returns raw text |
| `extract_text_from_file()` | `review.py` L348 | Unified dispatcher: PDF → PyPDF2 + OCR fallback; DOCX → python-docx; images → Chandra OCR |
| `ocr_with_chandra()` | `review.py` L313 | Submits files to Datalab Marker API; polls until complete or timeout |
| `generate_review()` | `review.py` L407 | Orchestrates prompt construction → LLM call → JSON parse → score normalisation |
| `parse_response()` | `review.py` L387 | Extracts JSON from LLM output; validates required keys; clamps scores 1–5 |
| `process_zip_file()` | `review.py` L437 | Iterates ZIP members, extracts text, calls `generate_review()` for each file |
| `overall_score()` | `review.py` L487 | Computes weighted percentage from raw 1–5 scores |
| `generate_excel()` | `review.py` L685 | Builds colour-coded openpyxl workbook for download |
| `render_candidate_card()` | `review.py` L607 | Renders single-candidate HTML card with pip score bars |
| `render_results_table()` | `review.py` L799 | Renders summary metrics + dataframe for batch ZIP results |
| `main()` | `review.py` L838 | Streamlit entry point: page config, sidebar, inputs, submission logic |
| Prompt loader | `review.py` L65 | `_load_prompt()` reads `.txt` files from `prompts/` at module import time |

## AI/LLM Integration

**Providers supported (runtime-selectable):**

| Provider | SDK | Auth env var |
|----------|-----|--------------|
| Gemini | `google-generativeai` | `GEMINI_API_KEY` |
| Claude | `anthropic` | `CLAUDE_API_KEY` |
| OpenAI | `openai` | `OPENAI_API_KEY2` |
| Ollama | `requests` (HTTP) | None (local) |
| Groq | `groq` | `GROQ_API_KEY` |

**Prompt strategy — system + user separation:**

All LLM calls use two prompt slots:
- **System prompt**: loaded from `prompts/` at startup; encodes the scoring rubric,
  field definitions, verdict logic, and strict JSON output format. One file per
  scorecard template.
- **User prompt**: `prompts/user.txt` is a simple template
  `RESUME:\n{text}\n\nJOB DESCRIPTION:\n{jd}`. When no JD is provided, only the
  resume text is sent.

**Scorecard templates:**

| Template key | System prompt file | JD required | Score dimensions |
|---|---|---|---|
| `AI Advisor` | `prompts/system.txt` | Yes | 9 fields |
| `General` | `prompts/system_general.txt` | No | 8 fields |
| `CV vs JD Analysis (GGHN)` | `prompts/system_cv_jd_analysis.txt` | Yes | 3 fields |
| `STL Consultant` | `prompts/system_stl.txt` | No | 7 fields |

All system prompts instruct the model to return **only** a valid JSON object (no
markdown, no commentary). `parse_response()` strips any accidental code fences
with a regex before parsing.

**OCR integration:**

Scanned PDFs and image files are sent to the **Chandra (Datalab Marker)** OCR
REST API at `https://www.datalab.to/api/v1/marker`. The function polls the
`request_check_url` every 2 seconds for up to 10 minutes.

## State Management

Streamlit re-runs the entire `main()` function on every interaction. There is **no
persistent server-side state**. All state within a session is held in:
- Streamlit widget values (sidebar selections, text areas, uploaded files)
- Local variables inside `main()` — specifically `all_reviews: List[Dict]` which
  accumulates results across multiple uploaded files within one submit cycle

There are no `st.session_state` usages. Results are not cached between reruns;
every "ANALYZE CANDIDATES" click reprocesses all uploaded files from scratch.

## Entry Points

**Application start:**
```
streamlit run review.py
```
Streamlit calls `main()` at `review.py` L838 on each page load and interaction.

**Module-level initialisation (runs once on import):**
- `load_dotenv()` (L13) — loads `.env`
- `PROVIDERS` and `SCORECARDS` dicts built (L16–188)
- All 5 prompt files loaded via `_load_prompt()` into module-level constants
  (`SYSTEM_PROMPT`, `SYSTEM_PROMPT_STL`, `SYSTEM_PROMPT_GENERAL`,
  `SYSTEM_PROMPT_CV_JD`, `USER_PROMPT`) at L70–74

---

*Architecture analysis: 2026-05-24*
