"""
SDP Assistent — Autonomous 4-Specialist SLR Orchestration Engine for LUNA.

Architecture & Workflow:
- Decoupled AI Evaluation Layer for LUNA hosted on Modal (serverless).
- Strictly Monochrome Dark UI (Pure Black #050505, Titanium Gray #18181B / #27272A, Pure White #FFFFFF).
- Independent Specialist Execution (No sequential lock, any student can be selected freely).
- 4-Checkpoint Pipeline for each student:
    CP1: Exploratory search & RQ/Query iteration generation (#1 to #5)
    CP2: Selecting the best Research Question & Main Query
    CP3: Full Search (up to 2000+ papers), Jev TypeSafe screening, Antigravity Deep Notes, Pre-2023 Studies
    CP4: Exporting Student BibTeX (.bib) for manual Zotero import
- Checkpoint Excel export at ANY stage in the exact reference format:
    Summary, Screening, Full-text notes, Pre-2023 (to discuss)
- Live Inspector with direct Excel & Bib download.
- Final Stage: Merged Zotero .bib export across all 4 students + Academic Word Report.
"""

import asyncio
from datetime import datetime
from pathlib import Path
from typing import Dict, List
import pandas as pd
import streamlit as st
from dotenv import load_dotenv

from core.antigravity_llm import synthesize_methodology_and_research_gap
from core.bib_export import export_final_bib
from core.config import (
    LUNA_MODULES,
    STUDENT_SPECS,
    ModuleConfig,
    StudentAgentSpec,
)
from core.excel_builder import build_checkpoint_workbook
from core.pipeline import (
    apply_cp2,
    checkpoint_excel,
    new_state,
    recommend,
    run_cp1,
    run_cp3,
    run_cp4,
    selected_log,
)
from core.report_builder import build_methodology_and_research_gap_docx

load_dotenv()

APP_DIR = Path(__file__).resolve().parent
OUTPUTS_DIR = APP_DIR / "outputs"
OUTPUTS_DIR.mkdir(parents=True, exist_ok=True)

st.set_page_config(
    page_title="SDP Assistent | LUNA SLR Command Panel",
    page_icon="▪",
    layout="wide",
    initial_sidebar_state="expanded",
)

