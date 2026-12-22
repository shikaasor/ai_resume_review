import os
import streamlit as st
from app_core import (
    SCORECARDS,
    PROVIDERS,
    OCR_ENGINES,
    EXCEL_MIME,
    build_page_reader,
    review_file,
    process_zip_file,
    generate_excel,
    render_candidate_card,
    render_results_table,
    rank_reviews,
    inject_custom_css,
)
from typing import List, Dict
from duplicates import DuplicateFinder
from progress import RunProgress, RunStopped, delete_saved_results, has_saved_results
from scorecard_store import load_scorecards

# ── Sidebar ───────────────────────────────────────────────────────────────────
with st.sidebar:
    st.markdown("## ⚙️ AI Provider")

    provider = st.selectbox("Provider", list(PROVIDERS.keys()))
    cfg = PROVIDERS[provider]

    model = st.selectbox("Model", cfg["models"])

    ollama_host = "http://localhost:11434"
    if provider == "Ollama":
        custom_model = st.text_input(
            "Custom model name",
            placeholder="e.g. llama3.2:3b",
            help="Leave blank to use the selection above.",
        )
        if custom_model.strip():
            model = custom_model.strip()
        ollama_host = st.text_input(
            "Ollama host URL",
            value="http://localhost:11434",
        )

    api_key = ""
    if cfg["requires_key"]:
        env_val = os.getenv(cfg["env_key"], "")
        api_key = st.text_input(
            cfg["env_key"],
            value=env_val,
            type="password",
            help=f"Set {cfg['env_key']} in your .env file, or paste it here.",
        )
        if not api_key:
            st.warning(f"API key required: `{cfg['env_key']}`")

    st.divider()
    st.markdown("## 📋 Scorecard")

    # Build merged dropdown: hardcoded + custom scorecards
    custom_scs = load_scorecards()
    merged_scorecards = dict(SCORECARDS)
    for sc in custom_scs:
        label = f"Custom: {sc['name']}"
        merged_scorecards[label] = {
            "system_prompt": "",
            "requires_jd": False,
            "score_fields": [(m["key"], m["label"]) for m in sc.get("metrics", [])],
            "info_fields": [],
            "required_keys": {m["key"] for m in sc.get("metrics", [])} | {
                "name_applicant", "phone_number", "email_address", "overall_assessment"
            },
        }

    scorecard_name = st.selectbox(
        "Evaluation template",
        list(merged_scorecards.keys()),
        help="Select the scoring rubric to apply to all uploaded resumes.",
    )
    active_scorecard = merged_scorecards[scorecard_name]

    st.divider()
    st.markdown("## 🔍 Scanned pages")
    ocr_choice = st.selectbox(
        "Read scans with",
        OCR_ENGINES,
        help=(
            "Used only for images and for PDF pages with no selectable text. "
            "Surya runs on this computer: private and free, but takes 1 to 2.5 minutes per page. "
            "The selected AI model (Gemini, Claude or OpenAI) takes seconds. "
            "If your choice is unavailable, the others are tried."
        ),
    )
    chandra_api_key = st.text_input(
        "CHANDRA_API_KEY (optional)",
        value=os.getenv("CHANDRA_API_KEY", ""),
        type="password",
        help="Only needed for Chandra. Get a key at datalab.to",
    )
    reader = build_page_reader(ocr_choice, provider, model, api_key, chandra_api_key)
    if not reader.engines:
        st.caption("No engine available: scanned pages can't be read.")

    if has_saved_results():
        st.divider()
        st.markdown("## 💾 Saved results")
        st.caption(
            "Scored resumes are saved on this computer so an interrupted run can "
            "continue. They include names and contact details."
        )
        if st.button("Delete saved results"):
            delete_saved_results()
            st.rerun()

    st.divider()
    st.markdown("### ℹ️ About")
    st.caption(
        "Upload PDFs, Word docs, images, or ZIP archives. "
        "Provides instant HR scorecard assessments."
    )
    st.markdown(
        f"<div class='provider-badge'>{provider} · {model}</div>",
        unsafe_allow_html=True,
    )

# ── Header ────────────────────────────────────────────────────────────────────
_, col_hdr, _ = st.columns([1, 2, 1])
with col_hdr:
    _, img_col, _ = st.columns([1, 1, 1])
    img_col.image("kaasor.png", use_container_width=True)
    st.markdown(
        "<h1 style='text-align:center; margin-bottom:0;'>RESUME REVIEW</h1>",
        unsafe_allow_html=True,
    )
    st.markdown(
        "<p style='text-align:center; font-size:1.2em; color:#B0BEC5; "
        "font-family:\"Orbitron\",sans-serif;'>The Perfect Hire</p>",
        unsafe_allow_html=True,
    )
    st.markdown(
        f"<p style='text-align:center; color:#00E5FF;'>"
        f"Powered by <strong>{provider}</strong> · <code>{model}</code></p>",
        unsafe_allow_html=True,
    )

