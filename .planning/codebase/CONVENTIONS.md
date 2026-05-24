# Coding Conventions

**Analysis Date:** 2026-05-24

## Style

**Language:** Python 3 (no version pin in repo; standard CPython assumed)

**Formatting:**
- No formatter config file detected (no `pyproject.toml`, `.flake8`, `setup.cfg`, or `ruff.toml`)
- Indentation: 4 spaces throughout `review.py`
- Line length: not enforced by tooling; some lines exceed 100 characters (HTML strings, f-strings)
- Blank lines: two blank lines between top-level functions and classes; one blank line inside functions to separate logical blocks

**Linting:**
- No linter config detected; no `mypy`, `flake8`, or `ruff` configuration present

**Type annotations:**
- Used consistently on all public functions: `Optional[str]`, `List[Dict]`, `Dict[str, dict]`
- Imported from `typing`: `List`, `Dict`, `Optional` (pre-3.9 style — not using built-in generics)

## Naming Patterns

**Constants:** `UPPER_SNAKE_CASE`
- Examples: `PROVIDERS`, `CHANDRA_API_URL`, `IMAGE_MIME_TYPES`, `SUPPORTED_EXTENSIONS`, `UPLOAD_TYPES`, `SCORE_FIELDS`, `SCORECARDS`, `EXCEL_MIME`

**Functions:** `lower_snake_case`
- Public helpers: `call_llm`, `extract_pdf_text`, `extract_docx_text`, `ocr_with_chandra`, `extract_text_from_file`, `generate_review`, `parse_response`, `process_zip_file`, `overall_score`, `generate_excel`, `render_candidate_card`, `render_results_table`, `main`
- Private/internal helpers: prefixed with `_`: `_load_prompt`, `_score_bar_html`, `_fill`, `_font`, `_align`

**Variables:** `lower_snake_case`
- Temporary locals: `ext`, `mime`, `text`, `review`, `pct`, `cfg`
- Loop indices: `idx`, `col_idx`, `row_idx`

**Module-level private data:** `_PROMPTS_DIR`, `_SCORE_FILLS`, `_ASSESS_FILLS` — prefixed with `_` to signal internal use

**Dict keys:** `snake_case` strings matching LLM JSON output field names (e.g., `"name_applicant"`, `"overall_assessment"`, `"percentage_suitability"`)

**CSS class names:** `kebab-case` strings in HTML (`"score-high"`, `"score-mid"`, `"score-low"`, `"candidate-card"`, `"glass-container"`, `"provider-badge"`)

## Patterns Used

**Dispatcher / registry pattern:**
- `PROVIDERS` dict maps provider name → config dict (models list, env key, requires_key flag)
- `SCORECARDS` dict maps scorecard name → full config (system prompt, score fields, required keys, info fields)
- `call_llm` uses an `if/elif` chain keyed on `provider` string to route to the correct SDK

**Lazy / deferred imports:**
- Provider SDKs (`google.generativeai`, `anthropic`, `openai`, `groq`, `requests`) are imported inside `call_llm` branches, not at module top level — avoids import errors when a provider's package is absent
- `docx` (python-docx) imported inside `extract_docx_text`; `openpyxl` symbols imported inside `generate_excel`

**Fallback chain:**
- `extract_pdf_text` tries PyPDF2 first, falls back to Chandra OCR if text is < 100 chars, then returns partial text as last resort

**Data-driven configuration:**
- Score fields, required JSON keys, and info display fields are all declared in `SCORECARDS` registry; rendering functions are generic and read from the active scorecard dict rather than being hard-coded per scorecard type

**Prompt externalisation:**
- All LLM prompts live in `prompts/` directory as plain `.txt` files, loaded at module import via `_load_prompt`

**HTML generation for UI:**
- Custom HTML cards and score bars are built as f-string fragments and passed to `st.markdown(..., unsafe_allow_html=True)`; CSS is injected via `inject_custom_css()`

## Error Handling

**Strategy:** Catch-and-surface — exceptions are caught, reported to the Streamlit UI via `st.error()`, and `None` is returned to callers.

