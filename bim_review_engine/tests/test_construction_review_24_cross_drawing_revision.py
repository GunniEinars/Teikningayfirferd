"""CORE/CR cross-drawing revision admission — CR25 narrowed authority.

CONSTRUCTION REVIEW-24 admitted a type-level comparison across two distinct
drawings when a *page-level* printed reference joined them, both pages carried
the same project/mark and their revision letters differed. CONSTRUCTION REVIEW-25
established adversarially that a page-level note proves only that two drawings are
related; it does not prove the marked subjects correspond. The production path now
requires the existing subject-local printed-callout/view binding (CORE-Q5) for
the different-revision path.

These tests keep the production extract -> index -> detect path:

* a general body note between two different drawings does **not** admit a
  same-mark subject comparison when the revisions differ;
* the same gate still refuses no reference, the same printed base, a project
  mismatch, an ambiguous revision and a different mark;
* a same-revision page-note pair keeps the older CR20 page-relationship path
  unchanged (that is a separate, documented scope).

The valid subject-local positive lives in
``test_construction_review_25_subject_local_correlation.py``.
"""

from __future__ import annotations

import json
from dataclasses import replace
from pathlib import Path

import fitz

from bim_engine.config import Config
from bim_engine.detection import DetectionController
from bim_engine.review_contract import build_review_contract
from bim_engine.storage import Database
from tests._pdf_fixture import run_pdf_run

MM_PER_PT = 25.4 / 72.0 * 50.0
W, H = 1191.0, 842.0
SCALE = "1:50"
A_NUMBER = "21031-TC-902-20000-1-01"
B_NUMBER = "21031-TC-902-20000-1-02"


def _insert(page, x: float, baseline: float, text: str, size: float = 10.0) -> None:
    page.insert_text((float(x), float(baseline)), text, fontsize=float(size))


def _tick(page, x: float, y: float) -> None:
    page.draw_line((x - 4.0, y - 4.0), (x + 4.0, y + 4.0), width=0.8)


def plan_pdf(
    path: Path,
    *,
    number: str,
    value: int,
    revision: str,
    project: str = "77031",
    mark: str = "Z1",
    reference: str | None = None,
) -> Path:
    """One A1 1:50 metric sheet with a closed footprint and printed mark."""
    path.parent.mkdir(parents=True, exist_ok=True)
    doc = fitz.open()
    page = doc.new_page(width=W, height=H)
    _insert(page, 60.0, 160.0, SCALE, 10.0)
    length = float(value) / MM_PER_PT
    x0, x1 = 200.0, 200.0 + length
    y = 300.0
    page.draw_line((x0, y), (x1, y), width=0.8)
    _tick(page, x0, y)
    _tick(page, x1, y)
    page.draw_rect(fitz.Rect(x0, y - 45.0, x1, y - 8.0), color=(0, 0, 0), width=0.8)
    mid = (x0 + x1) / 2.0
    _insert(page, mid - 12.0, y - 5.0, str(value), 10.0)
    _insert(page, mid + 22.0, y - 20.0, mark, 10.0)
    _insert(page, 60.0, 520.0, "ATH. 150", 9.0)

    tx, ty = 900.0, 600.0
    _insert(page, tx, ty, "Nr. teikningar:", 8.0)
    _insert(page, tx, ty + 14.0, number, 12.0)
    _insert(page, tx, ty + 34.0, "Verknúmer:", 8.0)
    _insert(page, tx, ty + 48.0, project, 12.0)
    _insert(page, tx + 150.0, ty + 34.0, "Útgáfa:", 8.0)
    _insert(page, tx + 150.0, ty + 48.0, revision, 12.0)
    _insert(page, tx + 230.0, ty + 34.0, "Mælikvarði@A1:", 8.0)
    _insert(page, tx + 230.0, ty + 48.0, SCALE, 12.0)
    if reference:
        _insert(page, 700.0, 120.0, reference, 10.0)
    doc.save(str(path))
    doc.close()
    return path


