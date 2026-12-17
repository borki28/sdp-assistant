"""
Per-student 4-checkpoint pipeline (UI-agnostic).

CP1  Exploratory search on the student's own site + 5 candidate research questions / Boolean queries,
     each query's real hit count recorded in the Search log.
CP2  Pick the most sensible research question (auto-recommended, user may override / edit the query).
CP3  Full search on the same site with the selected query (up to N = 2000+ records), title screening,
     Jev screening, abstract-based full-text notes, and strong pre-2023 studies.
CP4  Export relevant records of the selected RQ as .bib for manual Zotero import.

The state of one student is a plain dict kept in Streamlit session_state.
"""

import re
from datetime import datetime
from pathlib import Path
from typing import Callable, Dict, List, Optional, Sequence, Tuple

from core.antigravity_llm import (
    generate_research_questions,
    recommend_best_rq,
    write_full_text_notes,
    write_pre2023_rationales,
)
from core.bib_export import export_student_bib
from core.config import ModuleConfig, StudentAgentSpec
from core.excel_builder import build_checkpoint_workbook
from core.harvesters import count_query_results, harvest_for_student, parse_uploaded_bib
from core.jev_engine import screen_papers
from core.models import Pre2023StudyNote, ScreenedPaperRecord, SearchLogRecord

ProgressFn = Optional[Callable[[int, int, str], None]]


def new_state() -> Dict:
    return {
        "checkpoint": 0,
        "exploratory_count": 0,
        "exploratory_titles": [],
        "rq_source": "",
        "logs": [],
        "selected_id": None,
        "selected_reason": "",
        "records": [],
        "pre2023": [],
        "harvest_note": "",
        "total_hits": 0,
        "bib_bytes": None,
        "bib_count": 0,
    }


def _years(year_filter: str) -> Tuple[int, int]:
    ys = [int(y) for y in re.findall(r"(19\d{2}|20\d{2})", year_filter or "")]
    if len(ys) >= 2:
        return min(ys), max(ys)
    if len(ys) == 1:
        return ys[0], 2026
    return 2023, 2026


def _prefix(student: StudentAgentSpec) -> Optional[str]:
    return None if student.source_key == "SEMANTIC" else student.doi_prefix


def selected_log(state: Dict) -> Optional[SearchLogRecord]:
    for l in state["logs"]:
        if l.log_id == state.get("selected_id"):
            return l
    return None


# ---------------------------------------------------------------------------- CP1
async def run_cp1(state: Dict, student: StudentAgentSpec, module: ModuleConfig) -> None:
    prefix = _prefix(student)
    count, titles = await count_query_results(module.boolean_query, 2000, 2026, prefix)
    state["exploratory_count"] = count
    state["exploratory_titles"] = titles

    # richer sample of titles for RQ drafting
    if count:
        sample_papers, _, _ = await harvest_for_student(student, module.boolean_query, 2015, 2026, max_records=40)
        if sample_papers:
            titles = [p.title for p in sample_papers]
            state["exploratory_titles"] = titles

    iterations, source = await generate_research_questions(module, student, titles)
    state["rq_source"] = source

    today = datetime.now().strftime("%Y-%m-%d")
    logs: List[SearchLogRecord] = []
    for it in iterations:
        y0, y1 = _years(it.year_filter)
        n, _ = await count_query_results(it.query, y0, y1, prefix)
        logs.append(
            SearchLogRecord(
                log_id=it.log_id,
                date=today,
                rq_title=it.rq_title,
                query=it.query,
                year_filter=f"{y0}–{y1}",
                results=n,
                note=it.rationale_note,
                is_main_query=False,
            )
        )
    state["logs"] = logs
    state["selected_id"] = None
    state["records"], state["pre2023"], state["bib_bytes"] = [], [], None
    state["checkpoint"] = 1


# ---------------------------------------------------------------------------- CP2
def recommend(state: Dict) -> Tuple[int, str]:
    return recommend_best_rq(
        {l.log_id: l.results for l in state["logs"]},
        {l.log_id: l.year_filter for l in state["logs"]},
    )


async def apply_cp2(
    state: Dict,
    student: StudentAgentSpec,
    chosen_id: int,
    edited_query: Optional[str],
    year_window: Tuple[int, int],
) -> None:
    rec_id, rec_reason = recommend(state)
    log = next(l for l in state["logs"] if l.log_id == chosen_id)
    changed = False
    if edited_query and edited_query.strip() and edited_query.strip() != log.query:
        log.query = edited_query.strip()
        changed = True
    new_filter = f"{year_window[0]}–{year_window[1]}"
    if new_filter != log.year_filter:
        log.year_filter = new_filter
        changed = True
    if changed:
        log.results, _ = await count_query_results(log.query, year_window[0], year_window[1], _prefix(student))
    for l in state["logs"]:
        l.is_main_query = l.log_id == chosen_id
    reason = rec_reason if chosen_id == rec_id and not changed else (
        f"MAIN QUERY (team choice{', edited' if changed else ''}). {log.results} hits in {log.year_filter}."
    )
    log.note = f"{reason} {('| ' + log.note) if log.note and not log.note.startswith('MAIN') else ''}".strip()
    state["selected_id"] = chosen_id
    state["selected_reason"] = reason
    state["records"], state["pre2023"], state["bib_bytes"] = [], [], None
    state["checkpoint"] = 2


