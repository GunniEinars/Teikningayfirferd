"""ADAPTIVE ENGINE-2A: generalized (non-rectangular) measurement subjects.

These tests drive real synthetic drawing PDFs through the production extraction,
indexing and detection paths. They never inject a subject payload and never call
the grid classifier's internals to manufacture a result.

The positive class is a native dimension between two identified structural grid
axes. Its identity is the canonical axis pair, not the printed value. The negative
cases cover missing evidence, ambiguous axis identity, an inset reading, a wrong
scale authority, equal values on different pairs, conflicting values on one pair,
rotation, and the existing closed-footprint subject regression.
"""

from __future__ import annotations

import json
from pathlib import Path

import fitz
import pytest

from bim_engine.analysis_coverage import build_coverage_summary
from bim_engine.detection import DetectionController
from bim_engine.report_pdf import ReportOptions, build_review_report_pdf
from bim_engine.review_contract import CONTRACT_VERSION, build_review_contract
from bim_engine.storage import Database
from tests._core_q10_fixture import grid_sheet
from tests._pdf_fixture import run_pdf_run

A9_A10_A11 = (
    {"label": "A9", "edge": "top", "coord": 200.0},
    {"label": "A10", "edge": "top", "coord": 450.0},
    {"label": "A11", "edge": "top", "coord": 700.0},
)
A9_A10 = (
    {"label": "A9", "edge": "top", "coord": 200.0},
    {"label": "A10", "edge": "top", "coord": 450.0},
)
DIM_8820 = {"value": 8820.0, "endpoints": (200.0, 450.0), "y": 300.0}


def _subjects(db: Database, run_id: str) -> list[dict]:
    out: list[dict] = []
    for row in db.conn.execute(
        "SELECT annotation_key, printed_value, status, property_name, "
        "identity_scope, evidence_json, page_uid FROM dimension_annotations "
        "WHERE run_id = ? ORDER BY printed_value, annotation_key",
        (run_id,),
    ):
        evidence = json.loads(row["evidence_json"] or "{}")
        geometric = evidence.get("geometric_subject") or {}
        if not isinstance(geometric, dict):
            continue
        out.append(
            {
                "annotation_key": row["annotation_key"],
                "printed_value": row["printed_value"],
                "status": row["status"],
                "property_name": row["property_name"],
                "identity_scope": row["identity_scope"],
                "page_uid": row["page_uid"],
                "subject": geometric,
            }
        )
    return out


def _grid_subjects(db: Database, run_id: str) -> list[dict]:
    return [
        item
        for item in _subjects(db, run_id)
        if (item["subject"].get("semantic_subject") or {}).get("category")
        == "grid_axis_span"
    ]


def _grid_candidates(db: Database, run_id: str) -> list[dict]:
    # CONSTRUCTION REVIEW-17 added a second measurement-subject class
    # (``feature_span``). These AE-2A tests are about the grid class only, so the
    # helper is scoped to it; the grid expectations are unchanged.
    out = []
    for item in _subjects(db, run_id):
        measurement = item["subject"].get("measurement_subject")
        if isinstance(measurement, dict) and measurement.get(
            "subject_class"
        ) == "grid_axis_span":
            out.append({**item, "measurement": measurement})
        for competing in item["subject"].get("competing_measurement_subjects") or []:
            if (
                isinstance(competing, dict)
                and competing.get("subject_class") == "grid_axis_span"
            ):
                out.append({**item, "measurement": competing})
    return out


def _one_grid_run(tmp_path: Path, **kwargs):
    db, cfg, run_id, mapping = run_pdf_run(
        tmp_path, {"drawing.pdf": lambda path: grid_sheet(path, **kwargs)}
    )
    return db, cfg, run_id, mapping


def test_native_grid_axis_span_is_a_value_independent_subject(tmp_path):
    db, cfg, run_id, _ = _one_grid_run(
        tmp_path, axes=A9_A10_A11, dimension=DIM_8820
    )
    rows = _grid_subjects(db, run_id)
    assert len(rows) == 1
    item = rows[0]
    subject = item["subject"]
    semantic = subject["semantic_subject"]
    measurement = subject["measurement_subject"]

    assert subject["highest_stage"] == "E"
    assert semantic["category"] == "grid_axis_span"
    assert semantic["property"] == "grid_span_length"
    assert semantic["identifier"] == "GRID:H:A10-A9"
    assert semantic["identity_scope"] == "page_grid_axis_pair"
    assert semantic["value_independent"] is True
    assert semantic["comparison_admitted"] is False
    assert item["property_name"] == "grid_span_length"
    assert item["identity_scope"] == "page_grid_axis_pair"

    # The printed value is documentary; it is not part of the identity.
    assert measurement["property"] == "grid_span_length"
    assert measurement["printed_value_used_for_subject_identity"] is False
    assert "8820" not in semantic["identity_key"]
    evidence = measurement["evidence"]
    assert evidence["axis_pair"] == ["A10", "A9"]
    assert evidence["scale_denominator"] == 100
    assert evidence["scale_agreement"] is True
    assert evidence["unit"] == "mm"
    assert evidence["grid_line_span_mm"] == pytest.approx(8819.444, abs=0.01)
    assert evidence["coordinate_frame"] == "cropbox_unrotated"
    assert evidence["page_rotation"] == 0
    assert measurement["comparison"]["admitted"] is False
    assert (
        subject["cross_view_correspondence"]["status"]
        == "withheld_grid_axis_cross_page_identity_not_established"
    )