# =====================================================================
# STRICT MONOCHROME DARK THEME (BLACK / TITANIUM GRAY / PURE WHITE)
# ZERO ORANGE, ZERO NEON, ZERO SATURATED COLORS
# =====================================================================
MONOCHROME_CSS = """
<style>
    :root {
        --bg-black: #050505;
        --bg-panel: #0D0D0F;
        --bg-card: #121215;
        --titanium-border: #27272A;
        --titanium-light: #3F3F46;
        --titanium-muted: #A1A1AA;
        --pure-white: #FFFFFF;
        --off-white: #E4E4E7;
    }

    .stApp, [data-testid="stAppViewContainer"], [data-testid="stHeader"] {
        background-color: var(--bg-black) !important;
        color: var(--pure-white) !important;
        font-family: 'Inter', -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, monospace !important;
    }

    [data-testid="stSidebar"] {
        background-color: var(--bg-panel) !important;
        border-right: 1px solid var(--titanium-border) !important;
    }

    h1, h2, h3, h4, h5, h6, label, p, span, div {
        color: var(--pure-white);
    }

    .stButton > button, .stDownloadButton > button {
        background-color: #18181B !important;
        color: #FFFFFF !important;
        border: 1px solid #3F3F46 !important;
        border-radius: 4px !important;
        font-weight: 600 !important;
        letter-spacing: 0.02em !important;
        transition: all 0.15s ease-in-out !important;
        width: 100%;
    }
    .stButton > button:hover, .stDownloadButton > button:hover {
        background-color: #FFFFFF !important;
        color: #050505 !important;
        border-color: #FFFFFF !important;
    }

    div[data-baseweb="select"] > div,
    div[data-baseweb="input"] > div,
    textarea {
        background-color: #121215 !important;
        color: #FFFFFF !important;
        border: 1px solid #27272A !important;
        border-radius: 4px !important;
    }

    .luna-header-box {
        background: #0D0D0F;
        border: 1px solid #27272A;
        padding: 16px 20px;
        border-radius: 4px;
        margin-bottom: 16px;
    }
    .luna-title {
        font-size: 1.35rem;
        font-weight: 700;
        letter-spacing: 0.06em;
        color: #FFFFFF;
        margin: 0;
        text-transform: uppercase;
    }
    .luna-subtitle {
        font-size: 0.82rem;
        color: #A1A1AA;
        margin-top: 4px;
        font-family: monospace;
    }
    .dict-box {
        background: #0D0D0F;
        border: 1px solid #27272A;
        padding: 12px 14px;
        border-radius: 4px;
        margin-bottom: 12px;
        font-size: 0.82rem;
    }
    .dict-label {
        font-size: 0.70rem;
        text-transform: uppercase;
        letter-spacing: 0.08em;
        color: #A1A1AA;
        margin-bottom: 4px;
        font-family: monospace;
    }
    .dict-value {
        color: #E4E4E7;
        font-family: monospace;
        line-height: 1.45;
    }
    .student-card {
        background: #0E0E11;
        border: 1px solid #27272A;
        border-radius: 4px;
        padding: 14px;
        min-height: 250px;
        margin-bottom: 12px;
    }
    .student-card-active {
        background: #141418;
        border: 1.5px solid #FFFFFF;
        border-radius: 4px;
        padding: 14px;
        min-height: 250px;
        margin-bottom: 12px;
    }
    .badge-mono {
        display: inline-block;
        padding: 2px 6px;
        font-size: 0.70rem;
        font-family: monospace;
        font-weight: 600;
        border: 1px solid #3F3F46;
        background: #18181B;
        color: #FFFFFF;
        border-radius: 2px;
        text-transform: uppercase;
    }
    .badge-active {
        display: inline-block;
        padding: 2px 6px;
        font-size: 0.70rem;
        font-family: monospace;
        font-weight: 700;
        border: 1px solid #FFFFFF;
        background: #FFFFFF;
        color: #050505;
        border-radius: 2px;
        text-transform: uppercase;
    }
    .cp-pill {
        display: inline-block;
        padding: 2px 6px;
        margin-right: 4px;
        font-size: 0.68rem;
        font-family: monospace;
        border: 1px solid #3F3F46;
        border-radius: 2px;
    }
    .cp-done {
        background: #27272A;
        color: #FFFFFF;
        border-color: #52525B;
    }
    .cp-current {
        background: #FFFFFF;
        color: #050505;
        font-weight: bold;
    }
    .cp-pending {
        background: transparent;
        color: #71717A;
    }
</style>
"""
st.markdown(MONOCHROME_CSS, unsafe_allow_html=True)


# =====================================================================
# SESSION STATE INITIALIZATION
# =====================================================================
def init_session_state() -> None:
    if "selected_module_key" not in st.session_state:
        st.session_state.selected_module_key = "S2: Feature Extraction"
    if "students_state" not in st.session_state:
        st.session_state.students_state = {spec.student_id: new_state() for spec in STUDENT_SPECS}
    if "active_tab_sid" not in st.session_state:
        st.session_state.active_tab_sid = 1
    if "final_bib_bytes" not in st.session_state:
        st.session_state.final_bib_bytes = None
    if "final_docx_bytes" not in st.session_state:
        st.session_state.final_docx_bytes = None
    if "final_synthesis" not in st.session_state:
        st.session_state.final_synthesis = None

init_session_state()

def reset_module_state(new_mod: str) -> None:
    st.session_state.selected_module_key = new_mod
    st.session_state.students_state = {spec.student_id: new_state() for spec in STUDENT_SPECS}
    st.session_state.final_bib_bytes = None
    st.session_state.final_docx_bytes = None
    st.session_state.final_synthesis = None

