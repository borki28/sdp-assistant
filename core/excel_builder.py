"""
Checkpoint Excel Builder — replicates the reference workbook `S2_IEEE_SLR_EN.xlsx` exactly.

Sheets (same order / names / styles as the reference):
1. `Summary`               Title, Search log (#, Date, Query, Year filter, Results, Note) + Research Questions,
                           Screening funnel (live COUNTIF formulas), Labels, Notes
2. `Screening`             Title screening | Recommendation | Final decision | Rationale | Year | Title |
                           Publication | DOI | Link | Abstract   (freeze D2, autofilter, data validation)
3. `Full-text notes`       Paper | Recommendation | Approach | Raw data | Extracted features | Method |
                           Validation | Relevance to <module>   (freeze B2)
4. `Pre-2023 (to discuss)` Year | Title | Rationale | DOI | Abstract

Can be called at ANY checkpoint: sheets that are not yet filled are written with headers only.
"""

from io import BytesIO
from pathlib import Path
from typing import List, Optional

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.worksheet.datavalidation import DataValidation

from core.models import Pre2023StudyNote, ScreenedPaperRecord, SearchLogRecord


# --- Reference palette (taken from S2_IEEE_SLR_EN.xlsx) ---------------------
HEADER_FILL = PatternFill("solid", fgColor="FF1F4E78")
HEADER_FONT = Font(name="Arial", size=11, bold=True, color="FFFFFFFF")
GREEN = PatternFill("solid", fgColor="FFC6EFCE")   # Passed / Primary
AMBER = PatternFill("solid", fgColor="FFFFEB9C")   # Secondary
GREY = PatternFill("solid", fgColor="FFF2F2F2")    # Excluded / Exclude
YELLOW = PatternFill("solid", fgColor="FFFFFF00")  # Final decision column (editable by the team)

TITLE_FONT = Font(name="Arial", size=13, bold=True)
SECTION_FONT = Font(name="Arial", size=12, bold=True)
BODY_11 = Font(name="Arial", size=11)
BODY_11_B = Font(name="Arial", size=11, bold=True)
BODY_10 = Font(name="Arial", size=10)

WRAP_TOP = Alignment(wrap_text=True, vertical="top")
NOWRAP_TOP = Alignment(wrap_text=False, vertical="top")
HEADER_ALIGN = Alignment(wrap_text=True, vertical="center")

CHECKPOINT_LABELS = {
    1: "Checkpoint 1 — Exploratory search & candidate research questions",
    2: "Checkpoint 2 — Best research question / main query selected",
    3: "Checkpoint 3 — Full search with main query, screened & full-text notes",
    4: "Checkpoint 4 — Final: relevant records exported to .bib for Zotero",
}


def _header(ws, row: int, headers: List[str]) -> None:
    for col, text in enumerate(headers, start=1):
        c = ws.cell(row=row, column=col, value=text)
        c.fill = HEADER_FILL
        c.font = HEADER_FONT
        c.alignment = HEADER_ALIGN


def _fill_for(column: str, value: str) -> Optional[PatternFill]:
    if column == "C":
        return YELLOW
    if value in ("Passed", "Primary"):
        return GREEN
    if value == "Secondary":
        return AMBER
    if value in ("Excluded", "Exclude"):
        return GREY
    return None


