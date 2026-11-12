"""CORE-Q5 — printed view reference as a cross-drawing subject-binding scope.

Two layers of proof:

* the production pipeline (extraction → indexing → reference resolution → view
  detection → native comparison) ingests each synthetic PDF pair, so every
  view link, subject and comparison is earned by the pipeline;
* the assertions distinguish a *drawing/view relationship* from a
  *subject-property comparison*: a callout can be admitted as navigation while
  the subject binding is refused.

The fixtures are synthetic (no client drawings). They prove admission,
value-independent identity and fail-closed behaviour, not real-world drawing
accuracy.
"""

from __future__ import annotations

import json
import sqlite3
from pathlib import Path

import pytest

from bim_engine.detection import DetectionController
from bim_engine.native_dimension_comparison import (
    NATIVE_DIMENSION_COMPARISON_VERSION,
    VIEW_REFERENCE_BINDING_VERSION,
    VIEW_REFERENCE_SCOPE,
)
from bim_engine.view_references import VIEW_REFERENCE_VERSION
from tests._core_q5_fixture import SCENES
from tests._pdf_fixture import run_pdf_run


def _run_scene(tmp_path: Path, scene: str):
    truth = SCENES[scene]
    db, cfg, run_id, mapping = run_pdf_run(tmp_path, truth["pdfs"], edges=())
    cfg.native_dimension_comparison_enabled = True
    detection = DetectionController(db, cfg).detect(run_id)
    return detection, db, run_id, mapping


def _rows(db, run_id: str, table: str):
    db.conn.row_factory = sqlite3.Row
    return [
        dict(row)
        for row in db.conn.execute(
            f"SELECT * FROM {table} WHERE run_id = ?", (run_id,)
        )
    ]


def _comparisons(db, run_id: str):
    return [
        (row, json.loads(row.get("deterministic_json") or "{}"))
        for row in _rows(db, run_id, "visual_comparisons")
    ]


def _findings(db, run_id: str):
    return _rows(db, run_id, "visual_findings")


def _report(detection):
    return dict(detection.native_dimension_comparison or {})


@pytest.mark.parametrize("scene", [
    "shared_reference_no_shared_subject",
    "missing_target_drawing",
    "incompatible_properties",
    "similar_values_different_subjects",
    "ocr_only_reference",
    "repeated_target_identifier",
    "revision_relationship",
])
def test_correct_refusal_cases_stay_refused(tmp_path, scene):
    detection, db, run_id, _mapping = _run_scene(tmp_path, scene)
    try:
        truth = SCENES[scene]["expected"]
        assert truth["admission"] is False
        assert _findings(db, run_id) == []
        for _row, payload in _comparisons(db, run_id):
            assert payload.get("comparison_state") not in (
                "comparable_equal",
                "comparable_different",
            )
        report = _report(detection)
        assert report["different_comparisons"] == 0
        assert report["equal_comparisons"] == 0
        assert int(report.get("view_reference_subject_pairs_admitted") or 0) == 0
    finally:
        db.close()


def test_same_subject_different_value_is_admitted_value_independently(tmp_path):
    """Case 1/2: identical identity evidence, different numeric value."""

    equal_dir = tmp_path / "equal"
    equal_dir.mkdir()
    equal_detection, equal_db, equal_run, _ = _run_scene(
        equal_dir, "same_subject_equal"
    )
    different_dir = tmp_path / "different"
    different_dir.mkdir()
    different_detection, different_db, different_run, _ = _run_scene(
        different_dir, "same_subject_different"
    )
    try:
        equal_comparisons = _comparisons(equal_db, equal_run)
        different_comparisons = _comparisons(different_db, different_run)
        equal_findings = _findings(equal_db, equal_run)
        different_findings = _findings(different_db, different_run)

        assert len(equal_comparisons) == 1
        assert len(different_comparisons) == 1
        equal_row, equal_payload = equal_comparisons[0]
        different_row, different_payload = different_comparisons[0]

        # Exactly the same subject identity and binding basis.
        for payload in (equal_payload, different_payload):
            assert payload["scope"] == "type_level"
            assert payload["pipeline"] == "v1_general_annotation"
            assert payload["relationship"]["kind"] == VIEW_REFERENCE_SCOPE
            assert payload["relationship"]["binding_status"] == "admitted"
            assert payload["relationship"]["value_independent_identity"] is True
            assert payload["relationship"]["revision_claim"] is False
            assert payload["relationship"]["source_view_key"]
            assert payload["relationship"]["target_view_key"]
            assert payload["relationship"]["source_drawing_identifier"] == "C50.900"
            assert payload["relationship"]["target_drawing_identifier"] == "C50.901"
            assert payload["source"]["pdf_x"] is not None
            assert payload["target"]["pdf_x"] is not None
        assert (
            equal_payload["element_identifier"]
            == different_payload["element_identifier"]
        )
        assert equal_payload["property_name"] == different_payload["property_name"]
        assert equal_payload["direction"] == different_payload["direction"]
        assert equal_payload["subject_key"] == different_payload["subject_key"]

        # Only the value differs.
        assert equal_payload["source"]["value"] == 2000.0
        assert equal_payload["target"]["value"] == 2000.0
        assert different_payload["source"]["value"] == 2000.0
        assert different_payload["target"]["value"] == 2100.0
        assert equal_row["comparison_state"] == "comparable_equal"
        assert different_row["comparison_state"] == "comparable_different"
        assert equal_findings == []
        assert len(different_findings) == 1
    finally:
        equal_db.close()
        different_db.close()