# =====================================================================
# SIDEBAR CONTROLS
# =====================================================================
with st.sidebar:
    st.markdown("### ▫ SYSTEM PARAMETERS")
    st.caption("LUNA Decoupled AI Evaluation Layer (Modal Serverless)")

    max_papers_limit = st.slider(
        "Max Papers Harvest Limit (Per Student)",
        min_value=50,
        max_value=3000,
        value=2000,
        step=50,
        help="Allows harvesting up to 2000+ papers for comprehensive SLR coverage."
    )

    year_filter_range = st.slider(
        "Default Search Year Window",
        min_value=2000,
        max_value=2026,
        value=(2023, 2026),
        step=1,
    )

    max_notes_count = st.slider(
        "Max Full-Text Notes Analyzed by Antigravity",
        min_value=10,
        max_value=100,
        value=40,
        step=5,
    )

    send_all_to_jev = st.checkbox(
        "Send All Records to Jev AI (Skip Local Pre-filter)",
        value=False,
        help="If checked, sends every record directly to Jev TypeSafe AI without local keyword pruning."
    )

    include_pre2023_tab = st.checkbox(
        "Include Pre-2023 Discussion Tab (Foundational studies)",
        value=True,
    )

    st.markdown("---")
    st.markdown("### ▫ ANTI-HALLUCINATION PROTOCOL")
    st.caption("100% ISO DOI (10.xxxx/...) verification active. LLM invention of synthetic papers strictly blocked.")

    if st.button("RESET CURRENT MODAL STATE"):
        reset_module_state(st.session_state.selected_module_key)
        st.rerun()

# =====================================================================
# HEADER & ARCHITECTURAL STAGE SELECTOR (TIER 1 - 3)
# =====================================================================
st.markdown(
    """
    <div class="luna-header-box">
        <div class="luna-title">SDP ASSISTENT // LUNA AUTONOMOUS SLR WORKSPACE</div>
        <div class="luna-subtitle">
            DECOUPLED AI EVALUATION LAYER &bull; MODAL SERVERLESS ARCHITECTURE &bull; 4-CHECKPOINT ITERATIVE REVIEW
        </div>
    </div>
    """,
    unsafe_allow_html=True,
)

mod_col1, mod_col2 = st.columns([2, 1])
with mod_col1:
    mod_keys = list(LUNA_MODULES.keys())
    curr_mod_key = st.selectbox(
        "LUNA Mimari Aşamasını Seçin (Select LUNA Architectural Stage)",
        options=mod_keys,
        index=mod_keys.index(st.session_state.selected_module_key),
    )
    if curr_mod_key != st.session_state.selected_module_key:
        reset_module_state(curr_mod_key)
        st.rerun()

active_module: ModuleConfig = LUNA_MODULES[st.session_state.selected_module_key]