def _insert_extra_object(path: Path) -> None:
    doc = fitz.open(str(path))
    page = doc[0]
    length = 2000.0 / MM_PER_PT
    x0, x1 = 700.0, 700.0 + length
    y = 520.0
    page.draw_line((x0, y), (x1, y), width=0.8)
    _tick(page, x0, y)
    _tick(page, x1, y)
    page.draw_rect(fitz.Rect(x0, y - 45.0, x1, y - 8.0), color=(0, 0, 0), width=0.8)
    mid = (x0 + x1) / 2.0
    _insert(page, mid - 12.0, y - 5.0, "2000", 10.0)
    _insert(page, mid + 22.0, y - 20.0, "Z9", 10.0)
    doc.saveIncr()
    doc.close()


def _run(
    tmp_path,
    *,
    a_value: int = 2000,
    b_value: int = 2000,
    a_rev: str = "C",
    b_rev: str = "B",
    a_number: str = A_NUMBER,
    b_number: str = B_NUMBER,
    a_project: str = "77031",
    b_project: str = "77031",
    a_mark: str = "Z1",
    b_mark: str = "Z1",
    reference: bool = True,
    extra_a: bool = False,
):
    a_ref = f"SJÁ TEIKNINGU {b_number}" if reference else None
    b_ref = f"SJÁ TEIKNINGU {a_number}" if reference else None

    def build_a(path: Path) -> Path:
        result = plan_pdf(
            path,
            number=a_number,
            value=a_value,
            revision=a_rev,
            project=a_project,
            mark=a_mark,
            reference=a_ref,
        )
        if extra_a:
            _insert_extra_object(path)
        return result

    return run_pdf_run(
        tmp_path,
        {
            "a.pdf": build_a,
            "b.pdf": lambda path: plan_pdf(
                path,
                number=b_number,
                value=b_value,
                revision=b_rev,
                project=b_project,
                mark=b_mark,
                reference=b_ref,
            ),
        },
    )


def _detect(db: Database, cfg: Config, run_id: str):
    return DetectionController(
        db, replace(cfg, native_dimension_comparison_enabled=True)
    ).detect(run_id)


def _comparisons(db: Database, run_id: str):
    out = []
    for row in db.conn.execute(
        "SELECT comparison_state, deterministic_json FROM visual_comparisons "
        "WHERE run_id = ? ORDER BY comparison_id",
        (run_id,),
    ):
        out.append((row["comparison_state"], json.loads(row["deterministic_json"])))
    return out


def _findings(db: Database, run_id: str):
    return [
        dict(row)
        for row in db.conn.execute(
            "SELECT * FROM visual_findings WHERE run_id = ? ORDER BY visual_finding_id",
            (run_id,),
        )
    ]


def test_same_revision_print_reference_is_unchanged(tmp_path):
    db, cfg, run_id, _mapping = _run(tmp_path, a_rev="A", b_rev="A")
    _detect(db, cfg, run_id)
    comparisons = _comparisons(db, run_id)
    assert len(comparisons) == 1
    state, detail = comparisons[0]
    assert state == "comparable_equal"
    assert detail["revision_basis"] is None
    assert detail["cross_drawing_revision"] is None
    db.close()


def test_page_general_note_does_not_admit_subjects_across_different_revisions(tmp_path):
    """CR25: a page note is relationship evidence, not subject identity."""

    db, cfg, run_id, _mapping = _run(tmp_path, a_rev="C", b_rev="B")
    _detect(db, cfg, run_id)
    comparisons = _comparisons(db, run_id)
    assert len(comparisons) == 1
    state, detail = comparisons[0]
    assert state == "not_comparable"
    assert detail["element_identifier"] == "TYPELEVEL:Z1"
    assert detail["revision_basis"] is None
    assert detail["cross_drawing_revision"] is None
    refusal = detail["revision_pair_refusal"]
    assert refusal is not None
    assert refusal["reason"] == (
        "cross_drawing_subject_local_reference_unproven"
    )
    assert refusal["identity_evidence"]["admission_reason"] == (
        "cross_drawing_subject_local_reference_unproven"
    )
    # The page-level relationship is still recorded as provenance; it is simply
    # not promoted to subject identity.
    assert detail["page_relationship"]["edge_type"] in {
        "drawing_mentions_drawing",
        "drawing_references_drawing",
    }
    assert detail["page_relationship"]["view_relationship_established"] is False
    assert detail["page_relationship"]["physical_instance_correspondence"] is False
    assert _findings(db, run_id) == []

    contract = build_review_contract(db, run_id)
    item = contract["comparisons"]["items"][0]
    assert item["revision_basis"] is None
    assert item["cross_drawing_revision"] is None
    db.close()


