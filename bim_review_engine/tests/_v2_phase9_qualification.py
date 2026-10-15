"""V2 Phase 9 Gate-0 remediation - the final synthetic engineering qualification
collection and its independent ground truth."""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

import fitz

from bim_engine.v2_qualification import GroundTruthCase, GroundTruthDiscrepancy
from tests._pdf_fixture import blank_pdf, drawing_pdf, run_pdf_run
from tests._pdf_save import save_deterministic
from tests._v2_phase6_fixtures import scanned_from

W, H = 1191.0, 842.0
AB = 297.0
BC = 537.0
PID = "90071"


def ident(sheet: str, *, discipline: str = "AR", rev: str = "A41") -> str:
    return f"{PID}-{discipline}-902-{sheet}-1-00-{rev}"


@dataclass(frozen=True)
class QualificationScenario:
    id: str
    description: str
    pages: tuple[str, ...]
    element: str | None
    relationship: str | None
    planted_discrepancy: bool
    native_sufficient: bool
    visual_necessary: bool
    expected_outcome: str


@dataclass(frozen=True)
class QualificationCollection:
    name: str
    db: object
    config: object
    run_id: str
    mapping: dict
    truth: GroundTruthCase
    scenarios: tuple[QualificationScenario, ...] = ()
    expected_necessary_pages: tuple[str, ...] = ()
    scan_readings: dict = field(default_factory=dict)
    notes: str = ""


IDS = {
    "plan-a.pdf": ident("30000"),
    "plan-b.pdf": ident("30100", discipline="ST"),
    "section-c.pdf": ident("30300"),
    "units-a.pdf": ident("31000"),
    "units-b.pdf": ident("31100", discipline="ST"),
    "rep-1.pdf": ident("32000"),
    "rep-2.pdf": ident("32900", discipline="VS"),
    "adj-1.pdf": ident("33000"),
    "adj-2.pdf": ident("33100", discipline="ST"),
    "scan-small.pdf": ident("34000", discipline="VS"),
    "scan-multi.pdf": ident("34100", discipline="VS"),
    "unreadable.pdf": ident("34200"),
    "dense.pdf": ident("34300"),
    "rotated.pdf": ident("34400"),
}

EDGES = (
    ("plan-a.pdf", "plan-b.pdf"),
    ("plan-a.pdf", "section-c.pdf"),
    ("units-a.pdf", "units-b.pdf"),
    ("adj-1.pdf", "adj-2.pdf"),
)

_DENSE = tuple((297.0 + (i % 2) * 240.0, "7000") for i in range(30))


def _sheet(path, rel, dims):
    """A deterministic native-readable sheet (byte-reproducible)."""
    return drawing_pdf(path, number=IDS[rel], dimensions=dims, deterministic=True)


def _scan(path, rel, dims):
    """A deterministic raster-only sheet (no native text layer)."""
    return scanned_from(
        lambda q: drawing_pdf(q, number=IDS[rel], dimensions=dims, deterministic=True),
        path, deterministic=True,
    )


def _rotated_drawing(path: Path, *, number: str, dimensions) -> Path:
    drawing_pdf(path, number=number, dimensions=dimensions, deterministic=True)
    doc = fitz.open(str(path))
    try:
        doc[0].set_rotation(90)
        rotated = path.with_suffix(".rot.pdf")
        save_deterministic(doc, rotated)
    finally:
        doc.close()
    rotated.replace(path)
    return path


def _pdfs() -> dict:
    return {
        "plan-a.pdf": lambda p: _sheet(p, "plan-a.pdf", ((AB, "7200"), (BC, "5000"))),
        "plan-b.pdf": lambda p: _sheet(p, "plan-b.pdf", ((AB, "7500"), (BC, "5000"))),
        "section-c.pdf": lambda p: _sheet(p, "section-c.pdf", ((AB, "7200"), (BC, "5300"))),
        "units-a.pdf": lambda p: _sheet(p, "units-a.pdf", ((AB, "7200"),)),
        "units-b.pdf": lambda p: _sheet(p, "units-b.pdf", ((AB, "7200 mm"),)),
        "rep-1.pdf": lambda p: _sheet(p, "rep-1.pdf", ((AB, "5000"),)),
        "rep-2.pdf": lambda p: _sheet(p, "rep-2.pdf", ((AB, "9999"),)),
        "adj-1.pdf": lambda p: _sheet(p, "adj-1.pdf", ((AB, "7200"), (BC, "7200"))),
        "adj-2.pdf": lambda p: _sheet(p, "adj-2.pdf", ((AB, "7200"), (BC, "5400"))),
        "scan-small.pdf": lambda p: _scan(p, "scan-small.pdf", ((AB, "9500"),)),
        "scan-multi.pdf": lambda p: _scan(p, "scan-multi.pdf", ((AB, "9500"), (BC, "5400"))),
        "unreadable.pdf": lambda p: blank_pdf(p, deterministic=True),
        "dense.pdf": lambda p: _sheet(p, "dense.pdf", _DENSE),
        "rotated.pdf": lambda p: _rotated_drawing(p, number=IDS["rotated.pdf"], dimensions=((AB, "7200"),)),
    }