st.markdown("<br>", unsafe_allow_html=True)

# ── Inputs ────────────────────────────────────────────────────────────────────
col_left, col_right = st.columns([1, 1], gap="large")

with col_left:
    st.markdown('<div class="glass-container">', unsafe_allow_html=True)
    jd_optional = not active_scorecard["requires_jd"]
    st.subheader("Job Description" + (" *(optional)*" if jd_optional else ""))
    jd = st.text_area(
        "Paste the Job Description",
        height=300,
        label_visibility="collapsed",
        placeholder=(
            "Paste the job description here, or leave blank to rank candidates on general STL criteria…"
            if jd_optional
            else "Paste the full job description here…"
        ),
    )
    st.markdown("</div>", unsafe_allow_html=True)

with col_right:
    st.markdown('<div class="glass-container">', unsafe_allow_html=True)
    st.subheader("Candidate Resumes")
    uploaded_files = st.file_uploader(
        "Upload Resumes",
        accept_multiple_files=True,
        help=(
            "Supported: PDF, DOCX, DOC, PNG, JPG, JPEG, TIFF, BMP, WebP, ZIP. "
            "Images and scanned pages are read automatically, "
            "and files with a missing or wrong extension are recognised."
        ),
        label_visibility="collapsed",
    )
    if uploaded_files:
        st.caption(f"{len(uploaded_files)} file(s) selected")
    st.markdown("</div>", unsafe_allow_html=True)

# ── Action ────────────────────────────────────────────────────────────────────
_, col_btn, _ = st.columns([1, 1, 1])
with col_btn:
    submit = st.button("ANALYZE CANDIDATES", use_container_width=True)

if not submit:
    st.stop()

# Guard: custom scorecards are not yet wired for LLM evaluation
if not active_scorecard.get("system_prompt"):
    st.info(
        "Custom scorecard evaluation is coming in the next phase — "
        "analysis is not yet wired for custom metrics."
    )
    st.stop()

# Validation
errors = []
if active_scorecard["requires_jd"] and not jd.strip():
    errors.append("Job Description is required for this scorecard.")
if not uploaded_files:
    errors.append("No resume files uploaded.")
if cfg["requires_key"] and not api_key:
    errors.append(f"API key missing: `{cfg['env_key']}`")
if errors:
    for err in errors:
        st.error(err)
    st.stop()

st.markdown("---")
st.markdown("### Results")

all_reviews: List[Dict] = []
duplicates = DuplicateFinder()  # Covers every file in this run
progress = RunProgress(jd, provider, model, active_scorecard["system_prompt"])

for file in uploaded_files:
    ftype = file.type
    fname = file.name.lower()
    is_zip = (
        ftype in ("application/x-zip-compressed", "application/zip")
        or fname.endswith(".zip")
    )

    if is_zip:
        st.markdown(f"**Archive:** `{file.name}`")
        progress_bar = st.progress(0, text="Starting…")
        reviews = process_zip_file(
            file, jd, provider, model, api_key, ollama_host,
            scorecard=active_scorecard,
            reader=reader,
            duplicates=duplicates,
            progress=progress,
            progress_bar=progress_bar,
        )
        progress_bar.empty()

        if reviews:
            reviews = rank_reviews(reviews, active_scorecard)
            all_reviews.extend(reviews)
            render_results_table(reviews, file.name, active_scorecard)
        else:
            st.warning(f"No resumes were scored from `{file.name}`.")

    else:
        with st.spinner(f"Analyzing `{file.name}`…"):
            try:
                review = review_file(
                    file.read(), file.name, jd, provider, model, api_key, ollama_host,
                    active_scorecard, reader, duplicates, progress,
                )
            except RunStopped as e:
                progress.stopped = str(e)
                review = None
            if review:
                all_reviews.append(review)
                render_candidate_card(review, active_scorecard)

    if progress.stopped:
        break

if progress.stopped:
    st.error(
        f"**The run stopped early because {provider} kept failing:** {progress.stopped}\n\n"
        "Everything scored so far is saved. Once this is fixed, upload the same files with the "
        "same job description, model and scorecard, and it will continue from here."
    )
if progress.reused:
    st.info(f"{progress.reused} result(s) were reused from an earlier run.")

if duplicates.skipped:
    st.info(
        f"{len(duplicates.skipped)} duplicate file(s) skipped:\n"
        + "\n".join(f"- `{copy}` is the same as `{scored}`" for copy, scored in duplicates.skipped)
    )

if len(all_reviews) > 1:
    st.markdown("---")
    xlsx_all = generate_excel(rank_reviews(all_reviews, active_scorecard), active_scorecard)
    st.download_button(
        "⬇ Download Full Scorecard (Excel)",
        xlsx_all,
        "scorecard_all.xlsx",
        EXCEL_MIME,
        on_click="ignore",  # A rerun would clear the results.
        use_container_width=True,
    )
