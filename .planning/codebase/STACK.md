# Technology Stack

**Analysis Date:** 2026-05-24

## Languages

**Primary:**
- Python 3.x - All application logic, UI, and LLM dispatch (`review.py`)

**Secondary:**
- HTML/CSS (inline via `st.markdown`) - Custom UI theming and candidate cards (`review.py` lines 514–603)

## Runtime

**Environment:**
- Python 3.x (version not pinned in repo; no `.python-version` or `pyproject.toml`)

**Package Manager:**
- pip
- Lockfile: Not present (`requirements.txt` only, no `requirements.lock` or `poetry.lock`)

## Frameworks

**Core:**
- `streamlit` (unpinned) - Web application framework; all UI, file upload, sidebar, layout (`review.py`)

**Build/Dev:**
- `python-dotenv` (unpinned) - Loads `.env` file into `os.environ` at startup (`review.py` line 13)

## Key Dependencies

**Critical:**
- `google-generativeai` (unpinned) - Google Gemini API client; used via `google.generativeai` (`review.py` lines 203–208)
- `anthropic` (unpinned) - Anthropic Claude API client (`review.py` lines 211–220)
- `openai` (unpinned) - OpenAI GPT API client (`review.py` lines 222–230)
- `groq` (unpinned) - Groq API client for LLaMA/Mixtral models (`review.py` lines 245–253)
- `requests` (stdlib fallback) - HTTP client for Ollama local API and Chandra OCR polling (`review.py` lines 234–243, 313–345)

**Document Parsing:**
- `PyPDF2` (unpinned) - PDF text extraction (`review.py` lines 267–272)
- `python-docx` (unpinned) - DOCX/DOC text and table extraction (`review.py` lines 296–310)

**Output & Data:**
- `pandas` (unpinned) - DataFrame display in results table (`review.py` line 825)
- `openpyxl` (unpinned) - Colour-coded Excel workbook generation and download (`review.py` lines 687–796)
- `pillow` (unpinned) - Required by Streamlit for image handling; not called directly

## Build & Dev Tools

- No linter config detected (no `.eslintrc`, `flake8`, `ruff`, `mypy`, `black`, or `pre-commit` config)
- No test runner detected (no `pytest`, `unittest`, or `tests/` directory)
- No CI/CD pipeline files detected (no `.github/workflows/`, `Makefile`, or `Dockerfile`)

## Infrastructure

**Hosting:**
- Local dev only — `streamlit run review.py`, served at `http://localhost:8501` by default
- No containerization (no `Dockerfile` or `docker-compose.yml`)
- No cloud deployment config detected

**Streamlit Theme:**
- Config: `.streamlit/config.toml`
- Dark theme: `backgroundColor = "#0E1117"`, `primaryColor = "#00E5FF"`, `textColor = "#FAFAFA"`

## Configuration

**Environment:**
- Loaded via `python-dotenv` from `.env` at startup (`review.py` line 13)
- API keys read with `os.getenv(...)` throughout `review.py`

**Prompt Files:**
- All system/user prompts loaded from `prompts/` directory at startup
- Files: `prompts/system.txt`, `prompts/system_stl.txt`, `prompts/system_general.txt`, `prompts/system_cv_jd_analysis.txt`, `prompts/user.txt`

## Platform Requirements

**Development:**
- Python 3.x
- All packages in `requirements.txt` installed via `pip install -r requirements.txt`
- Image assets `icon.png` and `kaasor.png` must be present in project root

**Production:**
- No production deployment configuration present; app is designed for local or internal use

---

*Stack analysis: 2026-05-24*
