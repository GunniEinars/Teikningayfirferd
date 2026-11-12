"""CONSTRUCTION REVIEW-25 subject-local cross-drawing correspondence.

CR24 admitted a type-level comparison across two distinct drawings when a
*page-level* printed reference joined them and both pages carried the same
project/mark, even though the revision letters differed. CR25 established that
the page reference alone does not establish subject identity: a general body note
can join two drawings whose marks are reused for unrelated elements.

The production path now requires the existing subject-local CORE-Q5 binding: a
native printed callout must resolve to exactly one target view, and both readings
must lie inside the referenced source/target views. These tests use the
production extract -> index -> reference resolution -> detection path and real
PDFs. The ground truth is declared below and is never written by the engine.
"""

from __future__ import annotations

import json

from dataclasses import replace

import fitz

from bim_engine.config import Config
from bim_engine.detection import DetectionController
from bim_engine.review_contract import build_review_contract
from tests import _core_q5_fixture as q5
from tests._pdf_fixture import _insert, run_pdf_run

NOTE_TEXT = "SJÁ TEIKNINGU C50.901"


def _run(tmp_path, source_builder, target_builder):
    db, cfg, run_id, mapping = run_pdf_run(
        tmp_path,
        {"source.pdf": source_builder, "target.pdf": target_builder},
        edges=(),
    )
    cfg = replace(cfg, native_dimension_comparison_enabled=True)
    detection = DetectionController(db, cfg).detect(run_id)
    return detection, db, run_id, mapping


def _comparisons(db, run_id):
    return [
        (row["comparison_state"], json.loads(row["deterministic_json"]))
        for row in db.conn.execute(
            "SELECT comparison_state, deterministic_json FROM visual_comparisons "
            "WHERE run_id = ? ORDER BY comparison_id",
            (run_id,),
        )
    ]


def _findings(db, run_id):
    return [
        dict(row)
        for row in db.conn.execute(
            "SELECT * FROM visual_findings WHERE run_id = ? ORDER BY visual_finding_id",
            (run_id,),
        )
    ]


def _source(value: int = 2000, issue: str = "C"):
    def build(path):
        return q5.build_source_sheet(
            path,
            number="C50.900",
            issue=issue,
            target_number="C50.901",
            value=value,
            mark="U1",
        )

    return build


def _target(value: int = 2100, issue: str = "B"):
    def build(path):
        return q5.build_target_sheet(
            path,
            number="C50.901",
            issue=issue,
            value=value,
            mark="U1",
        )

    return build


def _note_source(value: int = 2000, issue: str = "C"):
    """A source sheet with a general body note instead of a local callout."""

    def build(path):
        source = q5.build_source_sheet(
            path,
            number="C50.900",
            issue=issue,
            target_number="C50.901",
            value=value,
            mark="U1",
            include_callout=False,
        )
        doc = fitz.open(str(source))
        page = doc[0]
        # Outside both view frames: a page-general note, not a subject anchor.
        _insert(page, 700.0, 130.0, NOTE_TEXT, 10.0)
        doc.saveIncr()
        doc.close()
        return source

    return build


def _target_subject_outside_referenced_view(value: int = 2100, issue: str = "B"):
    def build(path):
        return q5.build_target_mark_outside_view(
            path,
            number="C50.901",
            issue=issue,
            value=value,
        )

    return build


SCENES = {
    "subject_local_equal": {
        "source": _source(value=2000),
        "target": _target(value=2000),
        "expected": {
            "admitted": True,
            "outcome": "equal",
            "findings": 0,
        },
        "justification": (
            "The printed callout resolves to one target view; the same U1 mark is "
            "independently admitted inside both referenced views; the values agree. "
            "The independent sheet revision letters are not a revision claim."
        ),
    },
    "subject_local_changed": {
        "source": _source(value=1900),
        "target": _target(value=2000),
        "expected": {
            "admitted": True,
            "outcome": "different",
            "findings": 1,
        },
        "justification": (
            "The same subject-local identity evidence as the equality case; only "
            "the numeric value differs, so the existing comparator produces one "
            "advisory inquiry and no confirmed defect."
        ),
    },
    "page_note_subject_outside_view": {
        "source": _note_source(value=2000),
        "target": _target_subject_outside_referenced_view(value=2100),
        "expected": {
            "admitted": False,
            "outcome": "none",
            "findings": 0,
            "refusal": "cross_drawing_subject_local_reference_unproven",
        },
        "justification": (
            "A general body note names the drawing, but the referenced view carries "
            "U2 and U1 is in a different view. The page reference must not bind U1."
        ),
    },
    "callout_subject_outside_view": {
        "source": _source(value=2000),
        "target": _target_subject_outside_referenced_view(value=2100),
        "expected": {
            "admitted": False,
            "outcome": "none",
            "findings": 0,
        },
        "justification": (
            "The callout resolves to the view carrying U2. A U1 dimension elsewhere "
            "on the sheet must not be borrowed to force a comparison."
        ),
    },
    "equal_value_different_mark": {
        "source": _source(value=2000),
        "target": _target(value=2000),
        "expected": {
            "admitted": False,
            "outcome": "none",
            "findings": 0,
            "target_mark": "U9",
        },
        "justification": (
            "Equal numeric values are not identity. A different printed mark remains "
            "a different type-level subject."
        ),
    },
    "missing_reference": {
        "source": _source(value=2000),
        "target": _target(value=2000),
        "expected": {
            "admitted": False,
            "outcome": "none",
            "findings": 0,
            "omit_source_callout": True,
        },
        "justification": (
            "Without a native printed reference there is no relationship at all; "
            "no subject pair or comparison may be invented."
        ),
    },
    "ambiguous_target_view": {
        "source": _source(value=2000),
        "target": _target(value=2100),
        "expected": {
            "admitted": False,
            "outcome": "none",
            "findings": 0,
            "ambiguous_target_view": True,
        },
        "justification": (
            "The callout label matches two printed target view headings. The "
            "ambiguity must refuse the subject binding, not fall back to the page."
        ),
    },
}


def _builders(scene: dict):
    source = scene["source"]
    target = scene["target"]
    expected = scene["expected"]
    if expected.get("omit_source_callout"):
        def source_without_callout(path):
            return q5.build_source_sheet(
                path,
                number="C50.900",
                issue="C",
                target_number="C50.901",
                value=2000,
                mark="U1",
                include_callout=False,
            )

        source = source_without_callout
    if expected.get("target_mark") == "U9":
        def target_u9(path):
            return q5.build_target_sheet(
                path,
                number="C50.901",
                issue="B",
                value=2000,
                mark="U9",
            )

        target = target_u9
    if expected.get("ambiguous_target_view"):
        def target_ambiguous(path):
            return q5.build_target_sheet(
                path,
                number="C50.901",
                issue="B",
                value=2100,
                mark="U1",
                heading_a="1 SNIÐ",
                heading_b="1 SNIÐ",
            )

        target = target_ambiguous
    return source, target


def test_subject_local_equal_across_independent_revisions(tmp_path):
    scene = SCENES["subject_local_equal"]
    source, target = _builders(scene)
    detection, db, run_id, _mapping = _run(tmp_path, source, target)
    comparisons = _comparisons(db, run_id)
    assert len(comparisons) == 1
    state, detail = comparisons[0]
    assert state == "comparable_equal"
    assert detail["element_identifier"] == "TYPELEVEL:U1"
    assert detail["source"]["value"] == detail["target"]["value"] == 2000
    assert detail["revision_basis"] == (
        "different_sheet_identifiers_explicit_cross_drawing_reference"
    )
    evidence = detail["cross_drawing_revision"]
    assert evidence["relationship_authority"] == (
        "subject_local_admitted_view_reference"
    )
    assert evidence["revision_claim"] is False
    assert evidence["revision_order_known"] is False
    assert evidence["same_base_revision_pair"] is False
    assert evidence["physical_instance_correspondence"] is False
    assert evidence["source_identifier"] != evidence["target_identifier"]
    assert detail["scope"] == "type_level"
    assert detail["page_relationship"]["view_relationship_established"] is False
    assert detail["page_relationship"]["physical_instance_correspondence"] is False
    assert _findings(db, run_id) == []
    db.close()


def test_subject_local_changed_value_is_one_advisory_inquiry(tmp_path):
    scene = SCENES["subject_local_changed"]
    source, target = _builders(scene)
    detection, db, run_id, _mapping = _run(tmp_path, source, target)
    comparisons = _comparisons(db, run_id)
    assert len(comparisons) == 1
    state, detail = comparisons[0]
    assert state == "comparable_different"
    assert detail["revision_basis"] == (
        "different_sheet_identifiers_explicit_cross_drawing_reference"
    )
    findings = _findings(db, run_id)
    assert len(findings) == 1
    finding = findings[0]
    assert finding["severity"] == "inquiry"
    assert finding["category"] == "conflicting_dimension"
    assert finding["review_status"] == "unreviewed"
    payload = json.loads(finding["comparison_json"])
    assert payload["cross_drawing_revision"]["revision_claim"] is False
    assert payload["cross_drawing_revision"][
        "physical_instance_correspondence"
    ] is False
    db.close()


