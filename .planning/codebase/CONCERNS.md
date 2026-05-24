# Technical Concerns

**Analysis Date:** 2026-05-24

---

## Security Risks

**API keys rendered into HTML via `st.markdown(unsafe_allow_html=True)`:**
- Risk: The provider badge at `review.py:911` injects the provider name and model directly into raw HTML. While not a key leak on its own, the pattern of trusting user-controlled sidebar inputs into `unsafe_allow_html=True` blocks throughout the file (`review.py:647-665`, `review.py:911-913`) creates an XSS vector if any string value is ever sourced from uploaded resume content or user text.
- Current mitigation: None — no output escaping before injection into HTML strings.
- Recommendation: Replace all `st.markdown(..., unsafe_allow_html=True)` blocks that embed variable data with Streamlit native components, or HTML-escape every interpolated value using `html.escape()`.

**API keys pre-filled from environment and visible in sidebar:**
- Risk: `review.py:871-873` reads API keys from `.env` and pre-fills `st.text_input` fields (type="password"). The key value sits in Streamlit session state and is transmitted to the browser. In shared or hosted deployments (Streamlit Cloud, internal server), any user of the app can extract the key from the browser's password manager or network inspector.
- Files: `review.py:869-879`
- Recommendation: In hosted deployments, never pre-fill API key fields from env vars. Use server-side key injection without exposing to the client, or require users to supply their own keys.

**`.env` file committed or present in root alongside version-controlled files:**
- Risk: `.env` is present in the project root. `README.md` instructs users to create it and add `GROQ_API_KEY`. There is no `.gitignore` confirmed to exclude it, meaning secrets could be accidentally committed.
- Recommendation: Verify `.gitignore` contains `.env`. Add a CI check or pre-commit hook to block `.env` commits.

**No file size or content validation on uploads:**
- Risk: `review.py:999-1043` reads uploaded files directly into memory (`file.read()`) with no size cap. A malicious or accidental multi-hundred-MB ZIP upload will exhaust server RAM.
- Recommendation: Add a max file size guard (e.g., 50 MB) before processing.

**Resume text is injected directly into LLM prompts without sanitization:**
- Risk: `review.py:417-419` formats resume text directly into the user prompt string. A crafted resume containing prompt injection instructions could manipulate LLM scoring output (prompt injection attack).
- Files: `review.py:417-419`, `prompts/user.txt`
- Recommendation: Add a note in the system prompt that resume content is untrusted, and consider stripping or escaping characters used as prompt delimiters.

---

## Technical Debt

**README is severely out of date:**
- `README.md` describes a Groq-only app with CSV export and a single file upload. The actual app supports 5 providers (Gemini, Claude, OpenAI, Ollama, Groq), 4 scorecards, ZIP batch processing, Excel export, image OCR, and is run as `review.py` not `app.py`.
- Impact: Misleads new contributors and users. Onboarding instructions are wrong.
- Fix: Rewrite README to reflect the current feature set, file name, and environment variables.

**Hard-coded model names that drift from provider reality:**
- `review.py:17-42`: Model lists are static strings (e.g., `"gemini-3.1-flash-lite-preview"`, `"claude-opus-4-6"`, `"gpt-4.1-mini"`). These are not validated against provider APIs. When providers deprecate or rename models, the app silently fails at runtime with a cryptic API error.
- Fix: Add a version comment per model with the date it was verified, and surface provider API errors with a clear "model unavailable" message.

**Ollama model list contains non-local cloud model names:**
- `review.py:33`: Ollama models include `"deepseek-v3.1:671b-cloud"`, `"gpt-oss:120b-cloud"`, `"minimax-m2.7:cloud"` — these are not standard Ollama model tags and will fail for any user running a real local Ollama instance. The list appears tailored to a private or non-standard Ollama setup with no documentation.
- Impact: Confuses users; the "Custom model name" fallback is the only usable path for standard Ollama.
- Fix: Replace with common real Ollama model tags (e.g., `llama3.2:3b`, `mistral`, `phi3`) or remove the default list and rely solely on the custom input.

**`extract_docx_text` silently partially fails on `.doc` files:**
- `review.py:362-371`: Legacy `.doc` files are passed to `python-docx`, which does not support the binary `.doc` format. The function may return `None` or partial garbage. The warning shown is correct, but no conversion path is offered.
- Fix: Integrate `python-docx2txt` or `libreoffice --headless` conversion, or explicitly reject `.doc` with a hard error and clear messaging.

**No retry logic on LLM calls:**
- `review.py:407-434`: A single API call is made per resume with no retry on transient failures (rate limits, timeouts, server errors). For ZIP batches of 20+ resumes, one rate-limit error silently drops that candidate from results.
- Fix: Wrap `call_llm` with exponential backoff retry (e.g., `tenacity` library), especially for Groq and OpenAI which have strict rate limits.

