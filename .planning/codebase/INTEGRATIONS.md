# External Integrations

**Analysis Date:** 2026-05-24

## APIs & External Services

**Google Gemini:**
- Purpose: LLM inference for resume scoring and assessment
- SDK/Client: `google-generativeai` (`import google.generativeai as genai`)
- Models available: `gemini-3.1-flash-lite-preview`, `gemini-3-flash-preview`, `gemini-2.5-flash-lite`
- Auth: `GEMINI_API_KEY` env var (`review.py` line 19)
- Call site: `review.py` lines 203–208

**Anthropic Claude:**
- Purpose: LLM inference for resume scoring and assessment
- SDK/Client: `anthropic` (`import anthropic`)
- Models available: `claude-opus-4-6`, `claude-sonnet-4-5-20250929`, `claude-haiku-4-5-20251001`
- Auth: `CLAUDE_API_KEY` env var (`review.py` line 23)
- Call site: `review.py` lines 211–220

**OpenAI:**
- Purpose: LLM inference for resume scoring and assessment
- SDK/Client: `openai` (`from openai import OpenAI`)
- Models available: `gpt-4o`, `gpt-4.1-mini`, `gpt-4-turbo`
- Auth: `OPENAI_API_KEY2` env var (`review.py` line 29)
- Call site: `review.py` lines 222–230

**Groq:**
- Purpose: LLM inference for resume scoring and assessment (fast inference)
- SDK/Client: `groq` (`from groq import Groq`)
- Models available: `llama-3.3-70b-versatile`, `llama-3.1-8b-instant`, `mixtral-8x7b-32768`
- Auth: `GROQ_API_KEY` env var (`review.py` line 39)
- Call site: `review.py` lines 245–253

**Ollama (Local):**
- Purpose: LLM inference via locally-hosted models; no API key required
- Client: Raw `requests.post` to local REST API
- Models available: `deepseek-v3.1:671b-cloud`, `gpt-oss:120b-cloud`, `minimax-m2.7:cloud`, `lfm`, `gemma`
- Default host: `http://localhost:11434` (configurable in sidebar)
- Auth: None required (`requires_key: False`, `review.py` line 35)
- Endpoint: `POST {ollama_host}/api/generate` (`review.py` line 239)

**Chandra OCR (Datalab Marker):**
- Purpose: OCR for image-based/scanned PDFs and image files (PNG, JPG, TIFF, BMP, WebP)
- Client: Raw `requests.post` / `requests.get` (polling pattern)
- Base URL: `https://www.datalab.to/api/v1/marker` (`review.py` line 45)
- Auth: `CHANDRA_API_KEY` env var, passed as `X-Api-Key` header (`review.py` lines 321, 894–901)
- Output format: Markdown
- Polling: Up to 300 iterations at 2-second intervals (10-minute max) (`review.py` lines 331–343)
- Call site: `review.py` lines 313–345

**Google Fonts (CDN):**
- Purpose: Loads `Orbitron` and `Roboto` fonts for UI styling
- URL: `https://fonts.googleapis.com/css2?family=Orbitron:wght@400;700&family=Roboto:wght@300;400;700`
- Call site: `review.py` line 518 (injected via `st.markdown`)

## Authentication

**LLM Providers (Gemini, Claude, OpenAI, Groq):**
- API keys read from `.env` file via `python-dotenv` at startup
- Keys also overridable at runtime via Streamlit sidebar password inputs (`review.py` lines 870–879)
- No OAuth or session-based auth; keys are passed directly to provider SDKs

**Chandra OCR:**
- API key via `CHANDRA_API_KEY` env var, passed as `X-Api-Key` HTTP header
- Also configurable at runtime via sidebar input (`review.py` lines 892–901)

**Ollama:**
- No authentication; assumes trusted local network access

## Data Sources

**Uploaded Files (in-memory only):**
- PDF: text extracted via `PyPDF2` (`review.py` lines 260–290)
- DOCX/DOC: text extracted via `python-docx` (`review.py` lines 293–310)
- Images (PNG, JPG, JPEG, TIFF, BMP, WebP): sent to Chandra OCR API
- ZIP: extracted in-memory with `zipfile`; each contained resume processed individually

**Prompt Files (local filesystem):**
- Directory: `prompts/`
- Files loaded at startup: `system.txt`, `system_stl.txt`, `system_general.txt`, `system_cv_jd_analysis.txt`, `user.txt`
- Read path: `review.py` lines 63–74

**No persistent database.** All data lives in Streamlit session state or in-memory Python objects for the duration of a session.

## Environment Configuration

**Required env vars (for LLM providers — at least one must be set):**
- `GEMINI_API_KEY` — Google Gemini API key
- `CLAUDE_API_KEY` — Anthropic Claude API key
- `OPENAI_API_KEY2` — OpenAI API key (note non-standard var name)
- `GROQ_API_KEY` — Groq API key

**Optional env vars:**
- `CHANDRA_API_KEY` — Datalab Marker OCR API key; required only for image/scanned-PDF processing

**Secrets location:**
- `.env` file in project root (loaded by `python-dotenv`)
- Keys can also be pasted directly into the Streamlit sidebar at runtime (fallback for users without `.env`)

**Ollama host:**
- Not an env var; configured interactively in the sidebar; defaults to `http://localhost:11434`

## Webhooks & Callbacks

**Incoming:** None

**Outgoing:**
- Chandra OCR uses a two-step request/poll pattern: POST to submit, GET to `request_check_url` returned in POST response (`review.py` lines 329–342)

---

*Integration audit: 2026-05-24*
