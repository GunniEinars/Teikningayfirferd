"""Phase 5D — repeatable analysis-quality qualification harness.

This is a small, rigorous, **offline** harness that measures how well the
deterministic (Phase 1–3) analysis recovers a frozen set of synthetic drawings
whose discrepancies are defined by an independent ground truth that is *never*
given to any model.

It is deliberately conservative:

* It runs only the production deterministic pipeline
  (:class:`~bim_engine.indexing.IndexingController` +
  :class:`~bim_engine.detection.DetectionController`). It never calls a model.
* Ground-truth answers live in this module, not in the fixtures, and are used
  only for scoring. Nothing here is transmitted anywhere.
* Capabilities the deterministic engine does not implement (dimensions, unit
  equivalence, datum comparison) are scored as **honest abstention / incomplete
  coverage** instead of being reported as success.
* A model-assisted (DeepSeek) run is a *separate, explicitly bounded* mode. It is
  never launched here; :func:`model_assisted_plan` documents what an approved run
  would require. Do not treat the synthetic numbers as general real-world
  engineering accuracy.

The harness deliberately does **not** fabricate time savings.
"""

from __future__ import annotations

import tempfile
import time
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path

from .config import Config
from .constants import CONF_POSSIBLE, CONF_STRONG, CONF_VERIFIED, SEV_INQUIRY, SEV_WARNING
from .detection import DetectionController
from .extraction import PdfInfo, TextBlock, TextLine, TextSpan
from .findings_store import FindingsStore
from .identity import page_uid as make_page_uid
from .index_store import IndexStore
from .indexing import IndexingController
from .storage import Database

QUALIFICATION_TYPE = "bim_review_engine.analysis_qualification"
QUALIFICATION_VERSION = "1.1.0"

# The capability areas the qualification is designed to cover. Phase 5E expands
# the Phase 5D set to name the areas the mission evaluates explicitly (identity
# accuracy, reference/relationship detection, contradiction detection, comparable
# pairs, unsupported model claims) while keeping the original areas.
CAPABILITIES = (
    "drawing_number_extraction",
    "title_block_metadata_extraction",
    "drawing_identity_accuracy",
    "reference_and_relationship_detection",
    "plan_to_section_relationship",
    "dimension_extraction",
    "dimensional_contradiction",
    "equivalent_unit_values",
    "incompatible_datum_comparison",
    "comparable_pair_classification",
    "contradiction_detection",
    "legitimate_repeated_identifiers",
    "clean_drawings",
    "false_positives_and_missed",
    "evidence_location_correctness",
    "unsupported_ai_claims",
    "honest_abstention_and_coverage",
)

# Capabilities the deterministic engine does not implement; scored as abstention.
# They can only be measured with the bounded, separately-authorized model path.
DETERMINISTIC_GAPS = (
    "dimension_extraction",
    "equivalent_unit_values",
    "incompatible_datum_comparison",
    "comparable_pair_classification",
    "unsupported_ai_claims",
)

# Capabilities that require the visual (DeepSeek) path to be *evaluated at all*.
# The deterministic harness still records them as honest abstentions rather than
# claiming success.
MODEL_ONLY_CAPABILITIES = (
    "dimension_extraction",
    "equivalent_unit_values",
    "incompatible_datum_comparison",
    "comparable_pair_classification",
    "unsupported_ai_claims",
)

# Capabilities with no dedicated planted-contradiction fixture (measured
# indirectly through the global metrics / identity checks).
DERIVED_CAPABILITIES = (
    "plan_to_section_relationship",
    "dimensional_contradiction",
    "legitimate_repeated_identifiers",
    "clean_drawings",
    "false_positives_and_missed",
    "evidence_location_correctness",
    "honest_abstention_and_coverage",
)


# ---------------------------------------------------------------------------
# Frozen fixture builders (span/page specs; no ground truth here)
# ---------------------------------------------------------------------------


def _span(text, x0, y0, x1, y1, size=10.0, *, block_no=0, line_no=0, span_no=0, font="Arial"):
    return {"text": text, "x0": float(x0), "y0": float(y0), "x1": float(x1), "y1": float(y1),
            "size": float(size), "font": font, "block_no": int(block_no),
            "line_no": int(line_no), "span_no": int(span_no)}


