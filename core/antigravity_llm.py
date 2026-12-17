"""
Antigravity Reasoning Layer (Gemini) — grounded ONLY on harvested, DOI-verified records.

Functions
- generate_research_questions(): Checkpoint 1 — from exploratory search results, draft 5 RQs, each with a
                                  Boolean query (narrow -> broad -> refined -> balanced -> main).
- recommend_best_rq():            Checkpoint 2 — pick the most sensible RQ using real hit counts.
- write_full_text_notes():        Checkpoint 3 — Full-text notes rows + one-line Screening rationale for
                                  Primary/Secondary records (abstract-based; tagged as such).
- write_pre2023_rationales():     Checkpoint 3 — rationale for strong pre-2023 studies.
- synthesize_methodology_and_research_gap(): final .docx sections.

Gemini model chain is configurable via GEMINI_MODEL (comma-separated). Busy (503) models are skipped.
"""

import asyncio
import json
import os
import re
from typing import Dict, List, Optional, Tuple

from core.config import ModuleConfig, QueryIterationTemplate, StudentAgentSpec
from core.models import (
    AcademicPaper,
    FullTextAnalysisNote,
    JevEvaluationResult,
    ScreenedPaperRecord,
)

DEFAULT_MODELS = ["gemini-3.6-flash", "gemini-3.5-flash", "gemini-3.8-flash", "gemini-3.7-flash"]


def _models() -> List[str]:
    env = os.getenv("GEMINI_MODEL", "").strip()
    return [m.strip() for m in env.split(",") if m.strip()] or DEFAULT_MODELS


def gemini_available() -> bool:
    return bool(os.getenv("GEMINI_API_KEY", "").strip())


def _extract_json(text: str):
    text = text.strip()
    text = re.sub(r"^```(?:json)?", "", text).strip()
    text = re.sub(r"```$", "", text).strip()
    try:
        return json.loads(text)
    except Exception:
        m = re.search(r"(\{.*\}|\[.*\])", text, re.S)
        if m:
            return json.loads(m.group(1))
        raise


def _gemini_json_sync(prompt: str, temperature: float = 0.2):
    from google import genai
    from google.genai import types

    client = genai.Client(api_key=os.getenv("GEMINI_API_KEY", "").strip())
    last_err = None
    for model in _models():
        for attempt in range(2):
            try:
                resp = client.models.generate_content(
                    model=model,
                    contents=prompt,
                    config=types.GenerateContentConfig(
                        response_mime_type="application/json", temperature=temperature
                    ),
                )
                return _extract_json(resp.text or "")
            except Exception as exc:
                last_err = exc
                msg = str(exc)
                if "503" in msg or "UNAVAILABLE" in msg or "429" in msg:
                    if attempt == 0:
                        import time
                        time.sleep(2)
                        continue
                break  # try next model
    raise RuntimeError(f"All Gemini models failed: {last_err}")


async def gemini_json(prompt: str, temperature: float = 0.2):
    return await asyncio.to_thread(_gemini_json_sync, prompt, temperature)


LUNA_CONTEXT = (
    "LUNA is a Senior Design Project: a game-engine-DECOUPLED AI Evaluation Layer hosted on Modal (serverless). "
    "It does NOT build VR content. The game engine streams session events (S1 Session Store) and LUNA's modules "
    "assess trainees: S2 Feature Extraction (raw events + DAG -> features), S3 Scoring Engine, S4 Mastery Tracker "
    "(BKT+DKT), S5 Calibration (2PL IRT), S6 Hint Policy, S7 Weakness Predictor, S8 Persona Encoder, S9 Curriculum "
    "Planner, S10 Runtime Hint Agent, S11 Debrief Agent, S13 Guardian, S14 Report Generator, S15-S18 Scenario Studio. "
    "Domain: emergency / disaster / fire / evacuation safety training in VR."
)


