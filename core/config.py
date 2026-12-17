"""
LUNA Architecture Modules (S1–S20 from Architecture Diagram) & Dynamic Filtering Dictionary.

Defines the LUNA Architectural Stages across all 3 Tiers:
- Tier 1 (Session Ingest & Assessment): S1 Session Store, S2 Feature Extraction, S3 Scoring Engine, S4 Mastery Tracker, S5 Calibration
- Tier 2 (Learner Model, Adaptation & Delivery): S6 Hint Policy, S7 Weakness Predictor, S8 Persona Encoder, S9 Curriculum Planner, S10 Runtime Hint Agent, S11 Debrief Agent, S12 Voice Gateway, S13 Guardian, S14 Report Generator
- Tier 3 (Scenario Studio & Operations): S15 Scenario Compiler, S16 Player Agent, S17 Scenario Critic, S18 Synthetic Bootstrap, S19 Training Orchestrator, S20 Institutional Analytics
"""

from dataclasses import dataclass, field
from typing import Dict, List


@dataclass
class QueryIterationTemplate:
    log_id: int
    rq_title: str
    query: str
    year_filter: str
    estimated_scope: str
    rationale_note: str
    is_recommended_main: bool = False


@dataclass(frozen=True)
class ModuleConfig:
    code: str
    name: str
    tier: str
    folder_name: str
    description: str
    boolean_query: str
    semantic_query: str
    inclusion_keywords: List[str]
    blueprint_focus: str
    query_iterations: List[QueryIterationTemplate] = field(default_factory=list)


UNIVERSAL_EXCLUSION_KEYWORDS: List[str] = [
    "shader",
    "polygon rendering",
    "ray tracing",
    "mesh optimization",
    "stock market",
    "financial trading",
    "cryptocurrency",
    "surgical suture",
    "laparoscopic",
    "dental",
    "cosplay",
    "piano performance",
    "tetris",
]

UNIVERSAL_EXCLUSION_RULE: str = (
    "UNIVERSAL EXCLUSION (Noul = False): Strictly reject papers that (1) focus purely on "
    "3D graphics/rendering/VR hardware/game-engine shader development without behavioral "
    "assessment, OR (2) belong to non-crisis/non-safety domains such as finance/stock trading, "
    "clinical surgery/medicine, entertainment, or music, OR (3) focus only on system design/usability "
    "questionnaires without trainee behavioral performance measurement."
)

SCORING_BLUEPRINT_CRITERIA: str = (
    "BLUEPRINT SCORING (2-10): Since a software engineering team will implement LUNA as a "
    "game-engine-decoupled AI Evaluation Layer hosted on Modal (serverless), score papers on:\n"
    "1) Quantitative empirical proof of training/assessment effectiveness (+3 pts)\n"
    "2) Game-engine-agnostic (decoupled API / telemetry stream) modular design (+3 pts)\n"
    "3) Suitability for serverless (Modal) event-driven, low-latency execution (+2 pts)\n"
    "Base score starts at 2."
)


def _build_iterations(
    code: str,
    name: str,
    narrow_q: str,
    broad_q: str,
    mid_q: str,
    main_q: str,
    narrow_note: str,
    broad_note: str,
    mid_note: str,
    main_note: str,
) -> List[QueryIterationTemplate]:
    return [
        QueryIterationTemplate(
            log_id=1,
            rq_title=f"RQ1 (Narrow - Strict All-Block Intersection for {code} {name})",
            query=narrow_q,
            year_filter="2000–2026",
            estimated_scope="Narrow (~15-35 hits)",
            rationale_note=narrow_note,
            is_recommended_main=False,
        ),
        QueryIterationTemplate(
            log_id=2,
            rq_title=f"RQ2 (Broad - Unconstrained Domain & Behavior Terms for {code})",
            query=broad_q,
            year_filter="2000–2026",
            estimated_scope="Too Broad (~700-950 hits)",
            rationale_note=broad_note,
            is_recommended_main=False,
        ),
        QueryIterationTemplate(
            log_id=3,
            rq_title=f"RQ3 (Refined PICO - Behavioral & Assessment Phrases for {code})",
            query=mid_q,
            year_filter="2015–2026",
            estimated_scope="Moderate (~220-430 hits)",
            rationale_note=mid_note,
            is_recommended_main=False,
        ),
        QueryIterationTemplate(
            log_id=4,
            rq_title=f"RQ4 (Focused Competency & Telemetry Scope for {code}, 2015–2026)",
            query=main_q,
            year_filter="2015–2026",
            estimated_scope="Balanced (~180-260 hits)",
            rationale_note="Reasonable PICO balance; captures both rule-based and model-based studies.",
            is_recommended_main=False,
        ),
        QueryIterationTemplate(
            log_id=5,
            rq_title=f"RQ5 [RECOMMENDED MAIN QUERY] — {code} {name} (2023–2026 Kick-Off Window)",
            query=main_q,
            year_filter="2023–2026",
            estimated_scope="Optimal Target (~120-180 hits)",
            rationale_note=main_note,
            is_recommended_main=True,
        ),
    ]