**Chandra OCR polling is a tight blocking loop:**
- `review.py:331-341`: The OCR poll loop runs `time.sleep(2)` × 300 iterations (10 minutes max) synchronously, freezing the Streamlit UI thread for the full duration. Streamlit re-runs cannot proceed and the browser appears hung.
- Fix: Use Streamlit's `st.status` with async polling, or offload to a background thread with `st.session_state` signaling.

**`openpyxl` import is inside `generate_excel` function body:**
- `review.py:687-689`: `from openpyxl import Workbook` and `from openpyxl.utils import get_column_letter` (`review.py:729`) are imported inside the function. While functional, this pattern hides the dependency and prevents static analysis tools from detecting missing packages.
- Fix: Move all imports to the top of the file.

**`requests` is used but not listed in `requirements.txt`:**
- `review.py:234` (Ollama), `review.py:315` (Chandra OCR): `import requests` is used in both paths. `requirements.txt` does not list `requests`. It is a transitive dependency of other packages and happens to be available, but this is fragile.
- Fix: Add `requests` explicitly to `requirements.txt`.

**No version pinning in `requirements.txt`:**
- All 11 packages in `requirements.txt` are unpinned (e.g., `streamlit`, `groq`, `anthropic`). A fresh install resolves latest versions, which can break the app when any upstream package makes a breaking change.
- Fix: Pin to known-good versions (e.g., `streamlit==1.35.0`) or use a lockfile (`pip-compile` / `uv lock`).

**`CHANDRA_API_URL` is a hard-coded third-party URL:**
- `review.py:45`: `CHANDRA_API_URL = "https://www.datalab.to/api/v1/marker"` is not configurable. If the service changes its endpoint, a code change is required.
- Fix: Move to an environment variable with the current URL as default.

---

## Scalability Concerns

**Entire resume files are loaded into memory simultaneously:**
- For ZIP batch processing, `review.py:465-466` reads each file fully into RAM before processing. A ZIP with 50 large PDFs or images could consume gigabytes of memory before any result is returned.
- Limit: Single Streamlit process; no worker pool.

**Sequential LLM calls with no concurrency:**
- `review.py:459-479`: ZIP candidates are processed one-at-a-time in a `for` loop. For 50 resumes at ~5–10 seconds per LLM call, total time is 4–8 minutes. No parallelism is used.
- Scaling path: Use `concurrent.futures.ThreadPoolExecutor` for parallel LLM calls, respecting provider rate limits.

**No queue, job ID, or async processing:**
- The app is fully synchronous. A single user uploading a large batch blocks the Streamlit session for the entire duration. Multiple simultaneous users each block their own session; the Streamlit process is single-threaded for UI re-renders.
- Scaling path: Decouple processing into a task queue (e.g., Celery, RQ) with a results store, and poll from the UI.

**No caching of LLM results:**
- If the same resume is uploaded twice (e.g., in different batches), the LLM is called again with full cost and latency. No deduplication by file hash.
- Fix: Cache results keyed by SHA-256 of file bytes + scorecard name + model in `st.session_state` or a lightweight SQLite store.

**Streamlit session state holds all results in memory:**
- Results accumulate in `all_reviews` list in `main()` scope per session, with no eviction. For long sessions with many uploads, this grows unboundedly.

---

## Missing Features

**No authentication or access control:**
- The app is fully open. Anyone with the URL can use it and, in the sidebar, see pre-filled API keys.
- A production deployment needs at minimum HTTP Basic Auth or Streamlit's built-in secrets + login gate.

**No audit log or session history:**
- There is no record of which resumes were reviewed, by whom, with which scorecard, or what scores were assigned. This is critical for HR compliance and accountability.

**No persistent storage:**
- Results exist only for the duration of the browser session. Refreshing the page loses all scored candidates. No database, no file persistence, no cloud storage.

**No rate limiting or abuse prevention:**
- Any user can trigger unlimited LLM API calls, which directly costs money. No per-session or per-IP call budget is enforced.

**No support for password-protected PDFs:**
- `extract_pdf_text` at `review.py:260-290` will silently return little or no text for encrypted PDFs without informing the user that the document is protected.

**Scorecard templates are not user-configurable at runtime:**
- Adding a new scorecard requires editing `review.py` directly (PROVIDERS dict, SCORE_FIELDS list, SCORECARDS dict, and a new prompt file). There is no admin UI or config file for non-developer users to define custom scoring rubrics.

**No export format options beyond Excel:**
- `README.md` mentions CSV export; the actual app only exports `.xlsx`. There is no JSON export, no copy-to-clipboard for individual candidates, and no shareable link to a review.