**Patterns:**
- Text extraction functions (`extract_pdf_text`, `extract_docx_text`, `ocr_with_chandra`) wrap their logic in `try/except Exception as e` and call `st.error(f"...")` before returning `None`
- `generate_review` wraps the full LLM call + parse cycle in `try/except Exception as e`; returns `None` on failure
- `parse_response` returns `None` (not an exception) for malformed JSON or missing required keys; the caller displays the raw LLM output in that case
- Score clamping in `parse_response`: individual score fields are clamped to `[1, 5]` with `max(1, min(5, int(...)))`, defaulting to `1` on `ValueError`/`TypeError`
- No custom exception classes defined; all error signalling is via return value (`None`) or `st.error`/`st.warning`

**User-facing messages:**
- `st.error(...)` — fatal errors (parse failure, API error, OCR failure)
- `st.warning(...)` — soft failures (unsupported format, missing OCR key, legacy .doc)
- `st.info(...)` — informational notices (OCR triggered for scanned PDF)

## Logging

**Framework:** None — no `logging` module is used anywhere.

**Approach:** All runtime messages are sent directly to the Streamlit UI:
- `st.error(f"Error parsing PDF: {e}")` — exceptions
- `st.warning(...)` — non-fatal issues
- `st.info(...)` — status updates
- `st.spinner(...)` — progress for long-running operations
- `st.progress(...)` — numeric progress for ZIP batch processing

There is no file-based logging, no structured log output, and no log levels beyond what Streamlit's message functions provide.

## Documentation

**Docstrings:** Present on all non-trivial public functions; single-sentence summary with an optional second sentence explaining fallback behaviour or side effects. Style is plain prose (not NumPy or Google style).

Examples from `review.py`:
- `call_llm`: `"Route a prompt to the selected LLM provider and return the response text."`
- `extract_pdf_text`: multi-line explaining the OCR fallback
- `ocr_with_chandra`: `"Submit a file (image or PDF) to Chandra (Datalab Marker) OCR and return markdown."`
- `generate_excel`: `"Build a colour-coded, formatted Excel workbook from the review list."`

**Inline comments:** Used liberally with section dividers using `# ── Section Name ──` banners (Unicode box-drawing dash `──`) to break `review.py` into logical sections:
- `# ── Provider configuration ───`
- `# ── File-type config ───`
- `# ── Prompts ───`
- `# ── LLM dispatch ───`
- `# ── Text extraction ───`
- `# ── Response parsing & review generation ───`
- `# ── Score helpers ───`
- `# ── CSS ───`
- `# ── Result renderers ───`
- `# ── Main ───`

Short inline comments explain non-obvious logic (e.g., `# poll up to 10 minutes (2 s × 300)`, `# Alternate row background`, `# Freeze header & enable auto-filter`).

**Private helpers** are not individually docstring'd (e.g., `_fill`, `_font`, `_align` inside `generate_excel`).

## Configuration

**Environment variables:**
- Loaded at module start with `load_dotenv()` from `python-dotenv`
- Each provider's API key env var name is stored in the `PROVIDERS` registry under `"env_key"` (e.g., `"GEMINI_API_KEY"`, `"CLAUDE_API_KEY"`, `"OPENAI_API_KEY2"`, `"GROQ_API_KEY"`)
- `CHANDRA_API_KEY` used for OCR service
- Keys are read with `os.getenv(cfg["env_key"], "")` and can be overridden in the Streamlit sidebar UI at runtime

**No config file** beyond `.env` — no `config.py`, `settings.py`, `pyproject.toml`, or `config.yaml`

**Prompts as external files:**
- Stored under `prompts/` directory: `system.txt`, `system_stl.txt`, `system_general.txt`, `system_cv_jd_analysis.txt`, `user.txt`
- Loaded once at module import; changes require app restart

**Hardcoded values:**
- `CHANDRA_API_URL = "https://www.datalab.to/api/v1/marker"` — not configurable at runtime
- OCR poll limit: 300 iterations × 2 s = 10 minutes (hardcoded in `ocr_with_chandra`)
- Claude `max_tokens=2048` — hardcoded in `call_llm`
- Ollama default host `"http://localhost:11434"` — overridable via sidebar UI

---

*Convention analysis: 2026-05-24*