LUNA_MODULES: Dict[str, ModuleConfig] = {
    "S2: Feature Extraction": ModuleConfig(
        code="S2",
        name="Feature Extraction",
        tier="Tier 1 — Session Ingest & Assessment",
        folder_name="Final_S2_Feature_Extraction",
        description=(
            "Autonomous extraction of meaningful behavioral, kinematic (6DoF), gaze/frustum, "
            "survival/hesitation, and DAG trajectory features from raw S1 simulation events."
        ),
        boolean_query=(
            '("virtual reality" OR immersive OR "extended reality" OR "mixed reality" OR "serious game*") '
            'AND (emergency OR disaster OR evacuation OR fire OR earthquake OR "safety training") '
            'AND ("performance assessment" OR "skill assessment" OR "trainee assessment" OR "competenc* assessment" '
            'OR "performance metric*" OR "feature extraction" OR "learning analytics" OR "stealth assessment" '
            'OR "situational awareness" OR "behavio* analysis" OR "user behavio*" OR "trainee performance")'
        ),
        semantic_query="virtual reality emergency evacuation telemetry feature extraction eye tracking trajectory hesitation assessment",
        inclusion_keywords=[
            "feature",
            "telemetry",
            "gaze",
            "eye tracking",
            "eye-tracking",
            "trajectory",
            "6dof",
            "hesitation",
            "fixation",
            "dwell",
            "kinematic",
            "raycast",
            "frustum",
            "motion",
            "metric",
            "log",
            "assessment",
            "behavior",
            "behaviour",
        ],
        blueprint_focus=(
            "Directly addresses the S2 problem (extracting behavioural features from telemetry, "
            "gaze or motion at 10-90 Hz and assessing trainee performance) or offers an implementable "
            "rule-based / model-based pipeline (survival + CoDa, error-taxonomy tagger, optimal-path comparator)."
        ),
        query_iterations=_build_iterations(
            code="S2",
            name="Feature Extraction",
            narrow_q=(
                '("virtual reality" OR immersive OR "extended reality" OR "mixed reality" OR "serious game*") '
                'AND (emergency OR disaster OR evacuation OR fire OR earthquake OR "safety training") '
                'AND (telemetry OR "eye tracking" OR gaze OR "head movement" OR "interaction data" OR "event log*" OR "behavio* data") '
                'AND (assess* OR "performance metric*" OR "feature extraction" OR "learning analytics" OR "stealth assessment" OR "situational awareness")'
            ),
            broad_q=(
                '("virtual reality" OR immersive OR "extended reality" OR "mixed reality" OR "serious game*") '
                'AND (emergency OR disaster OR evacuation OR fire OR earthquake OR "safety training") '
                'AND (assess* OR "performance metric*" OR "feature extraction" OR "learning analytics" OR "stealth assessment" OR "situational awareness" OR behavio*)'
            ),
            mid_q=(
                '("virtual reality" OR immersive OR "extended reality" OR "mixed reality" OR "serious game*") '
                'AND (emergency OR disaster OR evacuation OR fire OR earthquake OR "safety training") '
                'AND (assess* OR "performance metric*" OR "feature extraction" OR "learning analytics" OR "stealth assessment" OR "situational awareness" OR "behavio* analysis" OR "user behavio*" OR "trainee performance")'
            ),
            main_q=(
                '("virtual reality" OR immersive OR "extended reality" OR "mixed reality" OR "serious game*") '
                'AND (emergency OR disaster OR evacuation OR fire OR earthquake OR "safety training") '
                'AND ("performance assessment" OR "skill assessment" OR "trainee assessment" OR "competenc* assessment" '
                'OR "performance metric*" OR "feature extraction" OR "learning analytics" OR "stealth assessment" '
                'OR "situational awareness" OR "behavio* analysis" OR "user behavio*" OR "trainee performance")'
            ),
            narrow_note="Too narrow: data block (B3) too restrictive; misses trajectory and graph-based papers.",
            broad_note="Too broad: standalone behavio* matches almost everything including crowd math and medical VR.",
            mid_note="Still broad: standalone assess* also matches building risk/damage assessment.",
            main_note="MAIN QUERY. Year range 2023–2026 per kick-off meeting. Captures telemetry, gaze, and competency extraction.",
        ),
    ),
    "S3: Scoring Engine": ModuleConfig(
        code="S3",
        name="Scoring Engine",
        tier="Tier 1 — Session Ingest & Assessment",
        folder_name="Final_S3_Scoring_Engine",
        description=(
            "Rule-based & multi-criteria stealth assessment engine consuming S2 features + weights "
            "to output structured skill outcome sequences."
        ),
        boolean_query=(
            '("virtual reality" OR immersive OR "serious game*") '
            'AND (emergency OR evacuation OR fire OR disaster OR "safety training") '
            'AND ("stealth assessment" OR "automated scoring" OR "rubric" OR "competency model" '
            'OR "performance evaluation" OR "graph" OR "optimal path" OR "skill assessment")'
        ),
        semantic_query="virtual reality emergency training stealth assessment automated scoring engine rubric graph evaluation",
        inclusion_keywords=[
            "score",
            "scoring",
            "assessment",
            "evaluation",
            "rubric",
            "graph",
            "shortest path",
            "competency",
            "metric",
            "penalty",
            "weight",
            "regret",
            "rule-based",
        ],
        blueprint_focus=(
            "Decoupled mathematical or rule-based scoring pipelines (DAG path diffing, Evidence-Centered "
            "Design, NFPA/IAAI compliance rubrics, weighted SOP scoring) that compute skill outcomes from S2 features."
        ),
        query_iterations=_build_iterations(
            code="S3",
            name="Scoring Engine",
            narrow_q='("virtual reality") AND ("emergency" OR "evacuation") AND ("stealth assessment") AND ("automated scoring" OR "rubric")',
            broad_q='("virtual reality" OR "simulation") AND ("emergency" OR "safety") AND ("score" OR "evaluation" OR "assessment")',
            mid_q='("virtual reality" OR immersive) AND (emergency OR evacuation OR "safety training") AND ("automated scoring" OR "performance evaluation" OR "stealth assessment")',
            main_q=(
                '("virtual reality" OR immersive OR "serious game*") '
                'AND (emergency OR evacuation OR fire OR disaster OR "safety training") '
                'AND ("stealth assessment" OR "automated scoring" OR "rubric" OR "competency model" '
                'OR "performance evaluation" OR "graph" OR "optimal path" OR "skill assessment")'
            ),
            narrow_note="Too narrow: restricts strictly to the literal phrase 'stealth assessment'.",
            broad_note="Too broad: generic 'score' pulls in SUS usability scores and questionnaire studies.",
            mid_note="Moderate scope: misses graph-based path comparators and competency rubrics.",
            main_note="MAIN QUERY. Year range 2023–2026 per kick-off meeting. Captures rubric, graph, and stealth scoring engines.",
        ),
    ),
    "S4 & S5: Mastery Tracker & Calibration": ModuleConfig(
        code="S4_S5",
        name="Mastery Tracker & Calibration",
        tier="Tier 1 — Session Ingest & Assessment",
        folder_name="Final_S4_S5_Mastery_Calibration",
        description=(
            "Longitudinal Bayesian Knowledge Tracing (BKT + DKT) mastery tracking (S4) and "
            "Item Response Theory (2PL IRT / GRM) scenario difficulty calibration (S5)."
        ),
        boolean_query=(
            '("virtual reality" OR immersive OR "serious game*" OR simulation) '
            'AND (training OR emergency OR safety OR education) '
            'AND ("knowledge tracing" OR "Bayesian" OR "skill mastery" OR "item response theory" '
            'OR "IRT" OR "competency tracking" OR "longitudinal assessment")'
        ),
        semantic_query="virtual reality training Bayesian knowledge tracing skill mastery item response theory calibration",
        inclusion_keywords=[
            "mastery",
            "bayesian",
            "bkt",
            "knowledge tracing",
            "irt",
            "item response",
            "calibration",
            "longitudinal",
            "retention",
            "skill",
            "probability",
            "latent",
        ],
        blueprint_focus=(
            "Probabilistic skill tracking (BKT/DKT) and psychometric item calibration (2PL IRT) "
            "operating over discrete skill outcome sequences."
        ),
        query_iterations=_build_iterations(
            code="S4_S5",
            name="Mastery Tracker & Calibration",
            narrow_q='("virtual reality") AND ("emergency") AND ("Bayesian Knowledge Tracing" OR "Item Response Theory")',
            broad_q='("virtual reality" OR simulation) AND (training) AND (mastery OR learning OR skill)',
            mid_q='("virtual reality" OR simulation) AND (safety OR emergency OR training) AND ("Bayesian" OR "mastery" OR "calibration")',
            main_q=(
                '("virtual reality" OR immersive OR "serious game*" OR simulation) '
                'AND (training OR emergency OR safety OR education) '
                'AND ("knowledge tracing" OR "Bayesian" OR "skill mastery" OR "item response theory" '
                'OR "IRT" OR "competency tracking" OR "longitudinal assessment")'
            ),
            narrow_note="Too narrow: very few VR fire papers explicitly use both BKT and emergency in title.",
            broad_note="Too broad: matches general VR learning curve questionnaires.",
            mid_note="Moderate: good coverage of probabilistic skill modeling.",
            main_note="MAIN QUERY. Year range 2023–2026 per kick-off meeting. Captures BKT, DKT, and IRT calibration.",
        ),
    ),
    "S6 & S10: Hint Policy & Runtime Hint Agent": ModuleConfig(
        code="S10",
        name="Runtime Hint Agent & Hint Policy",
        tier="Tier 2 — Learner Model, Adaptation & Delivery",
        folder_name="Final_S10_Runtime_Hint_Agent",
        description=(
            "Online during-session scaffolding: S6 Hint Policy (rules over hesitation + persona) and "
            "S10 Runtime Hint Agent (constrained LLM / low-latency intervention every 2-5s)."
        ),
        boolean_query=(
            '("virtual reality" OR immersive OR "extended reality" OR "serious game*") '
            'AND (emergency OR evacuation OR fire OR disaster OR "safety training") '
            'AND ("adaptive hint*" OR scaffolding OR "real-time intervention" OR "intelligent tutoring" '
            'OR "wayfinding" OR "dynamic guidance" OR "adaptive feedback")'
        ),
        semantic_query="virtual reality emergency safety training adaptive hints scaffolding real-time intervention wayfinding guidance",
        inclusion_keywords=[
            "hint",
            "scaffolding",
            "intervention",
            "real-time",
            "adaptive",
            "feedback",
            "tutor",
            "guidance",
            "wayfinding",
            "trigger",
            "prompt",
            "assistance",
            "alert",
        ],
        blueprint_focus=(
            "Low-latency (2-5s) online hint trigger policies and constrained LLM/rule-based scaffolding "
            "that intervene when trainee hesitation or off-route behavior is detected."
        ),
        query_iterations=_build_iterations(
            code="S10",
            name="Runtime Hint Agent",
            narrow_q='("virtual reality") AND ("fire evacuation") AND ("adaptive hint" OR "scaffolding") AND ("real-time")',
            broad_q='("virtual reality" OR immersive) AND (emergency OR evacuation) AND (feedback OR guidance OR navigation)',
            mid_q='("virtual reality" OR immersive) AND (emergency OR evacuation OR "safety training") AND (scaffolding OR "real-time feedback" OR "wayfinding" OR "tutoring")',
            main_q=(
                '("virtual reality" OR immersive OR "extended reality" OR "serious game*") '
                'AND (emergency OR evacuation OR fire OR disaster OR "safety training") '
                'AND ("adaptive hint*" OR scaffolding OR "real-time intervention" OR "intelligent tutoring" '
                'OR "wayfinding" OR "dynamic guidance" OR "adaptive feedback")'
            ),
            narrow_note="Too narrow: misses dynamic wayfinding and real-time instruction systems.",
            broad_note="Too broad: pulls in static signage and passive arrow studies.",
            mid_note="Moderate: captures interactive wayfinding and feedback.",
            main_note="MAIN QUERY. Year range 2023–2026 per kick-off meeting. Captures online hint policies and adaptive guidance.",
        ),
    ),
    "S7, S8 & S9: Persona, Weakness & Curriculum Planner": ModuleConfig(
        code="S9",
        name="Curriculum Planner & Learner Model",
        tier="Tier 2 — Learner Model, Adaptation & Delivery",
        folder_name="Final_S9_Curriculum_Planner",
        description=(
            "S7 Weakness Predictor (hybrid ML), S8 Persona Encoder (GMM + PCA over hazard + gaze), "
            "and S9 Curriculum Planner (outer-loop mastery + ZPD next-scenario selection)."
        ),
        boolean_query=(
            '("virtual reality" OR immersive OR "extended reality" OR "serious game*") '
            'AND (emergency OR disaster OR evacuation OR fire OR "safety training") '
            'AND ("curriculum" OR "dynamic difficulty" OR "personalized training" OR "adaptive scenario*" '
            'OR "learner model*" OR "user profiling" OR "clustering" OR "reinforcement learning")'
        ),
        semantic_query="virtual reality safety emergency training curriculum planning dynamic difficulty adaptation learner persona clustering",
        inclusion_keywords=[
            "curriculum",
            "difficulty",
            "adaptation",
            "adaptive",
            "personalized",
            "scenario",
            "progression",
            "persona",
            "cluster",
            "profile",
            "weakness",
            "reinforcement",
        ],
        blueprint_focus=(
            "Trainee behavioral persona clustering (GMM/PCA), weakness prediction, and outer-loop "
            "curriculum/scenario difficulty adaptation across training sessions."
        ),
        query_iterations=_build_iterations(
            code="S9",
            name="Curriculum Planner",
            narrow_q='("virtual reality") AND ("safety training" OR "emergency") AND ("curriculum learning" OR "dynamic difficulty adjustment")',
            broad_q='("virtual reality" OR simulation) AND (emergency OR safety) AND (adaptive OR personalized OR difficulty)',
            mid_q='("virtual reality" OR immersive) AND (emergency OR "safety training") AND ("adaptive scenario" OR "dynamic difficulty" OR "personalized" OR "clustering")',
            main_q=(
                '("virtual reality" OR immersive OR "extended reality" OR "serious game*") '
                'AND (emergency OR disaster OR evacuation OR fire OR "safety training") '
                'AND ("curriculum" OR "dynamic difficulty" OR "personalized training" OR "adaptive scenario*" '
                'OR "learner model*" OR "user profiling" OR "clustering" OR "reinforcement learning")'
            ),
            narrow_note="Too narrow: misses adaptive XR scenario controllers and trainee profiling.",
            broad_note="Too broad: matches hardware adaptive rendering/frame-rate papers.",
            mid_note="Moderate: good balance of scenario adaptation and profiling.",
            main_note="MAIN QUERY. Year range 2023–2026 per kick-off meeting. Captures S7/S8/S9 learner modeling and curriculum planning.",
        ),
    ),
    "S11, S13 & S14: Debrief Agent, Guardian & Report Generator": ModuleConfig(
        code="S11",
        name="Debrief Agent & Guardian",
        tier="Tier 2 — Learner Model, Adaptation & Delivery",
        folder_name="Final_S11_Debrief_Agent",
        description=(
            "Scenario-end (30-60s) LangGraph Debrief Agent (S11) consuming timeline + scores, "
            "verified by S13 Guardian (NLI + schema check) and formatted by S14 Report Generator."
        ),
        boolean_query=(
            '("virtual reality" OR immersive OR "extended reality" OR simulation) '
            'AND (emergency OR disaster OR evacuation OR firefighting OR "safety training") '
            'AND (debrief* OR "after action review" OR "automated feedback" OR "large language model*" '
            'OR "LLM" OR "summarization" OR "explainable" OR "post-training analysis")'
        ),
        semantic_query="virtual reality emergency firefighting training automated debriefing after action review LLM feedback summarization",
        inclusion_keywords=[
            "debrief",
            "debriefing",
            "after-action",
            "after action",
            "review",
            "feedback",
            "explanation",
            "summary",
            "summarization",
            "report",
            "llm",
            "language model",
        ],
        blueprint_focus=(
            "Automated post-simulation debriefing (AAR), timeline summarization, and NLI/schema-guarded "
            "LLM feedback generation without hallucination."
        ),
        query_iterations=_build_iterations(
            code="S11",
            name="Debrief Agent",
            narrow_q='("virtual reality") AND ("emergency" OR "firefighting") AND ("after action review" OR "automated debriefing") AND ("LLM" OR "AI")',
            broad_q='("virtual reality" OR simulation) AND (emergency OR safety) AND (feedback OR review OR report)',
            mid_q='("virtual reality" OR immersive) AND (emergency OR firefighting OR "safety training") AND (debrief* OR "after action review" OR "automated feedback")',
            main_q=(
                '("virtual reality" OR immersive OR "extended reality" OR simulation) '
                'AND (emergency OR disaster OR evacuation OR firefighting OR "safety training") '
                'AND (debrief* OR "after action review" OR "automated feedback" OR "large language model*" '
                'OR "LLM" OR "summarization" OR "explainable" OR "post-training analysis")'
            ),
            narrow_note="Too narrow: misses non-LLM automated debriefing and action summarization frameworks.",
            broad_note="Too broad: matches general post-experiment survey reports.",
            mid_note="Moderate: captures mission-critical debriefing frameworks.",
            main_note="MAIN QUERY. Year range 2023–2026 per kick-off meeting. Captures S11/S13/S14 automated debriefing and LLM synthesis.",
        ),
    ),
    "S15–S18: Scenario Studio (Compiler, Player Agent, Critic)": ModuleConfig(
        code="S15",
        name="Scenario Studio & DAG Compiler",
        tier="Tier 3 — Scenario Studio & Operations",
        folder_name="Final_S15_Scenario_Studio",
        description=(
            "Offline authoring pipeline: S15 Scenario Compiler (authored spec -> DAG), "
            "S16 Player Agent (hierarchical RL playtester), S17 Scenario Critic (solvability), "
            "and S18 Synthetic Bootstrap."
        ),
        boolean_query=(
            '("virtual reality" OR immersive OR "serious game*" OR simulation) '
            'AND (emergency OR evacuation OR disaster OR "safety training") '
            'AND ("scenario generation" OR "procedural generation" OR "authoring tool*" '
            'OR "directed acyclic graph" OR "playtesting" OR "reinforcement learning agent" OR "synthetic data")'
        ),
        semantic_query="virtual reality safety emergency training scenario authoring procedural generation DAG playtesting RL agent",
        inclusion_keywords=[
            "authoring",
            "scenario generation",
            "compiler",
            "graph",
            "dag",
            "playtest",
            "synthetic",
            "agent",
            "reinforcement",
            "simulation",
            "branching",
        ],
        blueprint_focus=(
            "Constrained LLM scenario compilation into Directed Acyclic Graphs (DAGs), automated RL playtesting "
            "for solvability verification, and synthetic trajectory bootstrapping."
        ),
        query_iterations=_build_iterations(
            code="S15",
            name="Scenario Studio",
            narrow_q='("virtual reality") AND ("safety training") AND ("scenario generation" OR "authoring") AND ("graph" OR "LLM")',
            broad_q='("virtual reality" OR simulation) AND (emergency OR training) AND (scenario OR design OR generation)',
            mid_q='("virtual reality" OR "serious game*") AND (emergency OR "safety training") AND ("scenario generation" OR "authoring tool" OR "reinforcement learning")',
            main_q=(
                '("virtual reality" OR immersive OR "serious game*" OR simulation) '
                'AND (emergency OR evacuation OR disaster OR "safety training") '
                'AND ("scenario generation" OR "procedural generation" OR "authoring tool*" '
                'OR "directed acyclic graph" OR "playtesting" OR "reinforcement learning agent" OR "synthetic data")'
            ),
            narrow_note="Too narrow: misses graph-based evacuation layout and RL agent playtesting papers.",
            broad_note="Too broad: matches manual 3D modeling papers.",
            mid_note="Moderate: captures authoring tools and RL simulation agents.",
            main_note="MAIN QUERY. Year range 2023–2026 per kick-off meeting. Captures S15-S18 Scenario Studio & DAG verification.",
        ),
    ),
}