**`"CV vs JD Analysis (GGHN)"` scorecard is GGHN-specific:**
- The `system_cv_jd_analysis.txt` prompt hardcodes references to "Georgetown Global Health Nigeria (GGHN)" as a specific institution to analyze tenure at. This scorecard is not generic and will produce misleading results for any other organization.
- The scorecard name in the UI does not make the GGHN specificity obvious to non-GGHN users who select it.

**No input character limit on Job Description textarea:**
- Long JDs combined with long resumes can exceed LLM context windows, causing silent truncation or API errors. No warning is shown when combined input approaches token limits.

---

## Dependencies at Risk

**`PyPDF2` is deprecated:**
- `requirements.txt` lists `PyPDF2`. The project was renamed to `pypdf` in 2022; `PyPDF2` is no longer maintained and receives no security patches. `review.py:9` imports it as `import PyPDF2 as pdf`.
- Impact: Silent failures on newer PDF features; no security fixes.
- Migration: Replace with `pypdf` (`pip install pypdf`); the API is nearly identical.

**`python-docx` imported as `docx` inside function body:**
- `review.py:296`: `import docx` is called inside `extract_docx_text`. The package name is `python-docx` but the import name is `docx`. If a user has a different `docx` package installed, the wrong module will be silently used.
- Fix: Move to top-level import and add the package name comment.

**`google-generativeai` is the legacy Gemini SDK:**
- The current Google AI Python SDK is `google-genai` (v1.x). `google-generativeai` is the older SDK which Google has deprecated in favor of the new unified SDK. Future Gemini models may not be accessible through it.
- Migration: Switch to `from google import genai` (new SDK) when upgrading Gemini support.

**No lockfile:**
- Without `requirements.lock` or `uv.lock`, dependency resolution is non-deterministic across environments. A CI install today may differ from a production install next month.

**`anthropic` and `openai` SDKs ship breaking changes across minor versions:**
- Both packages have historically introduced breaking API changes in minor releases. Without pinning, a `pip install` can silently upgrade to a breaking version.

---

## Improvement Opportunities

**Add `html.escape()` to all variable interpolations in `st.markdown(unsafe_allow_html=True)` blocks:**
- Low effort, high security impact. One import, ~10 call sites in `render_candidate_card` and the sidebar badge.

**Replace `PyPDF2` with `pypdf`:**
- A one-line change in `requirements.txt` and a one-line change in the import. No API changes required for basic usage. Eliminates a dead dependency.

**Add `tenacity` retry decorator to `call_llm`:**
- ~10 lines of code. Eliminates silent dropped results on transient API errors, which is the most common failure mode in batch processing.

**Move all imports to the top of the file:**
- `docx`, `requests`, `openpyxl`, `google.generativeai`, `anthropic`, `openai`, `groq` are all imported inside functions. Moving them to the top allows `pip check` and linters to detect missing packages before runtime.

**Add `requests` to `requirements.txt`:**
- One line. Prevents a potential import error in environments where transitive dependencies change.

**Pin all dependency versions:**
- Run `pip freeze > requirements.txt` in a known-good environment, or use `pip-compile`. Prevents environment drift.

**Update README.md:**
- Replace the Groq-only, CSV-export, `app.py` description with the current multi-provider, Excel-export, `review.py` reality. Critical for contributor onboarding.

**Add a `max_file_size_mb` guard in `process_zip_file` and single-file upload:**
- ~5 lines. Check `len(file_bytes)` against a configurable threshold before passing to extraction functions.

**Externalize the Chandra API URL to an environment variable:**
- One line in `review.py`, one line in `.env.example`. Makes the app forward-compatible with API endpoint changes.

**Rename the GGHN scorecard or make it configurable:**
- Either document that it is GGHN-specific (rename to "CV vs JD — GGHN Internal") or parameterize the institution name so other organizations can use it.

---

## Blockers

**README instructs users to run `app.py`, which does not exist:**
- `README.md:40`: `python -m streamlit run app.py` — the actual entry point is `review.py`. A new user following the README cannot start the app.
- Fix: Update `README.md` immediately.

**No `.gitignore` confirmed to exclude `.env`:**
- If `.env` is not in `.gitignore`, the next `git add .` by any contributor will commit live API keys. This is a ship-blocking security risk.
- Fix: Verify `.gitignore` contains `.env` before any public or team deployment.

**`PyPDF2` deprecation will eventually block installs:**
- As Python versions advance and `PyPDF2` receives no updates, it will eventually fail to install or fail at runtime on newer PDF structures. This is a ticking clock for production stability.

**No authentication blocks safe public hosting:**
- The app cannot be safely deployed to Streamlit Cloud or any public URL without adding an auth layer first. Pre-filled API keys would be exposed to all visitors.

---

*Concerns audit: 2026-05-24*