# ---------------------------------------------------------------------------
# Checkpoint 1 — research questions + Boolean queries
# ---------------------------------------------------------------------------
async def generate_research_questions(
    module: ModuleConfig,
    student: StudentAgentSpec,
    exploratory_titles: List[str],
) -> Tuple[List[QueryIterationTemplate], str]:
    """Return 5 candidate RQs (each with a Boolean query) and a provenance string."""
    if not gemini_available():
        return module.query_iterations, "Template RQs (no GEMINI_API_KEY)"

    sample = "\n".join(f"- {t}" for t in exploratory_titles[:30] if t)
    prompt = f"""{LUNA_CONTEXT}

You are {student.code_name}, the {student.role_title} of a 4-person SLR team.
Selected LUNA module: {module.code} {module.name} — {module.description}
Blueprint focus: {module.blueprint_focus}

An exploratory search on {student.provider_label} with this seed query:
{module.boolean_query}
returned (sample of real titles):
{sample or '(no titles)'}

Task: write exactly 5 candidate research questions for the {module.code} literature review, each paired with ONE
Boolean search query usable on {student.provider_label} (use AND / OR, quoted phrases, * wildcards; max ~12 OR terms per block).
Follow the team's iteration style:
 1 = too narrow (all PICO blocks incl. a strict data block),
 2 = too broad (generic behaviour/assessment terms),
 3 = refined PICO but still broad,
 4 = balanced (good PICO, 2015-2026),
 5 = MAIN query = best balanced query restricted to 2023-2026.
Return JSON: {{"items": [{{"rq": "...", "query": "...", "year_filter": "2000–2026|2015–2026|2023–2026", "note": "one-line critique"}}]}}"""
    try:
        data = await gemini_json(prompt, temperature=0.3)
        items = data.get("items", data) if isinstance(data, dict) else data
        out: List[QueryIterationTemplate] = []
        for i, it in enumerate(items[:5], start=1):
            out.append(
                QueryIterationTemplate(
                    log_id=i,
                    rq_title=str(it.get("rq", "")).strip(),
                    query=str(it.get("query", "")).strip(),
                    year_filter=str(it.get("year_filter", "2023–2026" if i == 5 else "2015–2026")).strip(),
                    estimated_scope="",
                    rationale_note=str(it.get("note", "")).strip(),
                    is_recommended_main=(i == 5),
                )
            )
        if len(out) >= 3 and all(o.query for o in out):
            return out, "Gemini-generated RQs grounded on exploratory search"
    except Exception as exc:
        return module.query_iterations, f"Template RQs (Gemini error: {str(exc)[:80]})"
    return module.query_iterations, "Template RQs (Gemini returned incomplete JSON)"


# ---------------------------------------------------------------------------
# Checkpoint 2 — choose the best RQ using real hit counts
# ---------------------------------------------------------------------------
def recommend_best_rq(results_by_id: Dict[int, int], year_by_id: Dict[int, str]) -> Tuple[int, str]:
    """
    Heuristic used by the team: prefer the query restricted to 2023–2026 whose hit count is in a
    screenable band (60–400). Otherwise pick the one closest to ~150 hits.
    """
    best_id, best_cost = None, 1e9
    for log_id, n in results_by_id.items():
        if n <= 0:
            continue
        in_window = "2023" in year_by_id.get(log_id, "")
        cost = abs(n - 150) / 150 + (0 if in_window else 0.6) + (0 if 60 <= n <= 400 else 1.0)
        if cost < best_cost:
            best_id, best_cost = log_id, cost
    if best_id is None:
        best_id = max(results_by_id, key=lambda k: results_by_id[k]) if results_by_id else 1
        return best_id, "No query in the screenable band; picked the one with most hits."
    n = results_by_id[best_id]
    return best_id, f"MAIN QUERY. {n} hits — screenable volume within the 2023–2026 kick-off window."


# ---------------------------------------------------------------------------
# Checkpoint 3 — full-text notes (abstract-grounded) for Primary/Secondary
# ---------------------------------------------------------------------------
def _short_author(authors: str) -> str:
    if not authors:
        return ""
    first = authors.split(" and ")[0].strip()
    last = first.split(",")[0] if "," in first else first.split(" ")[-1]
    return f"{last} et al." if " and " in authors else last


def _fallback_note(paper: AcademicPaper, jev: JevEvaluationResult, module: ModuleConfig) -> Tuple[FullTextAnalysisNote, str]:
    t = f"{paper.title} {paper.abstract}".lower()
    ml = any(k in t for k in ("neural", "deep learning", "machine learning", "transformer", "classifier", "llm", "random forest", "svm", "clustering"))
    approach = "Model-based" if ml else "Rule-based"
    raw = []
    if "eye" in t or "gaze" in t:
        raw.append("eye-tracking / gaze")
    if "trajector" in t or "position" in t or "movement" in t or "6dof" in t:
        raw.append("position / movement trajectory")
    if "eeg" in t or "heart" in t or "physiolog" in t:
        raw.append("physiological signals")
    if "log" in t or "telemetry" in t or "event" in t:
        raw.append("event logs / telemetry")
    note = FullTextAnalysisNote(
        paper=f"{paper.title} ({_short_author(paper.authors)}, {paper.year}, {paper.doi})",
        recommendation="Primary" if jev.recommendation == "Primary" else "Secondary",
        approach=approach,
        raw_data=", ".join(raw) or "Not specified in abstract",
        extracted_features="Not specified in abstract — read full text",
        method="Not specified in abstract — read full text",
        validation="Not specified in abstract — read full text",
        relevance_to_s2=f"[Abstract-based, rule fallback] Jev score {jev.score}/10 for {module.code}.",
    )
    return note, jev.rationale