def _title_block(number, *, project="DEMO21", project_number="77031", discipline="90200",
                 scale="1:50", company="Sýnishönnuður", issue="T01", dtype="Burðarvirki",
                 title="Teikning", category="Grunnmynd", x0=2043.8, y0=1180.0):
    spans: list[dict] = []
    lines = 0

    def add(text, x, y, size=8.0, sp=0):
        nonlocal lines
        spans.append(_span(text, x, y, x + 8 * len(text), y + size + 2, size,
                           block_no=1, line_no=lines, span_no=sp))
        lines += 1

    add("Verkefni:", x0, y0, 8.0); add(project, x0, y0 + 12, 12.0)
    add("Verknúmer:", x0, y0 + 24, 8.0); add(project_number, x0, y0 + 36, 12.0)
    add("Fyrirtæki:", x0, y0 + 60, 8.0); add(company, x0, y0 + 72, 12.0)
    add("Fagsvið/AD:", x0 + 120, y0 + 60, 8.0); add(discipline, x0 + 120, y0 + 72, 12.0)
    add("Mælikvarði@A1:", x0 + 220, y0 + 60, 8.0); add(scale, x0 + 220, y0 + 72, 12.0)
    add("Tegund teikningar:", x0, y0 + 100, 8.0)
    # The drawing-type value slot carries three visual lines: type, title, category.
    # ``build_identity`` reads them in that order, so a non-empty line is required
    # for the category to be recognised.
    add(dtype, x0, y0 + 112, 12.0)
    add(title or "Teikning", x0, y0 + 126, 12.0)
    add(category or "Grunnmynd", x0, y0 + 140, 12.0)
    add("Nr. teikningar:", x0, y0 + 170, 8.0)
    add(number, x0, y0 + 182, 12.0)
    add("Útgáfa:", x0 + 220, y0 + 200, 8.0)
    add(issue, x0 + 220, y0 + 212, 12.0)
    return spans


def _callout(target, marker_label, *, marker_x=980.0, marker_y=540.0, block_no=2):
    return [
        _span(marker_label, marker_x, marker_y, marker_x + 20, marker_y + 15, 13.2,
              block_no=block_no, line_no=0, span_no=0),
        _span(target, marker_x - 58, marker_y + 23, marker_x + 130, marker_y + 34, 9.4,
              block_no=block_no, line_no=1, span_no=0),
    ]


def _section_glyph(x, y, label="SNIÐ", *, block_no=90):
    """A SNIÐ/SECTION view glyph, proving a callout is a section marker."""
    return [
        _span(label, x - 30, y - 4, x + 5, y + 11, 13.2, block_no=block_no, line_no=0, span_no=0),
    ]


def _section_callout(target, marker_label, *, marker_x=980.0, marker_y=540.0, block_no=2):
    """A section callout carrying a real section glyph next to its target."""
    return _callout(target, marker_label, marker_x=marker_x, marker_y=marker_y,
                    block_no=block_no) + _section_glyph(
        marker_x + 30, marker_y, block_no=block_no + 50)



def _page(rel_path, number, extra=None, **tb):
    spans = _title_block(number, **tb)
    if extra:
        spans = spans + extra
    return {"rel_path": rel_path, "spans": spans}


# ---------------------------------------------------------------------------
# Ground truth + cases
# ---------------------------------------------------------------------------


@dataclass
class ExpectedFinding:
    rule_id: str
    identifiers: list[str] = field(default_factory=list)


@dataclass
class Case:
    case_id: str
    capability: str
    description: str
    pages: list[dict]
    expected: list[ExpectedFinding] = field(default_factory=list)
    expect_identity: list[tuple[str, str]] = field(default_factory=list)  # (rel_path, identifier)
    expect_fields: dict = field(default_factory=dict)
    expect_clean: bool = False
    expect_abstain: bool = False
    note: str = ""


A41 = "77031-TC-902-20000-1-00-A41"
A42 = "77031-TC-902-20000-1-00-A42"
A99 = "77031-TC-902-20000-1-00-A99"
ZZ1 = "77031-TC-902-20000-3-ZZ-001"
ZZ2 = "77031-TC-902-20000-3-ZZ-002"

# Phase 5E expansion: multiple drawing styles / series and deliberately varied
# complexity. All identifiers are synthetic and belong to no real project.
PLAN = "77031-TC-902-20000-1-10-A41"       # structural plan (Grunnmynd)
PLAN2 = "77031-TC-902-20000-1-10-A42"      # structural plan (Grunnmynd)
PLANX = "77031-TC-902-20000-1-10-B53"      # another plan
DET = "77031-TC-902-20100-3-10-001"        # detail sheet (Snið, deili)
ODD_ARITY = "77031-TC-902-20000-A41"       # six-part identifier (off-convention)
MISSING = "77031-TC-902-20000-3-ZZ-099"    # same series, absent from the set
MALFORMED = "77031-TC-902-20000-A99"       # truncated (six-part) identifier
FOREIGN = "99999-TC-902-20000-1-00-A41"    # external project number


