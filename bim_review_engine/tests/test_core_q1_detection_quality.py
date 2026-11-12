"""CORE-Q1 engineering detection quality — ground-truth set and rule regression.

Two kinds of proof live here.

1. **Ground truth** (``tests/_core_q1_fixture``): real synthetic PDFs ingested by
   the production extraction/indexing/detection path. Each case states the
   engineering truth independently of the implementation and asserts the observed
   outcome. A refusal is never counted as a successful discrepancy detection, and
   the ground truth records which cases are expected to be refused.

2. **Rule regression** for CORE-Q1: a dimension-line stroke that runs on past both
   extension lines must not decide the measured span when the termination
   geometry the producer already locates reproduces the printed value at the
   declared scale. Before this rule, such sheets could not produce any
   comparison at all (every annotation stayed ``ambiguous``), so a real
   discrepancy between two sheets was silently missed.

The bridge-level (subprocess) measurements for the same cases are recorded in
``snapshots/core_q1/`` by ``tools/core_q1_measure.py``.
"""

from __future__ import annotations

import json
from pathlib import Path

import fitz

from bim_engine.config import Config
from bim_engine.detection import DetectionController
from bim_engine.dimension_annotations import (
    BOUNDARY_BASIS_STROKE,
    BOUNDARY_BASIS_TERMINATION,
    DIMENSION_ANNOTATION_VERSION,
    detect_dimension_annotations,
)
from bim_engine.storage import Database
from tests._core_q1_fixture import (
    ID_A,
    ID_B,
    ID_C,
    ID_E,
    MM_PER_PT,
    plan_sheet_pdf,
)
from tests._pdf_fixture import run_pdf_run

SCALE_TEXT = "1:50"


def _detect(db: Database, cfg: Config, run_id: str):
    from dataclasses import replace

    return DetectionController(
        db, replace(cfg, native_dimension_comparison_enabled=True)
    ).detect(run_id)


def _annotations(db: Database, run_id: str, page_uid: str) -> list[dict]:
    return [
        dict(row)
        for row in db.conn.execute(
            "SELECT * FROM dimension_annotations WHERE run_id = ? AND page_uid = ? "
            "ORDER BY printed_value",
            (run_id, page_uid),
        )
    ]


def _comparisons(db: Database, run_id: str) -> list[dict]:
    out = []
    for row in db.conn.execute(
        "SELECT comparison_state, deterministic_json FROM visual_comparisons "
        "WHERE run_id = ? ORDER BY comparison_id",
        (run_id,),
    ):
        out.append(
            {
                "state": row["comparison_state"],
                "detail": json.loads(row["deterministic_json"] or "{}"),
            }
        )
    return out


def _findings(db: Database, run_id: str) -> list[dict]:
    return [
        dict(row)
        for row in db.conn.execute(
            "SELECT * FROM visual_findings WHERE run_id = ?", (run_id,)
        )
    ]


# ---------------------------------------------------------------------------
# Rule regression (CORE-Q1)
# ---------------------------------------------------------------------------


def _spans_and_geometry(*, value: int, overshoot: float):
    """One printed value, its dimension line, extension lines and a footprint."""

    from tests._core_q1_fixture import H, W  # noqa: F401  (documented page size)

    length = float(value) / MM_PER_PT
    x0, x1 = 200.0, 200.0 + length
    y = 300.0
    geometry = [
        {
            "k": "s",
            "x0": x0 - overshoot,
            "y0": y,
            "x1": x1 + overshoot,
            "y1": y,
            "style": "solid",
            "w": 0.5,
            "path": 1,
            "item": 0,
            "seqno": 1,
            "layer": "",
        }
    ]
    for offset, boundary in ((2, x0), (3, x1)):
        geometry.append(
            {
                "k": "s",
                "x0": boundary,
                "y0": y - 7.0,
                "x1": boundary,
                "y1": y + 7.0,
                "style": "solid",
                "w": 0.5,
                "path": 1,
                "item": 0,
                "seqno": offset,
                "layer": "",
            }
        )
    mid = (x0 + x1) / 2.0
    spans = [
        {
            "text": str(value),
            "x0": mid - 14.0,
            "y0": y - 14.0,
            "x1": mid + 14.0,
            "y1": y - 4.0,
            "size": 10.0,
            "direction_x": 1.0,
            "direction_y": 0.0,
            "evidence_origin": "native",
        },
        {
            "text": SCALE_TEXT,
            "x0": 60.0,
            "y0": 150.0,
            "x1": 85.0,
            "y1": 162.0,
            "size": 10.0,
            "direction_x": 1.0,
            "direction_y": 0.0,
            "evidence_origin": "native",
        },
    ]
    return spans, geometry, (x0, x1)


def _detect_annotations(spans, geometry):
    return detect_dimension_annotations(
        page_uid="page-q1",
        spans=spans,
        geometry=geometry,
        page_width=1191.0,
        page_height=842.0,
        scale=SCALE_TEXT,
        geometry_version="2.2.0",
    )


