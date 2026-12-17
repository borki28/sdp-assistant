"""
Jev AI (TypeSafe AI) Screening Engine — real API: POST https://api.typesafe.ai/v1/systemone

Two-stage screening (mirrors the reference workbook):
  Stage A  Title screening (local, free, instant) -> "Passed" / "Excluded"
           Universal Exclusion keywords + crisis/safety domain check.
  Stage B  Jev System-One decision on every Passed record (or ALL records if requested):
           - noul  `in_scope`         : universal-exclusion check (VR/graphics-only or non-crisis domain => low)
           - noul  `module_inclusion` : dynamic inclusion for the selected LUNA module
           - noul  `p_empirical`      : quantitative proof of training/assessment effect      (+3)
           - noul  `p_decoupled`      : engine-agnostic / API-decoupled telemetry pipeline     (+3)
           - noul  `p_serverless`     : low-latency, event-driven, serverless (Modal) friendly (+2)
           - choice `label`           : Primary / Secondary / Exclude
           Score (2-10) = 2 + 3*p_empirical + 3*p_decoupled + 2*p_serverless (rounded)
           Noul (Yes/No) = in_scope >= 0.5 AND module_inclusion >= 0.5

If the Jev call fails (network/quota), a transparent deterministic fallback is used and the
rationale is tagged "[Rule fallback]" so the team can see which rows were not AI-screened.
"""

import asyncio
import os
from typing import Callable, Dict, List, Optional, Tuple

import httpx

from core.config import UNIVERSAL_EXCLUSION_KEYWORDS, ModuleConfig
from core.models import AcademicPaper, JevEvaluationResult

JEV_DEFAULT_URL = "https://api.typesafe.ai/v1/systemone"

DOMAIN_TERMS = [
    "evacuation", "emergency", "fire", "hazard", "safety", "crisis", "disaster", "earthquake",
    "flood", "first responder", "incident", "rescue", "firefight", "wayfinding", "training",
]


# ---------------------------------------------------------------------------
# Stage A — local title screening
# ---------------------------------------------------------------------------
def title_screen(paper: AcademicPaper) -> Tuple[bool, str]:
    text = f"{paper.title} {paper.abstract}".lower()
    for kw in UNIVERSAL_EXCLUSION_KEYWORDS:
        if kw in text:
            return False, f"Universal Exclusion: out-of-scope keyword '{kw}'."
    if not any(t in text for t in DOMAIN_TERMS):
        return False, "No emergency / safety-training context in title or abstract."
    return True, ""


# ---------------------------------------------------------------------------
# Stage B — Jev System-One
# ---------------------------------------------------------------------------
def _questions(module: ModuleConfig) -> Dict:
    return {
        "in_scope": {
            "type": "noul",
            "instructions": (
                "The paper studies human behaviour or training in an emergency, disaster, evacuation, fire "
                "or safety-training context. It is NOT only about 3D graphics/rendering/VR hardware, and NOT "
                "about finance, clinical surgery/medicine, entertainment or music."
            ),
        },
        "module_inclusion": {
            "type": "noul",
            "instructions": f"The paper is relevant to LUNA module {module.code} {module.name}: {module.blueprint_focus}",
        },
        "p_empirical": {
            "type": "noul",
            "instructions": "The paper reports quantitative empirical evidence (participants, statistics, accuracy or effect sizes) on training or assessment outcomes.",
        },
        "p_decoupled": {
            "type": "noul",
            "instructions": "The method works on logged data (telemetry, gaze, motion, event logs) and could run outside the game engine as a separate module/API.",
        },
        "p_serverless": {
            "type": "noul",
            "instructions": "The method is lightweight, automated and suitable for low-latency, event-driven execution (e.g. a serverless function).",
        },
        "label": {
            "type": "choice",
            "instructions": f"Classify the paper's relevance for building LUNA {module.code} {module.name}.",
            "criteria": {
                "Primary": f"Directly addresses the {module.code} problem or gives an implementable pipeline.",
                "Secondary": "Does not solve it directly but informs it (domain, metrics or context).",
                "Exclude": "Neither of the above.",
            },
        },
    }


def _state(paper: AcademicPaper) -> str:
    abstract = paper.abstract[:3500] if paper.abstract else "(no abstract available)"
    return f"Title: {paper.title}\nYear: {paper.year}\nVenue: {paper.publication}\nAbstract: {abstract}"