def fixture_cases() -> list[Case]:
    """The frozen corpus. Ground truth is declared here, never in the drawings."""
    return [
        Case(
            case_id="c1_drawing_number",
            capability="drawing_number_extraction",
            description="A single clean sheet; the drawing number must be read from the title block.",
            pages=[_page(f"{A41}.pdf", A41)],
            expect_identity=[(f"{A41}.pdf", A41)],
        ),
        Case(
            case_id="c2_titleblock_metadata",
            capability="title_block_metadata_extraction",
            description="Title-block metadata (project, number, discipline, scale) must be extracted.",
            pages=[_page(f"{A41}.pdf", A41, project="DEMO21", project_number="77031",
                         discipline="90200", scale="1:50")],
            expect_fields={"project": "DEMO21", "project_number": "77031",
                           "discipline": "90200", "scale": "1:50"},
        ),
        Case(
            case_id="c3_identity_mismatch",
            capability="drawing_identity_accuracy",
            description="File name says A99 but the title block says A41 (planted identity conflict).",
            pages=[_page("77031-TC-902-20000-1-00-A99.pdf", A41)],
            expected=[ExpectedFinding("R-A1", [A41, A99])],
        ),
        Case(
            case_id="c4_duplicate_identity",
            capability="legitimate_repeated_identifiers",
            description="Two different files claim the same drawing number (planted duplicate).",
            pages=[_page("dup-a.pdf", A41), _page("dup-b.pdf", A41)],
            expected=[ExpectedFinding("R-E1", [A41])],
        ),
        Case(
            case_id="c5_marker_conflict",
            capability="contradiction_detection",
            description="One marker label points at two different target sheets (planted conflict).",
            # CR31 R-B1 treats MARKER_UNKNOWN as insufficient evidence, so the
            # planted contradiction must carry a recognised section glyph (the
            # same contract as c18_section_marker_conflict).
            pages=[
                _page("src.pdf", A41,
                      _section_callout(ZZ1, "1")
                      + _section_callout(ZZ2, "1", marker_x=300, marker_y=800, block_no=3)),
                _page(f"{ZZ1}.pdf", ZZ1, dtype="Ásýnd veggja", category="Ásýnd veggja"),
                _page(f"{ZZ2}.pdf", ZZ2, dtype="Ásýnd veggja", category="Ásýnd veggja"),
            ],
            expected=[ExpectedFinding("R-B1", [ZZ1, ZZ2])],
        ),
        Case(
            case_id="c6_repeated_section_clean",
            capability="legitimate_repeated_identifiers",
            description="The same section marker legitimately appears on two sheets; not a conflict.",
            pages=[
                _page("plan-1.pdf", A41, _callout(ZZ1, "1")),
                _page("plan-2.pdf", A42, _callout(ZZ1, "1")),
                _page(f"{ZZ1}.pdf", ZZ1),
            ],
            expect_clean=True,
        ),
        Case(
            case_id="c7_clean_set",
            capability="clean_drawings",
            description="A small consistent set with no planted discrepancy.",
            pages=[_page(f"{A41}.pdf", A41), _page(f"{A42}.pdf", A42)],
            expect_clean=True,
        ),
        Case(
            case_id="c8_dimensions_abstain",
            capability="dimension_extraction",
            description="Dimension extraction is not implemented deterministically; the harness expects abstention.",
            pages=[_page(f"{A41}.pdf", A41)],
            expect_abstain=True,
            note="Deterministic engine has no dimension rule; requires the visual (model) path.",
        ),
        Case(
            case_id="c9_units_abstain",
            capability="equivalent_unit_values",
            description="Unit equivalence is not implemented deterministically; the harness expects abstention.",
            pages=[_page(f"{A41}.pdf", A41)],
            expect_abstain=True,
            note="Deterministic engine has no unit rule; requires the visual (model) path.",
        ),
        Case(
            case_id="c10_datum_abstain",
            capability="incompatible_datum_comparison",
            description="Datum comparison is not implemented deterministically; the harness expects abstention.",
            pages=[_page(f"{A41}.pdf", A41)],
            expect_abstain=True,
            note="Deterministic engine has no datum rule; requires the visual (model) path.",
        ),
        # -- Phase 5E expansion: multiple drawing styles and realistic relations --
        Case(
            case_id="c11_plan_multiple_sections_clean",
            capability="plan_to_section_relationship",
            description=("Structural plan: three distinct section markers each target the one "
                         "elevation sheet (a legitimate relationship, not a conflict)."),
            pages=[
                _page("plan.pdf", PLAN,
                      _callout(ZZ1, "1") + _callout(ZZ1, "2", marker_x=400, marker_y=700, block_no=3)
                      + _callout(ZZ1, "3", marker_x=700, marker_y=900, block_no=4)),
                _page(f"{ZZ1}.pdf", ZZ1, dtype="Ásýnd veggja", category="Ásýnd veggja"),
            ],
            expect_clean=True,
        ),
        Case(
            case_id="c12_missing_same_series",
            capability="reference_and_relationship_detection",
            description="Plan references a same-series sheet that is absent from the set.",
            pages=[_page("plan.pdf", PLAN, _callout(MISSING, "5"))],
            expected=[ExpectedFinding("R-D1", [MISSING])],
        ),
        Case(
            case_id="c13_malformed_truncated",
            capability="reference_and_relationship_detection",
            description="Plan references a truncated (six-part) identifier.",
            pages=[_page("plan.pdf", PLAN, _callout(MALFORMED, "6"))],
            expected=[ExpectedFinding("R-D1", [MALFORMED])],
        ),
        Case(
            case_id="c14_external_reference_clean",
            capability="false_positives_and_missed",
            description="Plan references an external project number; a legitimate reference, not a defect.",
            pages=[_page("plan.pdf", PLAN, _callout(FOREIGN, "7"))],
            expect_clean=True,
        ),
        Case(
            case_id="c15_duplicate_and_ambiguous",
            capability="contradiction_detection",
            description=("Two sheets share one identifier and a plan references it: a duplicate "
                         "identity and an ambiguous target, never a 'missing drawing'."),
            pages=[
                _page("dup-a.pdf", A41),
                _page("dup-b.pdf", A41),
                _page("plan.pdf", PLAN, _callout(A41, "1")),
            ],
            expected=[ExpectedFinding("R-E1", [A41]), ExpectedFinding("R-E2", [A41])],
        ),
        Case(
            case_id="c16_set_convention_violation",
            capability="drawing_identity_accuracy",
            description="One sheet's identifier does not follow the set's arity convention.",
            pages=[_page(f"{PLAN}.pdf", PLAN), _page(f"{PLAN2}.pdf", PLAN2),
                   _page(f"{PLANX}.pdf", PLANX), _page(f"{ODD_ARITY}.pdf", ODD_ARITY)],
            expected=[ExpectedFinding("R-H1", [ODD_ARITY])],
        ),
        Case(
            case_id="c17_repeated_marker_same_target_clean",
            capability="legitimate_repeated_identifiers",
            description="The same marker number on two plans targets the same single elevation sheet.",
            pages=[
                _page("plan-1.pdf", PLAN, _callout(ZZ1, "1")),
                _page("plan-2.pdf", PLAN2, _callout(ZZ1, "1")),
                _page(f"{ZZ1}.pdf", ZZ1, dtype="Ásýnd veggja", category="Ásýnd veggja"),
            ],
            expect_clean=True,
        ),
        Case(
            case_id="c18_section_marker_conflict",
            capability="contradiction_detection",
            description="A plan uses section marker 1 for two different elevation sheets (known kind).",
            pages=[
                _page("plan.pdf", PLAN,
                      _section_callout(ZZ1, "1")
                      + _section_callout(ZZ2, "1", marker_x=300, marker_y=800, block_no=3)),
                _page(f"{ZZ1}.pdf", ZZ1, dtype="Ásýnd veggja", category="Ásýnd veggja"),
                _page(f"{ZZ2}.pdf", ZZ2, dtype="Ásýnd veggja", category="Ásýnd veggja"),
            ],
            expected=[ExpectedFinding("R-B1", [ZZ1, ZZ2])],
        ),
        Case(
            case_id="c19_reciprocal_marker_mismatch",
            capability="plan_to_section_relationship",
            description=("Plan marker 5 -> elevation; the elevation's marker 5 points to a "
                         "different plan (broken reciprocal relationship)."),
            pages=[
                _page("plan_a.pdf", PLAN, _section_callout(ZZ1, "5"), category="Grunnmynd"),
                _page("elev.pdf", ZZ1,
                      _section_callout(PLANX, "5", marker_x=980, marker_y=880),
                      dtype="Ásýnd veggja", category="Ásýnd veggja"),
                _page("plan_x.pdf", PLANX, category="Grunnmynd"),
            ],
            expected=[ExpectedFinding("R-F1", [ZZ1, PLANX])],
        ),
        Case(
            case_id="c20_reciprocal_marker_clean",
            capability="false_positives_and_missed",
            description="Plan marker 5 and the elevation's marker 5 point at each other (reciprocal).",
            pages=[
                _page("plan_a.pdf", PLAN, _section_callout(ZZ1, "5"), category="Grunnmynd"),
                _page("elev.pdf", ZZ1,
                      _section_callout(PLAN, "5", marker_x=980, marker_y=880),
                      dtype="Ásýnd veggja", category="Ásýnd veggja"),
            ],
            expect_clean=True,
        ),
        Case(
            case_id="c21_detail_series_identity",
            capability="drawing_number_extraction",
            description="A detail-series sheet (Snið, deili) is read correctly and is internally clean.",
            pages=[_page(f"{DET}.pdf", DET, dtype="Snið, deili og festingar", category="Snið")],
            expect_identity=[(f"{DET}.pdf", DET)],
            expect_clean=True,
        ),
        Case(
            case_id="c22_revision_metadata",
            capability="title_block_metadata_extraction",
            description="Title block carries an issue/revision code, extracted verbatim.",
            pages=[_page(f"{PLAN}.pdf", PLAN, issue="T01")],
            expect_fields={"issue": "T01"},
            expect_clean=True,
        ),
        Case(
            case_id="c23_dimension_annotations_abstain",
            capability="dimension_extraction",
            description=("A sheet carries dimension annotations; the deterministic engine has no "
                         "dimension rule and must not invent one."),
            pages=[_page(f"{PLAN}.pdf", PLAN, extra=[
                _span("2400", 300, 400, 340, 415, 9.0, block_no=5),
                _span("3600", 300, 430, 340, 445, 9.0, block_no=5),
            ])],
            expect_abstain=True,
            note="Dimension extraction requires the visual (model) path; not evaluated here.",
        ),
        Case(
            case_id="c24_comparable_pair_deferred_abstain",
            capability="comparable_pair_classification",
            description=("A plan-to-detail callout pair; deterministic comparison of the section "
                         "identity itself is deferred to the visual path."),
            pages=[
                _page("plan.pdf", PLAN, _section_callout(DET, "A")),
                _page(f"{DET}.pdf", DET, dtype="Snið", category="Snið"),
            ],
            expect_abstain=True,
            note=(
                "Section-identity comparison is deferred (R-C1/R-G1); it requires an "
                "independently grounded view/section correspondence contract, not "
                "merely another visual read."
            ),
        ),
    ]