with mod_col2:
    st.markdown(
        f"""
        <div class="dict-box" style="margin-top: 2px;">
            <div class="dict-label">TIER ARCHITECTURE</div>
            <div class="dict-value">
                <b>{active_module.tier}</b><br/>
                Module: <b>{active_module.code} ({active_module.name})</b><br/>
                Folder: <b>{active_module.folder_name}</b>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

# Blueprint & Dynamic Queries
q_col1, q_col2 = st.columns(2)
with q_col1:
    st.markdown(
        f"""
        <div class="dict-box">
            <div class="dict-label">SEED SEARCH QUERY ({active_module.code})</div>
            <div class="dict-value" style="font-size:0.75rem;">{active_module.boolean_query}</div>
            <div class="dict-label" style="margin-top:8px;">INCLUSION SIGNALS</div>
            <div class="dict-value" style="font-size:0.75rem;">{", ".join(active_module.inclusion_keywords[:10])}...</div>
        </div>
        """,
        unsafe_allow_html=True,
    )
with q_col2:
    st.markdown(
        f"""
        <div class="dict-box">
            <div class="dict-label">JEV AI TYPESAFE FILTERING &amp; BLUEPRINT DICTIONARY</div>
            <div class="dict-value" style="font-size:0.75rem;">
                &bull; <b>Universal Exclusion:</b> Pure 3D shaders, non-crisis (finance/surgery), or system-only reviews.<br/>
                &bull; <b>Dynamic Inclusion:</b> {active_module.blueprint_focus[:160]}...<br/>
                &bull; <b>Blueprint (2-10):</b> Empirical (+3) | Decoupled API (+3) | Serverless Modal (+2)
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

# =====================================================================
# INDEPENDENT 4-STUDENT OVERVIEW CARDS (NO LOCKS)
# =====================================================================
st.markdown("### ▫ 4-STUDENT SPECIALIST TEAM (SELECT & EXECUTE FREELY)")

card_cols = st.columns(4)

for idx, spec in enumerate(STUDENT_SPECS):
    sid = spec.student_id
    st_state = st.session_state.students_state[sid]
    cp = st_state["checkpoint"]
    recs = st_state["records"]
    logs = st_state["logs"]

    with card_cols[idx]:
        p_count = sum(1 for r in recs if r.jev.final_decision == "Primary")
        s_count = sum(1 for r in recs if r.jev.final_decision == "Secondary")

        cp_html = "".join([
            f'<span class="cp-pill {"cp-done" if cp > i else ("cp-current" if cp == i else "cp-pending")}">CP{i}</span>'
            for i in range(1, 5)
        ])

        st.markdown(
            f"""
            <div class="student-card-active">
                <div style="display:flex; justify-content:space-between; align-items:center;">
                    <span style="font-weight:700;">{spec.code_name.upper()}</span>
                    <span class="badge-mono">{spec.source_key}</span>
                </div>
                <div style="font-size:0.80rem; color:#A1A1AA; margin-top:2px;">{spec.provider_label}</div>
                <div style="margin: 8px 0;">{cp_html}</div>
                <div style="font-family:monospace; font-size:0.75rem; border-top:1px solid #27272A; padding-top:6px; color:#D4D4D8;">
                    Candidate RQs: <b>{len(logs)}</b><br/>
                    Harvested Papers: <b>{len(recs)}</b><br/>
                    Primary Blueprints: <b>{p_count}</b><br/>
                    Secondary Relevant: <b>{s_count}</b>
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )

# =====================================================================
# DETAILED STUDENT WORKSPACE (TABS)
# =====================================================================
st.markdown("---")
tab_titles = [f"Student {s.student_id}: {s.role_title} ({s.source_key})" for s in STUDENT_SPECS]
student_tabs = st.tabs(tab_titles)

for s_idx, spec in enumerate(STUDENT_SPECS):
    sid = spec.student_id
    st_state = st.session_state.students_state[sid]
    cp = st_state["checkpoint"]

    with student_tabs[s_idx]:
        st.markdown(f"#### ▫ WORKFLOW FOR {spec.code_name.upper()} ({spec.provider_label})")

        # -------------------------------------------------------------
        # STEP 1: CP1 - EXPLORATORY SEARCH & CANDIDATE RQS
        # -------------------------------------------------------------
        with st.expander(f"📍 CHECKPOINT 1: Exploratory Search & Candidate Research Questions ({'COMPLETED' if cp >= 1 else 'READY'})", expanded=(cp < 2)):
            st.caption(
                f"{spec.code_name} queries {spec.provider_label} with the seed query, retrieves real hits, "
                "and generates 5 candidate Research Questions (RQs) paired with Boolean query iterations (#1 Too Narrow -> #5 Main Target)."
            )

            c1_btn, c1_stat = st.columns([1, 2])
            with c1_btn:
                if st.button(f"▶ RUN CP1: DISCOVER RQS ({spec.source_key})", key=f"btn_cp1_{sid}"):
                    with st.spinner(f"{spec.code_name} exploring {spec.provider_label} & generating candidate RQs..."):
                        asyncio.run(run_cp1(st_state, spec, active_module))
                    st.rerun()

            with c1_stat:
                if cp >= 1:
                    st.success(f"CP1 Completed: {len(st_state['logs'])} candidate RQs generated. Real hit counts recorded in Search Log.")

            if st_state["logs"]:
                st.markdown("##### Candidate Research Questions & Query Iterations")
                rq_table_data = []
                for l in st_state["logs"]:
                    rq_table_data.append({
                        "#": f"RQ{l.log_id}",
                        "Research Question Title": l.rq_title,
                        "Query": l.query,
                        "Year Filter": l.year_filter,
                        "Real Hits": l.results,
                        "Rationale": l.note,
                    })
                st.dataframe(pd.DataFrame(rq_table_data), use_container_width=True, hide_index=True)

        # -------------------------------------------------------------
        # STEP 2: CP2 - SELECT BEST RESEARCH QUESTION / MAIN QUERY
        # -------------------------------------------------------------
        if cp >= 1:
            with st.expander(f"📍 CHECKPOINT 2: Select Best Research Question & Main Query ({'COMPLETED' if cp >= 2 else 'READY'})", expanded=(cp == 1 or cp == 2)):
                st.caption("Select the most sensible Research Question (RQ) and its Boolean Query to execute the full literature search.")

                rec_id, rec_reason = recommend(st_state)
                st.info(f"💡 **Automated Team Recommendation:** RQ{rec_id} — {rec_reason}")

                cp2_col1, cp2_col2 = st.columns([1, 2])
                with cp2_col1:
                    chosen_rq_id = st.selectbox(
                        "Choose RQ to proceed:",
                        options=[l.log_id for l in st_state["logs"]],
                        format_func=lambda x: f"RQ{x}: {next((l.rq_title for l in st_state['logs'] if l.log_id == x), '')[:45]}...",
                        index=max(0, rec_id - 1),
                        key=f"select_rq_{sid}",
                    )
                    curr_log = next(l for l in st_state["logs"] if l.log_id == chosen_rq_id)

                with cp2_col2:
                    edited_q = st.text_area(
                        "Boolean Search Query for selected RQ (editable):",
                        value=curr_log.query,
                        height=90,
                        key=f"query_edit_{sid}",
                    )

                y_col1, y_col2 = st.columns([1, 1])
                with y_col1:
                    sel_years = st.slider(
                        "Refined Year Window for Full Search:",
                        min_value=2010,
                        max_value=2026,
                        value=year_filter_range,
                        key=f"years_{sid}",
                    )

                with y_col2:
                    st.write("")
                    st.write("")
                    if st.button(f"✓ CONFIRM & APPLY RQ{chosen_rq_id} AS MAIN QUERY", key=f"btn_cp2_{sid}"):
                        with st.spinner("Applying RQ selection and verifying hit counts..."):
                            asyncio.run(apply_cp2(st_state, spec, chosen_rq_id, edited_q, sel_years))
                        st.rerun()

                if cp >= 2 and st_state.get("selected_id"):
                    s_log = selected_log(st_state)
                    st.success(f"Confirmed Main Query: RQ{st_state['selected_id']} ({s_log.results} hits in {s_log.year_filter})")

        # -------------------------------------------------------------
        # STEP 3: CP3 - FULL SEARCH, JEV SCREENING & ANTIGRAVITY NOTES
        # -------------------------------------------------------------
        if cp >= 2:
            with st.expander(f"📍 CHECKPOINT 3: Full Site Search & Multi-layer Screening ({'COMPLETED' if cp >= 3 else 'READY'})", expanded=(cp == 2 or cp == 3)):
                st.caption(
                    f"Executes full search on {spec.provider_label} with Main Query (up to {max_papers_limit} papers), "
                    "applies Jev AI TypeSafe screening, Antigravity deep full-text notes, and checks pre-2023 foundational papers."
                )

                # Optional user upload .bib
                bib_upload = st.file_uploader(
                    f"Optional: Upload manual .bib file exported from {spec.provider_label} (if preferred):",
                    type=["bib"],
                    key=f"bib_upload_{sid}",
                )

                if st.button(f"▶ RUN CP3: FULL SEARCH & JEV EVALUATION ({spec.source_key})", key=f"btn_cp3_{sid}"):
                    progress_bar = st.progress(0.0)
                    progress_text = st.empty()

                    def update_progress(curr, tot, msg):
                        fraction = min(1.0, max(0.0, curr / max(1, tot)))
                        progress_bar.progress(fraction)
                        progress_text.text(f"[{curr}/{tot}] {msg}")

                    bib_content = bib_upload.read().decode("utf-8", errors="ignore") if bib_upload else None

                    with st.spinner(f"Harvesting up to {max_papers_limit} papers, screening with Jev AI, and compiling notes..."):
                        asyncio.run(
                            run_cp3(
                                state=st_state,
                                student=spec,
                                module=active_module,
                                max_records=max_papers_limit,
                                send_all_to_jev=send_all_to_jev,
                                notes_max=max_notes_count,
                                include_pre2023=include_pre2023_tab,
                                uploaded_bib_text=bib_content,
                                progress=update_progress,
                            )
                        )
                    st.rerun()

                if cp >= 3:
                    recs = st_state["records"]
                    prim = sum(1 for r in recs if r.jev.final_decision == "Primary")
                    sec = sum(1 for r in recs if r.jev.final_decision == "Secondary")
                    exc = sum(1 for r in recs if r.jev.final_decision == "Exclude")
                    st.success(
                        f"CP3 Completed: Screened {len(recs)} papers! "
                        f"Primary: {prim} | Secondary: {sec} | Exclude: {exc} | Pre-2023 Studies: {len(st_state['pre2023'])}"
                    )

        # -------------------------------------------------------------
        # STEP 4: CP4 - EXPORT STUDENT BIB FOR MANUAL ZOTERO IMPORT
        # -------------------------------------------------------------
        if cp >= 3:
            with st.expander(f"📍 CHECKPOINT 4: Export Student BibTeX for Zotero ({'COMPLETED' if cp >= 4 else 'READY'})", expanded=(cp >= 3)):
                st.caption(
                    f"Exports all relevant papers (Primary & Secondary) for RQ{st_state.get('selected_id')} into a verified "
                    f"BibTeX file ({spec.bib_export_filename}) ready to be imported into Zotero Desktop."
                )

                b_col1, b_col2 = st.columns([1, 2])
                with b_col1:
                    if st.button(f"📦 GENERATE {spec.bib_export_filename}", key=f"btn_cp4_{sid}"):
                        run_cp4(st_state, spec, active_module, OUTPUTS_DIR)
                        st.rerun()

                with b_col2:
                    if st_state.get("bib_bytes"):
                        st.download_button(
                            label=f"⬇ DOWNLOAD {spec.bib_export_filename} ({st_state.get('bib_count')} Papers)",
                            data=st_state["bib_bytes"],
                            file_name=spec.bib_export_filename,
                            mime="application/x-bibtex",
                            key=f"dl_bib_{sid}",
                        )

        # -------------------------------------------------------------
        # CHECKPOINT EXCEL EXPORT (CAN BE DOWNLOADED AT ANY CHECKPOINT)
        # -------------------------------------------------------------
        if cp >= 1:
            st.markdown("##### 📥 Checkpoint Excel Snapshot (Downloadable at any stage)")
            excel_bytes = checkpoint_excel(st_state, spec, active_module, OUTPUTS_DIR)
            excel_filename = f"{spec.excel_filename.replace('.xlsx', '')}_CP{cp}.xlsx"

            st.download_button(
                label=f"⬇ DOWNLOAD {excel_filename} (Exact Reference Format)",
                data=excel_bytes,
                file_name=excel_filename,
                mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                key=f"dl_excel_cp_{sid}",
            )

# =====================================================================
# LIVE EXCEL CHECKPOINT INSPECTOR (3-TAB + PRE-2023 PREVIEW)
# =====================================================================
st.markdown("---")
st.markdown("### ▫ LIVE EXCEL CHECKPOINT INSPECTOR (3-TAB STANDARD TEMPLATE)")

available_specs = [s for s in STUDENT_SPECS if st.session_state.students_state[s.student_id]["checkpoint"] >= 1]

if not available_specs:
    st.info("Run Checkpoint 1 on any student above to view their live 3-Tab Excel table inspector.")
else:
    insp_tabs = st.tabs([f"{s.code_name}: {s.excel_filename}" for s in available_specs])

    for i_idx, spec in enumerate(available_specs):
        with insp_tabs[i_idx]:
            st_state = st.session_state.students_state[spec.student_id]
            cp = st_state["checkpoint"]
            recs = st_state["records"]
            logs = st_state["logs"]
            pre2023 = st_state["pre2023"]

            # Quick Download Button right above the table
            ins_col1, ins_col2 = st.columns([1, 3])
            with ins_col1:
                e_bytes = checkpoint_excel(st_state, spec, active_module, OUTPUTS_DIR)
                st.download_button(
                    label=f"⬇ DOWNLOAD {spec.excel_filename} (FULL .XLSX)",
                    data=e_bytes,
                    file_name=spec.excel_filename,
                    mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                    key=f"btn_dl_insp_{spec.student_id}",
                )
            with ins_col2:
                st.caption(f"Currently viewing Checkpoint {cp} data. Tables below replicate the Excel workbook sheets.")

            s_tab1, s_tab2, s_tab3, s_tab4 = st.tabs([
                "Sekme 1: Summary",
                "Sekme 2: Screening",
                "Sekme 3: Full-text notes",
                "Sekme 4: Pre-2023 (to discuss)",
            ])

            with s_tab1:
                st.markdown(f"**Search Log (#1 - #{len(logs)}) & Research Questions**")
                if logs:
                    df_log = pd.DataFrame([
                        {
                            "#": l.log_id,
                            "Status": "MAIN QUERY" if l.is_main_query else "Iteration",
                            "Date": l.date,
                            "Query": l.query,
                            "Year Filter": l.year_filter,
                            "Results": l.results,
                            "Note": l.note,
                        }
                        for l in logs
                    ])
                    st.dataframe(df_log, use_container_width=True, hide_index=True)

            with s_tab2:
                st.markdown(f"**Screening Funnel ({len(recs)} papers)**")
                if recs:
                    df_scr = pd.DataFrame([
                        {
                            "Title screening": r.jev.title_screening,
                            "Recommendation": r.jev.recommendation,
                            "Final decision": r.jev.final_decision,
                            "Jev Score": f"{r.jev.score}/10",
                            "Rationale": r.jev.rationale,
                            "Year": r.paper.year,
                            "Title": r.paper.title,
                            "Publication": r.paper.publication,
                            "DOI": r.paper.doi,
                            "Link": r.paper.link,
                            "Abstract": r.paper.abstract,
                        }
                        for r in recs
                    ])
                    st.dataframe(df_scr, use_container_width=True, hide_index=True)
                else:
                    st.info("No records screened yet. Run Checkpoint 3 to populate.")

            with s_tab3:
                st.markdown("**Full-text notes (Primary & Secondary Blueprint Papers)**")
                notes_rows = [
                    {
                        "Paper": r.full_text_note.paper,
                        "Recommendation": r.full_text_note.recommendation,
                        "Approach": r.full_text_note.approach,
                        "Raw data": r.full_text_note.raw_data,
                        "Extracted features": r.full_text_note.extracted_features,
                        "Method": r.full_text_note.method,
                        "Validation": r.full_text_note.validation,
                        "Relevance to S2": r.full_text_note.relevance_to_s2,
                    }
                    for r in recs if r.full_text_note
                ]
                if notes_rows:
                    st.dataframe(pd.DataFrame(notes_rows), use_container_width=True, hide_index=True)
                else:
                    st.info("No full-text notes generated yet. Run Checkpoint 3 to extract.")

            with s_tab4:
                st.markdown("**Pre-2023 Studies (Outside 2023-2026 window for supervisor discussion)**")
                if pre2023:
                    df_pre = pd.DataFrame([
                        {
                            "Year": p.year,
                            "Title": p.title,
                            "Rationale": p.rationale,
                            "DOI": p.doi,
                            "Abstract": p.abstract,
                        }
                        for p in pre2023
                    ])
                    st.dataframe(df_pre, use_container_width=True, hide_index=True)
                else:
                    st.info("No pre-2023 papers found or option disabled in sidebar.")

# =====================================================================
# FINAL STAGE: MERGED ZOTERO .BIB EXPORT & ACADEMIC WORD REPORT
# =====================================================================
st.markdown("---")
st.markdown("### ▫ FINAL SYNTHESIS: MULTI-AGENT ZOTERO .BIB BUNDLE & DOCX REPORT")

all_student_records = {sid: st.session_state.students_state[sid]["records"] for sid in (1, 2, 3, 4)}
total_harvested_all = sum(len(r) for r in all_student_records.values())

f_col1, f_col2 = st.columns(2)

with f_col1:
    st.markdown(
        f"""
        <div class="dict-box">
            <div class="dict-label">FINAL 1 // MERGED ZOTERO BIBTEX BUNDLE</div>
            <div class="dict-value">
                Target Collection: <b>{active_module.folder_name}</b><br/>
                Merges and deduplicates all Primary and Secondary papers from all 4 students into a single <b>.bib</b> file.
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )
    if st.button("📦 PREPARE MERGED FINAL ZOTERO .BIB", key="btn_final_bib"):
        bib_bytes, bib_path, count = export_final_bib(all_student_records, active_module, OUTPUTS_DIR)
        st.session_state.final_bib_bytes = bib_bytes
        st.session_state.final_bib_count = count
        st.session_state.final_bib_filename = bib_path.name

    if st.session_state.get("final_bib_bytes"):
        st.download_button(
            label=f"⬇ DOWNLOAD {st.session_state['final_bib_filename']} ({st.session_state.get('final_bib_count')} Papers)",
            data=st.session_state["final_bib_bytes"],
            file_name=st.session_state["final_bib_filename"],
            mime="application/x-bibtex",
            key="dl_final_merged_bib",
        )

with f_col2:
    st.markdown(
        """
        <div class="dict-box">
            <div class="dict-label">FINAL 2 // ACADEMIC RESEARCH GAP REPORT (.DOCX)</div>
            <div class="dict-value">
                Synthesizes findings across IEEE, ACM, Springer, and Semantic Scholar into academic English for advisor submission.
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )
    if st.button("⚙ GENERATE Methodology_and_Research_Gap.docx", key="btn_final_docx"):
        with st.spinner("Antigravity synthesizing multi-database review into Methodology_and_Research_Gap.docx..."):
            student_logs_dict = {sid: st.session_state.students_state[sid]["logs"] for sid in (1, 2, 3, 4)}
            synthesis = asyncio.run(
                synthesize_methodology_and_research_gap(
                    module=active_module,
                    student_records=all_student_records,
                    student_logs=student_logs_dict,
                )
            )
            docx_path = OUTPUTS_DIR / "Methodology_and_Research_Gap.docx"
            docx_bytes = build_methodology_and_research_gap_docx(
                module=active_module,
                synthesis_sections=synthesis,
                student_records=all_student_records,
                output_path=docx_path,
            )
            st.session_state.final_synthesis = synthesis
            st.session_state.final_docx_bytes = docx_bytes

    if st.session_state.get("final_docx_bytes"):
        st.download_button(
            label="⬇ DOWNLOAD Methodology_and_Research_Gap.docx",
            data=st.session_state["final_docx_bytes"],
            file_name="Methodology_and_Research_Gap.docx",
            mime="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            key="dl_final_docx_report",
        )

if st.session_state.get("final_synthesis"):
    st.markdown("#### ▫ ACADEMIC REPORT PREVIEW (`Methodology_and_Research_Gap.docx`)")
    syn = st.session_state["final_synthesis"]
    st.markdown(
        f"""
        <div class="dict-box">
            <div class="dict-label">1. EXECUTIVE SUMMARY</div>
            <div class="dict-value">{syn.get('executive_summary', '')}</div>
            <div class="dict-label" style="margin-top:10px;">4. IDENTIFIED RESEARCH GAP &amp; MODAL SERVERLESS CONTRIBUTION</div>
            <div class="dict-value">{syn.get('research_gap', '')}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )
