"""
Zotero Group Library Integration (`pyzotero`).

Once all 4 student checkpoints are completed and approved by the user:
1. Connects to the LUNA Zotero Group or User library via `pyzotero`.
2. Creates a collection named `Final_<Selected_Module>` (e.g., `Final_Feature_Extraction`).
3. Pushes all Jev-approved (Noul=True) golden papers via their verified DOIs into that collection.
4. Also exports a local `.bib` bundle of those final golden papers in `outputs/` for local Zotero Desktop import.
"""

import os
from pathlib import Path
from typing import Dict, List, Tuple

from core.config import ModuleConfig
from core.models import ScreenedPaperRecord


def sync_golden_papers_to_zotero(
    module: ModuleConfig,
    student_records: Dict[int, List[ScreenedPaperRecord]],
    output_dir: Path,
    library_id: str = "",
    library_type: str = "group",
    api_key: str = "",
) -> Tuple[bool, str, Path]:
    """
    Synchronize all golden (Jev Noul=True) papers across the 4 students to Zotero
    under collection `module.folder_name` (e.g., `Final_Feature_Extraction`).
    """
    output_dir.mkdir(parents=True, exist_ok=True)
    golden_records: List[ScreenedPaperRecord] = []
    seen_dois = set()

    for sid in sorted(student_records.keys()):
        for rec in student_records[sid]:
            if rec.jev.noul and rec.paper.doi.lower() not in seen_dois:
                golden_records.append(rec)
                seen_dois.add(rec.paper.doi.lower())

    # Always write a local verified BibTeX bundle for Zotero Desktop / manual import
    bib_bundle_path = output_dir / f"{module.folder_name}_Zotero_Export.bib"
    bib_entries = []
    for idx, rec in enumerate(golden_records, start=1):
        p = rec.paper
        cite_key = f"LUNA_{module.code}_{p.source_db}_{p.year}_{idx:03d}"
        clean_abs = (p.abstract or "").replace("{", "").replace("}", "")
        bib_entries.append(
            f"@article{{{cite_key},\n"
            f"  title = {{{p.title}}},\n"
            f"  author = {{{p.authors or 'Verified Authors'}}},\n"
            f"  journal = {{{p.publication}}},\n"
            f"  year = {{{p.year}}},\n"
            f"  doi = {{{p.doi}}},\n"
            f"  url = {{{p.link}}},\n"
            f"  abstract = {{{clean_abs}}},\n"
            f"  keywords = {{LUNA, {module.code}, {module.name}, {rec.jev.recommendation}, JevScore_{rec.jev.score}}},\n"
            f"  note = {{Jev Score: {rec.jev.score}/10 ({rec.jev.recommendation}) | Source: {p.source_db} | {rec.jev.rationale}}}\n"
            f"}}"
        )
    bib_bundle_path.write_text("\n\n".join(bib_entries), encoding="utf-8")

    lib_id = (library_id or os.getenv("ZOTERO_LIBRARY_ID", "")).strip()
    lib_type = (library_type or os.getenv("ZOTERO_LIBRARY_TYPE", "group")).strip()
    zot_key = (api_key or os.getenv("ZOTERO_API_KEY", "")).strip()

    if not lib_id or not zot_key or lib_id == "your_group_or_user_id":
        return (
            True,
            (
                f"Prepared Zotero collection payload '{module.folder_name}' with {len(golden_records)} "
                f"DOI-verified golden papers and exported '{bib_bundle_path.name}'. "
                f"(Provide ZOTERO_LIBRARY_ID & ZOTERO_API_KEY in sidebar to push live to Zotero Cloud via pyzotero)."
            ),
            bib_bundle_path,
        )

    try:
        from pyzotero import zotero

        zot = zotero.Zotero(lib_id, lib_type, zot_key)

        # Check or create collection named `module.folder_name` (e.g., Final_Feature_Extraction)
        collection_key = None
        existing_cols = zot.collections()
        for col in existing_cols:
            if col.get("data", {}).get("name") == module.folder_name:
                collection_key = col.get("key")
                break

        if not collection_key:
            created = zot.create_collections([{"name": module.folder_name}])
            if created and "successful" in created and "0" in created["successful"]:
                collection_key = created["successful"]["0"]["key"]

        items_to_create = []
        for rec in golden_records:
            p = rec.paper
            template = zot.item_template("journalArticle")
            template["title"] = p.title
            template["publicationTitle"] = p.publication
            template["date"] = str(p.year)
            template["DOI"] = p.doi
            template["url"] = p.link
            template["abstractNote"] = p.abstract
            template["extra"] = (
                f"LUNA Module: {module.code} ({module.name}) | "
                f"Jev Score: {rec.jev.score}/10 | Decision: {rec.jev.final_decision}"
            )
            if collection_key:
                template["collections"] = [collection_key]
            items_to_create.append(template)

        # Pyzotero create_items supports batches of up to 50 items
        for i in range(0, len(items_to_create), 50):
            zot.create_items(items_to_create[i : i + 50])

        return (
            True,
            (
                f"Successfully synced {len(items_to_create)} golden papers via DOI to LUNA Zotero "
                f"({lib_type} ID: {lib_id}) inside collection '{module.folder_name}'."
            ),
            bib_bundle_path,
        )
    except Exception as exc:
        return (
            False,
            f"pyzotero cloud sync encountered an error ({exc}); local Zotero bundle saved to {bib_bundle_path.name}.",
            bib_bundle_path,
        )