# ---------------------------------------------------------------------------
# Seeding (production storage path)
# ---------------------------------------------------------------------------


def _sha(text: str) -> str:
    import hashlib

    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _seed_case(db: Database, cfg: Config, case: Case) -> tuple[str, dict[str, str]]:
    """Seed one case as its own isolated run using production storage calls."""
    run_id = f"qual-{case.case_id}"
    db.create_run(run_id=run_id, source_root=f"C:/qual/{case.case_id}",
                  engine_version="qualification", min_native_text_chars=20)
    mapping: dict[str, str] = {}
    for spec in case.pages:
        rel_path = spec["rel_path"]
        sha = _sha(run_id + ":" + rel_path)
        width, height = 2384.0, 1684.0
        info = PdfInfo(valid=True, page_count=1, metadata={"format": "PDF 1.7"},
                       is_pdf=True, is_encrypted=False, needs_pass=False)
        db.upsert_source_file(sha, 1000, info, "valid")
        puid = make_page_uid(sha, 0)
        db.ensure_page(puid, sha, 0)
        run_file_id = db.add_run_file(run_id, rel_path, sha, 1000, 0.0, 1, "pending")
        db.add_run_page(run_id, run_file_id, puid, 0, "extracted")
        spans = spec.get("spans", [])
        blocks = [TextBlock(block_no=0, block_type=0, x0=0, y0=0, x1=width, y1=height)]
        seen: list[tuple[int, int]] = []
        for s in spans:
            key = (s["block_no"], s["line_no"])
            if key not in seen:
                seen.append(key)
        lines = []
        for bn, ln in seen:
            members = [s for s in spans if (s["block_no"], s["line_no"]) == (bn, ln)]
            lines.append(TextLine(block_no=bn, line_no=ln,
                                  x0=min(m["x0"] for m in members), y0=min(m["y0"] for m in members),
                                  x1=max(m["x1"] for m in members), y1=max(m["y1"] for m in members),
                                  span_count=len(members), wmode=0, direction_x=1.0, direction_y=0.0))
        tspan = [TextSpan(block_no=s["block_no"], line_no=s["line_no"], span_no=s["span_no"],
                          text=s["text"], x0=s["x0"], y0=s["y0"], x1=s["x1"], y1=s["y1"],
                          origin_x=s["x0"], origin_y=s["y1"], font=s["font"], size=s["size"],
                          flags=0, color=0, ascender=0.9, descender=-0.2, direction_x=1.0,
                          direction_y=0.0, bidi=0, char_count=len(s["text"])) for s in spans]
        char_count = sum(len(s["text"]) for s in spans)
        geometry = {
            "width_pt": width, "height_pt": height, "mediabox": (0, 0, width, height),
            "cropbox": (0, 0, width, height), "rect": (0, 0, width, height), "rotation": 0,
            "char_count": char_count, "text_block_count": 1, "text_line_count": len(lines),
            "span_count": len(tspan), "image_block_count": 0,
        }
        db.save_page_extraction(page_uid=puid, geometry=geometry, status="extracted",
                                requires_alternative=False, warnings=[], blocks=blocks,
                                lines=lines, spans=tspan, extraction_ms=1)
        mapping[rel_path] = puid
    return run_id, mapping


