import re
import json
import time
from datetime import date
from io import BytesIO
import streamlit as st
import os
import zipfile
import pandas as pd
import PyPDF2 as pdf
from dotenv import load_dotenv
from typing import List, Dict, Optional

load_dotenv()

# ── Provider configuration ────────────────────────────────────────────────────
# Models are ordered low to high cost within each provider.
PROVIDERS: Dict[str, dict] = {
    "Gemini": {
        "models": [
            "gemini-3.1-flash-lite",
            "gemini-3.5-flash-lite",
            "gemini-3-flash-preview",
            "gemini-3.6-flash",
            "gemini-3.8-flash",
            "gemini-helium",
            "gemini-4-hydrogen",
            "gemini-3.1-pro-preview",
            "gemini-4-neon",
            "gemini-4-carbon",
        ],
        "env_key": "GEMINI_API_KEY",
        "requires_key": True,
    },
    "Claude": {
        "models": [
            "claude-haiku-5-5",
            "claude-haiku-4-5",
            "claude-sonnet-5",
            "claude-sonnet-5-5",
            "claude-sonnet-5-6",
            "claude-opus-5-5",
            "claude-opus-5-6",
            "claude-opus-4-8",
            "claude-opus-5",
            "claude-fable-5-2",
        ],
        "env_key": "CLAUDE_API_KEY",
        "requires_key": True,
    },
    "OpenAI": {
        "models": [
            "gpt-6-luna",
            "gpt-5.6-luna",
            "gpt-5.4-mini",
            "gpt-6.1-terra",
            "gpt-6-sol",
            "gpt-6.1-sol",
            "gpt-6.2-sol",
            "gpt-6.2-astra",
            "gpt-6.3-astra",
            "gpt-6-astra",
        ],
        "env_key": "OPENAI_API_KEY2",
        "requires_key": True,
    },
    "Ollama": {
        "models": ["gemma4:e4b", "deepseek-v4.1-flash:cloud", "glm-5.3-flash:cloud", "minimax-m3:cloud", "kimi-k3:cloud", "deepseek-v4-pro:cloud"],
        "env_key": None,
        "requires_key": False,
    },
    "Groq": {
        "models": ["openai/gpt-oss-20b", "openai/gpt-oss-120b", "qwen/qwen3.8-27b"],
        "env_key": "GROQ_API_KEY",
        "requires_key": True,
    },
}

# ── File-type config ──────────────────────────────────────────────────────────
CHANDRA_API_URL = "https://www.datalab.to/api/v1/marker"

IMAGE_MIME_TYPES = {
    "png":  "image/png",
    "jpg":  "image/jpeg",
    "jpeg": "image/jpeg",
    "tiff": "image/tiff",
    "tif":  "image/tiff",
    "bmp":  "image/bmp",
    "webp": "image/webp",
}

SUPPORTED_EXTENSIONS = {"pdf", "docx", "doc"} | set(IMAGE_MIME_TYPES)

# Streamlit accepts these in the file uploader
UPLOAD_TYPES = ["zip", "pdf", "docx", "doc", "png", "jpg", "jpeg", "tiff", "tif", "bmp", "webp"]

# ── Prompts ───────────────────────────────────────────────────────────────────
_PROMPTS_DIR = os.path.join(os.path.dirname(__file__), "prompts")

def _load_prompt(filename: str) -> str:
    path = os.path.join(_PROMPTS_DIR, filename)
    with open(path, "r", encoding="utf-8") as f:
        return f.read().strip()

SYSTEM_PROMPT            = _load_prompt("system.txt")
SYSTEM_PROMPT_STL        = _load_prompt("system_stl.txt")
SYSTEM_PROMPT_GENERAL    = _load_prompt("system_general.txt")
SYSTEM_PROMPT_CV_JD      = _load_prompt("system_cv_jd_analysis.txt")
USER_PROMPT              = _load_prompt("user.txt")

