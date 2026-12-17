"""
Type-safe Pydantic Models & Anti-Hallucination DOI Verification Protocol.

Supports the 4-Checkpoint Iterative SLR Workflow:
- Checkpoint 1: Exploratory Search & Research Question (RQ) / Query Iterations (#1 to #5)
- Checkpoint 2: Selecting the Best RQ / Main Query
- Checkpoint 3: Full Site Search (up to 2000+ papers), Jev Screening, Antigravity Full-Text Notes & Pre-2023 Studies
- Checkpoint 4: Exporting Student `.bib` for manual Zotero import
"""

import re
from typing import Literal, Optional
from pydantic import BaseModel, Field, field_validator


DOI_REGEX = re.compile(r"^10\.\d{4,9}/[-._;()/:A-Za-z0-9]+$")


def clean_and_validate_doi(raw_doi: Optional[str]) -> Optional[str]:
    """Normalize a DOI string and verify it matches official Crossref/ISO DOI syntax."""
    if not raw_doi:
        return None
    cleaned = raw_doi.strip()
    for prefix in ("https://doi.org/", "http://doi.org/", "https://dx.doi.org/", "doi:", "DOI:"):
        if cleaned.lower().startswith(prefix.lower()):
            cleaned = cleaned[len(prefix) :].strip()
    cleaned = cleaned.rstrip(".")
    if DOI_REGEX.match(cleaned):
        return cleaned
    return None


class AcademicPaper(BaseModel):
    """Verified academic record retrieved from an external bibliographic database or BibTeX export."""

    title: str = Field(..., min_length=5)
    year: int = Field(..., ge=1990, le=2030)
    publication: str = Field(default="Academic Venue")
    doi: str = Field(..., description="Mandatory ISO DOI identifier (10.xxxx/...)")
    link: str
    abstract: str = Field(default="")
    source_db: str = Field(..., description="IEEE, ACM, SPRINGER, or SEMANTIC")
    authors: str = Field(default="")

    @field_validator("doi")
    @classmethod
    def enforce_official_doi(cls, v: str) -> str:
        validated = clean_and_validate_doi(v)
        if not validated:
            raise ValueError(
                f"Anti-Hallucination Protocol Violation: Invalid or missing official DOI '{v}'."
            )
        return validated


class JevEvaluationResult(BaseModel):
    """TypeSafe AI (Jev) evaluation output schema matching exact sample Excel labels."""

    noul: bool = Field(
        ...,
        description="True if the paper passes Universal Exclusion and Dynamic Inclusion filters.",
    )
    score: int = Field(
        ...,
        ge=2,
        le=10,
        description="Blueprint value score from 2 to 10.",
    )
    title_screening: Literal["Passed", "Excluded"]
    recommendation: Literal["Primary", "Secondary", "Exclude"]
    final_decision: Literal["Primary", "Secondary", "Exclude"]
    rationale: str = Field(
        ...,
        description="Concise engineering rationale explaining inclusion/exclusion and Blueprint score.",
    )


class FullTextAnalysisNote(BaseModel):
    """Antigravity LLM deep-reading extraction for Tab `Full text`."""

    paper: str = Field(..., description="Paper title (Authors, Year, DOI)")
    recommendation: Literal["Primary", "Secondary"]
    approach: str = Field(..., description="Rule-based vs Model-based")
    raw_data: str = Field(..., description="e.g., Head and hand 6DoF at ~75 Hz; 10 Hz logging")
    extracted_features: str = Field(
        ..., description="Autonomous features extracted from raw logs"
    )
    method: str = Field(..., description="Algorithmic/mathematical pipeline")
    validation: str = Field(..., description="Empirical test metrics, sample size, kappa/accuracy")
    relevance_to_s2: str = Field(
        ...,
        description="Architectural blueprint alignment with the selected LUNA module",
    )


class Pre2023StudyNote(BaseModel):
    """Strong pre-2023 study record for Tab `Not before 2023`."""

    year: int
    title: str
    rationale: str
    doi: str
    abstract: str


class SearchLogRecord(BaseModel):
    """Summary Tab search log entry (#1 to #5)."""

    log_id: int
    date: str
    rq_title: str = Field(default="")
    query: str
    year_filter: str
    results: int
    note: str
    is_main_query: bool = False


class ScreenedPaperRecord(BaseModel):
    """Combined record holding the verified paper, Jev evaluation, and optional Full-Text note."""

    paper: AcademicPaper
    jev: JevEvaluationResult
    full_text_note: Optional[FullTextAnalysisNote] = None