def test_page_general_note_changed_value_creates_no_finding(tmp_path):
    db, cfg, run_id, _mapping = _run(
        tmp_path, a_value=2100, b_value=2000, a_rev="C", b_rev="B"
    )
    _detect(db, cfg, run_id)
    comparisons = _comparisons(db, run_id)
    assert len(comparisons) == 1
    state, detail = comparisons[0]
    assert state == "not_comparable"
    assert detail["revision_basis"] is None
    assert detail["revision_pair_refusal"]["reason"] == (
        "cross_drawing_subject_local_reference_unproven"
    )
    assert _findings(db, run_id) == []
    db.close()


def test_no_explicit_reference_produces_no_comparison(tmp_path):
    db, cfg, run_id, _mapping = _run(
        tmp_path, a_rev="C", b_rev="B", reference=False
    )
    _detect(db, cfg, run_id)
    assert _comparisons(db, run_id) == []
    db.close()


def test_same_printed_base_is_never_admitted_by_the_cross_drawing_path(tmp_path):
    db, cfg, run_id, _mapping = _run(
        tmp_path,
        a_rev="C",
        b_rev="B",
        a_number=A_NUMBER,
        b_number=A_NUMBER,
    )
    _detect(db, cfg, run_id)
    assert all(
        state == "not_comparable"
        for state, _detail in _comparisons(db, run_id)
    )
    db.close()


def test_project_mismatch_is_refused(tmp_path):
    db, cfg, run_id, _mapping = _run(
        tmp_path, a_rev="C", b_rev="B", b_project="99999"
    )
    _detect(db, cfg, run_id)
    assert all(
        state == "not_comparable"
        for state, _detail in _comparisons(db, run_id)
    )
    for _state, detail in _comparisons(db, run_id):
        assert detail["cross_drawing_revision"] is None
    db.close()


def test_different_mark_produces_no_comparison(tmp_path):
    db, cfg, run_id, _mapping = _run(
        tmp_path, a_rev="C", b_rev="B", a_mark="Z1", b_mark="Z2"
    )
    _detect(db, cfg, run_id)
    assert _comparisons(db, run_id) == []
    db.close()


def test_unrelated_equal_value_does_not_add_a_second_comparison(tmp_path):
    db, cfg, run_id, _mapping = _run(
        tmp_path, a_rev="C", b_rev="B", extra_a=True
    )
    _detect(db, cfg, run_id)
    comparisons = _comparisons(db, run_id)
    assert len(comparisons) == 1
    state, detail = comparisons[0]
    assert state == "not_comparable"
    assert detail["element_identifier"] == "TYPELEVEL:Z1"
    assert detail["revision_pair_refusal"]["reason"] == (
        "cross_drawing_subject_local_reference_unproven"
    )
    assert _findings(db, run_id) == []
    db.close()


def test_ambiguous_revision_is_refused(tmp_path):
    db, cfg, run_id, _mapping = _run(tmp_path, a_rev="C", b_rev="?")
    _detect(db, cfg, run_id)
    assert all(
        state == "not_comparable"
        for state, _detail in _comparisons(db, run_id)
    )
    db.close()