# ---------------------------------------------------------------------------
# Scoring
# ---------------------------------------------------------------------------


@dataclass
class CaseResult:
    case_id: str
    capability: str
    description: str
    status: str  # pass | fail | abstained | task_failure
    expected: int
    matched: int
    false_positives: int
    false_negatives: int
    findings: int
    identity_ok: bool | None = None
    fields_ok: bool | None = None
    evidence_anchor_ratio: float | None = None
    duration_s: float = 0.0
    detail: list[str] = field(default_factory=list)


@dataclass
class QualificationReport:
    mode: str
    version: str
    started_at: str
    duration_s: float
    cases: list[CaseResult]
    true_positives: int
    false_positives: int
    false_negatives: int
    abstained: int
    task_failures: int
    capabilities_covered: list[str]
    limitations: list[str]
    model_only_capabilities: list[str] = field(default_factory=list)
    derived_capabilities: list[str] = field(default_factory=list)

    @property
    def precision(self) -> float | None:
        denom = self.true_positives + self.false_positives
        return self.true_positives / denom if denom else None

    @property
    def recall(self) -> float | None:
        denom = self.true_positives + self.false_negatives
        return self.true_positives / denom if denom else None

    @property
    def evidence_anchor_accuracy(self) -> float | None:
        ratios = [c.evidence_anchor_ratio for c in self.cases if c.evidence_anchor_ratio is not None]
        return sum(ratios) / len(ratios) if ratios else None

    @property
    def processing_coverage(self) -> float | None:
        """Fraction of cases that completed processing (no task failure).

        A low value means the pass did not cover the whole corpus; it is reported
        as an explicit limitation rather than hidden.
        """
        if not self.cases:
            return None
        completed = sum(1 for c in self.cases if c.status != "task_failure")
        return completed / len(self.cases)

    def capability_summary(self) -> dict[str, dict]:
        """Per-capability outcome counts, deterministic engine only.

        ``requires_model`` marks the capabilities the deterministic engine cannot
        evaluate (scored as honest abstentions); their real accuracy can only be
        established by the separately-authorized model path.
        """
        summary: dict[str, dict] = {}
        for cap in CAPABILITIES:
            cases = [c for c in self.cases if c.capability == cap]
            summary[cap] = {
                "cases": len(cases),
                "passed": sum(1 for c in cases if c.status == "pass"),
                "abstained": sum(1 for c in cases if c.status == "abstained"),
                "failed": sum(1 for c in cases if c.status == "fail"),
                "task_failures": sum(1 for c in cases if c.status == "task_failure"),
                "true_positives": sum(c.matched for c in cases),
                "false_positives": sum(c.false_positives for c in cases),
                "false_negatives": sum(c.false_negatives for c in cases),
                "requires_model": cap in DETERMINISTIC_GAPS,
            }
        return summary

    def to_dict(self) -> dict:
        return {
            "type": QUALIFICATION_TYPE,
            "version": self.version,
            "mode": self.mode,
            "started_at": self.started_at,
            "duration_s": round(self.duration_s, 3),
            "true_positives": self.true_positives,
            "false_positives": self.false_positives,
            "false_negatives": self.false_negatives,
            "precision": self.precision,
            "recall": self.recall,
            "abstained": self.abstained,
            "task_failures": self.task_failures,
            "evidence_anchor_accuracy": self.evidence_anchor_accuracy,
            "processing_coverage": self.processing_coverage,
            "capabilities_covered": self.capabilities_covered,
            "model_only_capabilities": self.model_only_capabilities,
            "derived_capabilities": self.derived_capabilities,
            "capability_summary": self.capability_summary(),
            "cases": [c.__dict__ for c in self.cases],
            "limitations": self.limitations,
        }

    def to_markdown(self) -> str:
        lines = [
            "# Greiningargæði — prófunarskýrsla (Phase 5E)",
            "",
            f"- Hamur: **{self.mode}**",
            f"- Útgáfa: {self.version}",
            f"- Keyrslutími: {self.duration_s:.2f} s",
            f"- Réttar niðurstöður (TP): {self.true_positives}",
            f"- Rangar niðurstöður (FP): {self.false_positives}",
            f"- Vantar (FN): {self.false_negatives}",
            f"- Nákvæmni (precision): {self.precision if self.precision is not None else '—'}",
            f"- Endurkall (recall): {self.recall if self.recall is not None else '—'}",
            f"- Sönnunarstaðsetningar: {self.evidence_anchor_accuracy if self.evidence_anchor_accuracy is not None else '—'}",
            f"- Meðferðarþekja (processing coverage): "
            f"{self.processing_coverage if self.processing_coverage is not None else '—'}",
            "",
            "| Tilvik | Hæfni | Staða | TP | FP | FN |",
            "| --- | --- | --- | --- | --- | --- |",
        ]
        for c in self.cases:
            lines.append(f"| {c.case_id} | {c.capability} | {c.status} | {c.matched} | "
                         f"{c.false_positives} | {c.false_negatives} |")
        lines += ["", "## Hæfni (deterministic)", "",
                  "| Hæfni | Tilvik | Staðin | Aðgerðarleysi | þarf líkan |",
                  "| --- | --- | --- | --- | --- |"]
        for cap, s in self.capability_summary().items():
            lines.append(f"| {cap} | {s['cases']} | {s['passed']} | {s['abstained']} | "
                         f"{'já' if s['requires_model'] else 'nei'} |")
        lines += ["", "## Takmarkanir", ""]
        lines += [f"- {item}" for item in self.limitations]
        return "\n".join(lines)


