"""
Asynchronous Academic Harvesters (2000+ papers) & Anti-Hallucination DOI Gatekeeper.

Each student searches ONLY its own source:
- Student 1 (IEEE):     IEEE Xplore REST API (if IEEE_API_KEY)  ->  else OpenAlex Boolean search scoped to DOI prefix 10.1109
- Student 2 (ACM):      OpenAlex Boolean search scoped to ACM DOI prefix 10.1145 (ACM DL has no public search API)
- Student 3 (Springer): Springer Nature Meta API (if SPRINGER_API_KEY) -> else OpenAlex Boolean search scoped to 10.1007
- Student 4 (Semantic): Semantic Scholar /paper/search/bulk (Boolean) -> on 429 rate-limit, OpenAlex Boolean (all publishers)

Why OpenAlex as the keyless engine: it supports full Boolean syntax (AND / OR / NOT, quoted phrases),
cursor pagination (200 per page) and DOI-prefix filtering, so 2000+ records can be harvested per query.

Anti-Hallucination Rule: every record MUST come from a real API response and carry a valid ISO DOI.
"""

import asyncio
import os
import re
from pathlib import Path
from typing import Callable, List, Optional, Tuple

import httpx

from core.config import StudentAgentSpec
from core.models import AcademicPaper, clean_and_validate_doi


OPENALEX_URL = "https://api.openalex.org/works"
ProgressFn = Optional[Callable[[int, int, str], None]]


def _mailto() -> str:
    return os.getenv("CROSSREF_MAILTO", "karakusb@mef.edu.tr").strip() or "karakusb@mef.edu.tr"


def _headers() -> dict:
    return {"User-Agent": f"SDP-Assistent/2.0 (LUNA SLR; mailto:{_mailto()})"}


def _openalex_abstract(inv_index: Optional[dict]) -> str:
    """Rebuild plain-text abstract from OpenAlex abstract_inverted_index."""
    if not inv_index:
        return ""
    positions = []
    for word, idxs in inv_index.items():
        for i in idxs:
            positions.append((i, word))
    positions.sort()
    return " ".join(w for _, w in positions)


def _strip_tags(text: str) -> str:
    if not text:
        return ""
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", text)).strip()


def _openalex_filter(year_start: int, year_end: int, doi_prefix: Optional[str]) -> str:
    parts = [f"publication_year:{year_start}-{year_end}", "has_doi:true"]
    if doi_prefix:
        parts.append(f"doi_starts_with:{doi_prefix}")
    return ",".join(parts)


def _openalex_to_paper(work: dict, source_key: str) -> Optional[AcademicPaper]:
    doi = clean_and_validate_doi(work.get("doi"))
    title = (work.get("title") or work.get("display_name") or "").strip()
    if not doi or len(title) < 5:
        return None
    loc = work.get("primary_location") or {}
    src = loc.get("source") or {}
    authors = " and ".join(
        (a.get("author") or {}).get("display_name", "")
        for a in (work.get("authorships") or [])[:12]
        if (a.get("author") or {}).get("display_name")
    )
    try:
        return AcademicPaper(
            title=title,
            year=int(work.get("publication_year") or 2024),
            publication=src.get("display_name") or "Unknown venue",
            doi=doi,
            link=loc.get("landing_page_url") or f"https://doi.org/{doi}",
            abstract=_openalex_abstract(work.get("abstract_inverted_index")),
            source_db=source_key,
            authors=authors,
        )
    except Exception:
        return None