# Scored fields in display order
SCORE_FIELDS = [
    ("ai_knowledge",                "AI Knowledge"),
    ("application_completeness",    "Application Completeness"),
    ("specialized_donor_experience","Donor Experience"),
    ("thematic_relevance",          "Thematic Relevance"),
    ("technical_expertise",         "Technical Expertise"),
    ("ai_capacity",                 "AI Capacity Building"),
    ("scale_of_experience",         "Scale of Experience"),
    ("strategic_advisory_skills",   "Strategic & Advisory"),
    ("communication_reporting",     "Communication & Reporting"),
]

SCORE_FIELDS_GENERAL = [
    ("education_credentials",        "Education & Credentials"),
    ("years_depth_of_experience",    "Years & Depth of Exp."),
    ("technical_functional_skills",  "Technical / Functional"),
    ("leadership_management",        "Leadership & Management"),
    ("sector_industry_fit",          "Sector / Industry Fit"),
    ("problem_solving_analytical",   "Problem Solving"),
    ("communication_reporting",      "Communication & Reporting"),
    ("application_completeness",     "Application Completeness"),
]

# Share of the overall percentage, out of 100. Scorecards without weights count
# every dimension equally.
SCORE_WEIGHTS_GENERAL = {
    "technical_functional_skills": 25,
    "years_depth_of_experience":   25,
    "education_credentials":       15,
    "sector_industry_fit":         10,
    "problem_solving_analytical":  10,
    "leadership_management":        5,
    "communication_reporting":      5,
    "application_completeness":     5,
}

SCORE_FIELDS_CV_JD = [
    ("jd_qualification_match", "Qualification Match"),
    ("jd_experience_match",    "Experience Match"),
    ("jd_overall_fit",         "Overall JD Fit"),
]

SCORE_FIELDS_STL = [
    ("ngo_industry_experience",            "NGO Experience"),
    ("leadership_roles",                   "Leadership Roles"),
    ("technical_thematic_relevance",       "Technical / Thematic"),
    ("programme_project_management",       "Programme Mgmt"),
    ("stakeholder_partnership_engagement", "Stakeholder Engagement"),
    ("communication_reporting",            "Communication & Reporting"),
    ("application_completeness",           "Application Completeness"),
]

# ── Scorecard registry ────────────────────────────────────────────────────────
SCORECARDS = {
    "AI Advisor": {
        "system_prompt": SYSTEM_PROMPT,
        "score_fields": SCORE_FIELDS,
        "requires_jd": True,
        "required_keys": {
            "name_applicant", "phone_number", "email_address",
            "educational_qualifications", "professional_certification",
            "relevant_work_experience", "overall_assessment",
            "ai_knowledge", "application_completeness", "specialized_donor_experience",
            "thematic_relevance", "technical_expertise", "ai_capacity",
            "scale_of_experience", "strategic_advisory_skills", "communication_reporting",
        },
        "info_fields": [
            ("Education",      "educational_qualifications"),
            ("Certifications", "professional_certification"),
            ("Experience",     "relevant_work_experience"),
        ],
    },
    "General": {
        "system_prompt": SYSTEM_PROMPT_GENERAL,
        "score_fields": SCORE_FIELDS_GENERAL,
        "score_weights": SCORE_WEIGHTS_GENERAL,
        "requires_jd": False,
        "required_keys": {
            "name_applicant", "phone_number", "email_address",
            "educational_qualifications", "professional_certification",
            "relevant_work_experience", "overall_assessment",
            "education_credentials", "years_depth_of_experience",
            "technical_functional_skills", "leadership_management",
            "sector_industry_fit", "problem_solving_analytical",
            "communication_reporting", "application_completeness",
        },
        "info_fields": [
            ("Education",      "educational_qualifications"),
            ("Certifications", "professional_certification"),
            ("Experience",     "relevant_work_experience"),
        ],
    },
    "CV vs JD Analysis (GGHN)": {
        "system_prompt": SYSTEM_PROMPT_CV_JD,
        "score_fields": SCORE_FIELDS_CV_JD,
        "requires_jd": True,
        "required_keys": {
            "name_applicant", "phone_number", "email_address",
            "year_of_qualification", "years_of_experience",
            "gghn_tenure", "gghn_responsibilities", "overall_assessment",
            "jd_qualification_match", "jd_experience_match", "jd_overall_fit",
        },
        "info_fields": [
            ("Qualification Year",    "year_of_qualification"),
            ("Years of Experience",   "years_of_experience"),
            ("GGHN Tenure",           "gghn_tenure"),
            ("GGHN Responsibilities", "gghn_responsibilities"),
        ],
    },
    "STL Consultant": {
        "system_prompt": SYSTEM_PROMPT_STL,
        "score_fields": SCORE_FIELDS_STL,
        "requires_jd": False,
        "required_keys": {
            "name_applicant", "phone_number", "email_address",
            "graduation_year", "academic_qualifications_summary", "overall_assessment",
            "ngo_industry_experience", "leadership_roles", "technical_thematic_relevance",
            "programme_project_management", "stakeholder_partnership_engagement",
            "communication_reporting", "application_completeness",
        },
        "info_fields": [
            ("Graduation Year",         "graduation_year"),
            ("Academic Qualifications", "academic_qualifications_summary"),
        ],
    },
}