def test_ambiguous_target_view_refuses_the_subject_binding(tmp_path):
    detection, db, run_id, _mapping = _run_scene(tmp_path, "ambiguous_target_view")
    try:
        report = _report(detection)
        assert report["different_comparisons"] == 0
        assert report["findings_inserted"] == 0
        assert report["refusal_counts"].get("view_reference_ambiguous") == 1
        assert report["view_reference_subject_pairs_refused"] == 1
        assert report["engineering_complete"] is False
        assert report["engineering_gap_reason"] == "view_reference_refused"
        comparisons = _comparisons(db, run_id)
        assert len(comparisons) == 1
        _row, payload = comparisons[0]
        assert payload["comparison_state"] == "not_comparable"
        assert payload["relationship"]["binding_status"] == "view_reference_ambiguous"
        assert payload["relationship"]["target_view_key"] is None
        assert _findings(db, run_id) == []
    finally:
        db.close()


def test_target_view_with_a_different_subject_refuses_the_page_level_fallback(tmp_path):
    """Case 12: the callout points at U2; a U1 elsewhere must not be borrowed."""

    detection, db, run_id, _mapping = _run_scene(
        tmp_path, "conflicting_view_subject"
    )
    try:
        report = _report(detection)
        assert report["different_comparisons"] == 0
        assert report["findings_inserted"] == 0
        assert (
            report["refusal_counts"].get("view_reference_subject_outside_view")
            == 1
        )
        assert report["view_reference_subject_pairs_refused"] == 1
        comparisons = _comparisons(db, run_id)
        assert len(comparisons) == 1
        _row, payload = comparisons[0]
        assert payload["comparison_state"] == "not_comparable"
        assert payload["element_identifier"] == "TYPELEVEL:U1"
        assert payload["relationship"]["target_view_heading"] == "1 SNIÐ"
        assert _findings(db, run_id) == []
    finally:
        db.close()


def test_two_subjects_in_the_referenced_view_never_select_the_wrong_member(tmp_path):
    detection, db, run_id, _mapping = _run_scene(
        tmp_path, "two_subjects_in_target_view"
    )
    try:
        comparisons = _comparisons(db, run_id)
        assert len(comparisons) == 1
        _row, payload = comparisons[0]
        assert payload["element_identifier"] == "TYPELEVEL:U1"
        assert payload["source"]["value"] == 2000.0
        assert payload["target"]["value"] == 2100.0
        # U2 is present in the target view but has no source counterpart.
        assert "TYPELEVEL:U2" not in json.dumps(payload)
    finally:
        db.close()


def test_view_reference_binding_version_is_recorded():
    # CORE-Q7 changed the persisted comparison view-field semantics, not the
    # view-reference binding rule, so the binding version stays 1.0.0 while the
    # native comparison contract advances.
    assert NATIVE_DIMENSION_COMPARISON_VERSION == "1.22.0"
    assert VIEW_REFERENCE_BINDING_VERSION == "1.0.0"
    # GENERALIZATION-4F adds the read-only stage-F/source-pointer projection
    # fields; the CORE-Q5 binding rule and version are unchanged.
    assert VIEW_REFERENCE_VERSION == "view-reference/1.5.0"

