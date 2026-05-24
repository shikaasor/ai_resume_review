<!-- refreshed: 2026-05-24 -->
# Codebase Structure

**Analysis Date:** 2026-05-24

## Directory Layout

```
ai_resume_review/
├── review.py                        # Entire application — UI, logic, LLM dispatch, export
├── .env                             # API keys (not committed; loaded by python-dotenv)
├── kaasor.png                       # Brand logo displayed in page header
├── icon.png                         # Streamlit page tab icon
├── README.md                        # Project overview and setup instructions
│
├── prompts/                         # Externalized LLM prompt templates (loaded at startup)
│   ├── system.txt                   # System prompt: AI Advisor scorecard
│   ├── system_general.txt           # System prompt: General (any role) scorecard
│   ├── system_stl.txt               # System prompt: STL Consultant scorecard
│   ├── system_cv_jd_analysis.txt    # System prompt: CV vs JD Analysis (GGHN) scorecard
│   └── user.txt                     # User prompt template: RESUME + JD placeholders
│
├── .streamlit/
│   └── config.toml                  # Streamlit theme: dark background, cyan accent (#00E5FF)
│
└── .planning/
    └── codebase/
        ├── ARCHITECTURE.md          # This project's architecture analysis
        └── STRUCTURE.md             # This file
```

## Key Files

| File | Purpose |
|------|---------|
| `review.py` | Single-file monolith. Contains all application code: Streamlit UI, provider/scorecard configuration, text extraction, LLM dispatch, JSON parsing, score calculation, HTML rendering, Excel generation. |
| `prompts/system.txt` | System prompt for the "AI Advisor" scorecard. Defines 9 scored dimensions for Applied AI Specialist Advisor roles in the international development sector. Instructs model to return strict JSON only. |
| `prompts/system_general.txt` | System prompt for the "General" scorecard. 8 scored dimensions applicable to any professional/technical role. JD is optional. |
| `prompts/system_stl.txt` | System prompt for the "STL Consultant" scorecard. 7 scored dimensions for Short-Term Local NGO consultant roles. JD is optional. |
| `prompts/system_cv_jd_analysis.txt` | System prompt for the "CV vs JD Analysis (GGHN)" scorecard. 3 scored dimensions with special focus on qualification year, years of experience, and GGHN (Georgetown Global Health Nigeria) tenure. JD required. |
| `prompts/user.txt` | Two-line user prompt template with `{text}` and `{jd}` placeholders. Used verbatim by `generate_review()` when a JD is provided; bare resume text is sent when no JD is supplied. |
| `.streamlit/config.toml` | Streamlit theme configuration. Sets `backgroundColor="#0E1117"`, `primaryColor="#00E5FF"`, `secondaryBackgroundColor="#262730"`, `textColor="#FAFAFA"`. Matches the custom CSS injected at runtime by `inject_custom_css()`. |
| `.env` | Environment variables for API keys (`GEMINI_API_KEY`, `CLAUDE_API_KEY`, `OPENAI_API_KEY2`, `GROQ_API_KEY`, `CHANDRA_API_KEY`). Never committed. Loaded by `python-dotenv` at `review.py` L13. |
| `kaasor.png` | Brand logo rendered in the page header via `st.image()` at `review.py` L919. |
| `icon.png` | Streamlit tab favicon set via `page_icon="icon.png"` at `review.py` L841. |

## Module Boundaries

Because the project is a single-file application, logical boundaries are
enforced by function grouping and comment banners inside `review.py`:

| Logical Unit | Lines | Contents |
|---|---|---|
| Provider & file-type config | L15–61 | `PROVIDERS` dict, `CHANDRA_API_URL`, `IMAGE_MIME_TYPES`, `SUPPORTED_EXTENSIONS`, `UPLOAD_TYPES` |
| Prompt loading | L62–74 | `_PROMPTS_DIR`, `_load_prompt()`, five prompt constants |
| Scorecard definitions | L76–188 | `SCORE_FIELDS_*` tuples, `SCORECARDS` registry dict |
| LLM dispatch | L191–256 | `call_llm()` — one branch per provider |
| Text extraction | L259–383 | `extract_pdf_text()`, `extract_docx_text()`, `ocr_with_chandra()`, `extract_text_from_file()` |
| Review generation & parsing | L386–483 | `parse_response()`, `generate_review()`, `process_zip_file()` |
| Score helpers | L486–511 | `overall_score()`, `score_css_class()`, `_score_bar_html()` |
| CSS injection | L513–603 | `inject_custom_css()` — inline `<style>` block |
| Result renderers | L606–834 | `render_candidate_card()`, `generate_excel()`, `render_results_table()` |
| Streamlit entry point | L837–1058 | `main()` — page config, sidebar, inputs, submission, result loop |

## Where to Add New Code

**New scorecard template:**
1. Create a new system prompt file in `prompts/` (e.g., `prompts/system_finance.txt`).
2. Define a `SCORE_FIELDS_FINANCE` list of `(key, label)` tuples in `review.py`
   alongside the existing `SCORE_FIELDS_*` constants (around L76–114).
3. Add a new entry to the `SCORECARDS` dict (around L117–188) referencing the new
   system prompt constant and score fields.
4. Load the prompt constant via `_load_prompt()` in the prompt-loading block (L70–74).

**New LLM provider:**
1. Add a new key to `PROVIDERS` (L16–42) with `models`, `env_key`, and
   `requires_key` fields.
2. Add a new `elif provider == "NewProvider":` branch inside `call_llm()` (L192).

**New file format support:**
1. Add the extension to `SUPPORTED_EXTENSIONS` (L57) and `UPLOAD_TYPES` (L60).
2. Add an extraction branch in `extract_text_from_file()` (L348).

**UI layout changes:**
All Streamlit rendering is in `main()` (L838). Sidebar configuration is at L847–913;
main-area layout is at L915–1055.

---

*Structure analysis: 2026-05-24*