def _build_result(paper: AcademicPaper, answers: Dict, module: ModuleConfig) -> JevEvaluationResult:
    def nv(k: str) -> float:
        try:
            return float(answers.get(k, {}).get("noul", 0.0))
        except Exception:
            return 0.0

    in_scope, inc = nv("in_scope"), nv("module_inclusion")
    pe, pd, ps = nv("p_empirical"), nv("p_decoupled"), nv("p_serverless")
    score = int(round(2 + 3 * pe + 3 * pd + 2 * ps))
    score = max(2, min(10, score))
    noul = in_scope >= 0.5 and inc >= 0.5
    label = (answers.get("label") or {}).get("choice", "Exclude")
    if not noul:
        label = "Exclude"
    elif label == "Exclude":
        label = "Secondary"
    if label == "Primary" and score < 6:
        label = "Secondary"

    rationale = (
        f"[Jev] Noul={'Yes' if noul else 'No'} | Score {score}/10 | in-scope {in_scope:.2f}, "
        f"{module.code}-inclusion {inc:.2f} | empirical {pe:.2f}, decoupled {pd:.2f}, serverless {ps:.2f}"
    )
    return JevEvaluationResult(
        noul=noul,
        score=score,
        title_screening="Passed",
        recommendation=label,
        final_decision=label,
        rationale=rationale,
    )


def _rule_fallback(paper: AcademicPaper, module: ModuleConfig, reason: str) -> JevEvaluationResult:
    text = f"{paper.title} {paper.abstract}".lower()
    hits = [k for k in module.inclusion_keywords if k.lower() in text]
    emp = any(t in text for t in ("participant", "significant", "accuracy", "experiment", "p <", "anova", "f1"))
    dec = any(t in text for t in ("telemetry", "log", "gaze", "eye tracking", "trajectory", "pipeline", "framework"))
    srv = any(t in text for t in ("real-time", "real time", "automated", "lightweight", "online", "stream"))
    score = max(2, min(10, 2 + (3 if emp else 0) + (3 if dec else 0) + (2 if srv else 0)))
    noul = len(hits) >= 2
    label = "Exclude" if not noul else ("Primary" if score >= 8 and len(hits) >= 4 else "Secondary")
    return JevEvaluationResult(
        noul=noul,
        score=score,
        title_screening="Passed",
        recommendation=label,
        final_decision=label,
        rationale=f"[Rule fallback: {reason}] {module.code} signals: {', '.join(hits[:5]) or 'none'} | Score {score}/10",
    )


async def _jev_one(
    client: httpx.AsyncClient, url: str, key: str, paper: AcademicPaper, module: ModuleConfig
) -> JevEvaluationResult:
    payload = {"model": "jev-latest", "state": _state(paper), "questions": _questions(module)}
    last = "no response"
    for attempt in range(3):
        try:
            r = await client.post(url, headers={"Authorization": f"Bearer {key}"}, json=payload)
            if r.status_code == 200:
                return _build_result(paper, r.json().get("answers", {}), module)
            last = f"HTTP {r.status_code}"
            if r.status_code in (401, 402, 403):
                break
            await asyncio.sleep(1.5 * (attempt + 1))
        except Exception as exc:
            last = type(exc).__name__
            await asyncio.sleep(1.5 * (attempt + 1))
    return _rule_fallback(paper, module, f"Jev {last}")


async def screen_papers(
    papers: List[AcademicPaper],
    module: ModuleConfig,
    send_all_to_jev: bool = False,
    concurrency: int = 8,
    progress: Optional[Callable[[int, int, str], None]] = None,
) -> List[JevEvaluationResult]:
    """Run Stage A on all papers and Stage B (Jev) on the survivors (or on all)."""
    key = os.getenv("JEV_API_KEY", "").strip()
    url = os.getenv("JEV_API_URL", JEV_DEFAULT_URL).strip() or JEV_DEFAULT_URL
    if "api.jev.ai" in url:  # old wrong default from v1
        url = JEV_DEFAULT_URL

    results: List[Optional[JevEvaluationResult]] = [None] * len(papers)
    to_jev: List[int] = []
    for i, p in enumerate(papers):
        ok, why = title_screen(p)
        if ok or send_all_to_jev:
            to_jev.append(i)
        else:
            results[i] = JevEvaluationResult(
                noul=False, score=2, title_screening="Excluded",
                recommendation="Exclude", final_decision="Exclude",
                rationale=f"[Title screening] {why}",
            )

    sem = asyncio.Semaphore(concurrency)
    done = 0
    async with httpx.AsyncClient(timeout=60) as client:
        async def run(i: int):
            nonlocal done
            async with sem:
                if key:
                    res = await _jev_one(client, url, key, papers[i], module)
                else:
                    res = _rule_fallback(papers[i], module, "no JEV_API_KEY")
                ok, why = title_screen(papers[i])
                if not ok:
                    res.title_screening = "Excluded"
                results[i] = res
                done += 1
                if progress and (done % 5 == 0 or done == len(to_jev)):
                    progress(done, len(to_jev), f"Jev screened {done}/{len(to_jev)}")

        await asyncio.gather(*(run(i) for i in to_jev))

    return [r for r in results if r is not None]