# ── LLM dispatch ──────────────────────────────────────────────────────────────
def call_llm(
    user_prompt: str,
    provider: str,
    model: str,
    api_key: str = "",
    ollama_host: str = "http://localhost:11434",
    system_prompt: str = "",
) -> str:
    """Route a prompt to the selected LLM provider and return the response text."""

    if provider == "Gemini":
        import google.generativeai as genai
        genai.configure(api_key=api_key)
        kwargs = {"system_instruction": system_prompt} if system_prompt else {}
        m = genai.GenerativeModel(model, **kwargs)
        response = m.generate_content(user_prompt)
        return response.text

    elif provider == "Claude":
        import anthropic
        client = anthropic.Anthropic(api_key=api_key)
        kwargs = {"system": system_prompt} if system_prompt else {}
        message = client.messages.create(
            model=model,
            max_tokens=16000,  # Covers thinking as well as the visible response.
            messages=[{"role": "user", "content": user_prompt}],
            **kwargs,
        )
        # Current models can return thinking blocks before the text block.
        return "".join(block.text for block in message.content if block.type == "text")

    elif provider == "OpenAI":
        from openai import OpenAI
        client = OpenAI(api_key=api_key)
        messages = []
        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})
        messages.append({"role": "user", "content": user_prompt})
        response = client.chat.completions.create(model=model, messages=messages)
        return response.choices[0].message.content

    elif provider == "Ollama":
        import requests
        payload: dict = {"model": model, "prompt": user_prompt, "stream": False}
        if system_prompt:
            payload["system"] = system_prompt
        response = requests.post(
            f"{ollama_host}/api/generate",
            json=payload,
            timeout=120,
        )
        response.raise_for_status()
        return response.json()["response"]

    elif provider == "Groq":
        from groq import Groq
        client = Groq(api_key=api_key)
        messages = []
        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})
        messages.append({"role": "user", "content": user_prompt})
        response = client.chat.completions.create(model=model, messages=messages)
        return response.choices[0].message.content

    else:
        raise ValueError(f"Unknown provider: {provider}")


# ── Text extraction ───────────────────────────────────────────────────────────
def extract_pdf_text(file_bytes: bytes, chandra_api_key: str = "") -> Optional[str]:
    """Extract text from a PDF given its raw bytes.

    Falls back to Chandra OCR when the PDF is image-based (scanned)
    and yields fewer than 100 characters of selectable text.
    """
    try:
        reader = pdf.PdfReader(BytesIO(file_bytes))
        text = "".join(
            page.extract_text() for page in reader.pages if page.extract_text()
        )
    except Exception as e:
        st.error(f"Error parsing PDF: {e}")
        return None

    if len(text.strip()) >= 100:
        return text

    # Insufficient text — likely a scanned/image-based PDF
    if chandra_api_key:
        st.info("PDF appears to be image-based — running OCR via Chandra…")
        return ocr_with_chandra(file_bytes, "resume.pdf", chandra_api_key)

    if text.strip():
        return text  # Return the little text we have rather than nothing

    st.warning(
        "This PDF contains no selectable text and no Chandra API key is set. "
        "Provide a Chandra key in the sidebar to enable OCR for scanned PDFs."
    )
    return None