@dataclass
class StudentAgentSpec:
    student_id: int
    code_name: str
    role_title: str
    source_key: str
    provider_label: str
    doi_prefix: str
    excel_filename: str
    bib_export_filename: str
    bib_fallback_files: List[str] = field(default_factory=list)


STUDENT_SPECS: List[StudentAgentSpec] = [
    StudentAgentSpec(
        student_id=1,
        code_name="Student 1",
        role_title="IEEE Xplore Specialist",
        source_key="IEEE",
        provider_label="IEEE Xplore",
        doi_prefix="10.1109",
        excel_filename="Student1_IEEE_Log.xlsx",
        bib_export_filename="Student1_IEEE_Selected_RQ.bib",
        bib_fallback_files=["IEEE_S2_Zotero_Export.bib", "Identification.bib"],
    ),
    StudentAgentSpec(
        student_id=2,
        code_name="Student 2",
        role_title="ACM Digital Library Specialist",
        source_key="ACM",
        provider_label="ACM Digital Library (Crossref)",
        doi_prefix="10.1145",
        excel_filename="Student2_ACM_Log.xlsx",
        bib_export_filename="Student2_ACM_Selected_RQ.bib",
        bib_fallback_files=["ACM_S2_Zotero_Export.bib", "Identification.bib"],
    ),
    StudentAgentSpec(
        student_id=3,
        code_name="Student 3",
        role_title="SpringerLink Specialist",
        source_key="SPRINGER",
        provider_label="SpringerLink / Springer Nature",
        doi_prefix="10.1007",
        excel_filename="Student3_Springer_Log.xlsx",
        bib_export_filename="Student3_Springer_Selected_RQ.bib",
        bib_fallback_files=[
            "SpringerLink_S2_Zotero_Export.bib",
            "SpringerLink_Query1_Zotero_Export.bib",
            "SpringerLink_Query2_Zotero_Export.bib",
            "SpringerNature_Query3_Zotero_Export.bib",
        ],
    ),
    StudentAgentSpec(
        student_id=4,
        code_name="Student 4",
        role_title="Semantic Scholar & ScienceDirect Specialist",
        source_key="SEMANTIC",
        provider_label="Semantic Scholar / ScienceDirect",
        doi_prefix="10.1016",
        excel_filename="Student4_Semantic_Log.xlsx",
        bib_export_filename="Student4_Semantic_Selected_RQ.bib",
        bib_fallback_files=[
            "ScienceDirect_2020_2026_Zotero_Export.bib",
            "ScienceDirect_S2_Zotero_Export.bib",
            "Identification.bib",
        ],
    ),
]