def test_missing_grid_evidence_creates_no_grid_subject(tmp_path):
    db, cfg, run_id, _ = _one_grid_run(tmp_path, axes=(), dimension=DIM_8820)
    assert _grid_subjects(db, run_id) == []
    assert _grid_candidates(db, run_id) == []


def test_inset_reading_is_withheld_not_promoted(tmp_path):
    db, cfg, run_id, _ = _one_grid_run(
        tmp_path,
        axes=A9_A10,
        dimension={"value": 8640.0, "endpoints": (202.55, 447.45), "y": 300.0},
    )
    assert _grid_subjects(db, run_id) == []
    candidates = _grid_candidates(db, run_id)
    assert len(candidates) == 1
    measurement = candidates[0]["measurement"]
    assert measurement["admission"] == "withheld"
    assert measurement["status"] == "inset_or_face_dimension"
    assert "shorter than the native grid-line separation" in measurement["refusal_reason"]


def test_ambiguous_axis_identity_is_withheld(tmp_path):
    db, cfg, run_id, _ = _one_grid_run(
        tmp_path,
        axes=(
            {"label": "A9", "edge": "top", "coord": 200.0},
            {"label": "A10", "edge": "top", "coord": 202.0},
        ),
        dimension=DIM_8820,
    )
    assert _grid_subjects(db, run_id) == []
    candidates = _grid_candidates(db, run_id)
    assert len(candidates) == 1
    measurement = candidates[0]["measurement"]
    assert measurement["admission"] == "withheld"
    assert measurement["status"] == "ambiguous_axis_identity"
    assert "more than one printed axis" in measurement["refusal_reason"]


def test_incorrect_scale_authority_withholds_the_grid_subject(tmp_path):
    db, cfg, run_id, _ = _one_grid_run(
        tmp_path, axes=A9_A10, dimension=DIM_8820, scale_label=None
    )
    assert _grid_subjects(db, run_id) == []


def test_equal_values_on_different_axis_pairs_stay_distinct(tmp_path):
    db, cfg, run_id, _ = _one_grid_run(
        tmp_path,
        axes=A9_A10_A11,
        dimension=DIM_8820,
        extra_dimensions=(
            {"value": 8820.0, "endpoints": (450.0, 700.0), "y": 340.0},
        ),
    )
    rows = _grid_subjects(db, run_id)
    assert len(rows) == 2
    identities = {
        row["subject"]["semantic_subject"]["identity_key"] for row in rows
    }
    identifiers = {
        row["subject"]["semantic_subject"]["identifier"] for row in rows
    }
    assert len(identities) == 2
    assert identifiers == {"GRID:H:A10-A9", "GRID:H:A10-A11"}
    # Same printed value does not merge the subjects.
    assert {row["printed_value"] for row in rows} == {8820.0}


def test_same_axis_pair_with_conflicting_values_admits_only_the_geometric_match(
    tmp_path,
):
    db, cfg, run_id, _ = _one_grid_run(
        tmp_path,
        axes=A9_A10,
        dimension=DIM_8820,
        extra_dimensions=(
            {"value": 8840.0, "endpoints": (200.0, 450.0), "y": 340.0},
        ),
    )
    admitted = _grid_subjects(db, run_id)
    assert len(admitted) == 1
    assert admitted[0]["printed_value"] == 8820.0
    candidates = _grid_candidates(db, run_id)
    assert len(candidates) == 2
    by_value = {item["printed_value"]: item["measurement"] for item in candidates}
    assert by_value[8840.0]["admission"] == "withheld"
    assert by_value[8840.0]["identifier"] == "GRID:H:A10-A9"
    assert by_value[8840.0]["comparison"]["admitted"] is False


def test_rotated_page_keeps_the_subject_in_the_stored_frame(tmp_path):
    db, cfg, run_id, _ = _one_grid_run(
        tmp_path, axes=A9_A10, dimension=DIM_8820, rotation=90
    )
    rows = _grid_subjects(db, run_id)
    assert len(rows) == 1
    semantic = rows[0]["subject"]["semantic_subject"]
    measurement = rows[0]["subject"]["measurement_subject"]
    evidence = measurement["evidence"]
    assert semantic["direction"] == "vertical"  # displayed orientation
    assert evidence["page_rotation"] == 90
    assert evidence["coordinate_frame"] == "cropbox_unrotated"
    assert evidence["axis_a"]["grid_line"]["coordinate"] in (200.0, 450.0)