def test_page_note_with_subject_outside_view_is_refused(tmp_path):
    scene = SCENES["page_note_subject_outside_view"]
    source, target = _builders(scene)
    detection, db, run_id, _mapping = _run(tmp_path, source, target)
    comparisons = _comparisons(db, run_id)
    assert len(comparisons) == 1
    state, detail = comparisons[0]
    assert state == "not_comparable"
    assert detail["revision_basis"] is None
    assert detail["cross_drawing_revision"] is None
    refusal = detail["revision_pair_refusal"]
    assert refusal is not None
    assert refusal["reason"] == scene["expected"]["refusal"]
    assert refusal["identity_evidence"]["admission_reason"] == (
        scene["expected"]["refusal"]
    )
    report = detection.native_dimension_comparison
    assert report["cross_revision_refusal_counts"][
        scene["expected"]["refusal"]
    ] == 1
    assert _findings(db, run_id) == []

    contract = build_review_contract(db, run_id)
    item = contract["comparisons"]["items"][0]
    assert item["revision_basis"] is None
    assert item["cross_drawing_revision"] is None
    db.close()


def test_callout_with_subject_outside_view_is_refused(tmp_path):
    scene = SCENES["callout_subject_outside_view"]
    source, target = _builders(scene)
    _detection, db, run_id, _mapping = _run(tmp_path, source, target)
    for state, detail in _comparisons(db, run_id):
        assert state == "not_comparable"
        assert detail["cross_drawing_revision"] is None
    assert _findings(db, run_id) == []
    db.close()


def test_equal_value_different_mark_is_not_correspondence(tmp_path):
    scene = SCENES["equal_value_different_mark"]
    source, target = _builders(scene)
    _detection, db, run_id, _mapping = _run(tmp_path, source, target)
    assert _comparisons(db, run_id) == []
    assert _findings(db, run_id) == []
    db.close()


def test_missing_reference_creates_no_comparison(tmp_path):
    scene = SCENES["missing_reference"]
    source, target = _builders(scene)
    _detection, db, run_id, _mapping = _run(tmp_path, source, target)
    assert _comparisons(db, run_id) == []
    assert _findings(db, run_id) == []
    db.close()


def test_ambiguous_target_view_refuses_subject_binding(tmp_path):
    scene = SCENES["ambiguous_target_view"]
    source, target = _builders(scene)
    _detection, db, run_id, _mapping = _run(tmp_path, source, target)
    assert _findings(db, run_id) == []
    for state, detail in _comparisons(db, run_id):
        assert state == "not_comparable"
        assert detail["cross_drawing_revision"] is None
    db.close()


def test_repeat_detection_keeps_one_current_claim(tmp_path):
    scene = SCENES["subject_local_equal"]
    source, target = _builders(scene)
    _detection, db, run_id, _mapping = _run(tmp_path, source, target)
    cfg = Config(
        data_dir=tmp_path / "unused",
        native_dimension_comparison_enabled=True,
    )
    # The first test helper already ran one detect; run it again on the same run.
    DetectionController(db, cfg).detect(run_id)
    contract = build_review_contract(db, run_id)["comparisons"]
    assert contract["current_count"] == 1
    assert contract["stale_count"] == 0
    assert contract["distinct_current_claims"] == 1
    assert db.conn.execute(
        "SELECT COUNT(*) FROM visual_comparisons WHERE run_id = ?", (run_id,)
    ).fetchone()[0] == 1
    db.close()


def test_scene_ground_truth_is_explicit():
    """The declared scenes are independent of any engine prediction."""

    assert SCENES["subject_local_equal"]["expected"] == {
        "admitted": True,
        "outcome": "equal",
        "findings": 0,
    }
    assert SCENES["subject_local_changed"]["expected"]["findings"] == 1
    assert SCENES["page_note_subject_outside_view"]["expected"]["admitted"] is False
    assert SCENES["callout_subject_outside_view"]["expected"]["admitted"] is False
    assert SCENES["equal_value_different_mark"]["expected"]["admitted"] is False
    assert SCENES["missing_reference"]["expected"]["admitted"] is False
    assert SCENES["ambiguous_target_view"]["expected"]["admitted"] is False