# ---------------------------------------------------------------------------
# Result COUNT only (Checkpoint 1: exploratory query iterations)
# ---------------------------------------------------------------------------
async def count_query_results(
    query: str,
    year_start: int,
    year_end: int,
    doi_prefix: Optional[str],
) -> Tuple[int, List[str]]:
    """Return (total hit count, up to 8 sample titles) for a Boolean query — used for the Search log."""
    params = {
        "search": query,
        "filter": _openalex_filter(year_start, year_end, doi_prefix),
        "per-page": 8,
        "select": "title",
        "mailto": _mailto(),
    }
    async with httpx.AsyncClient(timeout=30, headers=_headers()) as client:
        for attempt in range(3):
            try:
                r = await client.get(OPENALEX_URL, params=params)
                if r.status_code == 200:
                    j = r.json()
                    return int(j["meta"]["count"]), [w.get("title") or "" for w in j.get("results", [])]
                if r.status_code == 429:
                    await asyncio.sleep(2 * (attempt + 1))
                    continue
                return 0, [f"HTTP {r.status_code}: {r.text[:120]}"]
            except Exception as exc:  # network hiccup
                await asyncio.sleep(1.5)
                last = str(exc)
        return 0, [f"Network error: {last if 'last' in dir() else 'unknown'}"]


# ---------------------------------------------------------------------------
# FULL HARVEST (Checkpoint 3)
# ---------------------------------------------------------------------------
async def _harvest_openalex(
    query: str,
    year_start: int,
    year_end: int,
    doi_prefix: Optional[str],
    source_key: str,
    max_records: int,
    progress: ProgressFn = None,
) -> Tuple[List[AcademicPaper], int]:
    papers: List[AcademicPaper] = []
    seen = set()
    cursor = "*"
    total = 0
    async with httpx.AsyncClient(timeout=45, headers=_headers()) as client:
        while cursor and len(papers) < max_records:
            params = {
                "search": query,
                "filter": _openalex_filter(year_start, year_end, doi_prefix),
                "per-page": 200,
                "cursor": cursor,
                "mailto": _mailto(),
                "select": "doi,title,display_name,publication_year,primary_location,authorships,abstract_inverted_index",
            }
            r = None
            for attempt in range(4):
                try:
                    r = await client.get(OPENALEX_URL, params=params)
                    if r.status_code == 429:
                        await asyncio.sleep(2 * (attempt + 1))
                        continue
                    break
                except Exception:
                    await asyncio.sleep(2)
            if r is None or r.status_code != 200:
                break
            j = r.json()
            total = int(j.get("meta", {}).get("count", 0))
            results = j.get("results", [])
            if not results:
                break
            for w in results:
                p = _openalex_to_paper(w, source_key)
                if p and p.doi.lower() not in seen:
                    seen.add(p.doi.lower())
                    papers.append(p)
                    if len(papers) >= max_records:
                        break
            if progress:
                progress(len(papers), min(total, max_records), f"OpenAlex page fetched ({len(papers)}/{min(total, max_records)})")
            cursor = j.get("meta", {}).get("next_cursor")
    return papers, total


async def _harvest_ieee_official(
    query: str, year_start: int, year_end: int, max_records: int, progress: ProgressFn
) -> Tuple[List[AcademicPaper], int]:
    api_key = os.getenv("IEEE_API_KEY", "").strip()
    papers: List[AcademicPaper] = []
    seen = set()
    total = 0
    start = 1
    async with httpx.AsyncClient(timeout=40) as client:
        while len(papers) < max_records:
            params = {
                "apikey": api_key,
                "querytext": query,
                "start_year": year_start,
                "end_year": year_end,
                "max_records": 200,
                "start_record": start,
                "format": "json",
            }
            r = await client.get("https://ieeexploreapi.ieee.org/api/v1/search/articles", params=params)
            if r.status_code != 200:
                break
            data = r.json()
            total = int(data.get("total_records", 0))
            arts = data.get("articles", [])
            if not arts:
                break
            for a in arts:
                doi = clean_and_validate_doi(a.get("doi"))
                if not doi or doi.lower() in seen:
                    continue
                try:
                    papers.append(
                        AcademicPaper(
                            title=a.get("title", ""),
                            year=int(a.get("publication_year", 2024)),
                            publication=a.get("publication_title", "IEEE"),
                            doi=doi,
                            link=a.get("html_url") or f"https://doi.org/{doi}",
                            abstract=a.get("abstract", ""),
                            source_db="IEEE",
                            authors=" and ".join(
                                x.get("full_name", "") for x in a.get("authors", {}).get("authors", [])
                            ),
                        )
                    )
                    seen.add(doi.lower())
                except Exception:
                    continue
            if progress:
                progress(len(papers), min(total, max_records), "IEEE Xplore API page fetched")
            start += 200
            if start > total:
                break
    return papers, total