def _context(
    page_uid: str,
    *,
    identifier: str,
    revision: str,
    project: str = "77031",
    revision_origins: tuple[str, ...] = ("native",),
):
    from bim_engine.native_dimension_comparison import _PageContext
    from bim_engine.profiles import norm_identifier

    return _PageContext(
        page_uid=page_uid,
        page_index=0,
        rel_path=f"{page_uid}.pdf",
        source_identifier=identifier,
        normalized_identifier=norm_identifier(identifier),
        titleblock_identifier=identifier,
        titleblock_normalized_identifier=norm_identifier(identifier),
        filename_identifier=identifier,
        identifier_source="titleblock",
        identity_agreement="agree",
        identity_ambiguity=None,
        titleblock_evidence_origin="native",
        ocr_only_titleblock_identity=False,
        revision_evidence_origins=revision_origins,
        project_evidence_origins=("native",),
        drawing_type=None,
        drawing_category="Grunnmynd",
        discipline=None,
        drawing_title=None,
        scale="1:50",
        revision=revision,
        revision_ambiguous=False,
        revision_problem=None,
        project=project,
        project_ambiguous=False,
        project_problem=None,
        source_ok=True,
        identity_ok=True,
    )


def _observation(page_uid: str, identifier: str):
    from bim_engine.skill_dimension import (
        DIM_BASIS_NATIVE_GENERAL_ANNOTATION,
        VALID_OK,
        DimensionObservation,
    )

    return DimensionObservation(
        page_uid=page_uid,
        source_identifier=identifier,
        raw_value="204",
        value=204.0,
        unit="mm",
        family="length",
        direction="horizontal",
        element_identifier="TYPELEVEL:K1",
        property_name="marked_element_extent",
        pdf_x=100.0,
        pdf_y=100.0,
        evidence_text="204",
        basis=DIM_BASIS_NATIVE_GENERAL_ANNOTATION,
        validation_status=VALID_OK,
        unit_basis="printed_mm",
    )


def _graph(
    a: str,
    b: str,
    *,
    reference_type: str = "note_reference",
    target_identifier: str | None = "S-101",
):
    from types import SimpleNamespace

    from bim_engine.constants import EDGE_DRAWING_MENTIONS

    relationship = SimpleNamespace(
        edge_type=EDGE_DRAWING_MENTIONS,
        source_page_uid=a,
        target_page_uid=b,
        target_identifier=target_identifier or b,
        is_resolved=True,
        reference_type=reference_type,
        basis="direct",
        confidence=0.7,
        reference_id=1,
        edge_key="edge",
        resolution_status="resolved_unique",
        evidence={},
    )

    class _Graph:
        def relationships_between(self, _a, _b):
            return [relationship]

    return _Graph()


def test_cross_drawing_gate_refuses_same_printed_base():
    from bim_engine.native_dimension_comparison import _cross_drawing_revision_evidence

    a = _context("page-a", identifier="A-101", revision="C")
    b = _context("page-b", identifier="A-101", revision="B")
    pair = frozenset(("page-a", "page-b"))
    subject = ("TYPELEVEL:K1", "MARKED_ELEMENT_EXTENT", "horizontal")
    observations = {
        ("page-a", subject): _observation("page-a", "A-101"),
        ("page-b", subject): _observation("page-b", "A-101"),
    }
    assert (
        _cross_drawing_revision_evidence(
            a,
            b,
            pair,
            _graph("page-a", "page-b"),
            observations,
            subject,
            subject_local_admitted=True,
        )
        is None
    )


def test_cross_drawing_gate_requires_subject_local_admission():
    from bim_engine.native_dimension_comparison import _cross_drawing_revision_evidence

    a = _context("page-a", identifier="A-101", revision="C")
    b = _context("page-b", identifier="S-101", revision="B")
    pair = frozenset(("page-a", "page-b"))
    subject = ("TYPELEVEL:K1", "MARKED_ELEMENT_EXTENT", "horizontal")
    observations = {
        ("page-a", subject): _observation("page-a", "A-101"),
        ("page-b", subject): _observation("page-b", "S-101"),
    }
    assert (
        _cross_drawing_revision_evidence(
            a,
            b,
            pair,
            _graph("page-a", "page-b", reference_type="callout_target"),
            observations,
            subject,
        )
        is None
    )