def test_overshoot_dimension_is_measured_between_its_real_terminations():
    """The stroke runs 3.5 pt past both extension lines; the text says 2000 mm."""

    spans, geometry, (x0, x1) = _spans_and_geometry(value=2000, overshoot=3.5)
    detection = _detect_annotations(spans, geometry)
    rows = [item for item in detection.annotations if item.printed_text == "2000"]
    assert len(rows) == 1
    row = rows[0]
    assert row.status == "supported"
    assert row.termination["boundary_basis"] == BOUNDARY_BASIS_TERMINATION
    # The measured boundaries are the extension-line coordinates, not the
    # overshooting stroke endpoints.
    assert abs(row.boundaries[0] - x0) < 0.05
    assert abs(row.boundaries[1] - x1) < 0.05
    assert abs(row.span_pt - (x1 - x0)) < 0.05
    # The stroke span is preserved as evidence, not silently discarded.
    assert row.termination["stroke_span_pt"] is not None
    assert row.termination["stroke_span_pt"] > row.span_pt
    assert row.scale_error is not None and row.scale_error <= 0.02
    assert row.scale_agreement is True


def test_an_agreeing_stroke_span_is_never_re_measured():
    """Without drafting overshoot the historical stroke boundary is unchanged."""

    spans, geometry, (x0, x1) = _spans_and_geometry(value=2000, overshoot=0.0)
    detection = _detect_annotations(spans, geometry)
    rows = [item for item in detection.annotations if item.printed_text == "2000"]
    assert len(rows) == 1
    row = rows[0]
    assert row.status == "supported"
    assert row.termination["boundary_basis"] == BOUNDARY_BASIS_STROKE
    assert row.termination["stroke_span_pt"] is None
    assert abs(row.boundaries[0] - x0) < 0.05
    assert abs(row.boundaries[1] - x1) < 0.05


def test_a_contradictory_printed_value_is_still_refused():
    """Overshoot plus a value that matches no declared scale stays ambiguous.

    The correction only relocates the boundaries; it never makes an inconsistent
    printed value agree with the drawing.
    """

    spans, geometry, _ = _spans_and_geometry(value=2000, overshoot=3.5)
    # Claim 3000 mm on a span drawn for 2000 mm.
    spans[0]["text"] = "3000"
    detection = _detect_annotations(spans, geometry)
    rows = [item for item in detection.annotations if item.printed_text == "3000"]
    assert len(rows) == 1
    assert rows[0].status in ("ambiguous", "refused")
    assert rows[0].scale_agreement is False


def test_annotation_version_records_the_rule_change():
    # 2.7.0 is the CORE-Q1 termination-boundary rule. CORE-Q2 keeps it and adds
    # the printed-mark ambiguity rule; CORE-Q3 keeps both and adds the
    # contextual view-label role; CORE-Q4 keeps all of them and adds the
    # geometric footprint-candidate rule, so the version only moves forward.
    # GENERALIZATION-4F advanced the additive evidence layer (2.14.0) with
    # source-pointer localization; the CORE-Q1 span correction is unchanged.
    # CONSTRUCTION REVIEW-18 advanced the annotation evidence layer (2.19.0) with
    # the value-independent candidate-selection record; the span correction is
    # unchanged. CONSTRUCTION REVIEW-19 advances it (2.20.0) with the geometry-
    # first correspondence record; the span correction is unchanged.
    # CONSTRUCTION REVIEW-21 advances it (2.21.0) only for scale-cue recognition;
    # the span correction is unchanged.
    assert DIMENSION_ANNOTATION_VERSION == "2.21.0"


# ---------------------------------------------------------------------------
# Ground truth through the production pipeline
# ---------------------------------------------------------------------------


def test_case1_equal_dimensions_are_confirmed_as_equality(tmp_path):
    db, cfg, run_id, mapping = run_pdf_run(
        tmp_path,
        {
            "a.pdf": lambda path: plan_sheet_pdf(
                path, number=ID_A, value=2000, mark="Z1", reference=ID_B
            ),
            "b.pdf": lambda path: plan_sheet_pdf(
                path, number=ID_B, value=2000, mark="Z1", reference=ID_A
            ),
        },
        edges=(("a.pdf", "b.pdf"),),
    )
    try:
        outcome = _detect(db, cfg, run_id)
        report = outcome.native_dimension_comparison
        assert report["status"] == "completed"
        comparisons = [
            item
            for item in _comparisons(db, run_id)
            if item["detail"].get("pipeline") == "v1_general_annotation"
        ]
        assert len(comparisons) == 1
        assert comparisons[0]["state"] == "comparable_equal"
        assert comparisons[0]["detail"]["element_identifier"] == "TYPELEVEL:Z1"
        assert comparisons[0]["detail"]["property_name"] == "marked_element_extent"
        assert comparisons[0]["detail"]["source"]["value"] == 2000
        assert comparisons[0]["detail"]["target"]["value"] == 2000
        assert _findings(db, run_id) == []
    finally:
        db.close()