async def _harvest_springer_official(
    query: str, year_start: int, year_end: int, max_records: int, progress: ProgressFn
) -> Tuple[List[AcademicPaper], int]:
    api_key = os.getenv("SPRINGER_API_KEY", "").strip()
    papers: List[AcademicPaper] = []
    seen = set()
    total = 0
    start = 1
    q = f"({query}) AND onlinedatefrom:{year_start}-01-01 AND onlinedateto:{year_end}-12-31"
    async with httpx.AsyncClient(timeout=40) as client:
        while len(papers) < max_records:
            r = await client.get(
                "https://api.springernature.com/meta/v2/json",
                params={"q": q, "api_key": api_key, "p": 50, "s": start},
            )
            if r.status_code != 200:
                break
            data = r.json()
            try:
                total = int(data.get("result", [{}])[0].get("total", 0))
            except Exception:
                total = 0
            recs = data.get("records", [])
            if not recs:
                break
            for rec in recs:
                doi = clean_and_validate_doi(rec.get("doi"))
                if not doi or doi.lower() in seen:
                    continue
                pub_date = str(rec.get("publicationDate", ""))
                try:
                    papers.append(
                        AcademicPaper(
                            title=rec.get("title", ""),
                            year=int(pub_date[:4]) if pub_date[:4].isdigit() else 2024,
                            publication=rec.get("publicationName", "Springer"),
                            doi=doi,
                            link=f"https://doi.org/{doi}",
                            abstract=_strip_tags(str(rec.get("abstract", ""))),
                            source_db="SPRINGER",
                            authors=" and ".join(c.get("creator", "") for c in rec.get("creators", [])),
                        )
                    )
                    seen.add(doi.lower())
                except Exception:
                    continue
            if progress:
                progress(len(papers), min(total, max_records), "Springer Meta API page fetched")
            start += 50
            if start > total:
                break
    return papers, total


def _to_semantic_syntax(query: str) -> str:
    """Translate standard Boolean (AND/OR/NOT) to Semantic Scholar bulk syntax (+ | -)."""
    q = re.sub(r"\bAND\b", "+", query)
    q = re.sub(r"\bOR\b", "|", q)
    q = re.sub(r"\bNOT\b", "-", q)
    return q


async def _harvest_semantic(
    query: str, year_start: int, year_end: int, max_records: int, progress: ProgressFn
) -> Tuple[List[AcademicPaper], int, str]:
    headers = dict(_headers())
    key = os.getenv("SEMANTIC_SCHOLAR_API_KEY", "").strip()
    if key:
        headers["x-api-key"] = key
    papers: List[AcademicPaper] = []
    seen = set()
    total = 0
    token = None
    async with httpx.AsyncClient(timeout=45, headers=headers) as client:
        while len(papers) < max_records:
            params = {
                "query": _to_semantic_syntax(query),
                "year": f"{year_start}-{year_end}",
                "fields": "title,year,venue,externalIds,url,abstract,authors",
            }
            if token:
                params["token"] = token
            r = None
            for attempt in range(4):
                r = await client.get("https://api.semanticscholar.org/graph/v1/paper/search/bulk", params=params)
                if r.status_code == 429:
                    await asyncio.sleep(3 * (attempt + 1))
                    continue
                break
            if r is None or r.status_code != 200:
                return papers, total, f"Semantic Scholar HTTP {r.status_code if r else 'n/a'}"
            data = r.json()
            total = int(data.get("total", 0))
            for it in data.get("data", []) or []:
                doi = clean_and_validate_doi((it.get("externalIds") or {}).get("DOI"))
                if not doi or doi.lower() in seen or len(it.get("title") or "") < 5:
                    continue
                try:
                    papers.append(
                        AcademicPaper(
                            title=it["title"],
                            year=int(it.get("year") or 2024),
                            publication=it.get("venue") or "Semantic Scholar",
                            doi=doi,
                            link=f"https://doi.org/{doi}",
                            abstract=it.get("abstract") or "",
                            source_db="SEMANTIC",
                            authors=" and ".join(a.get("name", "") for a in (it.get("authors") or [])[:12]),
                        )
                    )
                    seen.add(doi.lower())
                except Exception:
                    continue
                if len(papers) >= max_records:
                    break
            if progress:
                progress(len(papers), min(total, max_records), "Semantic Scholar bulk page fetched")
            token = data.get("token")
            if not token:
                break
    return papers, total, "Semantic Scholar bulk API"


