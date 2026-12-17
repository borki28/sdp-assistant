"""
BibTeX export for MANUAL Zotero import (no Zotero API key needed).

- export_student_bib():  Checkpoint 4 — relevant records (Primary/Secondary by default) of ONE student's
                         selected research question -> `StudentX_<DB>_Selected_RQ.bib`
- export_final_bib():    Final stage — all 4 students merged & de-duplicated by DOI
                         -> `Final_<Module>_Zotero_Export.bib`

Zotero: File -> Import... -> choose the .bib -> "Place imported collections and items into new collection".
"""

import re
import unicodedata
from pathlib import Path
from typing import Dict, Iterable, List, Sequence

from core.config import ModuleConfig
from core.models import ScreenedPaperRecord


def _bib_escape(text: str) -> str:
    if not text:
        return ""
    text = text.replace("\\", " ").replace("{", "(").replace("}", ")")
    for ch in "&%$#_":
        text = text.replace(ch, "\\" + ch)
    return re.sub(r"\s+", " ", text).strip()


def _cite_key(rec: ScreenedPaperRecord, used: set) -> str:
    first = (rec.paper.authors.split(" and ")[0] if rec.paper.authors else "anon").strip()
    last = first.split(",")[0] if "," in first else (first.split(" ")[-1] if first else "anon")
    last = unicodedata.normalize("NFKD", last).encode("ascii", "ignore").decode() or "anon"
    word = re.sub(r"[^A-Za-z]", "", (rec.paper.title.split(" ")[0] if rec.paper.title else "x")) or "x"
    base = re.sub(r"[^A-Za-z0-9]", "", f"{last}{rec.paper.year}{word}") or "ref"
    key, n = base, 1
    while key in used:
        n += 1
        key = f"{base}{chr(96 + n) if n < 27 else n}"
    used.add(key)
    return key


def records_to_bib(records: Iterable[ScreenedPaperRecord], module: ModuleConfig, rq_text: str = "") -> str:
    used: set = set()
    out: List[str] = []
    for rec in records:
        p = rec.paper
        key = _cite_key(rec, used)
        is_conf = any(w in p.publication.lower() for w in ("conference", "proceedings", "symposium", "workshop"))
        etype = "inproceedings" if is_conf else "article"
        venue_field = "booktitle" if is_conf else "journal"
        kw = f"LUNA, {module.code}, {rec.jev.final_decision}, Jev{rec.jev.score}, {p.source_db}"
        note = f"Jev score {rec.jev.score}/10 | {rec.jev.final_decision} | Source: {p.source_db}"
        if rq_text:
            note += f" | RQ: {rq_text[:180]}"
        out.append(
            f"@{etype}{{{key},\n"
            f"  title = {{{_bib_escape(p.title)}}},\n"
            f"  author = {{{_bib_escape(p.authors) or 'Unknown'}}},\n"
            f"  {venue_field} = {{{_bib_escape(p.publication)}}},\n"
            f"  year = {{{p.year}}},\n"
            f"  doi = {{{p.doi}}},\n"
            f"  url = {{{p.link}}},\n"
            f"  abstract = {{{_bib_escape(p.abstract)}}},\n"
            f"  keywords = {{{kw}}},\n"
            f"  note = {{{_bib_escape(note)}}}\n"
            f"}}"
        )
    return "\n\n".join(out) + ("\n" if out else "")


def export_student_bib(
    records: List[ScreenedPaperRecord],
    module: ModuleConfig,
    output_path: Path,
    decisions: Sequence[str] = ("Primary", "Secondary"),
    rq_text: str = "",
) -> bytes:
    chosen = [r for r in records if r.jev.final_decision in decisions]
    chosen.sort(key=lambda r: (r.jev.final_decision != "Primary", -r.jev.score))
    data = records_to_bib(chosen, module, rq_text).encode("utf-8")
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_bytes(data)
    return data


def export_final_bib(
    student_records: Dict[int, List[ScreenedPaperRecord]],
    module: ModuleConfig,
    output_dir: Path,
    decisions: Sequence[str] = ("Primary", "Secondary"),
) -> tuple:
    seen = set()
    merged: List[ScreenedPaperRecord] = []
    for sid in sorted(student_records):
        for r in student_records[sid]:
            if r.jev.final_decision in decisions and r.paper.doi.lower() not in seen:
                seen.add(r.paper.doi.lower())
                merged.append(r)
    merged.sort(key=lambda r: (r.jev.final_decision != "Primary", -r.jev.score))
    path = output_dir / f"{module.folder_name}_Zotero_Export.bib"
    data = records_to_bib(merged, module).encode("utf-8")
    output_dir.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)
    return data, path, len(merged)