def _finding_blob(f: dict) -> str:
    import json

    targets = f.get("target_identifiers_json")
    try:
        targets = " ".join(json.loads(targets)) if targets else ""
    except Exception:
        targets = str(targets or "")
    return " ".join(str(x) for x in (
        f.get("rule_id"), f.get("source_identifier"), targets,
        f.get("title_is"), f.get("summary_is"), f.get("detail_is"),
    ) if x)


def _matches(finding: dict, expected: ExpectedFinding) -> bool:
    if finding.get("rule_id") != expected.rule_id:
        return False
    blob = _finding_blob(finding)
    return all(ident in blob for ident in expected.identifiers)


def _evidence_anchor_ratio(db: Database, run_id: str, finding_id: int) -> float | None:
    from . import drawing_evidence

    try:
        doc = drawing_evidence.build_finding_evidence(db, run_id, finding_id)
    except Exception:
        return None
    sides = list(doc.get("source_locations") or []) + list(doc.get("target_locations") or [])
    # Reference-context sides carry no observed evidence and must not depress the
    # evidence-anchor ratio (they are not evidence locations).
    sides = [s for s in sides if s.get("observed_evidence", True)]
    if not sides:
        return None
    located = sum(1 for s in sides if (s.get("location") or {}).get("status") in ("exact", "approximate"))
    return located / len(sides)


