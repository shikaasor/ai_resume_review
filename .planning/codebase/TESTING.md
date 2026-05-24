# Testing Patterns

**Analysis Date:** 2026-05-24

## Test Framework

**Runner:** None detected.

No testing framework is installed or configured. `requirements.txt` lists only runtime dependencies:
```
streamlit
PyPDF2
python-dotenv
pillow
pandas
groq
google-generativeai
anthropic
openai
python-docx
openpyxl
```

Neither `pytest`, `unittest`, `nose2`, nor any other test runner appears in `requirements.txt` or anywhere in the repository.

**Configuration files:** None. No `pytest.ini`, `setup.cfg [tool:pytest]`, `pyproject.toml [tool.pytest]`, or `tox.ini` exist.

**Run Commands:**
```bash
# No test commands defined — no tests exist to run
```

The only run command documented (in `README.md`) is the app itself:
```bash
python -m streamlit run app.py
```

## Test Coverage

**What is tested:** Nothing. There are zero test files in the repository.

**What is not tested:** Every part of the codebase.

Key logic with no test coverage:

| Function | File | Risk |
|---|---|---|
| `parse_response` | `review.py:387` | JSON extraction, key validation, score clamping |
| `call_llm` | `review.py:192` | Provider dispatch, API call routing |
| `extract_pdf_text` | `review.py:260` | PDF parsing, OCR fallback trigger logic |
| `extract_docx_text` | `review.py:293` | DOCX paragraph and table extraction |
| `ocr_with_chandra` | `review.py:313` | HTTP polling loop, status handling |
| `extract_text_from_file` | `review.py:348` | Extension-based dispatch |
| `generate_review` | `review.py:407` | LLM call + parse orchestration |
| `process_zip_file` | `review.py:437` | ZIP traversal, batch review aggregation |
| `overall_score` | `review.py:487` | Score percentage calculation |
| `score_css_class` | `review.py:493` | Threshold-based CSS class selection |
| `generate_excel` | `review.py:685` | Excel workbook construction, colour coding |

## Test Locations

No test files exist anywhere in the repository. The `.gitignore` includes entries for `htmlcov/`, `.coverage`, `.pytest_cache/`, and `nosetests.xml` — these are standard Python gitignore boilerplate, not evidence of past test activity.

```
# Expected test locations (none currently exist):
tests/
└── (empty)

# Or co-located:
test_review.py   (does not exist)
```

## Testing Gaps

The entire codebase is untested. The highest-priority gaps by risk:

**Critical — pure logic that can be unit tested without external dependencies:**

1. `parse_response` (`review.py:387`) — Takes a raw LLM string, extracts JSON, validates required keys, clamps scores. Completely testable with string fixtures. No mocking needed. Covers the most fragile part of the pipeline (malformed LLM output).

2. `overall_score` (`review.py:487`) — Simple arithmetic; trivially testable.

3. `score_css_class` (`review.py:493`) — Threshold boundary logic; trivially testable.

4. `extract_text_from_file` (`review.py:348`) — Dispatch logic testable with mocked sub-extractors.

**High — requires mocking external I/O:**

5. `call_llm` (`review.py:192`) — Provider dispatch testable by mocking each SDK client.

6. `extract_pdf_text` (`review.py:260`) — OCR fallback branch (< 100 chars triggers Chandra) testable with synthetic PDF bytes and a mocked `ocr_with_chandra`.

7. `extract_docx_text` (`review.py:293`) — Testable with real or synthetic `.docx` byte fixtures.

8. `process_zip_file` (`review.py:437`) — Testable with an in-memory ZIP constructed via `zipfile.ZipFile` + `BytesIO`.

**Lower priority — Streamlit UI functions (`main`, `render_candidate_card`, `inject_custom_css`):** These require Streamlit test utilities (e.g., `streamlit.testing.v1`) and are harder to unit test.

**No integration or end-to-end tests** exist for the full pipeline (upload → extract → LLM call → parse → render).

## How to Run Tests

No tests exist. To introduce testing:

1. Add `pytest` to `requirements.txt` (or a separate `requirements-dev.txt`)
2. Create a `tests/` directory at the project root
3. Run with:
```bash
pytest tests/
pytest tests/ -v          # verbose
pytest tests/ --cov=review --cov-report=html   # with coverage (requires pytest-cov)
```

For mocking LLM providers, use `unittest.mock.patch` or `pytest-mock`:
```python
from unittest.mock import patch, MagicMock
import pytest
from review import parse_response, overall_score, score_css_class

def test_parse_response_valid():
    raw = '```json\n{"name_applicant": "Jane", ...}\n```'
    # ...

def test_overall_score():
    review = {"ai_knowledge": 4, "technical_expertise": 3}
    score_fields = [("ai_knowledge", "AI"), ("technical_expertise", "Tech")]
    assert overall_score(review, score_fields) == 70.0

def test_score_css_class_boundaries():
    assert score_css_class(70.0) == "score-high"
    assert score_css_class(69.9) == "score-mid"
    assert score_css_class(39.9) == "score-low"
```

---

*Testing analysis: 2026-05-24*