def build_checkpoint_workbook(
    module_code: str,
    module_name: str,
    provider_label: str,
    checkpoint: int,
    search_logs: List[SearchLogRecord],
    records: Optional[List[ScreenedPaperRecord]] = None,
    pre2023: Optional[List[Pre2023StudyNote]] = None,
    selected_log_id: Optional[int] = None,
    labels_primary: str = "",
    notes_text: str = "",
    output_path: Optional[Path] = None,
) -> bytes:
    records = records or []
    pre2023 = pre2023 or []
    wb = Workbook()

    # ------------------------------------------------------------------ Summary
    ws = wb.active
    ws.title = "Summary"
    for col, w in zip("ABCDEF", (32, 12, 90, 12, 9, 45)):
        ws.column_dimensions[col].width = w

    ws["A1"] = f"{module_code} {module_name} – {provider_label} Systematic Literature Review"
    ws["A1"].font = TITLE_FONT
    ws["A1"].alignment = WRAP_TOP
    ws.row_dimensions[1].height = 44
    ws["C1"] = CHECKPOINT_LABELS.get(checkpoint, "")
    ws["C1"].font = Font(name="Arial", size=10, italic=True, color="FF595959")
    ws["C1"].alignment = WRAP_TOP

    ws["A3"] = "Search log"
    ws["A3"].font = SECTION_FONT
    _header(ws, 4, ["#", "Date", "Query", "Year filter", "Results", "Note"])

    row = 5
    for log in search_logs:
        is_main = log.is_main_query or (selected_log_id is not None and log.log_id == selected_log_id)
        values = [log.log_id, log.date, log.query, log.year_filter, log.results, log.note]
        for col, v in enumerate(values, start=1):
            c = ws.cell(row=row, column=col, value=v)
            c.font = BODY_11_B if is_main else BODY_11
            c.alignment = WRAP_TOP
        ws.row_dimensions[row].height = 94.5
        row += 1

    # Research questions block (Checkpoint 1/2 output)
    if any(l.rq_title for l in search_logs):
        row += 1
        ws.cell(row=row, column=1, value="Research questions").font = SECTION_FONT
        row += 1
        _header(ws, row, ["#", "Status", "Research question", "", "", "Why"])
        row += 1
        for log in search_logs:
            if not log.rq_title:
                continue
            chosen = selected_log_id is not None and log.log_id == selected_log_id
            status = "SELECTED" if chosen else ("Candidate" if selected_log_id is None else "Rejected")
            vals = {1: f"RQ{log.log_id}", 2: status, 3: log.rq_title, 6: log.note}
            for col, v in vals.items():
                c = ws.cell(row=row, column=col, value=v)
                c.font = BODY_11_B if chosen else BODY_11
                c.alignment = WRAP_TOP
            if chosen:
                ws.cell(row=row, column=2).fill = GREEN
            ws.merge_cells(start_row=row, start_column=3, end_row=row, end_column=5)
            ws.row_dimensions[row].height = 47
            row += 1

    # Screening funnel with live formulas (same as the reference workbook)
    row += 1
    ws.cell(row=row, column=1, value="Screening funnel (title → abstract → full text)").font = SECTION_FONT
    row += 1
    last = max(1000, len(records) + 50)
    funnel = [
        ("Records identified", f"=COUNTA(Screening!F2:F{last})"),
        ("Passed title screening", f'=COUNTIF(Screening!A2:A{last},"Passed")'),
        ("Recommended Primary", f'=COUNTIF(Screening!B2:B{last},"Primary")'),
        ("Recommended Secondary", f'=COUNTIF(Screening!B2:B{last},"Secondary")'),
        ("Final decision: Primary", f'=COUNTIF(Screening!C2:C{last},"Primary")'),
        ("Final decision: Secondary", f'=COUNTIF(Screening!C2:C{last},"Secondary")'),
        ("Final decision: Exclude", f'=COUNTIF(Screening!C2:C{last},"Exclude")'),
    ]
    for label, formula in funnel:
        a = ws.cell(row=row, column=1, value=label)
        a.font = BODY_11
        a.alignment = WRAP_TOP
        e = ws.cell(row=row, column=5, value=formula)
        e.font = BODY_11_B
        row += 1

    # Labels block
    row += 1
    ws.cell(row=row, column=1, value="Labels").font = SECTION_FONT
    row += 1
    label_rows = [
        ("Primary", labels_primary or (
            f"Directly addresses the {module_code} problem or offers an implementable "
            f"rule-based / model-based pipeline for {module_name}.")),
        ("Secondary", f"Does not solve the problem directly but informs it (domain, metrics or context)."),
        ("Exclude", "Neither of the above (includes records excluded at title screening)."),
    ]
    for lab, text in label_rows:
        a = ws.cell(row=row, column=1, value=lab)
        a.font = BODY_11_B
        a.alignment = WRAP_TOP
        c = ws.cell(row=row, column=3, value=text)
        c.font = BODY_11
        c.alignment = WRAP_TOP
        ws.merge_cells(start_row=row, start_column=3, end_row=row, end_column=6)
        ws.row_dimensions[row].height = 31.5
        row += 1

    # Notes block
    row += 1
    ws.cell(row=row, column=1, value="Notes").font = SECTION_FONT
    c = ws.cell(row=row, column=3, value=notes_text or CHECKPOINT_LABELS.get(checkpoint, ""))
    c.font = BODY_11
    c.alignment = WRAP_TOP
    ws.merge_cells(start_row=row, start_column=3, end_row=row, end_column=6)
    ws.row_dimensions[row].height = 60

    # ---------------------------------------------------------------- Screening
    sc = wb.create_sheet("Screening")
    headers = ["Title screening", "Recommendation", "Final decision", "Rationale", "Year",
               "Title", "Publication", "DOI", "Link", "Abstract"]
    _header(sc, 1, headers)
    sc.row_dimensions[1].height = 39.55
    for col, w in zip("ABCDEFGHIJ", (12, 14, 13, 60, 6, 60, 35, 26, 30, 80)):
        sc.column_dimensions[col].width = w

    order = {"Primary": 0, "Secondary": 1, "Exclude": 2}
    sorted_recs = sorted(records, key=lambda r: (order.get(r.jev.final_decision, 3), -r.jev.score, -r.paper.year))
    for i, rec in enumerate(sorted_recs, start=2):
        vals = [
            rec.jev.title_screening, rec.jev.recommendation, rec.jev.final_decision,
            rec.jev.rationale, rec.paper.year, rec.paper.title, rec.paper.publication,
            rec.paper.doi, rec.paper.link, rec.paper.abstract,
        ]
        for col, v in enumerate(vals, start=1):
            c = sc.cell(row=i, column=col, value=v)
            c.font = BODY_10
            letter = "ABCDEFGHIJ"[col - 1]
            c.alignment = WRAP_TOP if letter in "DFG" else NOWRAP_TOP
            if letter in "ABC":
                f = _fill_for(letter, str(v))
                if f:
                    c.fill = f
        sc.row_dimensions[i].height = 57.45 if rec.jev.final_decision != "Exclude" else 35.05
    sc.freeze_panes = "D2"
    sc.auto_filter.ref = f"A1:J{max(2, len(sorted_recs) + 1)}"
    dv = DataValidation(type="list", formula1='"Primary,Secondary,Exclude"', allow_blank=True)
    sc.add_data_validation(dv)
    dv.add(f"C2:C{max(2, len(sorted_recs) + 1)}")

    # ---------------------------------------------------------- Full-text notes
    ft = wb.create_sheet("Full-text notes")
    _header(ft, 1, ["Paper", "Recommendation", "Approach", "Raw data", "Extracted features",
                    "Method", "Validation", f"Relevance to {module_code}"])
    ft.row_dimensions[1].height = 26.85
    for col, w in zip("ABCDEFGH", (38, 14, 18, 30, 42, 32, 30, 42)):
        ft.column_dimensions[col].width = w
    r_i = 2
    for rec in sorted_recs:
        n = rec.full_text_note
        if not n:
            continue
        vals = [n.paper, n.recommendation, n.approach, n.raw_data, n.extracted_features,
                n.method, n.validation, n.relevance_to_s2]
        for col, v in enumerate(vals, start=1):
            c = ft.cell(row=r_i, column=col, value=v)
            c.font = BODY_10
            c.alignment = WRAP_TOP
        ft.cell(row=r_i, column=2).fill = GREEN if n.recommendation == "Primary" else AMBER
        ft.row_dimensions[r_i].height = 46.25
        r_i += 1
    ft.freeze_panes = "B2"

    # ---------------------------------------------------- Pre-2023 (to discuss)
    pr = wb.create_sheet("Pre-2023 (to discuss)")
    pr["A1"] = ("Outside the 2023–2026 range agreed in the kick-off meeting but strongly relevant; "
                "listed for team discussion.")
    pr["A1"].font = BODY_11
    _header(pr, 2, ["Year", "Title", "Rationale", "DOI", "Abstract"])
    for col, w in zip("ABCDE", (6, 60, 45, 28, 80)):
        pr.column_dimensions[col].width = w
    for i, p in enumerate(pre2023, start=3):
        for col, v in enumerate([p.year, p.title, p.rationale, p.doi, p.abstract], start=1):
            c = pr.cell(row=i, column=col, value=v)
            c.font = BODY_10
            c.alignment = WRAP_TOP if col in (2, 3) else NOWRAP_TOP
        pr.row_dimensions[i].height = 35.05

    buf = BytesIO()
    wb.save(buf)
    data = buf.getvalue()
    if output_path is not None:
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_bytes(data)
    return data
