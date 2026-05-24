import streamlit as st
from scorecard_store import load_scorecards, save_scorecard, delete_scorecard
from app_core import inject_custom_css

inject_custom_css()

# ── Header ────────────────────────────────────────────────────────────────────
st.markdown(
    "<h1 style='text-align:center;'>SCORECARD MANAGER</h1>",
    unsafe_allow_html=True,
)

# ── Session state defaults ────────────────────────────────────────────────────
if "pending_delete" not in st.session_state:
    st.session_state.pending_delete = None
if "editing_name" not in st.session_state:
    st.session_state.editing_name = None
if "metric_rows" not in st.session_state:
    st.session_state.metric_rows = [{"label": "", "description": "", "weight": 1.0, "max_score": 5}]

# ── List view ─────────────────────────────────────────────────────────────────
scorecards = load_scorecards()

st.markdown("### Saved Scorecards")

if not scorecards:
    st.info("No custom scorecards yet. Use the form below to create your first one.")
else:
    for sc in scorecards:
        name = sc["name"]
        metric_count = len(sc.get("metrics", []))
        col_name, col_count, col_edit, col_delete = st.columns([3, 1, 1, 1])
        col_name.markdown(f"**{name}**")
        col_count.markdown(f"{metric_count} metric{'s' if metric_count != 1 else ''}")

        if col_edit.button("Edit", key=f"edit_{name}"):
            st.session_state.editing_name = name
            st.session_state.pending_delete = None
            st.session_state.metric_rows = [
                {
                    "label": m.get("label", ""),
                    "description": m.get("description", ""),
                    "weight": float(m.get("weight", 1.0)),
                    "max_score": int(m.get("max_score", 5)),
                }
                for m in sc.get("metrics", [])
            ]
            st.rerun()

        if col_delete.button("Delete", key=f"delete_{name}"):
            st.session_state.pending_delete = name
            st.rerun()

    # Delete confirmation
    if st.session_state.pending_delete:
        target = st.session_state.pending_delete
        st.warning(f"Delete **'{target}'**? This cannot be undone.")
        c1, c2, _ = st.columns([1, 1, 4])
        if c1.button("Confirm Delete", key="confirm_delete"):
            delete_scorecard(target)
            st.session_state.pending_delete = None
            st.success(f"'{target}' deleted.")
            st.rerun()
        if c2.button("Cancel", key="cancel_delete"):
            st.session_state.pending_delete = None
            st.rerun()

st.markdown("---")

# ── Create / Edit form ────────────────────────────────────────────────────────
is_editing = st.session_state.editing_name is not None
form_title = f"Edit: {st.session_state.editing_name}" if is_editing else "Create New Scorecard"
st.markdown(f"### {form_title}")

sc_name = st.text_input(
    "Scorecard Name",
    value=st.session_state.editing_name or "",
    key="sc_name_input",
)

st.markdown("#### Metrics")

rows = st.session_state.metric_rows
for i, row in enumerate(rows):
    with st.expander(f"Metric {i + 1}: {row['label'] or '(unnamed)'}", expanded=True):
        c1, c2 = st.columns(2)
        rows[i]["label"] = c1.text_input("Label", value=row["label"], key=f"label_{i}")
        rows[i]["description"] = c2.text_area(
            "Description", value=row["description"], key=f"desc_{i}", height=80
        )
        c3, c4, c5 = st.columns([2, 2, 1])
        rows[i]["weight"] = c3.slider(
            "Weight", min_value=0.1, max_value=3.0, value=float(row["weight"]),
            step=0.1, key=f"weight_{i}"
        )
        score_options = ["1–5", "1–10"]
        current_idx = 0 if row["max_score"] == 5 else 1
        selected_range = c4.selectbox(
            "Score Range", score_options, index=current_idx, key=f"score_{i}"
        )
        rows[i]["max_score"] = 5 if selected_range == "1–5" else 10

        if c5.button("Remove", key=f"remove_{i}"):
            st.session_state.metric_rows.pop(i)
            st.rerun()

if st.button("➕ Add metric"):
    st.session_state.metric_rows.append(
        {"label": "", "description": "", "weight": 1.0, "max_score": 5}
    )
    st.rerun()

st.markdown("")

c_save, c_cancel = st.columns([1, 5])
if c_save.button("💾 Save Scorecard", type="primary"):
    name_val = sc_name.strip()
    filled_rows = [r for r in st.session_state.metric_rows if r["label"].strip()]
    if not name_val:
        st.error("Scorecard name is required.")
    elif not filled_rows:
        st.error("At least one metric with a non-empty label is required.")
    else:
        try:
            save_scorecard(name_val, filled_rows)
            st.session_state.editing_name = None
            st.session_state.metric_rows = [
                {"label": "", "description": "", "weight": 1.0, "max_score": 5}
            ]
            st.success(f"Scorecard '{name_val}' saved.")
            st.rerun()
        except ValueError as e:
            st.error(str(e))

if is_editing and c_cancel.button("Cancel Edit"):
    st.session_state.editing_name = None
    st.session_state.metric_rows = [
        {"label": "", "description": "", "weight": 1.0, "max_score": 5}
    ]
    st.rerun()