async def harvest_for_student(
    student: StudentAgentSpec,
    query: str,
    year_start: int,
    year_end: int,
    max_records: int = 2000,
    progress: ProgressFn = None,
) -> Tuple[List[AcademicPaper], int, str]:
    """
    Run the FULL search for one student with the selected (best) RQ query.
    Returns (papers, total_hits_reported_by_source, provenance_note).
    """
    key = student.source_key

    if key == "IEEE" and os.getenv("IEEE_API_KEY", "").strip():
        papers, total = await _harvest_ieee_official(query, year_start, year_end, max_records, progress)
        if papers:
            return papers, total, "IEEE Xplore official REST API"

    if key == "SPRINGER" and os.getenv("SPRINGER_API_KEY", "").strip():
        papers, total = await _harvest_springer_official(query, year_start, year_end, max_records, progress)
        if papers:
            return papers, total, "Springer Nature Meta API v2"

    if key == "SEMANTIC":
        papers, total, note = await _harvest_semantic(query, year_start, year_end, max_records, progress)
        if papers:
            return papers, total, note
        papers, total = await _harvest_openalex(query, year_start, year_end, None, key, max_records, progress)
        return papers, total, f"{note} unavailable (rate-limited) -> OpenAlex Boolean index (all publishers)"

    prefix = student.doi_prefix
    papers, total = await _harvest_openalex(query, year_start, year_end, prefix, key, max_records, progress)
    return papers, total, f"OpenAlex Boolean index scoped to {student.provider_label} DOI prefix {prefix}"


def parse_uploaded_bib(content: str, source_key: str) -> List[AcademicPaper]:
    """Parse a .bib exported manually from the database website (optional user upload)."""
    entries = re.split(r"@\w+\s*\{", content)[1:]
    papers: List[AcademicPaper] = []
    seen = set()

    def field(block: str, name: str) -> str:
        m = re.search(rf"\b{name}\s*=\s*\{{((?:[^{{}}]|\{{[^{{}}]*\}})*)\}}", block, re.I | re.S)
        if m:
            return re.sub(r"\s+", " ", m.group(1)).replace("{", "").replace("}", "").strip()
        m = re.search(rf'\b{name}\s*=\s*"([^"]*)"', block, re.I | re.S)
        return re.sub(r"\s+", " ", m.group(1)).strip() if m else ""

    for e in entries:
        doi = clean_and_validate_doi(field(e, "doi"))
        title = field(e, "title")
        if not doi or doi.lower() in seen or len(title) < 5:
            continue
        ym = re.search(r"(19|20)\d{2}", field(e, "year"))
        try:
            papers.append(
                AcademicPaper(
                    title=title,
                    year=int(ym.group(0)) if ym else 2024,
                    publication=field(e, "journal") or field(e, "booktitle") or "Unknown venue",
                    doi=doi,
                    link=field(e, "url") or f"https://doi.org/{doi}",
                    abstract=field(e, "abstract"),
                    source_db=source_key,
                    authors=field(e, "author"),
                )
            )
            seen.add(doi.lower())
        except Exception:
            continue
    return papers