def extract_docx_text(file_bytes: bytes) -> Optional[str]:
    """Extract text from a .docx file given its raw bytes."""
    try:
        import docx  # python-docx
        doc = docx.Document(BytesIO(file_bytes))
        parts: List[str] = []
        for para in doc.paragraphs:
            if para.text.strip():
                parts.append(para.text)
        for table in doc.tables:
            for row in table.rows:
                cells = [c.text.strip() for c in row.cells if c.text.strip()]
                if cells:
                    parts.append(" | ".join(cells))
        return "\n".join(parts) if parts else None
    except Exception as e:
        st.error(f"Error parsing DOCX: {e}")
        return None


def ocr_with_chandra(file_bytes: bytes, filename: str, api_key: str) -> Optional[str]:
    """Submit a file (image or PDF) to Chandra (Datalab Marker) OCR and return markdown."""
    import requests as req

    ext = filename.lower().rsplit(".", 1)[-1] if "." in filename else ""
    mime = IMAGE_MIME_TYPES.get(ext, "application/pdf")

    headers = {"X-Api-Key": api_key}
    files = {
        "file": (filename, file_bytes, mime),
        "output_format": (None, "markdown"),
        "mode": (None, "accurate"),
    }
    try:
        resp = req.post(CHANDRA_API_URL, files=files, headers=headers, timeout=60)
        resp.raise_for_status()
        check_url = resp.json()["request_check_url"]

        for _ in range(300):  # poll up to 10 minutes (2 s × 300)
            time.sleep(2)
            poll = req.get(check_url, headers=headers, timeout=30)
            result = poll.json()
            if result["status"] == "complete":
                return result.get("markdown", "")
            elif result["status"] == "failed":
                st.error(f"Chandra OCR failed: {result.get('error', 'Unknown error')}")
                return None

        st.error("Chandra OCR timed out after 10 minutes.")
        return None
    except Exception as e:
        st.error(f"Chandra OCR error: {e}")
        return None


def extract_text_from_file(
    file_bytes: bytes,
    filename: str,
    chandra_api_key: str = "",
) -> Optional[str]:
    """Unified dispatcher: route to the right extractor based on file extension."""
    ext = filename.lower().rsplit(".", 1)[-1] if "." in filename else ""

    if ext == "pdf":
        return extract_pdf_text(file_bytes, chandra_api_key)

    elif ext == "docx":
        return extract_docx_text(file_bytes)

    elif ext == "doc":
        # Try python-docx; it may partially work on some .doc files
        text = extract_docx_text(file_bytes)
        if not text:
            st.warning(
                f"`{filename}`: Legacy .doc format could not be parsed. "
                "Convert to .docx for best results."
            )
        return text

    elif ext in IMAGE_MIME_TYPES:
        if not chandra_api_key:
            st.warning(
                f"`{filename}`: Image OCR requires a Chandra API key "
                "(set `CHANDRA_API_KEY` in the sidebar)."
            )
            return None
        return ocr_with_chandra(file_bytes, filename, chandra_api_key)

    else:
        st.warning(f"Unsupported file type: `{filename}`")
        return None


# ── Response parsing & review generation ─────────────────────────────────────
def parse_response(content: str, scorecard: dict) -> Optional[Dict]:
    """Extract and validate the JSON scorecard from the LLM response."""
    cleaned = re.sub(r"```(?:json)?", "", content).strip().strip("`").strip()
    match = re.search(r"\{.*\}", cleaned, re.DOTALL)
    if not match:
        return None
    try:
        data = json.loads(match.group())
    except json.JSONDecodeError:
        return None
    if not scorecard["required_keys"].issubset(data.keys()):
        return None
    for key, _ in scorecard["score_fields"]:
        try:
            data[key] = max(1, min(5, int(data[key])))
        except (ValueError, TypeError):
            data[key] = 1
    return data