def _truth() -> GroundTruthCase:
    return GroundTruthCase(
        name="phase9_qualification",
        discrepancies=(
            GroundTruthDiscrepancy("GRID A-B", IDS["plan-a.pdf"], IDS["plan-b.pdf"], ("7200", "7500")),
            GroundTruthDiscrepancy("GRID B-C", IDS["plan-a.pdf"], IDS["section-c.pdf"], ("5000", "5300")),
            GroundTruthDiscrepancy("GRID B-C", IDS["adj-1.pdf"], IDS["adj-2.pdf"], ("7200", "5400")),
        ),
        non_discrepancy_elements=("GRID A-B", "GRID B-C"),
        unreadable_pages=3,
        expected_open_origins=("native_evidence_incomplete",),
        expected_necessary_follow_ups=3,
    )


def _scenarios() -> tuple[QualificationScenario, ...]:
    return (
        QualificationScenario("native_conflict_plan_plan", "natively readable A-B conflict across related plans", ("plan-a.pdf", "plan-b.pdf"), "GRID A-B", "plan-plan", True, True, False, "dimension conflict surfaced natively"),
        QualificationScenario("native_conflict_plan_section", "natively readable B-C conflict across a plan and its section", ("plan-a.pdf", "section-c.pdf"), "GRID B-C", "plan-section", True, True, False, "dimension conflict surfaced natively"),
        QualificationScenario("correct_dimension", "equal B-C on the related plans must not fire", ("plan-a.pdf", "plan-b.pdf"), "GRID B-C", "plan-plan", False, True, False, "no finding (positive control)"),
        QualificationScenario("equivalent_units", "7200 vs 7200 mm recognised equivalent", ("units-a.pdf", "units-b.pdf"), "GRID A-B", "unit-variant", False, True, False, "no finding (equivalent units)"),
        QualificationScenario("adjacent_binding", "closely positioned A-B (equal) vs B-C (conflict): correct element binding", ("adj-1.pdf", "adj-2.pdf"), "GRID B-C", "plan-plan", True, True, False, "only B-C fires; A-B must not (binding negative)"),
        QualificationScenario("raster_only_small", "small dimension readable only from a localized crop", ("scan-small.pdf",), "GRID A-B", None, False, False, True, "overview quarantined; localized crop trusted"),
        QualificationScenario("multiple_questions_one_sheet", "two independent raster-only dimensions on one sheet", ("scan-multi.pdf",), "GRID A-B + GRID B-C", None, False, False, True, "two independently accounted questions"),
        QualificationScenario("unreadable", "genuinely unreadable page stays an open question", ("unreadable.pdf",), None, None, False, False, True, "unresolved; never a false completeness"),
        QualificationScenario("dense_annotations", "densely annotated sheet is not truncated", ("dense.pdf",), None, None, False, True, False, "no spurious finding"),
        QualificationScenario("repeated_label_unrelated", "repeated label on unrelated drawings is never compared", ("rep-1.pdf", "rep-2.pdf"), "GRID A-B", None, False, True, False, "no finding (unrelated)"),
        QualificationScenario("rotated_annotation", "rotated sheet maps readings to the correct source coordinate", ("rotated.pdf",), "GRID A-B", None, False, True, False, "no provider call needed; source unmodified"),
    )


def build_qualification_collection(tmp_path: Path) -> QualificationCollection:
    root = tmp_path / "phase9_qualification"
    root.mkdir(parents=True, exist_ok=True)
    db, cfg, run_id, mapping = run_pdf_run(root, _pdfs(), edges=EDGES)
    return QualificationCollection(
        name="phase9_qualification",
        db=db,
        config=cfg,
        run_id=run_id,
        mapping=mapping,
        truth=_truth(),
        scenarios=_scenarios(),
        expected_necessary_pages=("scan-small.pdf", "scan-multi.pdf", "unreadable.pdf"),
        scan_readings={
            "scan-small.pdf": ("9500",),
            "scan-multi.pdf": ("9500", "5400"),
        },
        notes="14 synthetic sheets: native conflicts, equivalent units, binding, "
              "raster-only, unreadable, dense, repeated labels and a rotated sheet.",
    )


__all__ = [
    "QualificationScenario",
    "QualificationCollection",
    "build_qualification_collection",
    "IDS",
    "EDGES",
    "AB",
    "BC",
    "W",
    "H",
]