def run_qualification(workdir: str | Path | None = None) -> QualificationReport:
    """Run the deterministic qualification over the frozen corpus.

    Uses a throw-away data directory; never contacts a network or a model.
    """
    started = datetime.now(timezone.utc)
    tmp = Path(workdir) if workdir else Path(tempfile.mkdtemp(prefix="bim-qual-"))
    tmp.mkdir(parents=True, exist_ok=True)
    cfg = Config(data_dir=tmp / "data", source_root=tmp / "src")
    cfg.ensure_dirs()

    cases = fixture_cases()
    results: list[CaseResult] = []
    tp = fp = fn = abstained = failures = 0
    covered: set[str] = set()

    t0 = time.perf_counter()
    with Database(cfg.db_path) as db:
        db.init_schema()
        store = FindingsStore(db)
        for case in cases:
            c0 = time.perf_counter()
            detail: list[str] = []
            status = "pass"
            matched = case_fp = case_fn = 0
            findings: list[dict] = []
            identity_ok: bool | None = None
            fields_ok: bool | None = None
            anchor_ratio: float | None = None
            try:
                run_id, mapping = _seed_case(db, cfg, case)
                IndexingController(db, cfg).index_run(run_id)
                DetectionController(db, cfg).detect(run_id)
                findings = [dict(f) for f in store.list_findings(run_id)]

                if case.expect_identity:
                    identity_ok = True
                    idx = IndexStore(db)
                    for rel_path, expected_id in case.expect_identity:
                        puid = mapping.get(rel_path)
                        ident = idx.get_identity_for_page(run_id, puid) if puid else None
                        got = ident["full_identifier"] if ident else None
                        if got != expected_id:
                            identity_ok = False
                            detail.append(f"identity {rel_path}: got {got!r} expected {expected_id!r}")

                if case.expect_fields:
                    fields_ok = True
                    for key, want in case.expect_fields.items():
                        row = db.conn.execute(
                            "SELECT field_value FROM titleblock_fields WHERE run_id=? AND field_key=? LIMIT 1",
                            (run_id, key),
                        ).fetchone()
                        got = row["field_value"] if row else None
                        if got is None or want.lower() not in str(got).lower():
                            fields_ok = False
                            detail.append(f"field {key}: got {got!r} expected contains {want!r}")

                if case.expected:
                    remaining = list(findings)
                    for exp in case.expected:
                        hit = next((f for f in remaining if _matches(f, exp)), None)
                        if hit is None:
                            case_fn += 1
                            detail.append(f"missed {exp.rule_id} {exp.identifiers}")
                        else:
                            remaining.remove(hit)
                            matched += 1
                            ratio = _evidence_anchor_ratio(db, run_id, int(hit["finding_id"]))
                            if ratio is not None:
                                anchor_ratio = ratio
                    case_fp += len(remaining)
                    if remaining:
                        detail.append(f"unexpected findings: {[f.get('rule_id') for f in remaining]}")
                elif case.expect_clean or case.expect_abstain:
                    if findings:
                        case_fp += len(findings)
                        detail.append(f"unexpected findings on clean/abstain case: "
                                      f"{[f.get('rule_id') for f in findings]}")

                if case.expect_abstain:
                    status = "abstained"
                elif case.expect_clean or case.expect_identity or case.expect_fields:
                    ok = (case_fp == 0 and case_fn == 0
                          and identity_ok is not False and fields_ok is not False)
                    status = "pass" if ok else "fail"
                else:
                    status = "pass" if (case_fn == 0 and case_fp == 0) else "fail"
            except Exception as exc:  # a task failure is itself a measured outcome
                status = "task_failure"
                failures += 1
                detail.append(f"{type(exc).__name__}: {exc}")

            if status in ("abstained",):
                abstained += 1
            if case.capability not in DETERMINISTIC_GAPS and status != "task_failure":
                covered.add(case.capability)
            tp += matched
            fp += case_fp
            fn += case_fn
            results.append(CaseResult(
                case_id=case.case_id, capability=case.capability, description=case.description,
                status=status, expected=len(case.expected), matched=matched,
                false_positives=case_fp, false_negatives=case_fn, findings=len(findings),
                identity_ok=identity_ok, fields_ok=fields_ok,
                evidence_anchor_ratio=anchor_ratio,
                duration_s=round(time.perf_counter() - c0, 3), detail=detail,
            ))
    total = time.perf_counter() - t0

    limitations = [
        "Þessi prófun keyrir eingöngu ákvarðanabundna (Phase 1–3) greiningu; hún sendir ekkert "
        "til líkans og notar enga API-lykla.",
        "Sniðmátasafnið er lítið og tilbúið; þessi tölur sanna ekki almenna nákvæmni á raunverulegum "
        "verkfræðiteikningum.",
        "Hæfnir sem ákvarðanabundna vélin framkvæmir ekki (málsetning, einingajöfnuður, "
        "viðmiðunarsamanburður, samanburður sniða) eru metnar sem heiðarleg aðgerðarleysi, ekki árangur.",
        "Myndgreining (DeepSeek) er ekki keyrð hér; hún krefst sérstaks, afmarkaðs leyfis og er "
        "aðskilin frá þessari keyrslu.",
        "Engar fullyrðingar um tímasparnað eru gerðar.",
    ]
    return QualificationReport(
        mode="deterministic",
        version=QUALIFICATION_VERSION,
        started_at=started.isoformat(),
        duration_s=total,
        cases=results,
        true_positives=tp,
        false_positives=fp,
        false_negatives=fn,
        abstained=abstained,
        task_failures=failures,
        capabilities_covered=sorted(covered),
        limitations=limitations,
        model_only_capabilities=list(MODEL_ONLY_CAPABILITIES),
        derived_capabilities=list(DERIVED_CAPABILITIES),
    )


def model_assisted_plan(max_requests: int = 12, max_cost: float = 1.0) -> dict:
    """Document (never execute) a bounded, approved DeepSeek-assisted run.

    Live model qualification must be explicitly authorized, bounded by request
    and cost budgets, and is intentionally firewalled from the deterministic
    harness. This returns the plan only.
    """
    from . import benchmark, benchmark_fixtures

    cases, _, _ = benchmark_fixtures.synthetic_cases()
    return {
        "mode": "deepseek_assisted",
        "authorization_required": True,
        "network_required": True,
        "max_requests": max_requests,
        "max_cost": max_cost,
        "case_count": len(cases),
        "note": (
            "Krefst fersks, afmarkaðs leyfis eiganda verkefnisins. Ekki keyra án leyfis; "
            "notaðu " + benchmark.__name__ + ".run_benchmark með budget."
        ),
    }


__all__ = [
    "QUALIFICATION_TYPE",
    "QUALIFICATION_VERSION",
    "CAPABILITIES",
    "DETERMINISTIC_GAPS",
    "Case",
    "ExpectedFinding",
    "CaseResult",
    "QualificationReport",
    "fixture_cases",
    "run_qualification",
    "model_assisted_plan",
]