def generate_review(
    text: str,
    jd: str,
    provider: str,
    model: str,
    api_key: str,
    ollama_host: str,
    scorecard: dict,
) -> Optional[Dict]:
    try:
        # Models don't know the current date, so "Present" roles need it supplied.
        today = date.today().isoformat()
        if jd.strip():
            user_prompt = USER_PROMPT.format(text=text, jd=jd, today=today)
        else:
            user_prompt = f"TODAY'S DATE: {today}\n\n<resume>\n{text}\n</resume>"
        content = call_llm(
            user_prompt, provider, model, api_key, ollama_host,
            system_prompt=scorecard["system_prompt"],
        )
        result = parse_response(content, scorecard)
        if result is None:
            st.error("Could not parse the model response. Raw output:")
            st.code(content)
        else:
            result["percentage_suitability"] = overall_score(result, scorecard)
        return result
    except Exception as e:
        st.error(f"Error from {provider}: {e}")
        return None


def process_zip_file(
    zip_file,
    jd: str,
    provider: str,
    model: str,
    api_key: str,
    ollama_host: str,
    scorecard: dict,
    chandra_api_key: str = "",
    progress_bar=None,
) -> List[Dict]:
    reviews = []
    with zipfile.ZipFile(zip_file, "r") as zf:
        candidates = [
            n for n in zf.namelist()
            if not n.endswith("/")
            and n.lower().rsplit(".", 1)[-1] in SUPPORTED_EXTENSIONS
        ]
        total = len(candidates)
        if total == 0:
            return reviews

        for idx, entry in enumerate(candidates):
            if progress_bar:
                progress_bar.progress(
                    idx / total,
                    text=f"Analyzing {entry} ({idx + 1}/{total})…",
                )
            with zf.open(entry) as f:
                file_bytes = f.read()

            ext = entry.lower().rsplit(".", 1)[-1]
            if ext in IMAGE_MIME_TYPES:
                with st.spinner(f"OCR via Chandra: `{entry}`…"):
                    text = extract_text_from_file(file_bytes, entry, chandra_api_key)
            else:
                text = extract_text_from_file(file_bytes, entry, chandra_api_key)

            if text:
                review = generate_review(text, jd, provider, model, api_key, ollama_host, scorecard)
                if review:
                    review["File"] = entry
                    reviews.append(review)

        if progress_bar:
            progress_bar.progress(1.0, text="Done!")
    return reviews


# ── Score helpers ─────────────────────────────────────────────────────────────
def overall_score(review: Dict, scorecard: dict) -> float:
    """Compute an overall percentage from the scored fields, weighted if the scorecard has weights."""
    weights = scorecard.get("score_weights", {})
    pairs = [(review.get(k, 1), weights.get(k, 1)) for k, _ in scorecard["score_fields"]]
    total = sum(score * weight for score, weight in pairs)
    return round(total / (sum(weight for _, weight in pairs) * 5) * 100, 1)


VERDICTS = ("strongly recommend", "recommend", "consider", "do not recommend")


def verdict_rank(review: Dict) -> int:
    """Position of the review's verdict in VERDICTS, best first.

    An unrecognised verdict ranks with "consider" so a person still looks at it.
    """
    text = re.sub(r"^[^a-z]+", "", str(review.get("overall_assessment", "")).lower())
    for rank, verdict in enumerate(VERDICTS):
        if text.startswith(verdict):
            return rank
    return VERDICTS.index("consider")


def rank_reviews(reviews: List[Dict], scorecard: dict) -> List[Dict]:
    """Return reviews sorted by verdict, then by overall percentage, best first."""
    return sorted(reviews, key=lambda r: (verdict_rank(r), -overall_score(r, scorecard)))


def score_css_class(pct: float) -> str:
    if pct >= 70:
        return "score-high"
    elif pct >= 40:
        return "score-mid"
    return "score-low"


def _score_bar_html(value: int) -> str:
    """Render a 1-5 score as five filled/empty pips."""
    pips = ""
    for i in range(1, 6):
        color = "#00E5FF" if i <= value else "rgba(255,255,255,0.12)"
        pips += (
            f"<span style='display:inline-block;width:14px;height:14px;"
            f"border-radius:50%;background:{color};margin-right:3px;'></span>"
        )
    return pips