async def write_full_text_notes(
    records: List[ScreenedPaperRecord],
    module: ModuleConfig,
    max_papers: int = 60,
    batch_size: int = 6,
    progress=None,
) -> None:
    """Fill `full_text_note` and a human rationale for Primary/Secondary records (in place)."""
    targets = [r for r in records if r.jev.final_decision in ("Primary", "Secondary")]
    targets.sort(key=lambda r: (r.jev.final_decision != "Primary", -r.jev.score))
    targets = targets[:max_papers]
    if not targets:
        return

    if not gemini_available():
        for r in targets:
            r.full_text_note, _ = _fallback_note(r.paper, r.jev, module)
        return

    done = 0
    for start in range(0, len(targets), batch_size):
        batch = targets[start : start + batch_size]
        papers_txt = "\n\n".join(
            f"[{i}] TITLE: {r.paper.title}\nAUTHORS: {r.paper.authors[:200]}\nYEAR: {r.paper.year}\nDOI: {r.paper.doi}\n"
            f"JEV: {r.jev.final_decision}, score {r.jev.score}/10\nABSTRACT: {r.paper.abstract[:2500] or '(none)'}"
            for i, r in enumerate(batch)
        )
        prompt = f"""{LUNA_CONTEXT}
Selected module: {module.code} {module.name}. Focus: {module.blueprint_focus}

For EACH paper below, using ONLY the given abstract (never invent numbers, datasets or authors;
write "Not reported in abstract" when unknown), return JSON:
{{"items":[{{"i":0,
 "rationale":"1-2 sentences, why Primary/Secondary for {module.code} (style: 'VR fire evacuation; off-route alerts from telemetry; no validation.')",
 "approach":"Rule-based | Model-based | Metric definitions | Manual qualitative analysis",
 "raw_data":"e.g. Head and hand 6DoF at ~75 Hz; decisions and trial time",
 "extracted_features":"...",
 "method":"...",
 "validation":"sample size / metrics as reported",
 "relevance":"how it maps onto LUNA {module.code}"}}]}}

PAPERS:
{papers_txt}"""
        try:
            data = await gemini_json(prompt)
            items = {int(it.get("i", -1)): it for it in (data.get("items", []) if isinstance(data, dict) else data)}
        except Exception:
            items = {}
        for i, r in enumerate(batch):
            it = items.get(i)
            if not it:
                r.full_text_note, _ = _fallback_note(r.paper, r.jev, module)
                continue
            r.full_text_note = FullTextAnalysisNote(
                paper=f"{r.paper.title} ({_short_author(r.paper.authors)}, {r.paper.year}, {r.paper.doi})",
                recommendation="Primary" if r.jev.final_decision == "Primary" else "Secondary",
                approach=str(it.get("approach", "")),
                raw_data=str(it.get("raw_data", "")),
                extracted_features=str(it.get("extracted_features", "")),
                method=str(it.get("method", "")),
                validation=str(it.get("validation", "")),
                relevance_to_s2=f"[Abstract-based] {it.get('relevance', '')}",
            )
            r.jev.rationale = f"{it.get('rationale', '').strip()}  {r.jev.rationale}".strip()
        done += len(batch)
        if progress:
            progress(done, len(targets), f"Antigravity notes {done}/{len(targets)}")


async def write_pre2023_rationales(records: List[ScreenedPaperRecord], module: ModuleConfig) -> Dict[str, str]:
    if not records:
        return {}
    if not gemini_available():
        return {r.paper.doi: r.jev.rationale for r in records}
    txt = "\n".join(f"[{r.paper.doi}] {r.paper.title} ({r.paper.year}): {r.paper.abstract[:600]}" for r in records)
    prompt = f"""{LUNA_CONTEXT}
These pre-2023 papers are outside the agreed 2023–2026 window. For each, give a one-line rationale
(why the team should still discuss it for {module.code} {module.name}), based ONLY on the text.
Return JSON {{"items":[{{"doi":"...","rationale":"..."}}]}}
{txt}"""
    try:
        data = await gemini_json(prompt)
        return {it["doi"]: it.get("rationale", "") for it in data.get("items", [])}
    except Exception:
        return {r.paper.doi: r.jev.rationale for r in records}