def test_case2_a_genuine_discrepancy_is_detected_with_source_evidence(tmp_path):
    db, cfg, run_id, mapping = run_pdf_run(
        tmp_path,
        {
            "a.pdf": lambda path: plan_sheet_pdf(
                path, number=ID_A, value=2000, mark="Z1", reference=ID_C
            ),
            "c.pdf": lambda path: plan_sheet_pdf(
                path, number=ID_C, value=2100, mark="Z1", reference=ID_A
            ),
        },
        edges=(("a.pdf", "c.pdf"),),
    )
    try:
        _detect(db, cfg, run_id)
        comparisons = [
            item
            for item in _comparisons(db, run_id)
            if item["detail"].get("pipeline") == "v1_general_annotation"
        ]
        assert len(comparisons) == 1
        detail = comparisons[0]["detail"]
        assert comparisons[0]["state"] == "comparable_different"
        assert detail["delta"] == 100.0
        assert detail["scope"] == "type_level"
        for side in ("source", "target"):
            assert detail[side]["page_uid"] in mapping.values()
            assert detail[side]["pdf_x"] is not None
            assert detail[side]["pdf_y"] is not None
        findings = _findings(db, run_id)
        assert len(findings) == 1
        assert findings[0]["severity"] == "inquiry"
        assert findings[0]["source_page_uid"] in mapping.values()
    finally:
        db.close()


def test_case2b_the_same_discrepancy_drawn_with_production_overshoot_is_detected(
    tmp_path,
):
    """Before CORE-Q1 this pair produced no comparison at all."""

    db, cfg, run_id, mapping = run_pdf_run(
        tmp_path,
        {
            "a.pdf": lambda path: plan_sheet_pdf(
                path, number=ID_A, value=2000, mark="Z1",
                reference=ID_C, overshoot_pt=3.5,
            ),
            "c.pdf": lambda path: plan_sheet_pdf(
                path, number=ID_C, value=2100, mark="Z1",
                reference=ID_A, overshoot_pt=3.5,
            ),
        },
        edges=(("a.pdf", "c.pdf"),),
    )
    try:
        for rel_path, page_uid in mapping.items():
            rows = _annotations(db, run_id, page_uid)
            assert rows, rel_path
            assert all(row["status"] == "supported" for row in rows), rows
            payload = json.loads(rows[0]["termination_json"] or "{}")
            assert payload["boundary_basis"] == BOUNDARY_BASIS_TERMINATION
        _detect(db, cfg, run_id)
        comparisons = [
            item
            for item in _comparisons(db, run_id)
            if item["detail"].get("pipeline") == "v1_general_annotation"
        ]
        assert len(comparisons) == 1
        detail = comparisons[0]["detail"]
        assert comparisons[0]["state"] == "comparable_different"
        assert {detail["source"]["value"], detail["target"]["value"]} == {2000.0, 2100.0}
        findings = _findings(db, run_id)
        assert len(findings) == 1
        comparison = json.loads(findings[0]["comparison_json"] or "{}")
        assert comparison["evidence_authority"] == "native_mark_association_candidate"
        assert comparison["advisory_authority"] == (
            "advisory_type_level_printed_mark_association"
        )
    finally:
        db.close()


def test_case6_similar_geometry_with_a_different_mark_is_not_compared(tmp_path):
    db, cfg, run_id, _mapping = run_pdf_run(
        tmp_path,
        {
            "a.pdf": lambda path: plan_sheet_pdf(
                path, number=ID_A, value=2000, mark="Z1", reference=ID_E
            ),
            "e.pdf": lambda path: plan_sheet_pdf(
                path, number=ID_E, value=2100, mark="U4", reference=ID_A
            ),
        },
        edges=(("a.pdf", "e.pdf"),),
    )
    try:
        outcome = _detect(db, cfg, run_id)
        assert _comparisons(db, run_id) == []
        assert _findings(db, run_id) == []
        report = outcome.native_dimension_comparison
        assert report["pairs_considered"] == 0
        assert report["engineering_gap_reason"] == "no_comparable_subjects"
    finally:
        db.close()


def test_case7_missing_scale_authority_refuses_the_comparison(tmp_path):
    db, cfg, run_id, mapping = run_pdf_run(
        tmp_path,
        {
            "a.pdf": lambda path: plan_sheet_pdf(
                path, number=ID_A, value=2000, mark="Z1", reference=ID_B
            ),
            "b.pdf": lambda path: plan_sheet_pdf(
                path, number=ID_B, value=2000, mark="Z1", reference=ID_A,
                scale_text=None,
            ),
        },
        edges=(("a.pdf", "b.pdf"),),
    )
    try:
        _detect(db, cfg, run_id)
        assert _comparisons(db, run_id) == []
        assert _findings(db, run_id) == []
        sheet_b = _annotations(db, run_id, mapping["b.pdf"])
        assert sheet_b
        assert all(row["scale_agreement"] == 0 for row in sheet_b)
        assert all(row["status"] != "supported" for row in sheet_b)
    finally:
        db.close()