# ---------------------------------------------------------------------------- CP3
async def run_cp3(
    state: Dict,
    student: StudentAgentSpec,
    module: ModuleConfig,
    max_records: int,
    send_all_to_jev: bool,
    notes_max: int,
    include_pre2023: bool,
    uploaded_bib_text: Optional[str] = None,
    progress: ProgressFn = None,
) -> None:
    log = selected_log(state)
    if log is None:
        raise ValueError("Select a research question first (Checkpoint 2).")
    y0, y1 = _years(log.year_filter)

    if uploaded_bib_text:
        papers = [p for p in parse_uploaded_bib(uploaded_bib_text, student.source_key) if y0 <= p.year <= y1]
        total, note = len(papers), f"Uploaded .bib exported from {student.provider_label}"
    else:
        if progress:
            progress(0, 1, f"Searching {student.provider_label} ...")
        papers, total, note = await harvest_for_student(student, log.query, y0, y1, max_records, progress)
    state["harvest_note"] = note
    state["total_hits"] = total

    if progress:
        progress(0, max(1, len(papers)), "Jev screening ...")
    jev = await screen_papers(papers, module, send_all_to_jev=send_all_to_jev, progress=progress)
    records = [ScreenedPaperRecord(paper=p, jev=j) for p, j in zip(papers, jev)]

    if progress:
        progress(0, 1, "Antigravity full-text notes ...")
    await write_full_text_notes(records, module, max_papers=notes_max, progress=progress)
    state["records"] = records

    pre: List[Pre2023StudyNote] = []
    if include_pre2023 and y0 > 2000 and not uploaded_bib_text:
        if progress:
            progress(0, 1, "Looking for strong pre-2023 studies ...")
        old, _, _ = await harvest_for_student(student, log.query, 2000, y0 - 1, max_records=150)
        old_jev = await screen_papers(old, module)
        strong = [ScreenedPaperRecord(paper=p, jev=j) for p, j in zip(old, old_jev) if j.final_decision in ("Primary", "Secondary")]
        strong.sort(key=lambda r: (r.jev.final_decision != "Primary", -r.jev.score))
        strong = strong[:10]
        rats = await write_pre2023_rationales(strong, module)
        pre = [
            Pre2023StudyNote(
                year=r.paper.year, title=r.paper.title,
                rationale=rats.get(r.paper.doi) or r.jev.rationale,
                doi=r.paper.doi, abstract=r.paper.abstract,
            )
            for r in strong
        ]
    state["pre2023"] = pre

    log.results = total if total else len(papers)
    log.note = (
        f"{state['selected_reason']} Harvested {len(papers)} DOI-verified records via {note}."
    )
    state["bib_bytes"] = None
    state["checkpoint"] = 3


# ---------------------------------------------------------------------------- CP4
def run_cp4(
    state: Dict,
    student: StudentAgentSpec,
    module: ModuleConfig,
    output_dir: Path,
    decisions: Sequence[str] = ("Primary", "Secondary"),
) -> None:
    log = selected_log(state)
    rq = log.rq_title if log else ""
    data = export_student_bib(
        state["records"], module, output_dir / student.bib_export_filename, decisions=decisions, rq_text=rq
    )
    state["bib_bytes"] = data
    state["bib_count"] = sum(1 for r in state["records"] if r.jev.final_decision in decisions)
    state["checkpoint"] = 4


# ------------------------------------------------------------------- Excel at any CP
def checkpoint_excel(
    state: Dict,
    student: StudentAgentSpec,
    module: ModuleConfig,
    output_dir: Optional[Path] = None,
) -> bytes:
    cp = state["checkpoint"]
    notes = []
    if state.get("rq_source"):
        notes.append(f"Research questions: {state['rq_source']}.")
    if state.get("exploratory_count"):
        notes.append(f"Exploratory seed query returned {state['exploratory_count']} records on {student.provider_label}.")
    if state.get("harvest_note"):
        notes.append(f"Full search: {state['harvest_note']}.")
    if state["records"]:
        ft = sum(1 for r in state["records"] if r.full_text_note)
        notes.append(f"Title/abstract screening on {len(state['records'])} records; {ft} retained records have abstract-based notes in 'Full-text notes' (verify against full text).")
    if cp >= 4:
        notes.append(f"{state.get('bib_count', 0)} relevant records exported to {student.bib_export_filename} for Zotero.")
    path = None
    if output_dir is not None:
        path = output_dir / student.excel_filename.replace(".xlsx", f"_CP{cp}.xlsx")
    return build_checkpoint_workbook(
        module_code=module.code,
        module_name=module.name,
        provider_label=student.provider_label,
        checkpoint=cp,
        search_logs=state["logs"],
        records=state["records"],
        pre2023=state["pre2023"],
        selected_log_id=state.get("selected_id"),
        labels_primary=f"Directly addresses the {module.code} problem ({module.blueprint_focus})",
        notes_text=" ".join(notes),
        output_path=path,
    )