def test_cross_drawing_gate_refuses_non_native_revision_evidence():
    from bim_engine.native_dimension_comparison import _cross_drawing_revision_evidence

    a = _context("page-a", identifier="A-101", revision="C")
    b = _context(
        "page-b", identifier="S-101", revision="B", revision_origins=("ocr",)
    )
    pair = frozenset(("page-a", "page-b"))
    subject = ("TYPELEVEL:K1", "MARKED_ELEMENT_EXTENT", "horizontal")
    observations = {
        ("page-a", subject): _observation("page-a", "A-101"),
        ("page-b", subject): _observation("page-b", "S-101"),
    }
    assert (
        _cross_drawing_revision_evidence(
            a,
            b,
            pair,
            _graph("page-a", "page-b"),
            observations,
            subject,
            subject_local_admitted=True,
        )
        is None
    )


def test_cross_drawing_gate_refuses_a_bare_reference_type():
    from bim_engine.native_dimension_comparison import _cross_drawing_revision_evidence

    a = _context("page-a", identifier="A-101", revision="C")
    b = _context("page-b", identifier="S-101", revision="B")
    pair = frozenset(("page-a", "page-b"))
    subject = ("TYPELEVEL:K1", "MARKED_ELEMENT_EXTENT", "horizontal")
    observations = {
        ("page-a", subject): _observation("page-a", "A-101"),
        ("page-b", subject): _observation("page-b", "S-101"),
    }
    assert (
        _cross_drawing_revision_evidence(
            a,
            b,
            pair,
            _graph("page-a", "page-b", reference_type=None),
            observations,
            subject,
            subject_local_admitted=True,
        )
        is None
    )


def test_cross_drawing_gate_refuses_a_reference_to_a_third_page():
    from bim_engine.native_dimension_comparison import _cross_drawing_revision_evidence

    a = _context("page-a", identifier="A-101", revision="C")
    b = _context("page-b", identifier="S-101", revision="B")
    pair = frozenset(("page-a", "page-b"))
    subject = ("TYPELEVEL:K1", "MARKED_ELEMENT_EXTENT", "horizontal")
    observations = {
        ("page-a", subject): _observation("page-a", "A-101"),
        ("page-b", subject): _observation("page-b", "S-101"),
    }
    assert (
        _cross_drawing_revision_evidence(
            a,
            b,
            pair,
            _graph("page-a", "page-b", target_identifier="X-999"),
            observations,
            subject,
            subject_local_admitted=True,
        )
        is None
    )


def test_cross_drawing_gate_admits_only_the_explicit_evidence():
    from bim_engine.native_dimension_comparison import _cross_drawing_revision_evidence

    a = _context("page-a", identifier="A-101", revision="C")
    b = _context("page-b", identifier="S-101", revision="B")
    pair = frozenset(("page-a", "page-b"))
    subject = ("TYPELEVEL:K1", "MARKED_ELEMENT_EXTENT", "horizontal")
    observations = {
        ("page-a", subject): _observation("page-a", "A-101"),
        ("page-b", subject): _observation("page-b", "S-101"),
    }
    evidence = _cross_drawing_revision_evidence(
        a,
        b,
        pair,
        _graph("page-a", "page-b", reference_type="callout_target"),
        observations,
        subject,
        subject_local_admitted=True,
    )
    assert evidence is not None
    assert evidence["basis"] == (
        "different_sheet_identifiers_explicit_cross_drawing_reference"
    )
    assert evidence["relationship_authority"] == (
        "subject_local_admitted_view_reference"
    )
    assert evidence["revision_claim"] is False
    assert evidence["source_revision"] == "C"
    assert evidence["target_revision"] == "B"
    assert evidence["revision_order_known"] is False