# ── CSS ───────────────────────────────────────────────────────────────────────
def inject_custom_css():
    st.markdown(
        """
    <style>
    @import url('https://fonts.googleapis.com/css2?family=Orbitron:wght@400;700&family=Roboto:wght@300;400;700&display=swap');

    .stApp {
        background-image: linear-gradient(to bottom right, #0E1117, #1A1C24);
        font-family: 'Roboto', sans-serif;
    }

    h1, h2, h3 {
        font-family: 'Orbitron', sans-serif;
        color: #00E5FF !important;
        text-shadow: 0 0 10px rgba(0, 229, 255, 0.5);
    }

    .stButton>button {
        background: linear-gradient(45deg, #00E5FF, #2979FF);
        color: white;
        border: none;
        border-radius: 25px;
        padding: 10px 25px;
        font-family: 'Orbitron', sans-serif;
        letter-spacing: 1px;
        transition: all 0.3s ease;
        box-shadow: 0 0 15px rgba(0, 229, 255, 0.3);
        width: 100%;
    }

    .stButton>button:hover {
        transform: scale(1.05);
        box-shadow: 0 0 25px rgba(0, 229, 255, 0.6);
    }

    .stTextInput>div>div>input,
    .stTextArea>div>div>textarea {
        background-color: rgba(255, 255, 255, 0.05);
        border: 1px solid rgba(0, 229, 255, 0.2);
        border-radius: 10px;
        color: #FAFAFA;
    }

    .stTextInput>div>div>input:focus,
    .stTextArea>div>div>textarea:focus {
        border-color: #00E5FF;
        box-shadow: 0 0 10px rgba(0, 229, 255, 0.2);
    }

    .glass-container {
        background: rgba(255, 255, 255, 0.05);
        backdrop-filter: blur(10px);
        border-radius: 15px;
        border: 1px solid rgba(255, 255, 255, 0.1);
        padding: 20px;
        margin-bottom: 20px;
    }

    .stAlert {
        background-color: rgba(0, 229, 255, 0.1);
        border: 1px solid #00E5FF;
        color: #FAFAFA;
    }

    .score-high { color: #00E676; font-weight: 700; font-size: 1.25em; }
    .score-mid  { color: #FFD740; font-weight: 700; font-size: 1.25em; }
    .score-low  { color: #FF5252; font-weight: 700; font-size: 1.25em; }

    .candidate-card {
        background: rgba(255, 255, 255, 0.04);
        border-left: 4px solid #00E5FF;
        border-radius: 8px;
        padding: 16px 20px;
        margin-bottom: 16px;
    }

    .provider-badge {
        display: inline-block;
        background: linear-gradient(45deg, #00E5FF22, #2979FF22);
        border: 1px solid #00E5FF55;
        border-radius: 12px;
        padding: 3px 12px;
        font-size: 0.8em;
        color: #00E5FF;
        margin-top: 4px;
    }
    </style>
    """,
        unsafe_allow_html=True,
    )