def test_existing_closed_footprint_subject_wins_and_grid_is_competing(tmp_path):
    db, cfg, run_id, _ = _one_grid_run(
        tmp_path,
        axes=A9_A10,
        dimension={"value": 8820.0, "endpoints": (200.0, 450.0), "y": 340.0},
        footprint=(200.0, 250.0, 450.0, 300.0),
        mark="U1",
    )
    rows = _subjects(db, run_id)
    assert len(rows) == 1
    subject = rows[0]["subject"]
    assert subject["highest_stage"] == "E"
    semantic = subject["semantic_subject"]
    assert semantic["category"] == "marked_element_extent"
    assert semantic["identifier"] == "TYPELEVEL:U1"
    assert rows[0]["property_name"] == "marked_element_extent"
    competing = subject["competing_measurement_subjects"]
    assert len(competing) == 1
    assert competing[0]["identifier"] == "GRID:H:A10-A9"
    assert competing[0]["admission"] == "withheld_competing_explicit_subject"
    assert subject["measurement_subject"] is None


def test_geometric_coincidence_without_a_semantic_subject_is_not_a_grid_subject(
    tmp_path,
):
    db, cfg, run_id, _ = _one_grid_run(
        tmp_path,
        axes=(),
        dimension={"value": 8820.0, "endpoints": (200.0, 450.0), "y": 340.0},
        footprint=(200.0, 250.0, 450.0, 300.0),
    )
    assert _grid_subjects(db, run_id) == []
    assert _grid_candidates(db, run_id) == []
    assert all(
        (item["subject"].get("semantic_subject") or {}).get("category")
        != "grid_axis_span"
        for item in _subjects(db, run_id)
    )


def test_subject_evidence_persists_across_a_restart(tmp_path):
    db, cfg, run_id, _ = _one_grid_run(tmp_path, axes=A9_A10, dimension=DIM_8820)
    before = _grid_subjects(db, run_id)
    assert len(before) == 1
    identity = before[0]["subject"]["semantic_subject"]["identity_key"]
    db.close()

    reopened = Database(cfg.db_path)
    reopened.init_schema()
    after = _grid_subjects(reopened, run_id)
    assert len(after) == 1
    assert after[0]["subject"]["semantic_subject"]["identity_key"] == identity
    coverage_a = build_coverage_summary(
        reopened, run_id, task_complete=True, engineering_rules="complete"
    ).to_dict()
    coverage_b = build_coverage_summary(
        reopened, run_id, task_complete=True, engineering_rules="complete"
    ).to_dict()
    assert (
        coverage_a["measurement_subject_coverage"]
        == coverage_b["measurement_subject_coverage"]
    )
    reopened.close()


def test_normal_full_analysis_projects_subject_coverage_without_fabricating_a_comparison(
    tmp_path,
):
    db, cfg, run_id, _ = _one_grid_run(
        tmp_path,
        axes=A9_A10_A11,
        dimension=DIM_8820,
        extra_dimensions=(
            {"value": 8820.0, "endpoints": (450.0, 700.0), "y": 340.0},
        ),
    )
    cfg.native_dimension_comparison_enabled = True
    outcome = DetectionController(db, cfg).detect(run_id)
    assert outcome.status == "completed"

    contract = build_review_contract(db, run_id)
    assert contract["contract_version"] == CONTRACT_VERSION
    coverage = contract["analysis_coverage"]
    measurement = coverage["measurement_subject_coverage"]
    assert measurement["subject_class_counts"] == {"grid_axis_span": 2}
    assert measurement["qualified_observations"] == 2
    assert measurement["qualified_distinct_identities"] == 2
    assert measurement["comparison_admitted_subjects"] == 0
    assert measurement["comparison_authority"] == "not_established"
    assert any(
        "grid-axis span subject" in text for text in coverage.get("limitations") or []
    )
    # No comparison or finding is manufactured from a grid subject.
    assert contract["comparisons"]["count"] == 0
    assert contract.get("findings") == []
    comparisons = contract.get("comparisons") or {}
    comparison_items = (
        comparisons.get("items") if isinstance(comparisons, dict) else comparisons
    )
    assert all(
        (item.get("property") or "") != "grid_span_length"
        for item in comparison_items or []
    )
    assert not any(
        (item.get("rule_id") or "") == "grid_axis_span"
        for item in contract.get("findings") or []
    )

    outdir = tmp_path / "reports"
    for kind in ("management", "detailed"):
        output = outdir / f"{kind}.pdf"
        result = build_review_report_pdf(
            db,
            run_id,
            options=ReportOptions(report_kind=kind, include_evidence=False),
            output_path=output,
        )
        assert Path(result.output_path) == output
        doc = fitz.open(output)
        text = "\n".join(page.get_text() for page in doc)
        doc.close()
        assert "grid-ásviðföng" in text
        assert "samanburðir úr þeim" in text