# ---------------------------------------------------------------------------
# Final report
# ---------------------------------------------------------------------------
async def synthesize_methodology_and_research_gap(
    module: ModuleConfig,
    student_records: Dict[int, List[ScreenedPaperRecord]],
    student_logs: Optional[Dict[int, list]] = None,
) -> Dict[str, str]:
    golden: List[ScreenedPaperRecord] = []
    seen = set()
    total = 0
    for recs in student_records.values():
        total += len(recs)
        for r in recs:
            if r.jev.final_decision in ("Primary", "Secondary") and r.paper.doi.lower() not in seen:
                seen.add(r.paper.doi.lower())
                golden.append(r)
    golden.sort(key=lambda r: (r.jev.final_decision != "Primary", -r.jev.score))

    refs = "\n".join(
        f"- {r.paper.title} ({r.paper.year}). {r.paper.publication}. https://doi.org/{r.paper.doi} "
        f"[{r.jev.final_decision}, Jev {r.jev.score}/10, {r.paper.source_db}]"
        for r in golden
    )
    queries = ""
    if student_logs:
        for sid, logs in student_logs.items():
            main = [l for l in logs if l.is_main_query]
            if main:
                queries += f"Student {sid}: {main[0].query} ({main[0].year_filter}, {main[0].results} hits)\n"

    sections = {
        "module_name": f"{module.code} - {module.name}",
        "executive_summary": (
            f"This review covers {total} DOI-verified records retrieved by four database specialists "
            f"(IEEE Xplore, ACM Digital Library, SpringerLink, Semantic Scholar) for LUNA {module.code} {module.name}. "
            f"{len(golden)} unique records were retained as Primary or Secondary after Jev screening."
        ),
        "slr_methodology": (
            "Each specialist ran an exploratory search, drafted five candidate research questions with Boolean "
            "queries, recorded hit counts per iteration, selected the main query, ran the full search, screened "
            "titles/abstracts (local exclusion rules + Jev System-One decisions), wrote abstract-based full-text "
            "notes for retained records and exported them to BibTeX for Zotero.\nMain queries:\n" + (queries or "n/a")
        ),
        "literature_synthesis": "",
        "research_gap": "",
        "blueprint_specification": "",
        "verified_references": refs or "No references selected.",
    }

    if gemini_available() and golden:
        evidence = "\n".join(
            f"[{r.paper.doi}] {r.paper.title} ({r.paper.year}) — {r.jev.final_decision}; "
            f"{(r.full_text_note.approach + '; ' + r.full_text_note.extracted_features) if r.full_text_note else r.paper.abstract[:300]}"
            for r in golden[:40]
        )
        prompt = f"""{LUNA_CONTEXT}
Write the final SLR report sections for LUNA {module.code} {module.name} in formal academic English.
Cite ONLY the DOIs listed (format: (DOI: 10.xxxx/...)). Do not invent any paper, number or author.
Return JSON {{"literature_synthesis":"3-5 paragraphs grouping approaches (rule-based vs model-based, raw data types, validation quality)",
"research_gap":"3 numbered gaps grounded in the evidence, ending with how LUNA's decoupled serverless {module.code} addresses them",
"blueprint_specification":"bullet-style implementation guidance for {module.code} derived from the evidence"}}
EVIDENCE:
{evidence}"""
        try:
            data = await gemini_json(prompt, temperature=0.3)
            for k in ("literature_synthesis", "research_gap", "blueprint_specification"):
                if data.get(k):
                    sections[k] = str(data[k])
        except Exception as exc:
            sections["literature_synthesis"] = f"(Gemini synthesis unavailable: {str(exc)[:120]})"

    if not sections["literature_synthesis"]:
        sections["literature_synthesis"] = "\n\n".join(
            f"{r.paper.title} ({r.paper.year}, DOI: {r.paper.doi}) — {r.jev.rationale}" for r in golden[:15]
        ) or "No retained records."
    if not sections["research_gap"]:
        sections["research_gap"] = "To be completed by the team after full-text reading."
    if not sections["blueprint_specification"]:
        sections["blueprint_specification"] = "To be completed by the team."
    return sections