# ── Result renderers ──────────────────────────────────────────────────────────
def render_candidate_card(review: Dict, scorecard: dict):
    score_fields = scorecard["score_fields"]
    pct = overall_score(review, scorecard)
    css_cls = score_css_class(pct)
    name = review.get("name_applicant", "Unknown")
    phone = review.get("phone_number", "Not provided")
    email = review.get("email_address", "Not provided")
    assessment = review.get("overall_assessment", "")
    fname = review.get("File", "")

    # Info lines (education/cert/exp or graduation year/qualifications etc.)
    info_html = ""
    for label, key in scorecard["info_fields"]:
        val = review.get(key, "")
        if val:
            info_html += (
                f"<p style='margin:4px 0;font-size:0.85em;'>"
                f"<strong style='color:#00E5FF;'>{label}:</strong> "
                f"<span style='color:#CFD8DC;'>{val}</span></p>"
            )

    score_rows = ""
    items = list(score_fields)
    for i in range(0, len(items), 2):
        row_html = "<div style='display:flex;gap:12px;margin-bottom:8px;'>"
        for key, label in items[i:i + 2]:
            val = review.get(key, 1)
            row_html += (
                f"<div style='flex:1;background:rgba(255,255,255,0.04);border-radius:6px;padding:8px 10px;'>"
                f"<div style='font-size:0.72em;color:#90A4AE;margin-bottom:4px;'>{label}</div>"
                f"<div style='display:flex;align-items:center;gap:8px;'>"
                f"{_score_bar_html(val)}"
                f"<span style='font-size:0.85em;color:#FAFAFA;font-weight:600;'>{val}/5</span>"
                f"</div></div>"
            )
        row_html += "</div>"
        score_rows += row_html

    file_html = f"<small style='color:#90A4AE;'>{fname}</small><br>" if fname else ""

    st.markdown(
        f"""
        <div class="candidate-card">
            <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:6px;">
                <span style="font-size:1.15em;font-weight:700;color:#FAFAFA;">{name}</span>
                <span class="{css_cls}">{pct}%</span>
            </div>
            {file_html}
            <div style="display:flex;gap:16px;margin:8px 0;flex-wrap:wrap;">
                <span style="color:#90A4AE;font-size:0.82em;">📞 {phone}</span>
                <span style="color:#90A4AE;font-size:0.82em;">✉️ {email}</span>
            </div>
            {info_html}
            {'<p style="margin:0 0 12px;padding:8px 12px;background:rgba(0,229,255,0.07);border-left:3px solid #00E5FF;border-radius:4px;color:#FAFAFA;font-size:0.88em;"><strong>Assessment:</strong> ' + assessment + '</p>' if assessment else ''}
            <div style="margin-top:4px;">{score_rows}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )


EXCEL_MIME = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"

_SCORE_FILLS = {
    1: ("FF5252", "FFFFFF"),   # red   / white text
    2: ("FF7043", "FFFFFF"),   # deep-orange / white
    3: ("FFF176", "212121"),   # yellow / dark text
    4: ("A5D6A7", "1B5E20"),   # light-green / dark green text
    5: ("66BB6A", "FFFFFF"),   # green / white text
}

_ASSESS_FILLS = {
    "strongly recommend": ("C8E6C9", "1B5E20"),
    "recommend":          ("DCEDC8", "33691E"),
    "consider":           ("FFF9C4", "F57F17"),
    "do not recommend":   ("FFCDD2", "B71C1C"),
}

def generate_excel(reviews: List[Dict], scorecard: dict) -> bytes:
    """Build a colour-coded, formatted Excel workbook from the review list."""
    from openpyxl import Workbook
    from openpyxl.styles import Font, PatternFill, Alignment, Border, Side

    score_fields = scorecard["score_fields"]
    info_fields  = scorecard["info_fields"]
    score_keys   = {k for k, _ in score_fields}

    # Build column spec dynamically: (header, key, width, wrap)
    excel_columns = (
        [
            ("Name",             "name_applicant",         28, True),
            ("Overall %",        "percentage_suitability", 12, False),
            ("Overall Assessment","overall_assessment",    58, True),
            ("Email",            "email_address",          30, False),
            ("Phone",            "phone_number",           18, False),
        ]
        + [(label, key, 20, False) for key, label in score_fields]
        + [(label, key, 42, True) for label, key in info_fields]
        + [("File", "File", 30, False)]
    )

    wb = Workbook()
    ws = wb.active
    ws.title = "Scorecard"

    thin = Side(style="thin", color="D0D0D0")
    cell_border = Border(left=thin, right=thin, top=thin, bottom=thin)

    def _fill(hex_color: str) -> PatternFill:
        return PatternFill("solid", fgColor=hex_color)

    def _font(bold=False, color="212121", size=10) -> Font:
        return Font(bold=bold, color=color, size=size, name="Calibri")

    def _align(wrap=False, h="left", v="top") -> Alignment:
        return Alignment(horizontal=h, vertical=v, wrap_text=wrap)

    # ── Header row ────────────────────────────────────────────────────────────
    ws.row_dimensions[1].height = 42
    header_fill = _fill("1A237E")

    for col_idx, (header, _key, width, wrap) in enumerate(excel_columns, 1):
        from openpyxl.utils import get_column_letter
        cell = ws.cell(row=1, column=col_idx, value=header)
        cell.fill = header_fill
        cell.font = _font(bold=True, color="FFFFFF", size=10)
        cell.alignment = _align(wrap=True, h="center", v="center")
        cell.border = cell_border
        ws.column_dimensions[get_column_letter(col_idx)].width = width

    # ── Data rows ─────────────────────────────────────────────────────────────
    for row_idx, review in enumerate(reviews, 2):
        # Alternate row background
        row_bg = "F8F9FA" if row_idx % 2 == 0 else "FFFFFF"
        ws.row_dimensions[row_idx].height = 80

        for col_idx, (header, key, _width, wrap) in enumerate(excel_columns, 1):
            value = review.get(key, "")
            cell = ws.cell(row=row_idx, column=col_idx, value=value)
            cell.border = cell_border

            # Defaults
            cell.fill = _fill(row_bg)
            cell.font = _font(size=10)
            cell.alignment = _align(wrap=wrap, h="left" if wrap else "center")

            # Score cells (1–5)
            if key in score_keys and isinstance(value, int):
                score = max(1, min(5, value))
                bg, fg = _SCORE_FILLS[score]
                cell.fill = _fill(bg)
                cell.font = _font(bold=True, color=fg, size=11)
                cell.alignment = _align(h="center", v="center")

            # Overall % cell
            elif key == "percentage_suitability":
                try:
                    pct = float(value)
                except (TypeError, ValueError):
                    pct = 0.0
                if pct >= 70:
                    cell.fill = _fill("C8E6C9")
                    cell.font = _font(bold=True, color="1B5E20", size=11)
                elif pct >= 40:
                    cell.fill = _fill("FFF9C4")
                    cell.font = _font(bold=True, color="F57F17", size=11)
                else:
                    cell.fill = _fill("FFCDD2")
                    cell.font = _font(bold=True, color="B71C1C", size=11)
                cell.number_format = "0.0"
                cell.alignment = _align(h="center", v="center")

            # Assessment cell — colour by verdict keyword
            elif key == "overall_assessment":
                verdict = str(value).lower()
                for kw, (bg, fg) in _ASSESS_FILLS.items():
                    if verdict.startswith(kw):
                        cell.fill = _fill(bg)
                        cell.font = _font(color=fg, size=10)
                        break
                cell.alignment = _align(wrap=True, h="left", v="top")

    # ── Freeze header & enable auto-filter ────────────────────────────────────
    ws.freeze_panes = "A2"
    ws.auto_filter.ref = ws.dimensions

    buf = BytesIO()
    wb.save(buf)
    buf.seek(0)
    return buf.read()


def render_results_table(reviews: List[Dict], source_name: str, scorecard: dict):
    score_fields = scorecard["score_fields"]
    info_fields  = scorecard["info_fields"]

    scores = [overall_score(r, scorecard) for r in reviews]
    c1, c2, c3 = st.columns(3)
    c1.metric("Candidates", len(reviews))
    c2.metric("Avg. Score", f"{sum(scores) / len(scores):.1f}%" if scores else "N/A")
    c3.metric("Top Score", f"{max(scores):.0f}%" if scores else "N/A")

    rows = []
    for r in reviews:
        row = {
            "Name": r.get("name_applicant", ""),
            "Overall %": r.get("percentage_suitability", overall_score(r, scorecard)),
            "Assessment": r.get("overall_assessment", ""),
            "Email": r.get("email_address", ""),
            "Phone": r.get("phone_number", ""),
        }
        for key, label in score_fields:
            row[label] = r.get(key, 1)
        for label, key in info_fields:
            row[label] = r.get(key, "")
        row["File"] = r.get("File", "")
        rows.append(row)

    st.dataframe(pd.DataFrame(rows), use_container_width=True)

    xlsx = generate_excel(reviews, scorecard)
    st.download_button(
        "⬇ Download Scorecard (Excel)",
        xlsx,
        f"{source_name.replace('.zip', '')}_scorecard.xlsx",
        EXCEL_MIME,
        use_container_width=True,
    )
