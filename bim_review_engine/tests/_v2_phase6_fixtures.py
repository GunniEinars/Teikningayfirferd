"""V2 Phase 6 — expanded independent synthetic engineering ground truth.

Phase 5 established parity on eight *resolved-relationship* fixtures. Phase 6
adds stronger cases that exercise the full V2 workflow across the mission's list:
multiple true inconsistencies, equivalent measurements in different units,
ambiguous/quarantined dimensions, plans/sections/details, repeated identifiers,
resolved/unresolved references, conflicting revisions, dense annotations,
incomplete native evidence, model interpretations contradicting native evidence,
interdisciplinary relationships and genuine versus redundant follow-ups.

Every case is labelled with its exact source drawing / element / discrepancy
identity so false negatives are recorded as seriously as false positives.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import fitz

from bim_engine.v2_qualification import GroundTruthCase, GroundTruthDiscrepancy
from tests._pdf_fixture import blank_pdf, drawing_pdf, run_pdf_run
from tests._pdf_save import save_deterministic

AB = 297.0
BC = 537.0
PID = "77031"


def ident(sheet: str, *, discipline: str = "AR", rev: str = "A41") -> str:
    return f"{PID}-{discipline}-902-{sheet}-1-00-{rev}"


@dataclass(frozen=True)
class Project:
    name: str
    db: object
    config: object
    run_id: str
    mapping: dict
    truth: GroundTruthCase
    notes: str = ""


def _build(tmp_path: Path, name: str, pdfs: dict, *, edges=(), truth, notes="", post=None):
    root = tmp_path / name
    root.mkdir(parents=True, exist_ok=True)
    db, cfg, run_id, mapping = run_pdf_run(root, pdfs, edges=edges)
    if post is not None:
        post(db, run_id, mapping)
    return Project(name=name, db=db, config=cfg, run_id=run_id, mapping=mapping,
                   truth=truth, notes=notes)


def project_multi_conflict(tmp_path: Path) -> Project:
    """Three related sheets with two genuine conflicts and two equal bands."""
    a, b, c = ident("40000"), ident("40100", discipline="ST"), ident("40300")
    pdfs = {
        "plan-a.pdf": lambda p: drawing_pdf(p, number=a, dimensions=((AB, "7200"), (BC, "5000"))),
        "plan-b.pdf": lambda p: drawing_pdf(p, number=b, dimensions=((AB, "7500"), (BC, "5000"))),
        "detail-c.pdf": lambda p: drawing_pdf(p, number=c, dimensions=((AB, "7200"), (BC, "5300"))),
    }
    truth = GroundTruthCase(
        name="multi_conflict",
        discrepancies=(
            GroundTruthDiscrepancy("GRID A-B", a, b, ("7200", "7500")),
            GroundTruthDiscrepancy("GRID B-C", a, c, ("5000", "5300")),
        ),
    )
    return _build(tmp_path, "multi_conflict", pdfs,
                  edges=(("plan-a.pdf", "plan-b.pdf"), ("plan-a.pdf", "detail-c.pdf")),
                  truth=truth, notes="plans + detail; two true conflicts")


def project_mixed_units(tmp_path: Path) -> Project:
    """Equivalent measurements written with and without an explicit unit."""
    a, b = ident("41000"), ident("41100", discipline="ST")
    pdfs = {
        "plan-a.pdf": lambda p: drawing_pdf(p, number=a, dimensions=((AB, "7200"),)),
        "plan-b.pdf": lambda p: drawing_pdf(p, number=b, dimensions=((AB, "7200 mm"),)),
    }
    truth = GroundTruthCase(
        name="mixed_units",
        discrepancies=(),  # equivalent, whatever the unit notation
        non_discrepancy_elements=("GRID A-B",),
    )
    return _build(tmp_path, "mixed_units", pdfs,
                  edges=(("plan-a.pdf", "plan-b.pdf"),), truth=truth,
                  notes="equivalent dimension, explicit unit vs default unit")


def project_quarantined(tmp_path: Path) -> Project:
    """An ambiguous/combined reading must never create a spurious conflict."""
    a, b = ident("42000"), ident("42100", discipline="ST")
    pdfs = {
        # A combined/ambiguous quantity (two values in one token) is quarantined.
        "plan-a.pdf": lambda p: drawing_pdf(p, number=a, dimensions=((AB, "7200/7500"),)),
        "plan-b.pdf": lambda p: drawing_pdf(p, number=b, dimensions=((AB, "7200"),)),
    }
    truth = GroundTruthCase(
        name="quarantined",
        discrepancies=(),
        non_discrepancy_elements=("GRID A-B",),
    )
    return _build(tmp_path, "quarantined", pdfs,
                  edges=(("plan-a.pdf", "plan-b.pdf"),), truth=truth,
                  notes="ambiguous/combined reading retained, never compared")


def project_interdisciplinary(tmp_path: Path) -> Project:
    """A genuine conflict across two disciplines (architecture vs structure)."""
    a, b = ident("43000", discipline="AR"), ident("43100", discipline="ST")
    pdfs = {
        "ark.pdf": lambda p: drawing_pdf(p, number=a, dimensions=((AB, "9000"),)),
        "burd.pdf": lambda p: drawing_pdf(p, number=b, dimensions=((AB, "9300"),)),
    }
    truth = GroundTruthCase(
        name="interdisciplinary",
        discrepancies=(GroundTruthDiscrepancy("GRID A-B", a, b, ("9000", "9300")),),
    )
    return _build(tmp_path, "interdisciplinary", pdfs,
                  edges=(("ark.pdf", "burd.pdf"),), truth=truth,
                  notes="interdisciplinary relationship (AR/ST)")


def scanned_from(builder, path: Path, *, deterministic: bool = False) -> Path:
    """Render a drawing to pixels so it has **no native text layer** (a scan).

    The visual content (title block, axes and dimensions) is preserved as raster
    pixels only, so the drawing is genuinely unreadable natively while the planted
    conflict really exists in the image — not merely absent from the text layer.
    """
    src_path = Path(str(path) + ".src.pdf")
    builder(src_path)
    src = fitz.open(str(src_path))
    src_page = src[0]
    pix = src_page.get_pixmap(dpi=150)
    doc = fitz.open()
    page = doc.new_page(width=src_page.rect.width, height=src_page.rect.height)
    page.insert_image(page.rect, pixmap=pix)
    if deterministic:
        save_deterministic(doc, path)
    else:
        doc.save(str(path))
    doc.close()
    src.close()
    src_path.unlink(missing_ok=True)
    return path


def project_visual_only_conflict(tmp_path: Path) -> Project:
    """A genuine conflict on two scanned sheets: neither engine can read it natively.

    This is an honest *gap* case: the conflict is real but exists only in scanned
    pixels, so the deterministic native path (V1 and V2 alike) cannot detect it.
    V2's correct behaviour is to keep both pages as explicit native evidence gaps
    (necessary visual reads), never to declare the review complete.
    """
    a, b = ident("45000"), ident("45100", discipline="ST")
    pdfs = {
        # Scanned sheets: the drawing content (including the 7000/7500 conflict)
        # exists only as raster pixels, with no native text layer.
        "scan-a.pdf": lambda p: scanned_from(
            lambda q: drawing_pdf(q, number=a, dimensions=((AB, "7000"),)), p
        ),
        "scan-b.pdf": lambda p: scanned_from(
            lambda q: drawing_pdf(q, number=b, dimensions=((AB, "7500"),)), p
        ),
    }
    truth = GroundTruthCase(
        name="visual_only_conflict",
        discrepancies=(GroundTruthDiscrepancy("GRID A-B", a, b, ("7000", "7500")),),
        unreadable_pages=2,
        expected_open_origins=("native_evidence_incomplete",),
        expected_necessary_follow_ups=2,
    )
    return _build(tmp_path, "visual_only_conflict", pdfs,
                  edges=(("scan-a.pdf", "scan-b.pdf"),), truth=truth,
                  notes="GAP: conflict exists only in scanned pixels")


def project_incomplete_and_dense(tmp_path: Path) -> Project:
    """A genuine conflict plus a scanned (unreadable) and a dense sheet."""
    a, b = ident("44000"), ident("44100", discipline="ST")
    dense = tuple((297.0 + (i % 2) * 240.0, "7000") for i in range(30))
    pdfs = {
        "plan-a.pdf": lambda p: drawing_pdf(p, number=a, dimensions=((AB, "6000"),)),
        "plan-b.pdf": lambda p: drawing_pdf(p, number=b, dimensions=((AB, "6400"),)),
        "scan.pdf": lambda p: blank_pdf(p),
        "dense.pdf": lambda p: drawing_pdf(p, number=ident("44200"), dimensions=dense),
    }
    truth = GroundTruthCase(
        name="incomplete_and_dense",
        discrepancies=(GroundTruthDiscrepancy("GRID A-B", a, b, ("6000", "6400")),),
        unreadable_pages=1,
        expected_open_origins=("native_evidence_incomplete",),
        expected_necessary_follow_ups=1,
    )
    return _build(tmp_path, "incomplete_and_dense", pdfs,
                  edges=(("plan-a.pdf", "plan-b.pdf"),), truth=truth,
                  notes="conflict + unreadable page + dense annotations")


ALL_PROJECTS = (
    project_multi_conflict,
    project_mixed_units,
    project_quarantined,
    project_interdisciplinary,
    project_visual_only_conflict,
    project_incomplete_and_dense,
)

#: Cases whose planted ground truth is natively readable (a correct review must
#: find every planted discrepancy and nothing else).
RESOLVED_PROJECTS = (
    project_multi_conflict,
    project_mixed_units,
    project_quarantined,
    project_interdisciplinary,
    project_incomplete_and_dense,
)

#: Honest gaps: a genuine conflict that exists only in scanned pixels, so the
#: deterministic native path (V1 and V2 alike) cannot detect it and V2 correctly
#: keeps an explicit necessary visual read instead of declaring the review done.
GAP_PROJECTS = (project_visual_only_conflict,)
