# SDP Assistant — Automated Literature Review Pipeline

A Python automation pipeline built for Systematic Literature Reviews (SLRs) integrating **Zotero**, multi-source academic harvesters, AI agent screening, DOI verification, and structured reporting with human-in-the-loop checkpoints.

## Key Features
- **Multi-Source Harvesting & DOI Verification:** Cross-checks bibliographic metadata across IEEE Xplore, ACM, SpringerLink, Semantic Scholar, and Crossref.
- **AI-Assisted Multi-Phase Screening:** Supports structured PICO / PRISMA 2020 screening workflows with human-in-the-loop review gates (`core/jev_engine.py`, `core/antigravity_llm.py`).
- **Zotero Synchronization:** Automated reference import and library management via `pyzotero` (`core/zotero_sync.py`).
- **Export & Reporting:** Generates clean BibTeX (`.bib`), Excel registers (`.xlsx`), and Word reports (`.docx`) through a Streamlit interface (`app.py`).

## Project Structure
```text
sdp-assistant/
├── app.py                  # Streamlit UI entry point
├── core/
│   ├── harvesters.py       # Academic API & DOI harvesters
│   ├── jev_engine.py       # Multi-phase screening engine
│   ├── antigravity_llm.py  # AI synthesis & agent orchestration
│   ├── zotero_sync.py      # Zotero library sync
│   ├── bib_export.py       # BibTeX exporter
│   ├── excel_builder.py    # SLR Excel register generator
│   ├── report_builder.py   # DOCX report generator
│   ├── pipeline.py         # End-to-end pipeline orchestration
│   ├── models.py           # Pydantic schemas
│   └── config.py           # Configuration loader
├── .env.example            # Environment variable template
└── requirements.txt
```

## Quick Start
```bash
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env  # Add your API keys
streamlit run app.py
```
